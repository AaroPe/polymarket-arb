"""Week 1 smoke test — verifies read-only access to Gamma and CLOB APIs."""

import json
import sys

sys.path.insert(0, "src")

from polymarket_arb import clob, gamma


def main() -> int:
    try:
        markets = gamma.list_markets(limit=50)
    except Exception as exc:
        print(f"ERROR fetching markets: {exc}", file=sys.stderr)
        return 1

    if not markets:
        print("ERROR: gamma.list_markets returned an empty list", file=sys.stderr)
        return 1

    market = markets[0]
    print(f"question : {market.get('question', '<no question field>')}")
    print(f"end_date : {market.get('endDate') or market.get('end_date', '<no end_date field>')}")

    raw_token_ids = market.get("clobTokenIds", "[]")
    try:
        token_ids: list[str] = (
            json.loads(raw_token_ids) if isinstance(raw_token_ids, str) else raw_token_ids
        )
    except (json.JSONDecodeError, TypeError) as exc:
        print(f"ERROR parsing clobTokenIds: {exc}", file=sys.stderr)
        return 1

    if not token_ids:
        print("ERROR: no token IDs found in first market", file=sys.stderr)
        return 1

    token_id = token_ids[0]
    print(f"token_id : {token_id}")

    try:
        book = clob.get_book(token_id)
    except Exception as exc:
        print(f"ERROR fetching order book: {exc}", file=sys.stderr)
        return 1

    asks = book.get("asks", [])
    bids = book.get("bids", [])

    if asks:
        best_ask = min(float(o["price"]) for o in asks)
        print(f"best_ask : {best_ask:.4f}")
    else:
        print("best_ask : <no asks>")

    if bids:
        best_bid = max(float(o["price"]) for o in bids)
        print(f"best_bid : {best_bid:.4f}")
    else:
        print("best_bid : <no bids>")

    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
