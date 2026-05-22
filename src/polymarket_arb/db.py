"""SQLite persistence layer — schema init and write helpers."""

import json
import sqlite3
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS markets (
    market_id     TEXT PRIMARY KEY,
    question      TEXT NOT NULL,
    slug          TEXT NOT NULL DEFAULT '',
    end_date      TEXT NOT NULL DEFAULT '',
    n_conditions  INTEGER NOT NULL,
    last_seen_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS snapshots (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    market_id       TEXT NOT NULL REFERENCES markets(market_id),
    ts              TEXT NOT NULL,
    sum_best_ask    REAL NOT NULL,
    conditions_json TEXT NOT NULL,
    full_book_json  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS opportunities (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    market_id         TEXT NOT NULL REFERENCES markets(market_id),
    ts                TEXT NOT NULL,
    sum_best_ask      REAL NOT NULL,
    edge              REAL NOT NULL,
    fee_buffer        REAL NOT NULL,
    min_depth_shares  REAL NOT NULL,
    conditions_json   TEXT NOT NULL
);
"""

DEFAULT_DB_PATH = "data/polymarket.db"


def init_db(path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Create tables if they don't exist; return an open connection (WAL mode)."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(_SCHEMA)
    conn.commit()
    return conn


def upsert_market(
    conn: sqlite3.Connection,
    *,
    market_id: str,
    question: str,
    slug: str,
    end_date: str,
    n_conditions: int,
    last_seen_at: str,
) -> None:
    conn.execute(
        """
        INSERT INTO markets (market_id, question, slug, end_date, n_conditions, last_seen_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(market_id) DO UPDATE SET
            question     = excluded.question,
            slug         = excluded.slug,
            end_date     = excluded.end_date,
            n_conditions = excluded.n_conditions,
            last_seen_at = excluded.last_seen_at
        """,
        (market_id, question, slug, end_date, n_conditions, last_seen_at),
    )
    conn.commit()


def insert_snapshot(
    conn: sqlite3.Connection,
    *,
    market_id: str,
    ts: str,
    sum_best_ask: float,
    conditions: list[dict],
    full_book: dict,
) -> int:
    """Insert one price snapshot; returns the new row id."""
    cur = conn.execute(
        """
        INSERT INTO snapshots (market_id, ts, sum_best_ask, conditions_json, full_book_json)
        VALUES (?, ?, ?, ?, ?)
        """,
        (market_id, ts, sum_best_ask, json.dumps(conditions), json.dumps(full_book)),
    )
    conn.commit()
    return cur.lastrowid  # type: ignore[return-value]


def insert_opportunity(
    conn: sqlite3.Connection,
    *,
    market_id: str,
    ts: str,
    sum_best_ask: float,
    edge: float,
    fee_buffer: float,
    min_depth_shares: float,
    conditions: list[dict],
) -> int:
    """Insert one detected opportunity; returns the new row id."""
    cur = conn.execute(
        """
        INSERT INTO opportunities
            (market_id, ts, sum_best_ask, edge, fee_buffer, min_depth_shares, conditions_json)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (market_id, ts, sum_best_ask, edge, fee_buffer, min_depth_shares, json.dumps(conditions)),
    )
    conn.commit()
    return cur.lastrowid  # type: ignore[return-value]
