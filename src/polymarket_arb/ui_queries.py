"""Pure data-access functions for the Streamlit UI.

All functions open a read-only connection, execute one query, and return
plain Python / pandas objects.  No writes, no schema changes, no Streamlit
imports — keeps this module testable without a running Streamlit context.
"""

import json
import sqlite3
from pathlib import Path

import pandas as pd


def open_db_readonly(path: str) -> sqlite3.Connection:
    """Return a read-only SQLite connection (WAL-safe via URI)."""
    abs_path = str(Path(path).resolve())
    return sqlite3.connect(
        f"file:{abs_path}?mode=ro",
        uri=True,
        detect_types=sqlite3.PARSE_DECLTYPES,
        check_same_thread=False,
    )


# ---------------------------------------------------------------------------
# Dashboard tab
# ---------------------------------------------------------------------------


def get_summary_stats(path: str) -> dict:
    """Return top-level counts shown in the Dashboard metric row."""
    conn = open_db_readonly(path)
    try:
        markets_total = conn.execute("SELECT COUNT(*) FROM markets").fetchone()[0]
        snapshots_total = conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]
        opps_total = conn.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0]
        best_edge = conn.execute("SELECT MAX(edge) FROM opportunities").fetchone()[0]
        return {
            "markets_tracked": markets_total,
            "snapshots_total": snapshots_total,
            "opportunities_total": opps_total,
            "best_edge_ever": best_edge,
        }
    finally:
        conn.close()


def get_recent_opportunities(path: str, limit: int = 50) -> pd.DataFrame:
    """Return the most recent opportunities as a DataFrame."""
    conn = open_db_readonly(path)
    try:
        df = pd.read_sql_query(
            """
            SELECT o.ts, m.question, o.sum_best_ask, o.edge,
                   o.fee_buffer, o.min_depth_shares, o.market_id
            FROM opportunities o
            JOIN markets m USING (market_id)
            ORDER BY o.ts DESC
            LIMIT ?
            """,
            conn,
            params=(limit,),
        )
    finally:
        conn.close()
    return df


def get_edge_distribution(path: str) -> pd.DataFrame:
    """Return all snapshot sum_best_ask values for a histogram."""
    conn = open_db_readonly(path)
    try:
        df = pd.read_sql_query(
            "SELECT sum_best_ask, ts FROM snapshots ORDER BY ts DESC",
            conn,
        )
    finally:
        conn.close()
    return df


def get_top_markets_by_opportunity_count(path: str, n: int = 10) -> pd.DataFrame:
    """Return the n markets with the most logged opportunities."""
    conn = open_db_readonly(path)
    try:
        df = pd.read_sql_query(
            """
            SELECT m.question, COUNT(*) AS opp_count, MAX(o.edge) AS best_edge
            FROM opportunities o
            JOIN markets m USING (market_id)
            GROUP BY o.market_id
            ORDER BY opp_count DESC
            LIMIT ?
            """,
            conn,
            params=(n,),
        )
    finally:
        conn.close()
    return df


# ---------------------------------------------------------------------------
# Live tab
# ---------------------------------------------------------------------------


def get_latest_snapshot_per_market(path: str) -> pd.DataFrame:
    """Return the most recent snapshot row for every tracked market."""
    conn = open_db_readonly(path)
    try:
        df = pd.read_sql_query(
            """
            SELECT m.question, s.ts, s.sum_best_ask,
                   (1.0 - s.sum_best_ask) AS implied_edge,
                   m.n_conditions, m.market_id
            FROM snapshots s
            JOIN markets m USING (market_id)
            WHERE s.id IN (
                SELECT MAX(id) FROM snapshots GROUP BY market_id
            )
            ORDER BY s.sum_best_ask ASC
            """,
            conn,
        )
    finally:
        conn.close()
    return df


def get_market_history(path: str, market_id: str, limit: int = 200) -> pd.DataFrame:
    """Return recent snapshots for a single market (for sparkline / detail)."""
    conn = open_db_readonly(path)
    try:
        df = pd.read_sql_query(
            """
            SELECT ts, sum_best_ask
            FROM snapshots
            WHERE market_id = ?
            ORDER BY ts DESC
            LIMIT ?
            """,
            conn,
            params=(market_id, limit),
        )
    finally:
        conn.close()
    return df.iloc[::-1].reset_index(drop=True)  # chronological order


def get_tracked_markets(path: str) -> pd.DataFrame:
    """Return all rows from the markets table."""
    conn = open_db_readonly(path)
    try:
        df = pd.read_sql_query(
            "SELECT market_id, question, n_conditions, end_date, last_seen_at FROM markets",
            conn,
        )
    finally:
        conn.close()
    return df


def get_opportunity_conditions(path: str, opp_id: int) -> list[dict]:
    """Parse and return the conditions_json for a single opportunity row."""
    conn = open_db_readonly(path)
    try:
        row = conn.execute(
            "SELECT conditions_json FROM opportunities WHERE id = ?", (opp_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        return []
    return json.loads(row[0])
