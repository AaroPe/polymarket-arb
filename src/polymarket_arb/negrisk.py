"""NegRisk market discovery — reusable core extracted from scripts/list_negrisk.py."""

import json
from collections import defaultdict

from polymarket_arb import gamma

_FETCH_LIMIT = 100
_MIN_LEGS = 3


def _parse_token_ids(raw: str | list) -> list[str]:
    if isinstance(raw, list):
        return raw
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return []


def list_negrisk_markets(max_markets: int = 500, min_legs: int = _MIN_LEGS) -> list[dict]:
    """
    Page through active Gamma markets, group by negRiskMarketID, and return
    one dict per NegRisk event with ≥ min_legs conditions.

    Each returned dict has the shape expected by detector.scan_market:
      market_id      str   — event id (falls back to negRiskMarketID)
      question       str   — event title
      slug           str   — event slug (may be empty)
      end_date       str
      n_conditions   int
      total_volume   float
      yes_token_ids  list[str]  — YES token per leg, in leg order
    """
    all_markets: list[dict] = []
    offset = 0

    while len(all_markets) < max_markets:
        batch = gamma.list_markets(limit=_FETCH_LIMIT, active=True, offset=offset)
        all_markets.extend(batch)
        if len(batch) < _FETCH_LIMIT:
            break
        offset += _FETCH_LIMIT

    all_markets = all_markets[:max_markets]

    groups: dict[str, list[dict]] = defaultdict(list)
    for m in all_markets:
        if not m.get("negRisk"):
            continue
        nrm_id = m.get("negRiskMarketID", "")
        if nrm_id:
            groups[nrm_id].append(m)

    results: list[dict] = []
    for nrm_id, legs in groups.items():
        if len(legs) < min_legs:
            continue

        event = (legs[0].get("events") or [{}])[0]
        event_id = event.get("id", "") or nrm_id
        event_title = event.get("title", legs[0].get("question", ""))
        event_slug = event.get("slug", "")
        end_date = event.get("endDate") or legs[0].get("endDate", "")
        total_volume = event.get("volume") or sum(
            float(m.get("volumeNum") or 0) for m in legs
        )

        yes_tokens: list[str] = []
        for m in legs:
            tids = _parse_token_ids(m.get("clobTokenIds", "[]"))
            if tids:
                yes_tokens.append(tids[0])

        results.append(
            {
                "market_id": event_id,
                "question": event_title,
                "slug": event_slug,
                "end_date": end_date,
                "n_conditions": len(legs),
                "total_volume": round(float(total_volume), 2) if total_volume else 0.0,
                "yes_token_ids": yes_tokens,
            }
        )

    return results
