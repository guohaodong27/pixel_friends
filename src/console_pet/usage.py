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
        con.close()
        return {d: (v or 0) / 1000.0 for d, v in rows}
    except Exception:
        return {}

def total_energy(since_date: str) -> tuple[float, str]:
    by_date = energy_by_date(since_date)
    return sum(by_date.values()), (max(by_date) if by_date else "")
