import sys

sys.path.insert(0, "src")

import pytest

from polymarket_arb.clob import best_ask, depth_at_or_below
from polymarket_arb.detector import compute_edge


# ---------------------------------------------------------------------------
# compute_edge
# ---------------------------------------------------------------------------


def test_compute_edge_positive():
    """3 conditions at 0.40/0.35/0.20 with no fee → edge = 0.05."""
    assert compute_edge([0.40, 0.35, 0.20], 0.00) == pytest.approx(0.05)


def test_compute_edge_negative():
    """3 conditions at 0.34/0.33/0.33 with fee=0.02 → Σask=1.00, edge=-0.02 < 0."""
    assert compute_edge([0.34, 0.33, 0.33], 0.02) < 0


def test_compute_edge_exactly_zero_before_fee():
    """Σask = 1.00 exactly, fee=0.00 → edge = 0.0 (boundary, not an opportunity)."""
    assert compute_edge([0.34, 0.33, 0.33], 0.00) == pytest.approx(0.0)


def test_compute_edge_empty_raises():
    """Empty list must raise ValueError — not silently return 1."""
    with pytest.raises(ValueError, match="empty"):
        compute_edge([], 0.00)


def test_compute_edge_none_raises():
    """None in asks list must raise ValueError — not silently treat as zero."""
    with pytest.raises(ValueError, match="None"):
        compute_edge([0.40, None, 0.20], 0.00)


def test_compute_edge_all_none_raises():
    with pytest.raises(ValueError):
        compute_edge([None, None], 0.00)


# ---------------------------------------------------------------------------
# depth_at_or_below  (hand-built book fixture)
# ---------------------------------------------------------------------------


def _book(asks: list[tuple[float, float]]) -> dict:
    """Build a minimal order-book dict from (price, size) pairs."""
    return {
        "asks": [{"price": str(p), "size": str(s)} for p, s in asks],
        "bids": [],
    }


def test_depth_includes_asks_at_and_below_price():
    """Asks at 0.38 and 0.40 qualify; ask at 0.45 does not."""
    book = _book([(0.38, 50.0), (0.40, 100.0), (0.45, 200.0)])
    assert depth_at_or_below(book, 0.40) == pytest.approx(150.0)


def test_depth_no_qualifying_asks():
    """All asks are above the price — depth is 0."""
    book = _book([(0.50, 100.0), (0.60, 200.0)])
    assert depth_at_or_below(book, 0.40) == pytest.approx(0.0)


def test_depth_all_asks_qualify():
    book = _book([(0.30, 10.0), (0.32, 20.0), (0.35, 30.0)])
    assert depth_at_or_below(book, 0.35) == pytest.approx(60.0)


def test_depth_empty_book():
    assert depth_at_or_below({"asks": [], "bids": []}, 0.50) == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# best_ask — empty book
# ---------------------------------------------------------------------------


def test_best_ask_raises_on_empty_asks():
    with pytest.raises(ValueError, match="No asks"):
        best_ask({"asks": [], "bids": []})


def test_best_ask_raises_on_missing_asks_key():
    with pytest.raises(ValueError, match="No asks"):
        best_ask({"bids": []})
