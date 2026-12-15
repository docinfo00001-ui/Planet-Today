"""Container health probe: Streamlit HTTP health plus SQLite integrity."""
from __future__ import annotations
import os
import sqlite3
import sys
from urllib.request import urlopen

def check_health(database_path: str, health_url: str = "http://127.0.0.1:8501/_stcore/health") -> bool:
    try:
        with urlopen(health_url, timeout=3) as response:
            if response.status != 200:
                return False
        with sqlite3.connect(database_path, timeout=3) as db:
            return db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    except Exception:
        return False

if __name__ == "__main__":
    database=os.environ.get("PLANET_TODAY_DB_PATH","/data/planet_today.sqlite3")
    if not check_health(database):
        print("UNHEALTHY: app endpoint or SQLite integrity check failed",file=sys.stderr)
        raise SystemExit(1)
    print("HEALTHY: Streamlit endpoint and SQLite integrity check passed")
