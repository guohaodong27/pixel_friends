"""虚拟地址正式实现（lexicon v1）。

探测优先 · 纯函数 · 无全局映射字典。详见 docs/DESIGN.md §3。
地址 = f(探测到的本地网络, 社区密钥)；同子网网络词共享；持密钥可反解。
"""
from __future__ import annotations
import hashlib, hmac, ipaddress

LEXICON_VERSION = 3   # v3: 语义从大到小 + 前缀标记词专属词汇

STYLES = {
    "童话": (["奶油","蜜糖","棉花","泡泡","星星","月亮","蘑菇","布丁","果冻","彩虹","云朵","糖果","小鹿","萤火","风铃","花瓣"],
             ["郡","溪","谷","屋","桥","树","灯塔","花园","小径","湖","山丘","城堡","驿站","秋千","摇篮","邮局"]),
    "科幻": (["量子","曲率","离子","脉冲","全息","引力","光年","超弦","纳米","中子","相控","湮灭","星尘","真空","奇点","介子"],
             ["星港","环带","矩阵","枢纽","穹顶","方舟","信标","回廊","核心","哨站","船坞","高塔","节点","舱段","阵列","之门"]),
    "自然": (["晨雾","松涛","苔原","溪石","芦苇","山岚","候鸟","冰川","沙海","红杉","潮汐","岩层","季风","冻土","珊瑚","流萤"],
             ["湾","岭","滩","林","洲","谷","原","涧","崖","湖","坪","丘","泽","岬","岛","径"]),
}
STYLE_NAMES = list(STYLES)

# v2: 每层语义规模 0=大域 1=中区 2=聚落 3=地标（小），地址从大到小读
SCALE_NOUNS = {
    "童话": [
        ["郡","王国","洲","城堡","都城","公国","领地","王庭","仙境","州","府","邦","帝国","域","大陆","乐园"],
        ["谷","湖","溪","山丘","花园","森林","丘陵","绿洲","盆地","树林","川","原","岛","泽","湾","草甸"],
        ["村","镇","驿站","邮局","市集","农庄","小径","桥","码头","学堂","磨坊","果园","牧场","营地","渡口","街坊"],
        ["树","屋","灯塔","秋千","摇篮","小屋","窝","树洞","信箱","风铃","水井","篱笆","帐篷","灯柱","石碑","花圃"],
    ],
    "科幻": [
        ["星域","帝国","联邦","星区","疆域","自治领","星省","大区","联合体","公国","星邦","辖区","星郡","总署","共同体","版图"],
        ["环带","星港","穹顶","矩阵","星云","旋臂","轨道","星环","走廊","扇区","象限","星团","航道","深空","带","区"],
        ["哨站","枢纽","船坞","空间站","基地","回廊","节点","舱段","阵列","前哨","平台","港","站","营","寨","堡"],
        ["高塔","核心","之门","天线","探针","反应堆","控制室","舱门","尖塔","碑","塔","柱","灯","标","信标","塔尖"],
    ],
    "自然": [
        ["洲","大陆","洋","高原","盆地","山脉","沙漠","雨林","草原","群岛","海","疆","域","带","区","省"],
        ["岭","谷","湾","湖","川","原","泽","峡","丘","滩","林","涧","岬","岛","坪","崖"],
        ["村","寨","渡","驿","集","营","屯","庄","坞","埠","关","隘","径","桥","市","口"],
        ["树","石","泉","洞","巢","穴","亭","台","碑","柱","灯","塔","井","篱","篷","墩"],
    ],
}
SCALE_NAMES = ["大域", "中区", "聚落", "地标"]

def _scale_for(tiers, i):
    """网络层按位置递减(域→区→落)，主机/跨界主机位=最小地标。"""
    if tiers[i][3] in ("host", "shost"):
        return 3
    return min(i, 2)

