from .logutil import get_logger

log = get_logger("inventory")


class OutOfStock(Exception):
    pass


class Inventory:
    def __init__(self, stock):
        self._stock = dict(stock)

    def available(self, sku):
        return self._stock.get(sku, 0)

    def reserve(self, sku, qty):
        if qty <= 0:
            raise ValueError(f"qty must be positive, got {qty}")
        have = self._stock.get(sku, 0)
        if have < qty:
            log.warning("out of stock sku=%s requested=%d available=%d", sku, qty, have)
            raise OutOfStock(sku)
        self._stock[sku] = have - qty
        log.debug("reserved sku=%s qty=%d available=%d", sku, qty, self._stock[sku])

    def release(self, sku, qty):
        self._stock[sku] = self._stock.get(sku, 0) + qty
        log.debug("released sku=%s qty=%d available=%d", sku, qty, self._stock[sku])

    def reserve_all(self, lines):
        """Reserve every line, or none: a failure part-way releases what was taken."""
        done = []
        try:
            for line in lines:
                self.reserve(line.sku, line.qty)
                done.append(line)
        except Exception:
            for line in done:
                self.release(line.sku, line.qty)
            raise

    def release_all(self, lines):
        for line in lines:
            self.release(line.sku, line.qty)
