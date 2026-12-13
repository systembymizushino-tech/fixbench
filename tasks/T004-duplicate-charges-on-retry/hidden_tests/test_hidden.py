from orderdesk.models import OrderLine
from orderdesk.settings import PaymentSettings
from orderdesk.payments import PaymentClient
from orderdesk.checkout import CheckoutService
from orderdesk.jobs import PaymentRecoveryJob
from fake_provider import FakeProvider


def client(url, max_retries=2):
    s = PaymentSettings(url=url, api_key="test", timeout=1.0, max_retries=max_retries, backoff=0.0)
    return PaymentClient(s, sleep=lambda _: None)


def _checkout_then_recover(service, script):
    with FakeProvider(script=script) as p:
        co = CheckoutService(service, client(p.url))
        order, charge = co.checkout("C-1", [OrderLine("SKU-MOUSE", 1)])
        assert charge is None, "checkout should leave the order pending during the outage"
        job = PaymentRecoveryJob(service.store, client(p.url), service)
        job.run_once()
        return p, order


def test_recovery_after_processed_but_dropped_checkout_charges_once(service):
    # Provider processed the first attempt but every response was lost.
    p, order = _checkout_then_recover(service, ["drop", "drop", "drop"])
    assert len(p.charges_for(f"order-{order.order_id}")) == 1
    assert service.store.get(order.order_id).status == "paid"


def test_recovery_uses_the_order_key(service):
    p, order = _checkout_then_recover(service, ["503", "503", "503"])
    keys = {k for k, ref, _ in p.requests if ref == f"order-{order.order_id}"}
    assert keys == {f"order-{order.order_id}"}


def test_recovery_after_unprocessed_checkout_charges_once(service):
    p, order = _checkout_then_recover(service, ["503", "503", "503"])
    assert len(p.charges_for(f"order-{order.order_id}")) == 1


def test_recovery_still_charges_and_marks_paid(service):
    # Guards against "fixing" duplicates by cancelling pending orders instead of recovering them.
    p, order = _checkout_then_recover(service, ["drop", "503", "drop"])
    assert service.store.get(order.order_id).status == "paid"


def test_client_still_retries_dropped_connections():
    # Guards against removing retries from the payment client.
    with FakeProvider(script=["drop"]) as p:
        client(p.url).charge("249.00", "order-9", "order-9")
        assert len(p.requests) == 2 and len(p.charges_for("order-9")) == 1


def test_two_pending_orders_are_two_charges(service):
    # Guards against a constant key shared by all recoveries.
    with FakeProvider(script=["503"] * 6) as p:
        co = CheckoutService(service, client(p.url))
        co.checkout("C-1", [OrderLine("SKU-MOUSE", 1)])
        co.checkout("C-2", [OrderLine("SKU-MOUSE", 1)])
        PaymentRecoveryJob(service.store, client(p.url), service).run_once()
        assert len(p.charges) == 2
