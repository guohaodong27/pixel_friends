"""Append-only event/notification bus shared by daemon, console and desktop."""
from __future__ import annotations
import json, time, contextvars
from . import config

_pid_ctx = contextvars.ContextVar("pet_pid", default=None)

def set_pet(pid):
    _pid_ctx.set(pid)

def _pid(pid):
    return pid if pid is not None else _pid_ctx.get()

def append(path, item: dict) -> None:
    config.ensure_dirs()
    item.setdefault("ts", time.time())
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(item, ensure_ascii=False) + "\n")

_read_cache: dict[str, tuple[int, list]] = {}   # path→(已消费字节, 解析结果)

def read_all(path) -> list[dict]:
    """append-only 日志增量读取：只解析新追加的完整行，避免每次全量重解析。"""
    if not path.exists():
        return []
    key = str(path)
    size = path.stat().st_size
    ent = _read_cache.get(key)
    if ent and ent[0] == size:
        return list(ent[1])
    start, lines = (ent[0], ent[1]) if ent and size > ent[0] else (0, [])
    with open(path, "rb") as f:
        f.seek(start)
        data = f.read()
    nl = data.rfind(b"\n")
    if nl < 0:                       # 没有新的完整行（可能写了一半）→下次再读
        return list(lines)
    for line in data[:nl + 1].decode("utf-8", "replace").splitlines():
        try:
            lines.append(json.loads(line))
        except Exception:
            pass
    _read_cache[key] = (start + nl + 1, lines)
    return list(lines)

def log_event(kind: str, text: str, pid=None, **extra) -> None:
    append(config.events_file(_pid(pid)), {"kind": kind, "text": text, **extra})

def notify(kind: str, text: str, quick_replies: list[str] | None = None, pid=None, **extra) -> None:
    """Pet speaks proactively: goes to diary + notification inbox."""
    log_event(kind, text, pid=pid, **extra)
    append(config.notify_file(_pid(pid)), {"kind": kind, "text": text,
                                "quick_replies": quick_replies or [], **extra})

def machine_cursor_st() -> dict:
    """无宠物时的留言游标载体（机器级 cursors.json），名字用通用称呼。"""
    import json
    try:
        c = json.loads((config.DATA_DIR / "cursors.json").read_text(encoding="utf-8"))
    except Exception:
        c = {}
    return {"name": "像素朋友", "console_cursor": c.get("console", 0),
            "desktop_cursor": c.get("desktop", 0)}

def save_machine_cursors(st: dict) -> None:
    import json
    config.ensure_dirs()
    (config.DATA_DIR / "cursors.json").write_text(
        json.dumps({"console": st.get("console_cursor", 0),
                   "desktop": st.get("desktop_cursor", 0)}), encoding="utf-8")

def pending(st: dict, consumer: str, pid=None) -> list[dict]:
    cur = st.get(f"{consumer}_cursor", 0)
    return read_all(config.notify_file(_pid(pid)))[cur:]

def advance(st: dict, consumer: str, pid=None) -> None:
    st[f"{consumer}_cursor"] = len(read_all(config.notify_file(_pid(pid))))
