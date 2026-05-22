"""Thin wrapper around the Polymarket CLOB API.

Rate-limited to ≥100 ms between calls; retries once on transient network errors.
"""

import time

import requests

_BASE = "https://clob.polymarket.com"
_TIMEOUT = 10
_MIN_CALL_INTERVAL = 0.10  # seconds between outbound requests

_last_call_time: float = 0.0


def _throttle() -> None:
    global _last_call_time
    wait = _MIN_CALL_INTERVAL - (time.monotonic() - _last_call_time)
    if wait > 0:
        time.sleep(wait)
    _last_call_time = time.monotonic()


def _get(url: str, params: dict | None = None) -> dict:
    """GET with rate limiting and a single retry on transient errors."""
    _throttle()
    for attempt in range(2):
        try:
            resp = requests.get(url, params=params, timeout=_TIMEOUT)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException:
            if attempt == 0:
                time.sleep(1.0)
                _throttle()
                continue
            raise
    raise RuntimeError("unreachable")  # pragma: no cover


def get_orderbook(token_id: str) -> dict:
    """Return the full order book dict for a CLOB token."""
    return _get(f"{_BASE}/book", params={"token_id": token_id})


# Backward-compat alias — verify_api.py uses this name
get_book = get_orderbook


def best_ask(book: dict) -> float:
    """Lowest ask price in the book. Raises ValueError if there are no asks."""
    asks = book.get("asks") or []
    if not asks:
        raise ValueError("No asks in order book")
    return min(float(o["price"]) for o in asks)


def best_bid(book: dict) -> float:
    """Highest bid price in the book. Raises ValueError if there are no bids."""
    bids = book.get("bids") or []
    if not bids:
        raise ValueError("No bids in order book")
    return max(float(o["price"]) for o in bids)


def depth_at_or_below(book: dict, price: float) -> float:
    """Total share size of asks priced at or below `price`."""
    asks = book.get("asks") or []
    return sum(float(o["size"]) for o in asks if float(o["price"]) <= price)


def get_midpoint(token_id: str) -> float:
    data = _get(f"{_BASE}/midpoint", params={"token_id": token_id})
    return float(data["mid"])
