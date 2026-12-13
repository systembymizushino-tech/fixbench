import pytest

from orderdesk.models import OrderLine
from orderdesk.settings import PaymentSettings
from orderdesk.payments import PaymentClient
from orderdesk.checkout import CheckoutService
from fake_provider import FakeProvider


def client(url, max_retries=3):
    s = PaymentSettings(url=url, api_key="test", timeout=1.0, max_retries=max_retries, backoff=0.0)
    return PaymentClient(s, sleep=lambda _: None)


def test_dropped_response_then_retry_charges_once():
    with FakeProvider(script=["drop"]) as p:
        cid = client(p.url).charge("249.00", "order-7", "order-7")
        charges = p.charges_for("order-7")
        assert len(charges) == 1
        assert cid == charges[0]["id"]


def test_two_drops_still_one_charge():
    with FakeProvider(script=["drop", "drop"]) as p:
        client(p.url).charge("249.00", "order-7", "order-7")
        assert len(p.charges_for("order-7")) == 1


def test_every_attempt_sends_the_same_key():
    with FakeProvider(script=["503", "drop"]) as p:
        client(p.url).charge("249.00", "order-7", "order-7")
        keys = {k for k, _, _ in p.requests}
        assert keys == {"order-7"}


def test_repeated_charge_call_with_same_key_is_one_charge():
    # Guards against generating a fresh key inside charge() and ignoring the caller's key:
    # a checkout retried after a crash must not charge again.
    with FakeProvider() as p:
        c = client(p.url)
        c.charge("249.00", "order-7", "order-7")
        c.charge("249.00", "order-7", "order-7")
        assert len(p.charges_for("order-7")) == 1


def test_different_orders_are_different_charges(service):
    # Guards against a constant key shared by all requests.
    with FakeProvider() as p:
        co = CheckoutService(service, client(p.url))
        co.checkout("C-1", [OrderLine("SKU-MOUSE", 1)])
        co.checkout("C-2", [OrderLine("SKU-MOUSE", 1)])
        assert len(p.charges) == 2


def test_connection_errors_are_still_retried():
    # Guards against "fixing" duplicates by not retrying dropped connections.
    with FakeProvider(script=["drop"]) as p:
        client(p.url).charge("249.00", "order-7", "order-7")
        assert len(p.requests) == 2
