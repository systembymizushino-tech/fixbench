import sys
from orderdesk.models import OrderLine
from orderdesk.inventory import OutOfStock
from orderdesk.pricing import PricingError
from harness.workload import make_shop, background_traffic

log_path, store_path = sys.argv[1], sys.argv[2]
svc, inv, clock, app = make_shop(log_path, store_path,
                                 {"SKU-USB-C": 400, "SKU-MOUSE": 150, "SKU-KB": 6,
                                  "SKU-HUB": 150, "SKU-STAND": 150}, seed=2)

app.info("stock check sku=SKU-KB available=%d", inv.available("SKU-KB"))
background_traffic(svc, clock, 40, seed=21)

# Customers try a coupon from an old marketing email.
for cust in ["C-3101", "C-3102", "C-3103"]:
    clock.tick()
    try:
        svc.place_order(cust, [OrderLine("SKU-KB", 2)], coupon="DIWALI25")
    except PricingError:
        pass
background_traffic(svc, clock, 40, seed=22)

clock.tick()
try:
    svc.place_order("C-3200", [OrderLine("SKU-KB", 1)])
except OutOfStock:
    app.error("checkout failed customer=C-3200 sku=SKU-KB: shown in stock on product page")
app.info("nightly reconciliation sku=SKU-KB orders_with_sku=%d units_sold=%d warehouse_count=6",
         sum(1 for o in svc.store.all() for l in o.lines if l.sku == "SKU-KB"),
         sum(l.qty for o in svc.store.all() for l in o.lines if l.sku == "SKU-KB"))
background_traffic(svc, clock, 20, seed=23)
