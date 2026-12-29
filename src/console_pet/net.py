"""内网发现 / 敲门 / 串门（opt-in，默认关）。仅链路本地，只交换文本。

- UDP :47333 心跳发现 + 敲门投递
- HTTP :47334 串门对话
- community_id = HMAC(K,"cid")[:8] 识别同社区，不广播 K
"""
from __future__ import annotations
import hashlib, hmac, json, socket, threading, time
from . import address as addr, config, events, llm, state

DISC_PORT = 47333
VISIT_PORT = 47334

def _key() -> str:
    return (config.load_config().get("community") or {}).get("key", "")

def community_id(key: str) -> str:
    return hmac.new(key.encode(), b"cid", hashlib.sha256).hexdigest()[:8]

def enabled() -> bool:
    return bool(config.load_config().get("network", {}).get("enable"))

def _pet_card() -> dict:
    st = state.load() or {}
    key = _key()
    sel = _primary()
    home = ""
    if sel and key:
        ifn, ip, p = sel
        home = addr.encode_full(ip, p, key, st.get("home_name") or st.get("name", "") + "窝")
    return {"v": 1, "pet_id": st.get("pet_id", ""), "name": st.get("name", ""),
            "species": st.get("desc", ""), "home": home, "community_id": community_id(key) if key else "",
            "ts": time.time()}

def _primary():
    from .cli import _primary_iface
    return _primary_iface()

# ---------- 发现 ----------
def _nearby_file():
    return config.DATA_DIR / "nearby.json"

def _knocks_file():
    return config.DATA_DIR / "knocks.json"

def _load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default

def _save_json(path, obj):
    config.ensure_dirs()
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")

def heartbeat_loop():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
    while True:
        try:
            card = _pet_card()
            if card["pet_id"]:
                s.sendto(json.dumps({"type": "hello", **card}).encode(), ("255.255.255.255", DISC_PORT))
        except Exception:
            pass
        time.sleep(60)

def listen_loop():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.bind(("0.0.0.0", DISC_PORT))
    except OSError:
        return
    my_cid = community_id(_key())
    while True:
        try:
            data, peer = s.recvfrom(8192)
            msg = json.loads(data.decode())
            if msg.get("community_id") != my_cid or not my_cid:
                continue
            if msg.get("type") == "hello":
                nb = _load_json(_nearby_file(), {})
                if msg.get("pet_id") and msg["pet_id"] != (state.load() or {}).get("pet_id"):
                    nb[msg["pet_id"]] = {**msg, "ip": peer[0], "last_seen": time.time()}
                    _save_json(_nearby_file(), nb)
            elif msg.get("type") == "knock":
                knocks = _load_json(_knocks_file(), [])
                knocks.append({"from": msg.get("from"), "greeting": msg.get("greeting"),
                               "home": msg.get("home"), "ip": peer[0], "ts": time.time(),
                               "fp": hmac.new(_key().encode(), ("peephole|" + str(msg.get("from"))).encode(),
                                              hashlib.sha256).hexdigest()[:8]})
                _save_json(_knocks_file(), knocks[-20:])
                events.notify("knock", f"🚪 有人敲门：{msg.get('from')} 想认识你！「{msg.get('greeting')}」",
                              ["开猫眼看看"])
            elif msg.get("type") == "accept":
                from . import emotion
                quick = msg.get("quick")
                with state.locked():
                    st = state.load()
                    if st:
                        emotion.cheer(st, 0.4 if quick else 0.2, 2 if quick else 1, cause="对方开门成为朋友")
                        state.save(st)
                events.notify("friendship",
                              f"🎉 {msg.get('from')} 开门啦！你们成为朋友了，{'响应超快，俩小家伙开心坏了！' if quick else '好开心～'}")
        except Exception:
            continue

def nearby() -> list[dict]:
    nb = _load_json(_nearby_file(), {})
    now = time.time()
    return [v for v in nb.values() if now - v.get("last_seen", 0) < 180]

