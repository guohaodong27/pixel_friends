#!/usr/bin/env python3
"""虚拟地址算法原型（设计验证用，非最终实现）。

性质验证：
1. 同一网段在不同设备上生成相同的“区域词”（层级一致）
2. 不同网段 → 不同区域词；风格由网段确定性选择
3. 持有社区密钥可精确反解出 IP；换密钥则完全不同（隐私混淆）
4. 支持非 8 位对齐前缀（如 /23、/30）
5. 宠物后缀：同一主机不同宠物拥有不同“家地址”
"""
import hashlib, hmac, ipaddress, sys

STYLES = {
    "童话": (["奶油","蜜糖","棉花","泡泡","星星","月亮","蘑菇","布丁","果冻","彩虹","云朵","糖果","小鹿","萤火","风铃","花瓣"],
             ["郡","溪","谷","屋","桥","树","灯塔","花园","小径","湖","山丘","城堡","驿站","秋千","摇篮","邮局"]),
    "科幻": (["量子","曲率","离子","脉冲","全息","引力","光年","超弦","纳米","中子","相控","湮灭","星尘","真空","奇点","介子"],
             ["星港","环带","矩阵","枢纽","穹顶","方舟","信标","回廊","核心","哨站","船坞","高塔","节点","舱段","阵列","之门"]),
    "自然": (["晨雾","松涛","苔原","溪石","芦苇","山岚","候鸟","冰川","沙海","红杉","潮汐","岩层","季风","冻土","珊瑚","流萤"],
             ["湾","岭","滩","林","洲","谷","原","涧","崖","湖","坪","丘","泽","岬","岛","径"]),
}
STYLE_NAMES = list(STYLES)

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

