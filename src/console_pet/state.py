"""Pet state persistence with file locking."""
from __future__ import annotations
import contextlib, json, os, sys, time
if sys.platform == "win32":
    import msvcrt
else:
    import fcntl
from . import config

STAGES = ["egg", "baby", "child", "teen", "adult"]
STAGE_NAMES = {"egg": "蛋", "baby": "幼年体", "child": "成长体", "teen": "成熟体", "adult": "完全体"}
STAGE_LEVEL = {"egg": 0, "baby": 1, "child": 4, "teen": 7, "adult": 10}

def now() -> float:
    return time.time()

def default_state() -> dict:
    return {
        "version": 1,
        "created_at": now(),
        "pet_id": "",
        "home_name": "",
        "name": "",
        "desc": "",
        "genome": {},
        "hatched": False,
        "hatch_date": "",
        "energy": 0.0,
        "level": 0,
        "stage": "egg",
        "mood": "curious",
        "last_chat_at": 0.0,
        "last_usage_date": "",
        "last_proactive_at": 0.0,
        "last_event_at": 0.0,
        "pending_mutation": None,   # {key, omen, started_at, mature_at}
        "mutations": [],
        "accessory": "none",
        "activity": None,
        "outfit": None,
        "festival_action": None,
        "festival_action_until": 0.0,
        "festival_done_date": "",
        "festival_next_show": 0.0,
        "pending_memory": None,
        "memorial_done_date": "",
        "bless_done_date": "",
        "episodic": [],
        "learned_actions": [],
        "showing_off": None,
        "showing_off_until": 0.0,
        "last_learn_at": 0.0,
        "wardrobe": ["none"],
        "friends": [],
        "souvenirs": [],
        "chat_count": 0,
        "console_cursor": 0,        # notifications read by console
        "desktop_cursor": 0,
        "usage_seen": {},           # date -> energy counted (to allow corrections)
    }

@contextlib.contextmanager
def locked(pid=None):
    config.ensure_dirs()
    with open(config.lock_file(pid), "a+", encoding="utf-8") as f:
        if sys.platform == "win32":
            # msvcrt 按字节区间加锁：确保锁文件至少 1 字节，锁 [0,1)
            f.seek(0, os.SEEK_END)
            if f.tell() == 0:
                f.write("0"); f.flush()
            f.seek(0)
            while True:
                try:
                    msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
                    break
                except OSError:
                    time.sleep(0.05)   # LK_LOCK 重试约10次后抛错；继续等，语义对齐 flock
            try:
                yield
            finally:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            fcntl.flock(f, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)

def load(pid=None) -> dict | None:
    config.migrate_legacy()
    if not config.state_file(pid).exists():
        return None
    try:
        st = default_state()
        st.update(json.loads(config.state_file(pid).read_text(encoding="utf-8")))
        if not st.get("home_name"):
            st["home_name"] = st.get("name", "小宠物") + "窝"
        return st
    except Exception:
        return None

def save(st: dict, pid=None) -> None:
    config.ensure_dirs()
    tmp = config.state_file(pid).with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, config.state_file(pid))

def level_for_energy(energy: float, cfg: dict) -> int:
    n = 0
    k = cfg["energy_per_level_sq"]
    while energy >= k * (n + 1) * (n + 1):
        n += 1
        if n > 99:
            break
    return n

def stage_for_level(level: int, hatched: bool) -> str:
    if not hatched:
        return "egg"
    stage = "baby"
    for s in ("child", "teen", "adult"):
        if level >= STAGE_LEVEL[s]:
            stage = s
    return stage

def next_level_energy(level: int, cfg: dict) -> float:
    return cfg["energy_per_level_sq"] * (level + 1) ** 2

def mood_of(st: dict) -> str:
    t = now()
    hour = time.localtime().tm_hour
    if st["stage"] == "egg":
        return "curious"
    last_chat = st.get("last_chat_at") or st.get("created_at", t)
    last_event = st.get("last_event_at") or st.get("created_at", t)
    if t - last_chat < 3600:
        return "happy"
    if hour >= 23 or hour < 7:
        return "sleepy"
    if st.get("last_usage_date") == time.strftime("%Y-%m-%d"):
        return "excited"
    if t - last_chat > 3 * 86400 and t - last_event > 86400:
        return "lonely"
    return "calm"

MOOD_EMOJI = {"curious": "🥚", "happy": "😸", "excited": "✨", "calm": "😊", "sleepy": "😴", "lonely": "🥺"}
MOOD_NAMES = {"curious": "好奇", "happy": "开心", "excited": "兴奋", "calm": "安逸", "sleepy": "困困", "lonely": "想你"}
