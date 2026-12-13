import json
import os
import random
import sys

import orderdesk
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(orderdesk.__file__)), "tests"))

from fake_provider import FakeProvider
from orderdesk.models import OrderLine
from orderdesk.settings import load_payment_settings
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
                                  "SKU-HUB": 2000, "SKU-STAND": 2000}, seed=5)
alerts, deploy = get_logger("alerts"), get_logger("deploy")
rng = random.Random(51)
mail = EmailNotifier(flaky_mail(random.Random(9), 0.12))
quotes = QuoteService(CATALOG)

with FakeProvider(id_prefix="ch_live_") as live, FakeProvider(id_prefix="ch_test_") as sandbox:
    # config.json is committed for local development and points at the provider's sandbox.
    cfg = os.path.join(os.path.dirname(store_path), "config.json")
    with open(cfg, "w") as f:
        json.dump({"payments": {"url": sandbox.url, "api_key": "sk_test_local", "timeout": 2.0,
                                "max_retries": 3}, "email": {"relay": "smtp.internal:25"}}, f)

    def run(n, settings):
        client = PaymentClient(settings, sleep=lambda d: clock.tick(d, d))
        co = CheckoutService(svc, client, notifier=mail)
        skus = ["SKU-USB-C", "SKU-MOUSE", "SKU-HUB", "SKU-STAND", "SKU-KB"]
        for _ in range(n):
            clock.tick(0.5, 6)
            cart_views(quotes, clock, rng, rng.randint(1, 4), app)
            lines = [OrderLine(s, rng.randint(1, 3)) for s in rng.sample(skus, rng.randint(1, 2))]
            try:
                co.checkout(f"C-{rng.randint(6000, 6400)}", lines, rng.choice([None, None, "FEST20"]))
            except (PaymentDeclined, OutOfStock, PricingError):
                pass

    # Before the deploy, production read the live endpoint from its own config file.
    prod_cfg = cfg + ".prod"
    with open(prod_cfg, "w") as f:
        json.dump({"payments": {"url": live.url, "api_key": "sk_live_redacted", "timeout": 2.0}}, f)
    settings = load_payment_settings(prod_cfg, env={})
    app.info("payments client ready timeout=%.1fs max_retries=%d", settings.timeout, settings.max_retries)
    run(90, settings)

    deploy.info("deploy v2.14.0 started: config moved to environment variables (12-factor); repo config.json shipped in image")
    env = {"ORDERDESK_CONFIG": cfg, "ORDERDESK_PAYMENTS_URL": live.url,
           "ORDERDESK_PAYMENTS_API_KEY": "sk_live_redacted", "ORDERDESK_PAYMENTS_TIMEOUT": "3"}
    deploy.info("environment: %s", ", ".join(sorted(k for k in env)))
    settings = load_payment_settings(None, env=env)
    app.info("payments client ready timeout=%.1fs max_retries=%d", settings.timeout, settings.max_retries)
    deploy.info("deploy v2.14.0 finished; smoke test: checkout ok")
    run(160, settings)

    alerts.warning("ALERT smtp_failure_rate=%.2f above 0.05", mail.failed / max(1, mail.sent + mail.failed))
    app.info("daily settlement report: live_charges_today=%d expected_from_orders=%d",
             len(live.charges), sum(1 for o in svc.store.all() if o.status == "paid"))
