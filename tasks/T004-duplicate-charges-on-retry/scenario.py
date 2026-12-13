import os
import random
import sys

import orderdesk
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(orderdesk.__file__)), "tests"))

from fake_provider import FakeProvider
from orderdesk.models import OrderLine
from orderdesk.settings import PaymentSettings
from orderdesk.payments import PaymentClient, PaymentDeclined
from orderdesk.inventory import OutOfStock
from orderdesk.pricing import PricingError
from orderdesk.checkout import CheckoutService
from orderdesk.jobs import PaymentRecoveryJob
from orderdesk.notifications import EmailNotifier
from orderdesk.quotes import QuoteService
from orderdesk.logutil import get_logger
from harness.workload import make_shop, flaky_mail, cart_views, CATALOG

log_path, store_path = sys.argv[1], sys.argv[2]
svc, inv, clock, app = make_shop(log_path, store_path,
                                 {"SKU-USB-C": 5000, "SKU-MOUSE": 2000, "SKU-KB": 800,
                                  "SKU-HUB": 2000, "SKU-STAND": 2000}, seed=4)
alerts = get_logger("alerts")
rng = random.Random(41)
mail = EmailNotifier(flaky_mail(random.Random(7)))
quotes = QuoteService(CATALOG)

phase = {"name": "normal"}


def provider_behaviour():
    r = rng.random()
    if phase["name"] == "outage":       # load balancer resets connections; some requests never reach the API
        return "drop" if r < 0.55 else "503" if r < 0.9 else "ok"
    return "503" if r < 0.03 else "402" if r < 0.05 else "ok"


with FakeProvider(default=provider_behaviour) as provider:
    def client():
        s = PaymentSettings(url=provider.url, api_key="sk_live_redacted", timeout=2.0, max_retries=3, backoff=0.2)
        return PaymentClient(s, sleep=lambda d: clock.tick(d, d))

    co = CheckoutService(svc, client(), notifier=mail)
    job = PaymentRecoveryJob(svc.store, client(), svc, notifier=mail)
    app.info("payments client ready timeout=2.0s max_retries=3")
    skus = ["SKU-USB-C", "SKU-MOUSE", "SKU-HUB", "SKU-STAND", "SKU-KB"]

    def traffic(n):
        for _ in range(n):
            clock.tick(0.5, 5)
            cart_views(quotes, clock, rng, rng.randint(1, 4), app)
            lines = [OrderLine(s, rng.randint(1, 3)) for s in rng.sample(skus, rng.randint(1, 2))]
            try:
                co.checkout(f"C-{rng.randint(5000, 5400)}", lines, rng.choice([None, None, "WELCOME10"]))
            except (PaymentDeclined, OutOfStock, PricingError):
                pass

    traffic(120)
    phase["name"] = "outage"
    alerts.warning("ALERT payments_error_rate high: provider returning 503 and connection resets")
    traffic(45)
    phase["name"] = "normal"
    alerts.info("RESOLVED payments_error_rate back to normal")
    for _ in range(3):                  # recovery job runs every few minutes
        clock.tick(60, 180)
        recovered, failed, left = job.run_once()
        app.info("payment recovery run recovered=%d failed=%d still_pending=%d", recovered, failed, left)
    traffic(80)

    paid = [o for o in svc.store.all() if o.status == "paid"]
    by_ref = {}
    for c in provider.charges.values():
        by_ref.setdefault(c["reference"], []).append(c)
    app.info("reconciliation: orders_paid=%d provider_charges=%d emails_failed=%d",
             len(paid), len(provider.charges), mail.failed)
    for ref, cs in sorted(by_ref.items()):
        if len(cs) > 1:
            alerts.error("ALERT reconciliation mismatch reference=%s provider_charges=%d amount_each=%s",
                         ref, len(cs), cs[0]["amount"])
