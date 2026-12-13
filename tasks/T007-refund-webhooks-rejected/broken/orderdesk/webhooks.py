"""Incoming webhooks from the payment provider (refunds, disputes).

Each request carries headers:
    Provider-Timestamp: unix seconds
    Provider-Signature: hex HMAC-SHA256 of  b"<timestamp>." + <raw request body>  with the webhook secret
Requests older than TOLERANCE seconds are rejected to stop replays.
"""
import hashlib
import hmac
import json

from .logutil import get_logger

log = get_logger("webhooks")

TOLERANCE = 300


class WebhookRejected(Exception):
    pass


def sign(secret, timestamp, raw_body):
    return hmac.new(secret.encode(), f"{timestamp}.".encode() + raw_body, hashlib.sha256).hexdigest()


def verify(secret, raw_body, timestamp, signature, now):
    if abs(now - int(timestamp)) > TOLERANCE:
        raise WebhookRejected("timestamp outside tolerance")
    expected = sign(secret, timestamp, raw_body)
    if not hmac.compare_digest(expected, signature):
        raise WebhookRejected("bad signature")


class WebhookHandler:
    def __init__(self, secret, store, clock):
        self.secret = secret
        self.store = store
        self.clock = clock
        self.processed = set()

    def handle(self, raw_body, headers):
        """Returns an HTTP status code. The provider retries anything that is not 2xx."""
        try:
            event = json.loads(raw_body)
            body = json.dumps(event).encode()      # normalise formatting before verifying
            verify(self.secret, body, headers.get("Provider-Timestamp", "0"),
                   headers.get("Provider-Signature", ""), self.clock())
        except (WebhookRejected, ValueError) as e:
            log.warning("webhook rejected reason=%s length=%d", e, len(raw_body))
            return 401
        if event["id"] in self.processed:
            return 200
        self.processed.add(event["id"])
        if event["type"] == "charge.refunded":
            order_id = int(event["data"]["reference"].split("-")[1])
            order = self.store.get(order_id)
            if order is not None:
                order.status = "refunded"
                self.store.save(order)
                log.info("refund recorded order_id=%d event=%s", order_id, event["id"])
        else:
            log.info("webhook ignored type=%s event=%s", event["type"], event["id"])
        return 200
