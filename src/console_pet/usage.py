"""Read cc-switch usage rollups (read-only) and convert to pet energy."""
from __future__ import annotations
import sqlite3
from . import config

def energy_by_date(since_date: str) -> dict[str, float]:
    """Energy per day from cc-switch usage_daily_rollups.

    energy = (input + output + 0.1*(cache_read + cache_creation)) / 1000
    """
    db = config.CCSWITCH_DB
    if not db.exists():
        return {}
    try:
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=2)
        rows = con.execute(
            "SELECT date, SUM(input_tokens + output_tokens + "
            "0.1*(cache_read_tokens + cache_creation_tokens)) "
            "FROM usage_daily_rollups WHERE date >= ? GROUP BY date",
            (since_date,),
        ).fetchall()
        if not rows:
            # 新版 cc-switch 用量只在逐请求日志里（rollups 空）。按本地日聚合。
            # input_token_semantics=1 表示 input 已含缓存 → 先扣除，避免缓存被 1.1 倍重复计。
            rows = con.execute(
                "SELECT date(created_at, 'unixepoch', 'localtime') AS d, "
                "SUM(MAX(0, input_tokens - CASE WHEN input_token_semantics = 1 "
                "THEN cache_read_tokens + cache_creation_tokens ELSE 0 END) "
                "+ output_tokens + 0.1*(cache_read_tokens + cache_creation_tokens)) "
                "FROM proxy_request_logs WHERE d >= ? GROUP BY d",
                (since_date,),
            ).fetchall()
        con.close()
        return {d: (v or 0) / 1000.0 for d, v in rows}
    except Exception:
        return {}

def db_status() -> tuple:
    """(kind, reason)：kind=None 正常；missing/empty/unreadable 供预置提醒选变体。"""
    db = config.CCSWITCH_DB
    if not db.exists():
        return "missing", f"找不到 cc-switch 用量库（找过 {db}）"
    try:
        con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=2)
        n = 0
        for t in ("usage_daily_rollups", "proxy_request_logs"):
            try:
                n += con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            except Exception:
                pass
        con.close()
    except Exception:
        return "unreadable", "cc-switch 用量库读不了"
    if n == 0:
        return "empty", "cc-switch 用量库是空的（确认 cc-switch 在运行且会话同步开着）"
    return None, ""

def db_issue() -> str | None:
    """用量库不可用的原因；正常返回 None。"""
    return db_status()[1] or None

def total_energy(since_date: str) -> tuple[float, str]:
    by_date = energy_by_date(since_date)
    return sum(by_date.values()), (max(by_date) if by_date else "")
