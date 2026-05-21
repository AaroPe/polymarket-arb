import sys

sys.path.insert(0, "src")

from polymarket_arb import gamma


def test_gamma_exposes_list_markets():
    assert callable(gamma.list_markets)


def test_gamma_exposes_get_market():
    assert callable(gamma.get_market)
