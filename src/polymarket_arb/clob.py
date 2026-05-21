import requests

_BASE = "https://clob.polymarket.com"
_TIMEOUT = 10


def get_book(token_id: str) -> dict:
    resp = requests.get(f"{_BASE}/book", params={"token_id": token_id}, timeout=_TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def get_midpoint(token_id: str) -> float:
    resp = requests.get(f"{_BASE}/midpoint", params={"token_id": token_id}, timeout=_TIMEOUT)
    resp.raise_for_status()
    data = resp.json()
    return float(data["mid"])
