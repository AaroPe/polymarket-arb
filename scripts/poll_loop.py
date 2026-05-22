"""Phase 2 / Week 3 — Intra-market NegRisk arbitrage polling loop.

Usage:
    python scripts/poll_loop.py [--interval 30] [--fee-buffer 0.02] \
                                [--max-markets 50] [--db data/polymarket.db]
"""

import argparse
import os
import signal
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, "src")

from polymarket_arb import db, detector, negrisk


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Poll NegRisk markets for intra-market arb")
    p.add_argument("--interval", type=float, default=30.0,
                   help="Seconds between poll ticks (default: 30)")
    p.add_argument("--fee-buffer", type=float,
                   default=float(os.environ.get("FEE_BUFFER", "0.02")),
                   help="Fee buffer subtracted from edge (default: 0.02 or $FEE_BUFFER)")
    p.add_argument("--max-markets", type=int, default=50,
                   help="Max NegRisk events to scan per tick (default: 50)")
    p.add_argument("--db", type=str, default=db.DEFAULT_DB_PATH,
                   help=f"SQLite database path (default: {db.DEFAULT_DB_PATH})")
    return p


def _now_label() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> int:
    args = _build_parser().parse_args()

    conn = db.init_db(args.db)

    shutdown = False

    def _handle_sigint(sig, frame) -> None:
        nonlocal shutdown
        print("\n[poll_loop] Ctrl-C received — finishing current tick then exiting cleanly.")
        shutdown = True

    signal.signal(signal.SIGINT, _handle_sigint)

    print(
        f"[poll_loop] started  db={args.db}  interval={args.interval}s  "
        f"fee_buffer={args.fee_buffer}  max_markets={args.max_markets}"
    )

    tick = 0
    while not shutdown:
        tick += 1
        tick_start = time.monotonic()
        ts_label = _now_label()

        print(f"\n[{ts_label}] === tick {tick} ===")

        try:
            markets = negrisk.list_negrisk_markets(max_markets=500)
        except Exception as exc:
            print(f"[{ts_label}] ERROR fetching NegRisk market list: {exc}")
            markets = []

        markets = markets[: args.max_markets]
        print(f"[{ts_label}] scanning {len(markets)} markets …")

        for mkt in markets:
            if shutdown:
                break

            result = detector.scan_market(mkt, args.fee_buffer)

            if result["error"]:
                print(
                    f"  [{ts_label}] {'ERR':<4} "
                    f"{result['question'][:55]:<55} — {result['error']}"
                )
                continue

            db.upsert_market(
                conn,
                market_id=result["market_id"],
                question=result["question"],
                slug=mkt.get("slug", ""),
                end_date=result["end_date"],
                n_conditions=result["n_conditions"],
                last_seen_at=result["ts"],
            )

            db.insert_snapshot(
                conn,
                market_id=result["market_id"],
                ts=result["ts"],
                sum_best_ask=result["sum_best_ask"],
                conditions=result["conditions"],
                full_book=result["full_book"],
            )

            opp_flag = ""
            if result["is_opportunity"]:
                db.insert_opportunity(
                    conn,
                    market_id=result["market_id"],
                    ts=result["ts"],
                    sum_best_ask=result["sum_best_ask"],
                    edge=result["edge"],
                    fee_buffer=result["fee_buffer"],
                    min_depth_shares=result["min_depth_shares"],
                    conditions=result["conditions"],
                )
                opp_flag = "  *** OPPORTUNITY ***"

            print(
                f"  [{ts_label}] "
                f"Σask={result['sum_best_ask']:.4f}  "
                f"edge={result['edge']:+.4f}  "
                f"{result['question'][:55]:<55}"
                f"{opp_flag}"
            )

        elapsed = time.monotonic() - tick_start
        if not shutdown:
            sleep_for = max(0.0, args.interval - elapsed)
            print(f"[{_now_label()}] tick {tick} done in {elapsed:.1f}s — sleeping {sleep_for:.1f}s")
            time.sleep(sleep_for)

    conn.close()
    print(f"[{_now_label()}] [poll_loop] shutdown complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
