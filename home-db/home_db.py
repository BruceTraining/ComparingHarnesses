#!/usr/bin/env python3
"""home_db.py: the Home Database of the Intelligent Home, shared by its 3 MCP servers.

This file holds the schema (the 5 tables of home.db), the connection, and the small helpers that every
writer uses. It isn't a server, and it never runs on its own. Each server file imports it, and each one
holds only its own tools:

    home_db_mail.py       record_bill, record_purchase                           (the mail reader)
    home_db_chat.py       spend_on, bill_trend, query_sql, export_csv, add_note  (the family's chat)
    home_db_readonly.py   spend_on, bill_trend, query_sql, export_csv            (scheduled jobs that only read)

Keep all 4 files in the same folder: Python finds "import home_db" in the folder of the server it starts.
"""
import os
import sqlite3
from datetime import datetime, timezone

DB_PATH = os.environ.get("HOME_DB_PATH", os.path.expanduser("~/home-db/home.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS sources (
  id INTEGER PRIMARY KEY, received_at TEXT NOT NULL, sender TEXT, subject TEXT, excerpt TEXT);
CREATE TABLE IF NOT EXISTS bills (
  id INTEGER PRIMARY KEY, recorded_at TEXT NOT NULL, vendor TEXT NOT NULL, category TEXT NOT NULL,
  period_start TEXT, period_end TEXT, amount REAL NOT NULL, currency TEXT NOT NULL DEFAULT 'USD',
  usage_qty REAL, usage_unit TEXT, due_date TEXT, source_id INTEGER REFERENCES sources(id));
CREATE TABLE IF NOT EXISTS purchases (
  id INTEGER PRIMARY KEY, recorded_at TEXT NOT NULL, store TEXT NOT NULL, purchased_on TEXT NOT NULL,
  item_raw TEXT NOT NULL, item TEXT NOT NULL, quantity REAL, unit TEXT, unit_price REAL,
  line_total REAL NOT NULL, category TEXT, source_id INTEGER REFERENCES sources(id));
CREATE TABLE IF NOT EXISTS notes (
  id INTEGER PRIMARY KEY, written_at TEXT NOT NULL, author TEXT NOT NULL, text TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS activity (
  id INTEGER PRIMARY KEY, at TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, detail TEXT);
"""

TABLES = ("bills", "purchases", "notes", "activity", "sources")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(readonly: bool = False) -> sqlite3.Connection:
    if readonly:
        conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
        conn.execute("PRAGMA query_only = 1")
    else:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        conn = sqlite3.connect(DB_PATH)
        conn.executescript(SCHEMA)
    conn.row_factory = sqlite3.Row
    return conn


def log(conn: sqlite3.Connection, actor: str, action: str, detail: str) -> None:
    conn.execute("INSERT INTO activity (at, actor, action, detail) VALUES (?, ?, ?, ?)",
                 (now(), actor, action, detail))


def add_source(conn: sqlite3.Connection, sender: str, subject: str, excerpt: str) -> int:
    cur = conn.execute("INSERT INTO sources (received_at, sender, subject, excerpt) VALUES (?, ?, ?, ?)",
                       (now(), sender, subject, excerpt[:2000]))
    return int(cur.lastrowid)
