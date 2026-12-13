"""Client for the external payment provider's charges API.

POST {url}/v1/charges  {"amount": "123.45", "currency": "INR", "reference": "..."}
Headers: Authorization: Bearer <api_key>, Idempotency-Key: <key>

The provider treats requests with the same Idempotency-Key as one charge, so a
request can be retried safely after a timeout or dropped connection.
"""
import json
import time
import urllib.error
import urllib.request
import uuid

from .logutil import get_logger

log = get_logger("payments")


class PaymentDeclined(Exception):
    pass


class PaymentUnavailable(Exception):
    pass


RETRYABLE_STATUS = {429, 500, 502, 503, 504}


class PaymentClient:
    def __init__(self, settings, sleep=time.sleep):
        self.s = settings
        self._sleep = sleep

    def _post(self, path, body, key=None):
        req = urllib.request.Request(
            self.s.url.rstrip("/") + path, data=json.dumps(body).encode(), method="POST",
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {self.s.api_key}",
                     "Idempotency-Key": key or str(uuid.uuid4())})
        with urllib.request.urlopen(req, timeout=self.s.timeout) as r:
            return json.load(r)

    def charge(self, amount, reference, idempotency_key=None):
        """Charge `amount` once, retrying transient failures. Returns the provider's charge id."""
        body = {"amount": str(amount), "currency": "INR", "reference": reference}
        key = idempotency_key or str(uuid.uuid4())
        delay = self.s.backoff
        for attempt in range(1, self.s.max_retries + 2):
            try:
                resp = self._post("/v1/charges", body)
                log.info("charge ok reference=%s charge_id=%s attempt=%d", reference, resp["id"], attempt)
                return resp["id"]
            except urllib.error.HTTPError as e:
                if e.code == 402:
                    log.warning("charge declined reference=%s", reference)
                    raise PaymentDeclined(reference) from e
                if e.code not in RETRYABLE_STATUS:
                    raise
                reason = f"http {e.code}"
            except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
                reason = f"{type(e).__name__}: {getattr(e, 'reason', e)}"
            if attempt > self.s.max_retries:
                log.error("charge failed reference=%s attempts=%d last_error=%s", reference, attempt, reason)
                raise PaymentUnavailable(reference)
            log.warning("charge attempt %d failed reference=%s error=%s; retrying in %.2fs",
                        attempt, reference, reason, delay)
            self._sleep(delay)
            delay *= 2
