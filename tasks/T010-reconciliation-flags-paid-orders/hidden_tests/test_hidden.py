import pytest

from orderdesk.models import OrderLine
from orderdesk.settings import PaymentSettings
from orderdesk.payments import PaymentClient
from orderdesk.checkout import CheckoutService
from orderdesk.reconcile import fetch_all_charges, reconcile
from fake_provider import FakeProvider


def _settings(p):
    return PaymentSettings(url=p.url, timeout=2.0, max_retries=0, backoff=0.0)


def _charge(p, n):
    c = PaymentClient(_settings(p), sleep=lambda _: None)
    for i in range(n):
        c.charge("10.00", f"order-{i + 1}", f"order-{i + 1}")


@pytest.mark.parametrize("n", [0, 1, 99, 100, 101, 200, 245])
def test_fetches_every_charge_once(n):
    with FakeProvider() as p:
        _charge(p, n)
        got = fetch_all_charges(_settings(p))
        assert len(got) == n
        assert len({c["id"] for c in got}) == n


def test_reconcile_large_store_has_no_false_alarms(tmp_path, catalog):
    from orderdesk.inventory import Inventory
    from orderdesk.storage import OrderStore
    from orderdesk.orders import OrderService
    svc = OrderService(catalog, Inventory({"SKU-USB-C": 10000}), OrderStore(str(tmp_path / "o.json")))
    with FakeProvider() as p:
        co = CheckoutService(svc, PaymentClient(_settings(p), sleep=lambda _: None))
        for i in range(150):
            co.checkout(f"C-{i}", [OrderLine("SKU-USB-C", 1)])
        assert reconcile(svc.store, _settings(p)) == ([], [])


def test_page_size_not_inflated():
    # Guards against "fixing" it by asking for one huge page; the provider caps limit at 100.
    from orderdesk import reconcile as r
    assert r.PAGE_SIZE <= 100
