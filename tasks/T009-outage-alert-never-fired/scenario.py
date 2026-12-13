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
from orderdesk.metrics import RollingRate, AlertRule
from orderdesk.notifications import EmailNotifier
from orderdesk.quotes import QuoteService
from orderdesk.logutil import get_logger
from harness.workload import make_shop, flaky_mail, cart_views, CATALOG

log_path, store_path = sys.argv[1], sys.argv[2]
svc, inv, clock, app = make_shop(log_path, store_path,
                                 {"SKU-USB-C": 9000, "SKU-MOUSE": 4000, "SKU-KB": 2000,
                                  "SKU-HUB": 4000, "SKU-STAND": 4000}, seed=9)
mon = get_logger("monitoring")
rng = random.Random(91)
quotes = QuoteService(CATALOG)
mail = EmailNotifier(flaky_mail(random.Random(11), 0.05))
phase = {"outage": False}


def behaviour():
    r = rng.random()
    if phase["outage"]:
        return "503" if r < 0.7 else "ok"
    return "503" if r < 0.01 else "402" if r < 0.03 else "ok"


with FakeProvider(default=behaviour) as p:
    client = PaymentClient(PaymentSettings(url=p.url, timeout=2.0, max_retries=2, backoff=0.2),
                           sleep=lambda d: clock.tick(d, d))
    rate = RollingRate(window_seconds=60, clock=clock)
    rule = AlertRule("payments_error_rate", rate, threshold=0.25, min_events=10,
                     pager=lambda m: mon.error("PAGE sent to on-call: %s", m))
    co = CheckoutService(svc, client, notifier=mail, metrics=rate)
    mon.info("alert rule payments_error_rate: failure share of checkout payments > 0.25 over 60s, min 10 events")
    skus = ["SKU-USB-C", "SKU-MOUSE", "SKU-HUB", "SKU-STAND", "SKU-KB"]
    last_report = [clock()]

    def traffic(seconds):
        end = clock() + seconds
        while clock() < end:
            clock.tick(3, 9)
            cart_views(quotes, clock, rng, rng.randint(0, 2), app)
            try:
                co.checkout(f"C-{rng.randint(9000, 9900)}",
                            [OrderLine(s, rng.randint(1, 3)) for s in rng.sample(skus, rng.randint(1, 2))])
            except (PaymentDeclined, OutOfStock, PricingError):
                pass
            r, n = rule.evaluate()
            if clock() - last_report[0] >= 300:
                mon.info("metric payments_error_rate=%.3f events_in_window=%d", r, n)
                last_report[0] = clock()

    traffic(3 * 3600)
    phase["outage"] = True
    traffic(40 * 60)
    phase["outage"] = False
    traffic(30 * 60)
    pending = sum(1 for o in svc.store.all() if o.status == "payment_pending")
    app.info("end of day: payment_pending_orders=%d pages_sent=%d", pending, int(rule.firing))
