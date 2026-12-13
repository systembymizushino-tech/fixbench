import sys
from orderdesk.models import OrderLine
from orderdesk.storage import OrderStore
from orderdesk.orders import OrderService
from harness.workload import make_shop, background_traffic, CATALOG

log_path, store_path = sys.argv[1], sys.argv[2]
svc, inv, clock, app = make_shop(log_path, store_path,
                                 {"SKU-USB-C": 2000, "SKU-MOUSE": 800, "SKU-KB": 300,
                                  "SKU-HUB": 800, "SKU-STAND": 800}, seed=3)

receipts = {}
def receipt(o):
    receipts.setdefault(o.order_id, o.customer)
    app.info("receipt emailed order_id=%d customer=%s total=%s", o.order_id, o.customer, o.total)

for o in background_traffic(svc, clock, 60, seed=31):
    receipts[o.order_id] = o.customer

clock.tick()
o = svc.place_order("C-4410", [OrderLine("SKU-KB", 1), OrderLine("SKU-MOUSE", 1)])
receipt(o)
for o in background_traffic(svc, clock, 30, seed=32):
    receipts[o.order_id] = o.customer

# Two customers change their minds.
for oid in (12, 47):
    clock.tick()
    svc.cancel_order(oid)
    receipts.pop(oid, None)

# Service restarts during a deploy.
app.info("service restart: reloading order store")
svc = OrderService(CATALOG, inv, OrderStore(store_path))
for o in background_traffic(svc, clock, 40, seed=33):
    receipts.setdefault(o.order_id, o.customer)  # first receipt issued under this id wins

clock.tick()
o = svc.place_order("C-4520", [OrderLine("SKU-STAND", 1)])
receipt(o)
for o in background_traffic(svc, clock, 30, seed=34):
    receipts.setdefault(o.order_id, o.customer)

# Support audit: look up every receipt's order id and compare customers.
for oid, cust in sorted(receipts.items()):
    stored = svc.store.get(oid)
    if stored is None or stored.customer != cust:
        app.error("support lookup order_id=%d receipt_customer=%s stored_customer=%s",
                  oid, cust, stored.customer if stored else None)
