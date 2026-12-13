"""Checkout: place the order, then take payment. A failed payment cancels the order."""
from .payments import PaymentDeclined, PaymentUnavailable
from .logutil import get_logger

log = get_logger("checkout")


class CheckoutService:
    def __init__(self, orders, payments):
        self.orders = orders
        self.payments = payments

    def checkout(self, customer, lines, coupon=None):
        order = self.orders.place_order(customer, lines, coupon)
        try:
            charge_id = self.payments.charge(order.total, reference=f"order-{order.order_id}",
                                             idempotency_key=f"order-{order.order_id}")
        except (PaymentDeclined, PaymentUnavailable) as e:
            self.orders.cancel_order(order.order_id)
            log.warning("checkout failed order_id=%d customer=%s reason=%s",
                        order.order_id, customer, type(e).__name__)
            raise
        log.info("checkout complete order_id=%d customer=%s charge_id=%s total=%s",
                 order.order_id, customer, charge_id, order.total)
        return order, charge_id
