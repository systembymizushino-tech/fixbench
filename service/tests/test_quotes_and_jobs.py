from decimal import Decimal

from orderdesk.models import OrderLine
from orderdesk.quotes import QuoteService, LineCache
from orderdesk.settings import PaymentSettings
from orderdesk.payments import PaymentClient
from orderdesk.checkout import CheckoutService
from orderdesk.jobs import PaymentRecoveryJob
from orderdesk.notifications import EmailNotifier
from fake_provider import FakeProvider


def test_quote_uses_cache(catalog):
    svc = QuoteService(catalog)
    svc.quote([OrderLine("SKU-MOUSE", 2)])
    svc.quote([OrderLine("SKU-MOUSE", 2)])
    assert svc.cache.hits == 1


def test_quote_prices_cart(catalog):
    q = QuoteService(catalog).quote([OrderLine("SKU-MOUSE", 2), OrderLine("SKU-USB-C", 12)])
    assert q["subtotal"] == Decimal("1598.00") + Decimal("2838.60")


def test_cache_expires():
    now = [0.0]
    c = LineCache(ttl=10, clock=lambda: now[0])
    c.put("k", 1)
    now[0] = 11
    assert c.get("k") is None


def _client(url):
    return PaymentClient(PaymentSettings(url=url, timeout=1.0, max_retries=1, backoff=0.0), sleep=lambda _: None)


def test_unavailable_payment_leaves_order_pending_then_recovers(service):
    with FakeProvider(script=["503", "503"]) as p:
        co = CheckoutService(service, _client(p.url))
        order, charge = co.checkout("C-1", [OrderLine("SKU-MOUSE", 1)])
        assert charge is None and service.store.get(order.order_id).status == "payment_pending"
        job = PaymentRecoveryJob(service.store, _client(p.url), service)
        assert job.run_once() == (1, 0, 0)
        assert service.store.get(order.order_id).status == "paid"


def test_notifier_never_raises():
    def broken(*a):
        raise OSError("smtp timeout")
    n = EmailNotifier(broken)
    assert n.send("a@b", "s", "b") is False and n.failed == 1


def test_flags_on_and_default():
    from orderdesk.flags import is_enabled
    assert is_enabled("marketing_emails", env={"ORDERDESK_FLAG_MARKETING_EMAILS": "true"}) is True
    assert is_enabled("marketing_emails", env={}) is False


def test_webhook_signature_roundtrip(tmp_path):
    import json
    from orderdesk.webhooks import WebhookHandler, sign
    from orderdesk.storage import OrderStore
    h = WebhookHandler("whsec", OrderStore(str(tmp_path / "o.json")), clock=lambda: 1000)
    body = json.dumps({"id": "evt_1", "type": "charge.dispute", "data": {}}).encode()
    assert h.handle(body, {"Provider-Timestamp": "1000", "Provider-Signature": sign("whsec", "1000", body)}) == 200
    assert h.handle(body, {"Provider-Timestamp": "1000", "Provider-Signature": "0" * 64}) == 401
