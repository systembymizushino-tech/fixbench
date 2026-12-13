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
from orderdesk.notifications import EmailNotifier
from orderdesk.quotes import QuoteService
from orderdesk.logutil import get_logger
from harness.workload import make_shop, flaky_mail, cart_views, CATALOG

log_path, store_path = sys.argv[1], sys.argv[2]
svc, inv, clock, app = make_shop(log_path, store_path,
                                 {"SKU-USB-C": 5000, "SKU-MOUSE": 2000, "SKU-KB": 800,
                                  "SKU-HUB": 2000, "SKU-STAND": 2000}, seed=8)
ops = get_logger("ops")
rng = random.Random(81)
quotes = QuoteService(CATALOG)
os.environ["ORDERDESK_FLAG_MARKETING_EMAILS"] = "on"
mail = EmailNotifier(flaky_mail(random.Random(8), 0.06))
skus = ["SKU-USB-C", "SKU-MOUSE", "SKU-HUB", "SKU-STAND", "SKU-KB"]

with FakeProvider() as p:
    client = PaymentClient(PaymentSettings(url=p.url, timeout=2.0, max_retries=3, backoff=0.2),
                           sleep=lambda d: clock.tick(d, d))
    co = CheckoutService(svc, client, notifier=mail)

    def traffic(n):
        for _ in range(n):
            clock.tick(1, 8)
            cart_views(quotes, clock, rng, rng.randint(1, 4), app)
            try:
                co.checkout(f"C-{rng.randint(8000, 8400)}",
                            [OrderLine(s, rng.randint(1, 3)) for s in rng.sample(skus, rng.randint(1, 2))],
                            rng.choice([None, "FEST20", "FEST20"]))
            except (PaymentDeclined, OutOfStock, PricingError):
                pass

    ops.info("config: ORDERDESK_FLAG_MARKETING_EMAILS=on (winter-sale campaign start)")
    traffic(90)
    os.environ["ORDERDESK_FLAG_MARKETING_EMAILS"] = "off"
    ops.info("config change by ops: ORDERDESK_FLAG_MARKETING_EMAILS=off (campaign ended; unsubscribe compliance)")
    ops.info("config reloaded without restart")
    traffic(150)
    app.info("email stats: sent=%d failed=%d", mail.sent, mail.failed)
