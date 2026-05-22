"""Tests for ui_queries.py using an in-memory SQLite fixture.

These tests never touch a real DB file and never import Streamlit.
"""

import json
import sqlite3
import sys
from pathlib import Path

import pytest

# Ensure src/ is on the path when running from the repo root.
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from polymarket_arb import ui_queries
from polymarket_arb.db import _SCHEMA


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def db_path(tmp_path):
    """Create a fully-initialised SQLite DB in a temp dir and return its path."""
    path = tmp_path / "test.db"
    conn = sqlite3.connect(str(path))
    conn.executescript(_SCHEMA)

    # Two markets
    conn.execute(
        "INSERT INTO markets VALUES (?,?,?,?,?,?)",
        ("m1", "Will X happen?", "will-x", "2026-12-31", 3, "2026-01-01T00:00:00Z"),
    )
    conn.execute(
        "INSERT INTO markets VALUES (?,?,?,?,?,?)",
        ("m2", "Who wins Y?", "who-wins-y", "2026-06-30", 5, "2026-01-01T00:00:00Z"),
    )

    # Snapshots: m1 has two, m2 has one
    conn.execute(
        "INSERT INTO snapshots (market_id, ts, sum_best_ask, conditions_json, full_book_json) VALUES (?,?,?,?,?)",
        ("m1", "2026-01-01T00:00:00Z", 1.05, "[]", "{}"),
    )
    conn.execute(
        "INSERT INTO snapshots (market_id, ts, sum_best_ask, conditions_json, full_book_json) VALUES (?,?,?,?,?)",
        ("m1", "2026-01-01T00:01:00Z", 0.97, "[]", "{}"),
    )
    conn.execute(
        "INSERT INTO snapshots (market_id, ts, sum_best_ask, conditions_json, full_book_json) VALUES (?,?,?,?,?)",
        ("m2", "2026-01-01T00:01:00Z", 1.02, "[]", "{}"),
    )

    # One opportunity for m1
    cond = [{"label": "A", "ask": 0.48}, {"label": "B", "ask": 0.49}]
    conn.execute(
        "INSERT INTO opportunities (market_id, ts, sum_best_ask, edge, fee_buffer, min_depth_shares, conditions_json) VALUES (?,?,?,?,?,?,?)",
        ("m1", "2026-01-01T00:01:00Z", 0.97, 0.01, 0.02, 150.0, json.dumps(cond)),
    )

    conn.commit()
    conn.close()
    return str(path)


# ---------------------------------------------------------------------------
# open_db_readonly
# ---------------------------------------------------------------------------


def test_open_db_readonly_returns_connection(db_path):
    conn = ui_queries.open_db_readonly(db_path)
    assert conn is not None
    conn.close()


def test_open_db_readonly_cannot_write(db_path):
    conn = ui_queries.open_db_readonly(db_path)
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("INSERT INTO markets VALUES ('x','q','s','e',1,'t')")
    conn.close()


# ---------------------------------------------------------------------------
# get_summary_stats
# ---------------------------------------------------------------------------


def test_summary_stats_counts(db_path):
    s = ui_queries.get_summary_stats(db_path)
    assert s["markets_tracked"] == 2
    assert s["snapshots_total"] == 3
    assert s["opportunities_total"] == 1
    assert abs(s["best_edge_ever"] - 0.01) < 1e-9


def test_summary_stats_no_opps(tmp_path):
    path = tmp_path / "empty.db"
    conn = sqlite3.connect(str(path))
    conn.executescript(_SCHEMA)
    conn.commit()
    conn.close()
    s = ui_queries.get_summary_stats(str(path))
    assert s["opportunities_total"] == 0
    assert s["best_edge_ever"] is None


# ---------------------------------------------------------------------------
# get_recent_opportunities
# ---------------------------------------------------------------------------


def test_recent_opportunities_shape(db_path):
    df = ui_queries.get_recent_opportunities(db_path)
    assert len(df) == 1
    assert "edge" in df.columns
    assert "question" in df.columns


def test_recent_opportunities_edge_value(db_path):
    df = ui_queries.get_recent_opportunities(db_path)
    assert abs(df.iloc[0]["edge"] - 0.01) < 1e-9


# ---------------------------------------------------------------------------
# get_edge_distribution
# ---------------------------------------------------------------------------


def test_edge_distribution_row_count(db_path):
    df = ui_queries.get_edge_distribution(db_path)
    assert len(df) == 3


def test_edge_distribution_columns(db_path):
    df = ui_queries.get_edge_distribution(db_path)
    assert "sum_best_ask" in df.columns


# ---------------------------------------------------------------------------
# get_top_markets_by_opportunity_count
# ---------------------------------------------------------------------------


def test_top_markets_single_result(db_path):
    df = ui_queries.get_top_markets_by_opportunity_count(db_path)
    assert len(df) == 1
    assert df.iloc[0]["opp_count"] == 1
    assert "best_edge" in df.columns


# ---------------------------------------------------------------------------
# get_latest_snapshot_per_market
# ---------------------------------------------------------------------------


def test_latest_snapshot_one_per_market(db_path):
    df = ui_queries.get_latest_snapshot_per_market(db_path)
    assert len(df) == 2  # one row per market


def test_latest_snapshot_uses_most_recent(db_path):
    df = ui_queries.get_latest_snapshot_per_market(db_path)
    m1_row = df[df["market_id"] == "m1"].iloc[0]
    # Most recent snapshot for m1 has sum_best_ask=0.97
    assert abs(m1_row["sum_best_ask"] - 0.97) < 1e-9


def test_latest_snapshot_implied_edge(db_path):
    df = ui_queries.get_latest_snapshot_per_market(db_path)
    m1_row = df[df["market_id"] == "m1"].iloc[0]
    assert abs(m1_row["implied_edge"] - (1.0 - 0.97)) < 1e-9


# ---------------------------------------------------------------------------
# get_market_history
# ---------------------------------------------------------------------------


def test_market_history_chronological_order(db_path):
    df = ui_queries.get_market_history(db_path, "m1")
    assert len(df) == 2
    # Earlier ts first (chronological)
    assert df.iloc[0]["ts"] < df.iloc[1]["ts"]


def test_market_history_unknown_market(db_path):
    df = ui_queries.get_market_history(db_path, "nonexistent")
    assert df.empty


# ---------------------------------------------------------------------------
# get_tracked_markets
# ---------------------------------------------------------------------------


def test_tracked_markets_count(db_path):
    df = ui_queries.get_tracked_markets(db_path)
    assert len(df) == 2


def test_tracked_markets_columns(db_path):
    df = ui_queries.get_tracked_markets(db_path)
    for col in ("market_id", "question", "n_conditions", "end_date", "last_seen_at"):
        assert col in df.columns


# ---------------------------------------------------------------------------
# get_opportunity_conditions
# ---------------------------------------------------------------------------


def test_opportunity_conditions_parsed(db_path):
    conds = ui_queries.get_opportunity_conditions(db_path, 1)
    assert len(conds) == 2
    assert conds[0]["label"] == "A"
    assert abs(conds[0]["ask"] - 0.48) < 1e-9


def test_opportunity_conditions_missing_id(db_path):
    conds = ui_queries.get_opportunity_conditions(db_path, 9999)
    assert conds == []
