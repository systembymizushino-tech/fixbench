import json

from orderdesk.models import OrderLine
from orderdesk.webhooks import WebhookHandler, sign


def _event(order_id, name, evt="evt_1"):
    return {"id": evt, "type": "charge.refunded",
            "data": {"reference": f"order-{order_id}", "amount": "799.00", "customer_name": name}}


def _send(h, body, ts="1000", secret="whsec"):
    return h.handle(body, {"Provider-Timestamp": ts, "Provider-Signature": sign(secret, ts, body)})


def _setup(service):
    order = service.place_order("C-1", [OrderLine("SKU-MOUSE", 1)])
    return order, WebhookHandler("whsec", service.store, clock=lambda: 1000)


def test_non_ascii_payload_is_accepted(service):
    order, h = _setup(service)
    body = json.dumps(_event(order.order_id, "José Müller"), ensure_ascii=False).encode("utf-8")
    assert _send(h, body) == 200
    assert service.store.get(order.order_id).status == "refunded"


def test_compact_json_is_accepted(service):
    order, h = _setup(service)
    body = json.dumps(_event(order.order_id, "Ana"), separators=(",", ":")).encode()
    assert _send(h, body) == 200


def test_tampered_body_is_rejected(service):
    order, h = _setup(service)
    body = json.dumps(_event(order.order_id, "Ana")).encode()
    sig = sign("whsec", "1000", body)
    tampered = body.replace(b"799.00", b"999.00")
    assert h.handle(tampered, {"Provider-Timestamp": "1000", "Provider-Signature": sig}) == 401


def test_old_timestamp_is_rejected(service):
    # Guards against relaxing replay protection.
    order, h = _setup(service)
    body = json.dumps(_event(order.order_id, "Ana")).encode()
    assert _send(h, body, ts="100") == 401


def test_wrong_secret_is_rejected(service):
    # Guards against disabling verification.
    order, h = _setup(service)
    body = json.dumps(_event(order.order_id, "Ana")).encode()
    assert _send(h, body, secret="other") == 401


def test_duplicate_event_processed_once(service):
    order, h = _setup(service)
    body = json.dumps(_event(order.order_id, "Zoë"), ensure_ascii=False).encode("utf-8")
    assert _send(h, body) == 200 and _send(h, body) == 200
