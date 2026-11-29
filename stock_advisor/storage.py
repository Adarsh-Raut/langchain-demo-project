"""Saving orders to a small SQLite file, so your spending is remembered between runs.

SQLite is a database that lives in a single file (data/advisor.db). No server is needed.
Set the ADVISOR_DB environment variable to use a different file (the tests do this).
"""
import os
import sqlite3
from datetime import datetime
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "advisor.db"


def _connect() -> sqlite3.Connection:
    path = Path(os.environ.get("ADVISOR_DB", DEFAULT_DB))
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute(
        "CREATE TABLE IF NOT EXISTS orders ("
        " id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL, ticker TEXT NOT NULL,"
        " shares INTEGER NOT NULL, price REAL NOT NULL, total REAL NOT NULL, placed_at TEXT NOT NULL)"
    )
    return con


def save_order(user_id: str, order: dict) -> None:
    with _connect() as con:   # 'with' saves (commits) the change
        con.execute(
            "INSERT INTO orders (user_id, ticker, shares, price, total, placed_at) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, order["ticker"], order["shares"], order["price"], order["total"],
             datetime.now().isoformat(timespec="seconds")),
        )


def orders_this_month(user_id: str) -> list[dict]:
    month = datetime.now().strftime("%Y-%m")
    with _connect() as con:
        rows = con.execute(
            "SELECT ticker, shares, price, total, placed_at FROM orders"
            " WHERE user_id = ? AND placed_at LIKE ? ORDER BY id",
            (user_id, month + "%"),
        ).fetchall()
    return [dict(r) for r in rows]


def spent_this_month(user_id: str) -> float:
    return sum(o["total"] for o in orders_this_month(user_id))