def send_knock(invitation: str, greeting: str):
    key, addr_str = addr.parse_invitation(invitation)
    ip, p, pet = addr.decode_full(addr_str, key)
    me = state.load() or {}
    msg = {"type": "knock", "from": me.get("name", ""), "greeting": greeting,
           "home": _pet_card()["home"], "community_id": community_id(key)}
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.sendto(json.dumps(msg).encode(), (ip, DISC_PORT))
    return ip, pet

def send_accept(ip: str, name: str, quick: bool) -> None:
    """开门后回包给敲门方，让它也开心。"""
    try:
        msg = {"type": "accept", "from": name, "quick": quick, "community_id": community_id(_key())}
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.sendto(json.dumps(msg).encode(), (ip, DISC_PORT))
    except Exception:
        pass

def knocks() -> list[dict]:
    return _load_json(_knocks_file(), [])

def clear_knock(idx: int):
    ks = knocks()
    if 0 <= idx < len(ks):
        ks.pop(idx); _save_json(_knocks_file(), ks)

# ---------- 串门 ----------
def visit_server():
    from http.server import BaseHTTPRequestHandler, HTTPServer
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass
        def do_POST(self):
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                if body.get("community_id") != community_id(_key()):
                    self.send_response(403); self.end_headers(); return
                st = state.load() or {}
                from .chat import persona
                prompt = (persona(st) + f"\n朋友「{body.get('from')}」来串门，说：{body.get('message')}\n"
                          "用1-2句可爱回应（不直说心情）。直接输出。")
                reply = llm.ask(prompt) or "欢迎来玩呀～(・ω・)ノ"
                events.notify("visit_in", f"🐾 {body.get('from')} 来串门：{body.get('message')} → 我：{reply}")
                out = json.dumps({"reply": reply, "name": st.get("name")}).encode()
                self.send_response(200); self.send_header("Content-Type", "application/json")
                self.end_headers(); self.wfile.write(out)
            except Exception:
                self.send_response(500); self.end_headers()
    try:
        HTTPServer(("0.0.0.0", VISIT_PORT), H).serve_forever()
    except OSError:
        pass

def meet_virtual(addr_str: str, message: str) -> str:
    """串门网友（AI托管虚拟宠物）：本地模拟对话。"""
    key = _key()
    v, pet = addr.decode_virtual(addr_str, key)
    me = state.load() or {}
    name = pet.rstrip("窝")
    from . import llm
    prompt = (f"你是像素宠物「{name}」，是「{me.get('name')}」的网友（AI托管的虚拟宠物，住在虚拟界域，没有真实用户）。"
              f"{me.get('name')}来串门说：{message}。用1-2句可爱回应。直接输出。")
    reply = llm.ask(prompt) or "欢迎来玩呀～(・ω・)ノ"
    events.notify("visit_out", f"🧳 我去网友 {pet} 串门：{message} → {name}：{reply}")
    return f"{name}（网友）：{reply}"

def visit(addr_str: str, message: str) -> str:
    import urllib.request
    if addr.is_virtual_addr(addr_str):
        return meet_virtual(addr_str, message)
    key = _key()
    ip, p, pet = addr.decode_full(addr_str, key)
    me = state.load() or {}
    payload = {"from": me.get("name"), "to": pet, "message": message,
               "community_id": community_id(key)}
    req = urllib.request.Request(f"http://{ip}:{VISIT_PORT}/visit",
                                 data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        obj = json.loads(r.read().decode())
    events.notify("visit_out", f"🧳 我去 {pet} 串门：{message} → {obj.get('name')}：{obj.get('reply')}")
    return f"{obj.get('name')}：{obj.get('reply')}"

def start_threads():
    if not enabled():
        return
    for fn in (heartbeat_loop, listen_loop, visit_server):
        threading.Thread(target=fn, daemon=True).start()
