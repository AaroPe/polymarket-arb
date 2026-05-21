"""Week 2 deliverable — discovers NegRisk events and saves them to data/negrisk_markets.csv.

NegRisk is an event-level concept: a group of 3+ sibling YES/NO markets that share a
negRiskMarketID. Each market leg is individually binary (2 clobTokenIds), so filtering
on token count is wrong. We group by negRiskMarketID and keep groups with 3+ legs.
"""

import json
import sys
from collections import defaultdict

import pandas as pd

sys.path.insert(0, "src")

from polymarket_arb import gamma

_FETCH_LIMIT = 100
_MAX_MARKETS = 500
_MIN_LEGS = 3


def _parse_token_ids(raw: str | list) -> list[str]:
    if isinstance(raw, list):
        return raw
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return []


def main() -> int:
    all_markets: list[dict] = []
    offset = 0

    while len(all_markets) < _MAX_MARKETS:
        try:
            batch = gamma.list_markets(limit=_FETCH_LIMIT, active=True, offset=offset)
        except Exception as exc:
            print(f"ERROR fetching markets at offset {offset}: {exc}", file=sys.stderr)
            return 1

        all_markets.extend(batch)
        if len(batch) < _FETCH_LIMIT:
            break
        offset += _FETCH_LIMIT

    all_markets = all_markets[:_MAX_MARKETS]

    # Group by negRiskMarketID — that's the shared contract address across sibling legs
    groups: dict[str, list[dict]] = defaultdict(list)
    for m in all_markets:
        if not m.get("negRisk"):
            continue
        nrm_id = m.get("negRiskMarketID", "")
        if nrm_id:
            groups[nrm_id].append(m)

    rows: list[dict] = []
    for nrm_id, legs in groups.items():
        if len(legs) < _MIN_LEGS:
            continue

        # Pull event metadata from the first leg's embedded events list
        event = (legs[0].get("events") or [{}])[0]
        event_id = event.get("id", "")
        event_title = event.get("title", legs[0].get("question", ""))
        end_date = event.get("endDate") or legs[0].get("endDate", "")
        # Event-level volume is more accurate than summing legs (avoids double-counting)
        total_volume = event.get("volume") or sum(
            float(m.get("volumeNum") or 0) for m in legs
        )

        # Collect the YES token (index 0) from each leg — these are the arb-relevant tokens
        yes_tokens = []
        for m in legs:
            tids = _parse_token_ids(m.get("clobTokenIds", "[]"))
            if tids:
                yes_tokens.append(tids[0])

        rows.append(
            {
                "event_id": event_id,
                "event_title": event_title,
                "n_markets": len(legs),
                "end_date": end_date,
                "total_volume": round(float(total_volume), 2) if total_volume else "",
                "yes_token_ids": json.dumps(yes_tokens),
            }
        )

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("n_markets", ascending=False)
        print(df.to_string(index=False))
    else:
        print("No NegRisk events found in scanned batch.")

    output_path = "data/negrisk_markets.csv"
    df.to_csv(output_path, index=False)
    print(f"\nSaved to {output_path}")
    print(
        f"Found {len(rows)} NegRisk events out of "
        f"{len({m.get('negRiskMarketID') for m in all_markets if m.get('negRisk')})} "
        f"total NegRisk market IDs across {len(all_markets)} markets scanned."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
