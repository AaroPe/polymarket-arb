"""Intra-market NegRisk arbitrage detector.

Pure computation — no DB writes, no side effects beyond CLOB HTTP calls.
"""

import json
from datetime import datetime, timezone

from polymarket_arb import clob


def compute_edge(asks: list[float | None], fee_buffer: float) -> float:
    """
    Edge = 1.0 − Σ(best_ask) − fee_buffer.

    Raises ValueError for an empty list or any None entry — never silently
    treats a missing ask as zero (would give false positives).
    """
    if not asks:
        raise ValueError("asks list is empty — cannot compute edge")
    none_count = sum(1 for a in asks if a is None)
    if none_count:
        raise ValueError(f"{none_count} condition(s) have no ask price (None)")
    return 1.0 - sum(asks) - fee_buffer  # type: ignore[arg-type]


def _error_result(market_meta: dict, fee_buffer: float, ts: str, error: str) -> dict:
    return {
        "market_id": market_meta.get("market_id", ""),
        "question": market_meta.get("question", ""),
        "end_date": market_meta.get("end_date", ""),
        "n_conditions": market_meta.get("n_conditions", 0),
        "ts": ts,
        "sum_best_ask": None,
        "edge": None,
        "fee_buffer": fee_buffer,
        "min_depth_shares": None,
        "conditions": [],
        "full_book": {},
        "is_opportunity": False,
        "error": error,
    }


def scan_market(market_meta: dict, fee_buffer: float) -> dict:
    """
    Fetch order books for every YES token in a NegRisk event, compute Σ(best_ask)
    and edge, and return a structured result dict.

    Always returns — never raises.  Callers check result["error"] is None before
    trusting the numerical fields.

    Return shape:
      market_id       str
      question        str
      end_date        str
      n_conditions    int
      ts              str   ISO-8601 UTC
      sum_best_ask    float | None
      edge            float | None
      fee_buffer      float
      min_depth_shares float | None  — max complete arb packages (depth-capped)
      conditions      list[{token_id, best_ask, depth_shares}]
      full_book       dict[token_id -> raw book dict]  — for replay
      is_opportunity  bool
      error           str | None
    """
    token_ids: list[str] = market_meta.get("yes_token_ids", [])
    if isinstance(token_ids, str):
        token_ids = json.loads(token_ids)

    ts = datetime.now(timezone.utc).isoformat()

    if not token_ids:
        return _error_result(market_meta, fee_buffer, ts, "No yes_token_ids in market metadata")

    conditions: list[dict] = []
    full_book: dict[str, dict] = {}

    for token_id in token_ids:
        try:
            book = clob.get_orderbook(token_id)
            ask = clob.best_ask(book)
            depth = clob.depth_at_or_below(book, ask)
        except ValueError as exc:
            return _error_result(
                market_meta, fee_buffer, ts,
                f"No asks for token {token_id}: {exc}",
            )
        except Exception as exc:
            return _error_result(
                market_meta, fee_buffer, ts,
                f"Failed to fetch book for token {token_id}: {exc}",
            )

        conditions.append({"token_id": token_id, "best_ask": ask, "depth_shares": depth})
        full_book[token_id] = book

    asks = [c["best_ask"] for c in conditions]
    try:
        edge = compute_edge(asks, fee_buffer)
    except ValueError as exc:
        return _error_result(market_meta, fee_buffer, ts, str(exc))

    return {
        "market_id": market_meta.get("market_id", ""),
        "question": market_meta.get("question", ""),
        "end_date": market_meta.get("end_date", ""),
        "n_conditions": len(token_ids),
        "ts": ts,
        "sum_best_ask": sum(asks),
        "edge": edge,
        "fee_buffer": fee_buffer,
        "min_depth_shares": min(c["depth_shares"] for c in conditions),
        "conditions": conditions,
        "full_book": full_book,
        "is_opportunity": edge > 0,
        "error": None,
    }