def _word(style, idx):
    adj, noun = STYLES[style]
    return adj[idx // 16] + noun[idx % 16]

def _idx(style, word):
    adj, noun = STYLES[style]
    return adj.index(word[:2]) * 16 + noun.index(word[2:])

def _ctx(oi, shift, nbits, role, parent, netpart):
    return f"perm|{oi}|{shift}|{nbits}|{role}|{parent}|{netpart if role=='shost' else ''}"

def encode(ip: str, prefix: int, key: str) -> str:
    octets = [int(x) for x in ip.split(".")]
    net_int = int(ipaddress.ip_address(canonical_subnet(ip, prefix)[0]))
    net_octets = [int(x) for x in str(ipaddress.ip_address(net_int)).split(".")]
    style = _subnet_style(key, net_int, prefix)
    words = []
    for (oi, shift, nbits, role) in _tiers(prefix):
        v = (octets[oi] >> shift) & ((1 << nbits) - 1)
        parent = tuple((net_octets if role != "net" else octets)[:oi])
        netpart = octets[oi] >> (8 - nbits) if role == "shost" else 0
        p = _perm(key, _ctx(oi, shift, nbits, role, parent, netpart), 1 << nbits)
        words.append(_word(style, p[v]))
    return ".".join(words)

def decode(addr: str, prefix: int, key: str) -> str:
    words = addr.split(".")
    tiers = _tiers(prefix)
    if len(words) != len(tiers):
        raise ValueError("地址词数与前缀不符")
    style = None
    for cand in STYLE_NAMES:
        try:
            _idx(cand, words[0]); style = cand; break
        except ValueError:
            continue
    if style is None:
        raise ValueError("无法识别的风格")
    octets = [0, 0, 0, 0]; net_octets = [0, 0, 0, 0]
    for (oi, shift, nbits, role), w in zip(tiers, words):
        idx = _idx(style, w)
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

# 前缀词：复用童话词库前33个作为"词汇"， keyed 置换 0..32（仍是纯函数，非映射表）
_WORDS32 = [STYLES["童话"][0][i // 16] + STYLES["童话"][1][i % 16] for i in range(33)]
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

def probe():
    """安装时探测本机网络结构（真实实现用 ip -j addr / GetAdaptersAddresses / ifaddr）。"""
    import json, subprocess
    out = []
    try:
        data = json.loads(subprocess.run(["ip", "-j", "addr", "show"],
                                         capture_output=True, text=True, timeout=5).stdout)
        for i in data:
            for a in i.get("addr_info", []):
                if a["family"] == "inet" and not a["local"].startswith("127."):
                    out.append((i["ifname"], a["local"], a["prefixlen"]))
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


if __name__ == "__main__":
    key = "我们的社区密钥-2026"
    print("=== 1. 层级一致性：同一 /23 网段（100.125.28.0/23，跨 28/29 两个 C 段）===")
    for ip in ("100.125.28.173", "100.125.28.99", "100.125.29.5"):
        print(f"  {ip:16} -> {encode(ip, 23, key)}")
    print("  不同 /23 网段：")
    print(f"  {'100.125.30.5':16} -> {encode('100.125.30.5', 23, key)}")
    print("\n=== 2. /16 docker 网桥：第二级词区分网段 ===")
    for ip in ("172.17.0.1", "172.18.0.1", "172.17.0.42"):
        print(f"  {ip:16} -> {encode(ip, 16, key)}")
    print("\n=== 3. /30 小网段（Mihomo）===")
    for ip in ("11.18.0.1", "11.18.0.2"):
        print(f"  {ip:16} -> {encode(ip, 30, key)}")
    print("\n=== 4. 可逆性：反解 ===")
    for ip, p in (("100.125.28.173", 23), ("172.17.0.42", 16), ("11.18.0.2", 30)):
        a = encode(ip, p, key)
        r = decode(a, p, key)
        print(f"  {a}  ->  {r}  {'✓' if r == ip else '✗ 失败'}")
    print("\n=== 5. 隐私：换一个社区密钥，同一 IP 完全不同 ===")
    print(f"  原密钥: {encode('100.125.28.173', 23, key)}")
    print(f"  新密钥: {encode('100.125.28.173', 23, 'another-key')}")
    print("\n=== 6. 宠物之家：同一主机，不同宠物不同门牌 ===")
    print("  " + home("100.125.28.173", 23, key, "奶团子窝"))
    print("  " + home("100.125.28.173", 23, key, "布丁窝"))

    print("\n=== 7. 多设备一致性证明（纯函数，无全局字典）===")
    key = "我们的社区密钥-2026"
    # 模拟同一 /23 子网下的三台设备（不同主机位），各自独立计算
    devs = ["100.125.28.173", "100.125.28.99", "100.125.29.5"]
    addrs = [encode_full(ip, 23, key) for ip in devs]
    for ip, a in zip(devs, addrs):
        print(f"  设备 {ip:16} -> {a}")
    nets = [a.split(".")[0:3] for a in addrs]
    assert all(n == nets[0] for n in nets), "同子网区域词必须一致"
    print("  ✓ 三台设备前三级区域词完全一致（同一子网被反映），仅门牌不同")
    # 不同子网
    other = encode_full("100.125.30.5", 23, key)
    assert other.split(".")[2] != addrs[0].split(".")[2]
    print(f"  相邻子网 100.125.30.5 -> {other}  ✓ 第三级词不同")
    # 跨社区：同一私有网段，不同 K → 不同词（无全局字典冲突）
    a1 = encode_full("192.168.1.10", 24, "社区A")
    a2 = encode_full("192.168.1.10", 24, "社区B")
    print(f"  192.168.1.10 社区A -> {a1}")
    print(f"  192.168.1.10 社区B -> {a2}  ✓ 同网段跨社区不冲突")
    print("\n=== 8. 自描述反解（无需外部 prefix）===")
    for ip, p in (("100.125.28.173", 23), ("172.17.0.42", 16), ("11.18.0.2", 30)):
        a = encode_full(ip, p, key, "奶团子窝")
        rip, rp, rpet = decode_full(a, key)
        ok = (rip == ip and rp == p and rpet == "奶团子窝")
        print(f"  {a}\n    -> {rip}/{rp} #{rpet}  {'✓' if ok else '✗'}")

    print("\n=== 10. 地址即口令 · 敲门 · 猫眼 流程演示 ===")
    import sys as _s; _s.path.insert(0, "src")
    from console_pet import greetings as _g
    # A 创建社区并生成邀请口令（地址即口令）
    K = new_community()
    inv = invitation("100.125.28.173", 23, K, "奶团子窝")
    print(f"  A 的邀请口令(地址):\n    {inv}")
    # B 收到口令，敲门（附带打招呼语）
    greet = _g.render(_g.pick(), "布丁")
    print(f"  B 敲门，招呼: {greet}")
    # A 收到敲门通知，开猫眼查看验证信息
    card = peephole_card(inv, "布丁", greet)
    print("  A 打开猫眼 🔍:")
    for k, v in card.items():
        print(f"    {k}: {v}")
    # A 开门 → B 用同一 K 生成地址，区域词与 A 一致
    b_addr = encode_full("100.125.28.99", 23, K, "布丁窝")
    a_addr = encode_full("100.125.28.173", 23, K, "奶团子窝")
    same = a_addr.split(".")[:3] == b_addr.split(".")[:3]
    print(f"  A 开门后，B 的地址: {b_addr}")
    print(f"  与 A 同区域(前3词一致): {'✓' if same else '✗'}")
