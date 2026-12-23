"""Repeatable, in-memory data quality exercise."""
import sqlite3
from server import SCHEMA, ingest, sample

if __name__ == "__main__":
    db = sqlite3.connect(":memory:")
    db.executescript(SCHEMA)
    rows = [sample(r, 1700000000+t) for t in range(5000) for r in ("R01","R02")]
    rows += rows[:500] + [dict(r, unit="?") for r in rows[:100]]
    result = ingest(db, rows)
    print(result)
    assert result == dict(saved=10000, replayed=500, rejected=100)
