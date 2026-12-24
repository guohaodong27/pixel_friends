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
    with open(path, "a") as f:
        f.write(json.dumps(item, ensure_ascii=False) + "\n")

def read_all(path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out

def log_event(kind: str, text: str, pid=None, **extra) -> None:
    append(config.events_file(_pid(pid)), {"kind": kind, "text": text, **extra})

def notify(kind: str, text: str, quick_replies: list[str] | None = None, pid=None, **extra) -> None:
    """Pet speaks proactively: goes to diary + notification inbox."""
    log_event(kind, text, pid=pid, **extra)
    append(config.notify_file(_pid(pid)), {"kind": kind, "text": text,
                                "quick_replies": quick_replies or [], **extra})

def pending(st: dict, consumer: str, pid=None) -> list[dict]:
    cur = st.get(f"{consumer}_cursor", 0)
    return read_all(config.notify_file(_pid(pid)))[cur:]

def advance(st: dict, consumer: str, pid=None) -> None:
    st[f"{consumer}_cursor"] = len(read_all(config.notify_file(_pid(pid))))
