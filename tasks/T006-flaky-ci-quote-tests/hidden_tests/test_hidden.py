import os
import subprocess
import sys
from decimal import Decimal

import orderdesk
from orderdesk.models import OrderLine, Product
from orderdesk.quotes import QuoteService, LineCache

TESTS = os.path.join(os.path.dirname(os.path.dirname(orderdesk.__file__)), "tests")


def test_services_with_different_catalogs_do_not_share_prices(catalog):
    sale = dict(catalog, **{"SKU-MOUSE": Product("SKU-MOUSE", "Wireless mouse", Decimal("599.00"))})
    a = QuoteService(catalog).quote([OrderLine("SKU-MOUSE", 3)])
    b = QuoteService(sale).quote([OrderLine("SKU-MOUSE", 3)])
    assert a["subtotal"] == Decimal("2397.00")
    assert b["subtotal"] == Decimal("1797.00")


def test_cache_still_works_within_a_service(catalog):
    # Guards against "fixing" the flake by removing caching.
    svc = QuoteService(catalog)
    for _ in range(3):
        svc.quote([OrderLine("SKU-KB", 1)])
    assert svc.cache.hits == 2 and svc.cache.misses == 1


def test_explicit_cache_is_used(catalog):
    c = LineCache()
    QuoteService(catalog, cache=c).quote([OrderLine("SKU-MOUSE", 4)])
    assert c.misses == 1


def _run_in_order(names):
    ids = [f"{os.path.join(TESTS, 'test_quotes_and_jobs.py')}::{n}" for n in names]
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *ids],
                       cwd=TESTS, capture_output=True, text=True)
    return r.returncode, r.stdout[-800:]


def test_visible_quote_tests_pass_in_any_order():
    for order in (["test_quote_prices_cart", "test_quote_uses_cache"],
                  ["test_quote_uses_cache", "test_quote_prices_cart"]):
        code, out = _run_in_order(order)
        assert code == 0, out


def test_visible_tests_unchanged():
    # Guards against weakening the visible test instead of fixing the code.
    src = open(os.path.join(TESTS, "test_quotes_and_jobs.py")).read()
    assert "assert svc.cache.hits == 1" in src
