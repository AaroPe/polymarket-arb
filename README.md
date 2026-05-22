# Polymarket Arbitrage Bot

A paper-execution arbitrage detector for prediction markets on Polymarket, built by Aaro and Nikke. The system replicates methodology from recent academic literature (Saguillo et al. 2025, Cheng/Yang/Zou 2026) to identify and log pricing inefficiencies across correlated market conditions — initially focusing on NegRisk (multi-condition) markets where the sum of implied probabilities systematically deviates from 1.

## Stack

- **Python 3.11+** — core language
- **requests** — HTTP calls to Gamma and CLOB APIs
- **pandas / numpy** — data wrangling and numerical work
- **py-clob-client** — official Polymarket CLOB client (adopted in Week 3)
- **pytest / ruff** — testing and linting

## Setup

```bash
git clone <repo-url>
cd polymarket-arb
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # fill in any keys you have
```

## Running the scripts

**Week 1 — API smoke test:**
```bash
python scripts/verify_api.py
```
Fetches the first 50 active markets, prints the top market's question and best bid/ask.

**Week 2 — NegRisk market discovery:**
```bash
python scripts/list_negrisk.py
```
Pages through up to 500 active markets, filters to NegRisk candidates, prints a summary table, and saves `data/negrisk_markets.csv`.

**Week 3 — Intra-market detector:**
```bash
python scripts/poll_loop.py [--interval 30] [--fee-buffer 0.02] \
                             [--max-markets 50] [--db data/polymarket.db]
```

On each tick the loop:
1. Fetches the live NegRisk market universe from the Gamma API.
2. For each event, fetches the CLOB order book for every YES token.
3. Computes `edge = 1.00 − Σ(best_ask) − fee_buffer`.
4. Writes every snapshot to SQLite (`snapshots` table).
5. If `edge > 0`, also writes to the `opportunities` table.
6. Prints one summary line per market to stdout.

Shut down gracefully with **Ctrl-C** — in-progress writes are flushed before exit.

`FEE_BUFFER` can also be set in `.env` (default `0.02`).

### Querying the database

```bash
sqlite3 data/polymarket.db

-- most recent opportunities
SELECT ts, market_id, round(sum_best_ask,4) AS sigma_ask,
       round(edge,4) AS edge, min_depth_shares
FROM opportunities
ORDER BY ts DESC LIMIT 10;

-- snapshots for a specific market
SELECT ts, round(sum_best_ask,4) FROM snapshots
WHERE market_id = '<event_id>'
ORDER BY ts DESC LIMIT 20;

-- all tracked markets
SELECT market_id, question, n_conditions, last_seen_at FROM markets;
```

**Week 3 add-on — Local Streamlit UI:**
```bash
streamlit run scripts/ui.py             # uses data/polymarket.db by default
streamlit run scripts/ui.py -- --db /path/to/other.db
```

Two tabs:
- **Dashboard** — summary metrics, recent opportunities table, Σask histogram, top-markets bar chart.
- **Live** — latest snapshot per market, highlighted green when Σask < 1.00, 5-second auto-refresh (toggle to pause), per-market history scatter.

The UI is read-only: it opens the DB via a `file:…?mode=ro` URI and never writes.

### Running tests

```bash
pytest tests/
```

Tests in `tests/test_detector.py` cover `compute_edge` and `depth_at_or_below`.
Tests in `tests/test_ui_queries.py` cover all query functions using an in-memory SQLite
fixture — no network calls, no Streamlit context required.

## Branch policy

- `main` is protected — no direct pushes.
- All work happens on `feat/<short-description>` branches.
- Every PR requires approval from the other team member before merging.
