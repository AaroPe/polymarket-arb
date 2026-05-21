import requests

_BASE = "https://gamma-api.polymarket.com"
_TIMEOUT = 10


def list_markets(
    active: bool = True,
    closed: bool = False,
    limit: int = 50,
    offset: int = 0,
) -> list[dict]:
    params: dict = {"limit": limit, "offset": offset}
    if active:
        params["active"] = "true"
    if closed:
        params["closed"] = "true"
    resp = requests.get(f"{_BASE}/markets", params=params, timeout=_TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def get_market(market_id: str) -> dict:
    resp = requests.get(f"{_BASE}/markets/{market_id}", timeout=_TIMEOUT)
    resp.raise_for_status()
    return resp.json()
