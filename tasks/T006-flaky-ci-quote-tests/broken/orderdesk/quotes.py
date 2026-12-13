"""Price quotes for the cart page. Pricing a cart is cheap but called on every page view,
so line totals are cached for a short time."""
import time

from .pricing import line_total, PricingError
from .logutil import get_logger

log = get_logger("quotes")


class LineCache:
    def __init__(self, ttl=30.0, clock=time.monotonic):
        self.ttl = ttl
        self.clock = clock
        self._data = {}
        self.hits = 0
        self.misses = 0

    def get(self, key):
        item = self._data.get(key)
        if item and self.clock() - item[1] < self.ttl:
            self.hits += 1
            return item[0]
        self.misses += 1
        return None

    def put(self, key, value):
        self._data[key] = (value, self.clock())

    def clear(self):
        self._data.clear()


_DEFAULT_CACHE = LineCache()      # shared so every request handler benefits from warm entries


class QuoteService:
    def __init__(self, catalog, cache=None):
        self.catalog = catalog
        self.cache = cache if cache is not None else _DEFAULT_CACHE

    def quote(self, lines):
        """Return {"lines": [(sku, qty, total)], "subtotal": Decimal} without reserving stock."""
        out, subtotal = [], 0
        for line in lines:
            product = self.catalog.get(line.sku)
            if product is None:
                raise PricingError(f"unknown sku {line.sku}")
            key = (line.sku, line.qty)
            total = self.cache.get(key)
            if total is None:
                total = line_total(product, line.qty)
                self.cache.put(key, total)
            out.append((line.sku, line.qty, total))
            subtotal += total
        return {"lines": out, "subtotal": subtotal}
