import pytest

from orderdesk.models import OrderLine
from orderdesk.settings import PaymentSettings, load_payment_settings
from orderdesk.payments import PaymentClient, PaymentDeclined, PaymentUnavailable
from orderdesk.checkout import CheckoutService
from fake_provider import FakeProvider


def client(url, **kw):
    s = PaymentSettings(url=url, api_key="test", timeout=1.0, max_retries=3, backoff=0.0)
    for k, v in kw.items():
        setattr(s, k, v)
    return PaymentClient(s, sleep=lambda _: None)


def test_charge_succeeds():
    with FakeProvider() as p:
        cid = client(p.url).charge("100.00", "order-1", "order-1")
        assert cid.startswith("ch_")
        assert len(p.charges_for("order-1")) == 1


def test_retries_on_503_then_succeeds():
    with FakeProvider(script=["503", "503"]) as p:
        client(p.url).charge("100.00", "order-1", "order-1")
        assert len(p.requests) == 3


def test_decline_is_not_retried():
    with FakeProvider(script=["402"]) as p:
        with pytest.raises(PaymentDeclined):
            client(p.url).charge("100.00", "order-1", "order-1")
        assert len(p.requests) == 1


def test_gives_up_after_max_retries():
    with FakeProvider(default="503") as p:
        with pytest.raises(PaymentUnavailable):
            client(p.url, max_retries=2).charge("100.00", "order-1", "order-1")
        assert len(p.requests) == 3


def test_checkout_cancels_order_when_declined(service, inventory):
    with FakeProvider(script=["402"]) as p:
        co = CheckoutService(service, client(p.url))
        with pytest.raises(PaymentDeclined):
            co.checkout("C-1", [OrderLine("SKU-KB", 1)])
    assert inventory.available("SKU-KB") == 5
    assert service.store.all() == []


def test_settings_from_file(tmp_path):
    cfg = tmp_path / "config.json"
    cfg.write_text('{"payments": {"url": "http://file", "timeout": 5, "max_retries": 1}}')
    s = load_payment_settings(str(cfg), env={})
    assert (s.url, s.timeout, s.max_retries) == ("http://file", 5.0, 1)


def test_settings_from_env():
    s = load_payment_settings(None, env={"ORDERDESK_PAYMENTS_URL": "http://env", "ORDERDESK_PAYMENTS_TIMEOUT": "7"})
    assert (s.url, s.timeout) == ("http://env", 7.0)
