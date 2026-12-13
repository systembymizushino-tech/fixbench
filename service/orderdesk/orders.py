from .models import Order
from .pricing import price_order, PricingError
from .logutil import get_logger

log = get_logger("orders")


class OrderService:
    def __init__(self, catalog, inventory, store):
        self.catalog = catalog
        self.inventory = inventory
        self.store = store

    def place_order(self, customer, lines, coupon=None):
        if not lines:
            raise ValueError("order has no lines")
        log.info("placing order customer=%s lines=%s coupon=%s",
                 customer, [(l.sku, l.qty) for l in lines], coupon)

        self.inventory.reserve_all(lines)
        try:
            prices = price_order(self.catalog, lines, coupon)
        except PricingError as e:
            self.inventory.release_all(lines)
            log.warning("order rejected customer=%s reason=%s", customer, e)
            raise

        order = Order(order_id=self.store.next_id(), customer=customer, lines=list(lines),
                      coupon=coupon, **prices)
        self.store.save(order)
        log.info("order placed order_id=%d customer=%s total=%s", order.order_id, customer, order.total)
        return order

    def cancel_order(self, order_id):
        order = self.store.get(order_id)
        if order is None:
            raise KeyError(order_id)
        self.inventory.release_all(order.lines)
        self.store.delete(order_id)
        log.info("order cancelled order_id=%d customer=%s", order_id, order.customer)
        return order
