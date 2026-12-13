import json
import random
import sys

from orderdesk.models import OrderLine
from orderdesk.webhooks import WebhookHandler, sign
from orderdesk.notifications import EmailNotifier
from orderdesk.quotes import QuoteService
from orderdesk.logutil import get_logger
from harness.workload import make_shop, flaky_mail, cart_views, CATALOG

log_path, store_path = sys.argv[1], sys.argv[2]
svc, inv, clock, app = make_shop(log_path, store_path,
                                 {"SKU-USB-C": 5000, "SKU-MOUSE": 2000, "SKU-KB": 800,
                                  "SKU-HUB": 2000, "SKU-STAND": 2000}, seed=7)
ops, alerts = get_logger("ops"), get_logger("alerts")
rng = random.Random(71)
quotes = QuoteService(CATALOG)
names = ["Priya Sharma", "Arjun Mehta", "Ana Silva", "Wei Chen", "José García", "Rahul Nair", "Zoë Martin",
         "Sneha Iyer", "Đorđe Petrović", "Kavya Rao", "Lukas Müller", "Fatima Khan", "Nikhil Das", "Søren Berg"]
skus = ["SKU-USB-C", "SKU-MOUSE", "SKU-HUB", "SKU-STAND", "SKU-KB"]

orders = []
for _ in range(160):
    clock.tick(0.5, 4)
    cart_views(quotes, clock, rng, rng.randint(1, 3), app)
    o = svc.place_order(f"C-{rng.randint(7000, 7400)}",
                        [OrderLine(s, rng.randint(1, 3)) for s in rng.sample(skus, rng.randint(1, 2))])
    o.status = "paid"
    svc.store.save(o)
    orders.append((o, rng.choice(names)))

handler = WebhookHandler("whsec_live_redacted", svc.store, clock=clock)
ops.warning("ntp: system clock offset 2.8s from pool, adjusting")
refunded = rng.sample(orders, 36)
for i, (o, name) in enumerate(refunded):
    event = {"id": f"evt_{9000 + i}", "type": "charge.refunded",
             "data": {"reference": f"order-{o.order_id}", "amount": str(o.total), "customer_name": name,
                      "reason": rng.choice(["requested_by_customer", "duplicate", "damaged"])}}
    for attempt in range(3):                     # provider retries non-2xx with a fresh signature
        clock.tick(5, 40)
        ts = str(int(clock()))
        body = json.dumps(event, ensure_ascii=False).encode("utf-8")
        code = handler.handle(body, {"Provider-Timestamp": ts, "Provider-Signature": sign("whsec_live_redacted", ts, body)})
        app.info("webhook delivery event=%s attempt=%d status=%d", event["id"], attempt + 1, code)
        if code == 200:
            break
    if rng.random() < 0.3:
        clock.tick(1, 3)
        cart_views(quotes, clock, rng, 2, app)
    if i == 20:
        ops.warning("ntp: system clock offset 3.1s from pool, adjusting")

statuses = [svc.store.get(o.order_id).status for o, _ in refunded]
alerts.warning("ALERT webhook_failure_rate=%.2f above 0.02 (provider will disable endpoint at 0.25)",
               statuses.count("paid") / len(statuses))
app.info("finance check: provider_refunds=%d refunded_orders=%d", len(refunded), statuses.count("refunded"))
