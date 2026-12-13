import os
import random
import sys

import orderdesk
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(orderdesk.__file__)), "tests"))

from fake_provider import FakeProvider
from orderdesk.models import OrderLine
from orderdesk.settings import PaymentSettings
from orderdesk.payments import PaymentClient, PaymentDeclined, PaymentUnavailable
from orderdesk.inventory import OutOfStock
from orderdesk.pricing import PricingError
from orderdesk.checkout import CheckoutService
from orderdesk.logutil import get_logger
from harness.workload import make_shop

log_path, store_path = sys.argv[1], sys.argv[2]
svc, inv, clock, app = make_shop(log_path, store_path,
                                 {"SKU-USB-C": 3000, "SKU-MOUSE": 900, "SKU-KB": 300,
                                  "SKU-HUB": 900, "SKU-STAND": 900}, seed=4)
alerts = get_logger("alerts")
rng = random.Random(41)

# Provider has a bad hour: its load balancer resets ~4% of requests after processing them,
# and returns 503 for ~3%. Some cards are declined.
script = []
for _ in range(400):
    r = rng.random()
    script.append("drop" if r < 0.04 else "503" if r < 0.07 else "402" if r < 0.09 else "ok")

with FakeProvider(script=script) as provider:
    settings = PaymentSettings(url=provider.url, api_key="sk_live_redacted", timeout=2.0,
                               max_retries=3, backoff=0.2)
    payments = PaymentClient(settings, sleep=lambda s: clock.tick(s, s))
    co = CheckoutService(svc, payments)
    app.info("payments client configured url=%s timeout=%.1fs max_retries=%d",
             "https://api.payprovider.example", settings.timeout, settings.max_retries)

    paid, retries_window, window = {}, 0, 0
    skus = ["SKU-USB-C", "SKU-MOUSE", "SKU-HUB", "SKU-STAND", "SKU-KB"]
    for i in range(240):
        clock.tick(0.5, 6)
        lines = [OrderLine(s, rng.randint(1, 3)) for s in rng.sample(skus, rng.randint(1, 2))]
        before = len(provider.requests)
        try:
            order, charge_id = co.checkout(f"C-{rng.randint(5000, 5400)}", lines,
                                           rng.choice([None, None, "WELCOME10"]))
            paid[f"order-{order.order_id}"] = (order.customer, order.total)
        except (PaymentDeclined, PaymentUnavailable, OutOfStock, PricingError):
            pass
        retries_window += len(provider.requests) - before - 1
        window += 1
        if window == 60:
            rate = retries_window / window
            if rate > 0.05:
                alerts.warning("ALERT payments_retry_rate=%.2f threshold=0.05 window=60 checkouts", rate)
            retries_window = window = 0

    # Nightly reconciliation against the provider's settlement report.
    by_ref = {}
    for c in provider.charges.values():
        by_ref.setdefault(c["reference"], []).append(c)
    app.info("reconciliation: orders_paid=%d provider_charges=%d", len(paid), len(provider.charges))
    for ref, cs in sorted(by_ref.items()):
        if len(cs) > 1:
            alerts.error("ALERT reconciliation mismatch reference=%s provider_charges=%d amount_each=%s",
                         ref, len(cs), cs[0]["amount"])
