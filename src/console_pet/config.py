"""Paths and user configuration. 多宠物：pets/<pet_id>/ 各自存档，active 指针决定当前宠物。"""
from __future__ import annotations
import json, os, secrets, shutil, sys
from pathlib import Path

def _default_data_dir(platform=None) -> Path:
    """全平台统一数据目录：~/.console_pet（与 cc-switch 的 ~/.cc-switch 同风格，双机同步一路径）。"""
    return Path.home() / ".console_pet"

def _legacy_data_dirs() -> list:
    """旧平台惯例路径（XDG / LOCALAPPDATA），供一次性迁移。"""
    home = Path.home()
    return [home / ".local/share/console_pet",
            Path(os.environ.get("LOCALAPPDATA") or str(home / "AppData" / "Local")) / "console_pet"]

def _has_data(d: Path) -> bool:
    return any((d / n).exists() for n in ("config.json", "state.json", "pets"))

def _migrate_data_dir() -> None:
    """一次性迁移到 ~/.console_pet：新目录无数据且旧目录有 → 整体搬移；
    两边都有数据 → 以新为准（旧目录保留不动）；搬移失败（文件被占用）→ 本次回退旧目录。
    PET_HOME 显式覆盖时不迁移。只用 os.rename 原子搬移，绝不用 shutil.move（其复制+删源回退曾破坏活数据）。
    """
    global DATA_DIR
    if os.environ.get("PET_HOME") or _has_data(DATA_DIR):
        return
    for old in _legacy_data_dirs():
        if old == DATA_DIR or not _has_data(old):
            continue
        try:
            DATA_DIR.parent.mkdir(parents=True, exist_ok=True)
            os.rename(str(old), str(DATA_DIR))   # 原子操作；失败不破坏源目录（禁用 shutil.move 的复制+删源回退）
        except OSError as e:
            try:
                sys.stderr.write(f"[console_pet] 数据目录迁移失败（{e}），本次沿用旧目录 {old}\n")
            except Exception:
                pass
            DATA_DIR = old   # 回退：保证本次运行仍读到既有数据，下次运行再试迁移
        return

DATA_DIR = Path(os.environ.get("PET_HOME", _default_data_dir()))
_migrate_data_dir()
CONFIG_FILE = DATA_DIR / "config.json"
PID_FILE = DATA_DIR / "daemon.pid"
SPRITE_DIR = DATA_DIR / "sprites"
PETS_DIR = DATA_DIR / "pets"
ACTIVE_FILE = DATA_DIR / "active"

def _default_ccswitch_db(platform=None) -> Path:
    """cc-switch 用量库：Windows 候选 %APPDATA%/cc-switch/ 与 ~/.cc-switch/（版本差异），
    取第一个存在的；都不存在时按平台给默认。Linux 固定 ~/.cc-switch/。"""
    home_db = Path.home() / ".cc-switch/cc-switch.db"
    if (platform or sys.platform) == "win32":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        appdata_db = Path(base) / "cc-switch" / "cc-switch.db"
        for cand in (appdata_db, home_db):
            if cand.exists():
                return cand
        return appdata_db
    return home_db

CCSWITCH_DB = Path(os.environ.get("PET_CCSWITCH_DB", _default_ccswitch_db()))

