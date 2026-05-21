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

## Branch policy

- `main` is protected — no direct pushes.
- All work happens on `feat/<short-description>` branches.
- Every PR requires approval from the other team member before merging.