def _h(key: str, ctx: str) -> bytes:
    return hmac.new(key.encode(), ctx.encode(), hashlib.sha256).digest()

def _randbelow(key: str, ctx: str, n: int, counter: list) -> int:
    # HMAC-counter PRNG + rejection sampling（跨设备/跨语言可复现）
    while True:
        block = _h(key, ctx + "|" + str(counter[0])); counter[0] += 1
        v = int.from_bytes(block[:4], "big")
        limit = (1 << 32) - ((1 << 32) % n)
        if v < limit:
            return v % n

def _perm(key: str, ctx: str, n: int) -> list[int]:
    arr = list(range(n)); counter = [0]
    for i in range(n - 1, 0, -1):
        j = _randbelow(key, ctx, i + 1, counter)
        arr[i], arr[j] = arr[j], arr[i]
    return arr

def _inv(p: list[int]) -> list[int]:
    out = [0] * len(p)
    for i, v in enumerate(p):
        out[v] = i
    return out

def canonical_subnet(ip: str, prefix: int):
    """探测到的 (ip,prefix) 规范化为子网身份 (网络号, prefix)。
    同子网的所有设备规范化结果相同——这是"反映同一子网"的锚点。"""
    net = int(ipaddress.ip_address(ip)) & (((1 << 32) - (1 << (32 - prefix))) if prefix else 0)
    return str(ipaddress.ip_address(net)), prefix

def _tiers(prefix: int):
    """探测到的前缀 → 层级列表 (octet, shift, nbits, role)。
    跨界字节拆成 网络词(net)+主机词(shost)，保证网络词在同子网内完全共享。
    role: net=网络层 host=完整主机字节 shost=跨界字节的主机位"""
    t = []; full = prefix // 8; k = prefix % 8
    for i in range(full):
        t.append((i, 0, 8, "net"))
    if k:
        hb = 8 - k
        t.append((full, hb, k, "net"))       # 跨界字节的网络位
        t.append((full, 0, hb, "shost"))     # 跨界字节的主机位
    for j in range(full + (1 if k else 0), 4):
        t.append((j, 0, 8, "host"))
    return t

def _subnet_style(key, ip_int, prefix):
    mask = ((1 << 32) - (1 << (32 - prefix))) if prefix else 0
    net = ip_int & mask
    return STYLE_NAMES[int.from_bytes(_h(key, f"style|subnet|{net}|{prefix}")[:4], "big") % 3]

