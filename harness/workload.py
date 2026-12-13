"""Shared setup for task scenarios: a seeded shop, a fake clock and background traffic.

Scenarios run against a *built task workspace* (broken code), so the logs they write
are real output of the faulty service, not hand-written.
"""
import random
from decimal import Decimal

from orderdesk import logutil
from orderdesk.models import Product, OrderLine
from orderdesk.inventory import Inventory, OutOfStock
from orderdesk.storage import OrderStore
from orderdesk.orders import OrderService
from orderdesk.pricing import PricingError

CATALOG = {
    "SKU-USB-C": Product("SKU-USB-C", "USB-C cable", Decimal("249.00")),
    "SKU-MOUSE": Product("SKU-MOUSE", "Wireless mouse", Decimal("799.00")),
    "SKU-KB": Product("SKU-KB", "Mechanical keyboard", Decimal("3499.00")),
    "SKU-HUB": Product("SKU-HUB", "7-port USB hub", Decimal("1299.00")),
    "SKU-STAND": Product("SKU-STAND", "Laptop stand", Decimal("1899.00")),
}


class FakeClock:
    def __init__(self, start=1796083200.0, seed=0):  # 2026-12-01 00:00:00 UTC
        self.t = start
        self.rng = random.Random(seed)

    def __call__(self):
        return self.t

    def tick(self, lo=0.05, hi=3.0):
        self.t += self.rng.uniform(lo, hi)


def make_shop(log_path, store_path, stock, seed=0):
    clock = FakeClock(seed=seed)
    logutil.set_clock(clock)
    logutil.configure(log_path)
    inv = Inventory(stock)
    svc = OrderService(CATALOG, inv, OrderStore(store_path))
    return svc, inv, clock, logutil.get_logger("app")


def background_traffic(svc, clock, n, seed, skus=None, customers=200):
    """Ordinary orders that succeed or fail for normal reasons; this is log noise."""
    placed = []
    rng = random.Random(seed)
    skus = skus or ["SKU-USB-C", "SKU-MOUSE", "SKU-HUB", "SKU-STAND"]
    for _ in range(n):
        clock.tick()
        lines = [OrderLine(s, rng.randint(1, 4)) for s in rng.sample(skus, rng.randint(1, 2))]
        coupon = rng.choice([None, None, None, "WELCOME10", "FEST20"])
        try:
            placed.append(svc.place_order(f"C-{rng.randint(1000, 1000 + customers)}", lines, coupon))
        except (OutOfStock, PricingError):
            pass
    return placed


def flaky_mail(rng, failure_rate=0.08):
    """Email transport for scenarios: the SMTP relay times out now and then (log noise, unrelated to the faults)."""
    def send(to, subject, body):
        if rng.random() < failure_rate:
            raise OSError("smtp relay timeout after 10s")
    return send


def cart_views(quotes, clock, rng, n, log):
    """Cart-page quote traffic: cheap, cached, and noisy in the logs."""
    skus = ["SKU-USB-C", "SKU-MOUSE", "SKU-HUB", "SKU-STAND", "SKU-KB"]
    for _ in range(n):
        clock.tick(0.05, 0.5)
        lines = [OrderLine(s, rng.randint(1, 12)) for s in rng.sample(skus, rng.randint(1, 3))]
        q = quotes.quote(lines)
        log.debug("cart quote lines=%d subtotal=%s cache_hits=%d cache_misses=%d",
                  len(lines), q["subtotal"], quotes.cache.hits, quotes.cache.misses)
