from __future__ import annotations
import sqlite3
from contextlib import contextmanager
from app.config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS heads (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  media TEXT NOT NULL,
  state TEXT NOT NULL,
  pages_done INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  head_id TEXT NOT NULL,
  pages INTEGER NOT NULL,
  status TEXT NOT NULL,
  queue_pos INTEGER NOT NULL DEFAULT 0,
  note TEXT DEFAULT '',
  declared_pages INTEGER,
  cap_used INTEGER
);
CREATE TABLE IF NOT EXISTS locks (
  head_id TEXT PRIMARY KEY,
  job_id INTEGER,
  held INTEGER NOT NULL DEFAULT 0,
  since TEXT
);
CREATE TABLE IF NOT EXISTS paper_path (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  jammed INTEGER NOT NULL DEFAULT 0,
  sheet_in_path INTEGER NOT NULL DEFAULT 0,
  note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS policy (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  exclusive_mode TEXT NOT NULL,
  jam_fate TEXT NOT NULL,
  cancel_releases INTEGER NOT NULL,
  requeue_front INTEGER NOT NULL,
  page_cap INTEGER NOT NULL DEFAULT 20,
  page_over_mode TEXT NOT NULL DEFAULT '截到帽内'
);
CREATE TABLE IF NOT EXISTS submissions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at TEXT NOT NULL DEFAULT (datetime('now')),
  title TEXT NOT NULL,
  head_id TEXT NOT NULL,
  declared_pages INTEGER NOT NULL,
  page_cap INTEGER NOT NULL,
  page_over_mode TEXT NOT NULL,
  verdict TEXT NOT NULL,
  job_id INTEGER,
  note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at TEXT NOT NULL DEFAULT (datetime('now')),
  kind TEXT NOT NULL,
  detail TEXT NOT NULL
);
"""


def _migrate(con: sqlite3.Connection) -> None:
    """对早期快照库做幂等加列：旧库冷加载后也要有页帽与超页口。"""
    job_cols = {r["name"] for r in con.execute("PRAGMA table_info(jobs)")}
    if "declared_pages" not in job_cols:
        con.execute("ALTER TABLE jobs ADD COLUMN declared_pages INTEGER")
    if "cap_used" not in job_cols:
        con.execute("ALTER TABLE jobs ADD COLUMN cap_used INTEGER")
    pol_cols = {r["name"] for r in con.execute("PRAGMA table_info(policy)")}
    if "page_cap" not in pol_cols:
        con.execute("ALTER TABLE policy ADD COLUMN page_cap INTEGER NOT NULL DEFAULT 20")
    if "page_over_mode" not in pol_cols:
        con.execute(
            "ALTER TABLE policy ADD COLUMN page_over_mode TEXT NOT NULL DEFAULT '截到帽内'"
        )


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    _migrate(con)
    con.commit()
    return con


@contextmanager
def db():
    con = connect()
    try:
        yield con
        con.commit()
    finally:
        con.close()


def rows(con, sql, args=()):
    return [dict(r) for r in con.execute(sql, args).fetchall()]


def one(con, sql, args=()):
    r = con.execute(sql, args).fetchone()
    return dict(r) if r else None


def log(con, kind: str, detail: str) -> None:
    con.execute("INSERT INTO events(kind, detail) VALUES (?, ?)", (kind, detail))