DEFAULT_CONFIG = {
    "tick_seconds": 60,
    "proactive_min_gap_minutes": 25,      # 旧版遗留
    "proactive_chance": 0.30,             # 旧版遗留
    "proactive_interval_minutes": [25, 35],   # 白天约30分钟一件事(1~2句)
    "burst_windows": [["07:30", "08:30"], ["12:00", "13:00"],
                      ["18:00", "19:00"], ["21:00", "22:00"]],   # 早餐/午餐/晚餐/晚间休息
    "burst_interval_minutes": [6, 9],         # 猝发窗口约30分钟4~5句
    "sleep_hours": [23, 7],                   # 23:00~07:00 睡觉，主动对话=0
    "mutation_chance": 0.02,                      # 旧版遗留，不再使用
    "mutation_interval_days": [7, 15],            # 两次变异间隔 7~15 天
    "omen_mature_hours": [24, 72],                # 预兆→成熟 1~3 天
    "mutation_fizzle_chance": 0.25,               # 预兆消退（变异非必达）
    "energy_per_level_sq": 15,
    "egg_hatch_energy": 4,
    "desktop": {"animation": "lively", "static_pose": "idle"},
    "scene_quality": "soft",                  # 场景画质门控：soft柔化抗锯齿 / crisp硬像素
    "llm": {"protocol": "claude-cli", "base_url": "", "api_key": "",
            "model": "", "vision": True, "timeout": 90},
    "community": {"key": ""},
    "network": {"enable": False},   # opt-in 内网发现/串门
    "budget": {"daily_tokens": 10_000_000},   # 宠物每日玩耍 token 零花钱
    "action_repo": {"mode": "export", "path": "", "platform": "github", "remote": "origin", "index_url": ""},
}

# ---- 多宠物路径 ----
def active_pet() -> str | None:
    if ACTIVE_FILE.exists():
        return ACTIVE_FILE.read_text(encoding="utf-8").strip() or None
    return None

def set_active(pid: str) -> None:
    ensure_dirs()
    ACTIVE_FILE.write_text(pid, encoding="utf-8")

def pet_dir(pid: str | None = None) -> Path:
    pid = pid or active_pet()
    return PETS_DIR / pid if pid else DATA_DIR

def state_file(pid=None) -> Path: return pet_dir(pid) / "state.json"
def chat_file(pid=None) -> Path: return pet_dir(pid) / "chat.jsonl"
def events_file(pid=None) -> Path: return pet_dir(pid) / "events.jsonl"
def notify_file(pid=None) -> Path: return pet_dir(pid) / "notifications.jsonl"
def lock_file(pid=None) -> Path: return pet_dir(pid) / ".lock"

def list_pets() -> list[str]:
    if not PETS_DIR.exists():
        return []
    return sorted(p.name for p in PETS_DIR.iterdir() if (p / "state.json").exists())

def migrate_legacy() -> None:
    """把旧的扁平单宠物存档迁移到 pets/<id>/。"""
    flat = DATA_DIR / "state.json"
    if flat.exists() and not ACTIVE_FILE.exists():
        try:
            st = json.loads(flat.read_text(encoding="utf-8"))
        except Exception:
            return
        pid = st.get("pet_id") or secrets.token_hex(4)
        st["pet_id"] = pid
        if not st.get("home_name"):
            st["home_name"] = st.get("name", "小宠物") + "窝"
        d = PETS_DIR / pid
        d.mkdir(parents=True, exist_ok=True)
        (d / "state.json").write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
        for name in ("chat.jsonl", "events.jsonl", "notifications.jsonl", ".lock"):
            src = DATA_DIR / name
            if src.exists():
                shutil.move(str(src), str(d / name))
        flat.unlink(missing_ok=True)
        ACTIVE_FILE.write_text(pid, encoding="utf-8")

def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SPRITE_DIR.mkdir(parents=True, exist_ok=True)

_cfg_cache = None   # (mtime_ns, size, cfg)

def load_config() -> dict:
    global _cfg_cache
    import copy
    try:
        st = CONFIG_FILE.stat()
        key = (st.st_mtime_ns, st.st_size)
    except OSError:
        key = None
    if _cfg_cache and key and _cfg_cache[0] == key:
        return copy.deepcopy(_cfg_cache[1])
    cfg = dict(DEFAULT_CONFIG)
    if key:
        try:
            cfg.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass
    if key:
        _cfg_cache = (key, copy.deepcopy(cfg))
    return cfg

def save_config(cfg: dict) -> None:
    ensure_dirs()
    CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        os.chmod(CONFIG_FILE, 0o600)
    except OSError:
        pass