def _word(style, idx, scale=None):
    adj, noun = STYLES[style]
    if scale is None:
        return adj[idx // 16] + noun[idx % 16]
    return adj[idx // 16] + SCALE_NOUNS[style][scale][idx % 16]

def _idx(style, word, scale=None):
    adj, noun = STYLES[style]
    pool = noun if scale is None else SCALE_NOUNS[style][scale]
    return adj.index(word[:2]) * 16 + pool.index(word[2:])

def _ctx(oi, shift, nbits, role, parent, netpart):
    return f"perm|{oi}|{shift}|{nbits}|{role}|{parent}|{netpart if role=='shost' else ''}"

def encode(ip: str, prefix: int, key: str, force_style: str | None = None) -> str:
    octets = [int(x) for x in ip.split(".")]
    net_int = int(ipaddress.ip_address(canonical_subnet(ip, prefix)[0]))
    net_octets = [int(x) for x in str(ipaddress.ip_address(net_int)).split(".")]
    style = force_style or _subnet_style(key, net_int, prefix)
    tiers = _tiers(prefix)
    words = []
    for i, (oi, shift, nbits, role) in enumerate(tiers):
        v = (octets[oi] >> shift) & ((1 << nbits) - 1)
        parent = tuple((net_octets if role != "net" else octets)[:oi])
        netpart = octets[oi] >> (8 - nbits) if role == "shost" else 0
        p = _perm(key, _ctx(oi, shift, nbits, role, parent, netpart), 1 << nbits)
        words.append(_word(style, p[v], _scale_for(tiers, i)))
    return ".".join(words)

def decode(addr: str, prefix: int, key: str) -> str:
    words = addr.split(".")
    tiers = _tiers(prefix)
    if len(words) != len(tiers):
        raise ValueError("地址词数与前缀不符")
    style = None
    for cand in STYLE_NAMES:
        try:
            _idx(cand, words[0], 0); style = cand; break
        except ValueError:
            continue
    if style is None:
        raise ValueError("无法识别的风格")
    octets = [0, 0, 0, 0]; net_octets = [0, 0, 0, 0]
    for i, ((oi, shift, nbits, role), w) in enumerate(zip(tiers, words)):
        idx = _idx(style, w, _scale_for(tiers, i))
        parent = tuple((net_octets if role != "net" else octets)[:oi])
        netpart = net_octets[oi] >> (8 - nbits) if role == "shost" else 0
        p = _inv(_perm(key, _ctx(oi, shift, nbits, role, parent, netpart), 1 << nbits))
        v = p[idx]
        octets[oi] |= v << shift
        if role == "net":
            net_octets[oi] |= v << shift
    return ".".join(map(str, octets))

def home(ip, prefix, key, pet_slug):
    return encode(ip, prefix, key) + "#" + pet_slug


# ---------------- 规范子网身份 & 自描述地址 ----------------
def canonical_subnet(ip: str, prefix: int):
    """探测到的 (ip,prefix) 规范化为子网身份 (网络号, prefix)。
    同子网的所有设备规范化结果相同——这是"反映同一子网"的锚点。"""
    net = int(ipaddress.ip_address(ip)) & (((1 << 32) - (1 << (32 - prefix))) if prefix else 0)
    return str(ipaddress.ip_address(net)), prefix

# 前缀标记词：专属"印记/祝福"童话词汇（33个，对应前缀0..32），与地址层级词完全不重复。
# 用柔和童话名词（印记/星印/祝福/守护…）配可爱形容词，组合自然不突兀。keyed 置换可逆。
PREFIX_ADJ = ["奶油","蜜糖","棉花","泡泡","星星","月亮","云朵","糖果",
              "彩虹","果冻","蘑菇","布丁","小鹿","萤火","风铃","花瓣"]
PREFIX_NOUN = ["印记","符印","星印","月印","云印","花印","雪印","梦印",
               "心印","愿印","光印","灵印","祝福","守护","甜印","暖印"]
PREFIX_WORDS = [PREFIX_ADJ[i // 16] + PREFIX_NOUN[i % 16] for i in range(33)]
_WORDS32 = PREFIX_WORDS
def _prefix_perm(key):
    return _perm(key, "prefix|v1", 33)

def encode_full(ip, prefix, key, pet=None):
    """自描述地址：W0.W1.W2.W3 ~ 前缀词 [#窝名]。前缀词只依赖 K，可先解析。"""
    base = encode(ip, prefix, key)
    pt = _WORDS32[_prefix_perm(key)[prefix]]
    return base + "~" + pt + (("#" + pet) if pet else "")

def decode_full(addr, key):
    body, _, pet = addr.partition("#")
    base, _, pt = body.partition("~")
    prefix = _inv(_prefix_perm(key))[_WORDS32.index(pt)]
    ip = decode(base, prefix, key)
    return ip, prefix, (pet or None)

def _parse_netipaddress(txt):
    """解析 PowerShell Get-NetIPAddress 的 JSON → [(iface, ip, prefixlen)]。
    过滤回环与 APIPA(169.254)；单对象/数组/空输出都兼容。"""
    import json
    try:
        data = json.loads(txt or "")
    except Exception:
        return []
    if isinstance(data, dict):
        data = [data]
    out = []
    for a in data if isinstance(data, list) else []:
        ip = a.get("IPAddress", "")
        if ip and not ip.startswith("127.") and not ip.startswith("169.254."):
            out.append((a.get("InterfaceAlias", "if"), ip, int(a.get("PrefixLength", 24))))
    return out

def _parse_ipconfig(txt):
    """ipconfig 回退解析（中/英文系统均可）：只认合法掩码（二进制连续的1），
    网关/DNS 行不会误判成掩码。返回 [(iface, ip, prefixlen)]。"""
    import re
    def mask_prefix(s):
        parts = s.split(".")
        if len(parts) != 4:
            return None
        try:
            bits = "".join(f"{int(o):08b}" for o in parts)
        except ValueError:
            return None
        if len(bits) != 32 or "01" in bits:   # 1 后面出现 0 再出现 1 = 非连续掩码
            return None
        return bits.count("1")
    out = []
    iface, ip = "if", None
    for line in txt.splitlines():
        if line.strip() and not line[0].isspace():
            iface = line.strip().rstrip(":")   # 适配器标题行（无缩进）
            ip = None
        m = re.search(r"IPv4[^\d]*(\d+\.\d+\.\d+\.\d+)", line)
        if m:
            ip = m.group(1)
            continue
        if ip:
            m = re.search(r":\s*(\d+\.\d+\.\d+\.\d+)\s*$", line)
            if m:
                pl = mask_prefix(m.group(1))
                if pl is not None:
                    if not ip.startswith("127.") and not ip.startswith("169.254."):
                        out.append((iface, ip, pl))
                    ip = None
    return out

def probe():
    """跨平台探测本机网络。Windows: Get-NetIPAddress（真实前缀）；Linux: ip -j addr；
    macOS/BSD: ifconfig；通用回退: socket.getaddrinfo（前缀未知按 /24 估算）。"""
    import json, subprocess, re, socket, sys
    out = []
    if sys.platform == "win32":
        try:
            txt = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 "Get-NetIPAddress -AddressFamily IPv4 | "
                 "Select-Object InterfaceAlias,IPAddress,PrefixLength | ConvertTo-Json -Compress"],
                capture_output=True, text=True, encoding="oem", errors="replace",
                timeout=15).stdout
            out = _parse_netipaddress(txt)
            if out:
                return out
        except Exception:
            pass
        try:
            txt = subprocess.run(["ipconfig"], capture_output=True, text=True,
                                 encoding="oem", errors="replace", timeout=10).stdout
            out = _parse_ipconfig(txt)
            if out:
                return out
        except Exception:
            pass
    try:
        data = json.loads(subprocess.run(["ip", "-j", "addr", "show"],
                                         capture_output=True, text=True, timeout=5).stdout)
        for i in data:
            for a in i.get("addr_info", []):
                if a["family"] == "inet" and not a["local"].startswith("127."):
                    out.append((i["ifname"], a["local"], a["prefixlen"]))
        if out:
            return out
    except Exception:
        pass
    try:
        txt = subprocess.run(["ifconfig"], capture_output=True, text=True, timeout=5).stdout
        iface = None
        for line in txt.splitlines():
            m = re.match(r"^(\w[\w.]*):", line)
            if m:
                iface = m.group(1)
            m = re.search(r"inet (\d+\.\d+\.\d+\.\d+) netmask (0x[0-9a-f]+)", line)
            if m and not m.group(1).startswith("127."):
                out.append((iface or "if", m.group(1), bin(int(m.group(2), 16)).count("1")))
        if out:
            return out
    except Exception:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127."):
                out.append(("host", ip, 24))
    except Exception:
        pass
    return out



# ---------------- 地址即口令 · 敲门 · 猫眼 ----------------
KEY_BANK = [STYLES["童话"][0][i // 16] + STYLES["童话"][1][i % 16] for i in range(256)]

def new_community() -> str:
    """社区密钥 = 8 个随机词（64bit），本身即一段口令。"""
    import secrets
    return ".".join(secrets.choice(KEY_BANK) for _ in range(8))

def invitation(ip, prefix, key, pet) -> str:
    """邀请口令 = 密钥串 || 家庭地址。分享它 = 分享地址+进入社区的钥匙。"""
    return key + "||" + encode_full(ip, prefix, key, pet)

def parse_invitation(inv):
    key, _, addr = inv.partition("||")
    return key, addr

def peephole_card(inv, knocker_pet, greeting):
    """猫眼：收件人开门前看到的验证信息（不直接暴露完整 IP）。"""
    key, addr = parse_invitation(inv)
    ip, prefix, pet = decode_full(addr, key)
    region = ".".join(addr.split("#")[0].split("~")[0].split(".")[: (prefix // 8 + (1 if prefix % 8 else 0))])
    fp = _h(key, "peephole|" + knocker_pet).hex()[:8]
    return {"来客": knocker_pet, "招呼": greeting, "邀请方宠物": pet,
            "所在区域": region, "验证指纹": fp, "网段": f"{canonical_subnet(ip, prefix)[0]}/{prefix}"}



def dream_address(name: str, key: str) -> str:
    """NPC 梦境宠物地址：保留基准网段 198.18.0.0/15（永不真实路由）。"""
    h = int(hashlib.sha256(name.encode()).hexdigest(), 16)
    ip = f"198.18.{h % 256}.{(h >> 8) % 256}"
    return encode_full(ip, 16, key, name + "窝")

# ---------------- 网友虚拟地址（首段≥256，永不解析到真实IP） ----------------
_V_PRE = ["云端","星域","数据","梦境","光纤","像素","缓存","量子","虚空","霓虹","代码","银河","镜像","幻境","比特","星河"]
_V_SUF = ["之海","彼岸","深处","边缘","回廊","港湾","群岛","高原","绿洲","秘境","角落","星空","浅滩","隙间","尽头","摇篮"]
VIRTUAL_REALMS = [a + b for a in _V_PRE for b in _V_SUF]   # 256 个虚构界域
_VIRTUAL_SET = set(VIRTUAL_REALMS)
DREAM_STYLE = "童话"

def encode_virtual(v_ip, key: str, pet: str) -> str:
    """v_ip=(V,c,a,h)，V≥256 为网友虚拟界域。首词为界域名，其余按城市/区/门牌。"""
    V, c, a, h = v_ip
    words = [VIRTUAL_REALMS[V - 256]]
    for i, val in enumerate((c, a, h)):
        ctx = "vcity" if i == 0 else f"vperm|{i}|{V}"   # 城市段共享→同城网友同词
        p = _perm(key, ctx, 256)
        words.append(_word(DREAM_STYLE, p[val], i + 1))
    return ".".join(words) + "#" + pet

def decode_virtual(addr: str, key: str):
    body, _, pet = addr.partition("#")
    words = body.split(".")
    V = 256 + VIRTUAL_REALMS.index(words[0])
    vals = []
    for i, w in enumerate(words[1:]):
        idx = _idx(DREAM_STYLE, w, i + 1)
        ctx = "vcity" if i == 0 else f"vperm|{i}|{V}"
        p = _inv(_perm(key, ctx, 256))
        vals.append(p[idx])
    return (V, *vals), pet

def is_virtual_addr(addr: str) -> bool:
    return addr.split("#")[0].split(".")[0] in _VIRTUAL_SET

def dream_address(name: str, key: str, close_city: int | None = None) -> str:
    """网友地址：界域(≥256)虚构；close_city 给定则共享城市段（模拟同城）。"""
    h = int(hashlib.sha256(name.encode()).hexdigest(), 16)
    realm = h % 256
    city = close_city if close_city is not None else (h >> 8) % 256
    area = (h >> 16) % 256
    host = (h >> 24) % 256
    return encode_virtual((256 + realm, city, area, host), key, name + "窝")
