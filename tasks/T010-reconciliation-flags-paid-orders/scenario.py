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
from orderdesk.reconcile import reconcile
from orderdesk.notifications import EmailNotifier
from orderdesk.quotes import QuoteService
from orderdesk.logutil import get_logger
from harness.workload import make_shop, flaky_mail, cart_views, CATALOG

log_path, store_path = sys.argv[1], sys.argv[2]
svc, inv, clock, app = make_shop(log_path, store_path,
                                 {"SKU-USB-C": 9000, "SKU-MOUSE": 4000, "SKU-KB": 2000,
                                  "SKU-HUB": 4000, "SKU-STAND": 4000}, seed=10)
alerts, finance = get_logger("alerts"), get_logger("finance")
rng = random.Random(101)
quotes = QuoteService(CATALOG)
mail = EmailNotifier(flaky_mail(random.Random(12), 0.05))
skus = ["SKU-USB-C", "SKU-MOUSE", "SKU-HUB", "SKU-STAND", "SKU-KB"]

with FakeProvider(default=lambda: "402" if rng.random() < 0.03 else "ok") as p:
    settings = PaymentSettings(url=p.url, api_key="sk_live_redacted", timeout=2.0, max_retries=2, backoff=0.2)
    co = CheckoutService(svc, PaymentClient(settings, sleep=lambda d: clock.tick(d, d)), notifier=mail)

    def day(n, label):
        for _ in range(n):
            clock.tick(5, 30)
            cart_views(quotes, clock, rng, rng.randint(0, 2), app)
            try:
                co.checkout(f"C-{rng.randint(10000, 11000)}",
                            [OrderLine(s, rng.randint(1, 3)) for s in rng.sample(skus, rng.randint(1, 2))])
            except (PaymentDeclined, OutOfStock, PricingError):
                pass
        missing, orphan = reconcile(svc.store, settings)
        if missing or orphan:
            alerts.error("ALERT reconciliation %s: %d paid orders have no provider charge (first: %s), %d orphan charges",
                         label, len(missing), ", ".join(missing[:5]), len(orphan))
        else:
            app.info("reconciliation %s: clean", label)

    day(60, "day 1")                    # a quiet launch day
    day(45, "day 2")
    finance.info("black friday traffic expected; provider list API rate limit raised")
    day(160, "day 3")
    finance.warning("manual check: sampled 10 flagged orders in the provider dashboard; all 10 have successful charges")
