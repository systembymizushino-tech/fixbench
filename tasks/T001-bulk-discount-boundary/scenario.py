import sys
from orderdesk.models import OrderLine
from harness.workload import make_shop, background_traffic

log_path, store_path = sys.argv[1], sys.argv[2]
svc, inv, clock, app = make_shop(log_path, store_path,
                                 {"SKU-USB-C": 500, "SKU-MOUSE": 200, "SKU-KB": 50,
                                  "SKU-HUB": 200, "SKU-STAND": 200}, seed=1)

background_traffic(svc, clock, 25, seed=11)
for qty, cust in [(12, "C-2001"), (10, "C-1042"), (15, "C-2002"), (10, "C-2003")]:
    clock.tick()
    o = svc.place_order(cust, [OrderLine("SKU-USB-C", qty)])
    app.info("receipt order_id=%d customer=%s sku=SKU-USB-C qty=%d subtotal=%s total=%s",
             o.order_id, cust, qty, o.subtotal, o.total)
background_traffic(svc, clock, 15, seed=12)
