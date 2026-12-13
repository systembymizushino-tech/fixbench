"""Checkout: place the order, then take payment.

A declined card cancels the order. If the provider cannot be reached, the order is kept
as "payment_pending" and the payment recovery job (jobs.py) finishes it later.
"""
from .payments import PaymentDeclined, PaymentUnavailable
from .logutil import get_logger

log = get_logger("checkout")


class CheckoutService:
    def __init__(self, orders, payments, notifier=None, metrics=None):
        self.orders = orders
        self.payments = payments
        self.notifier = notifier
        self.metrics = metrics            # optional RollingRate of payment failures

    def checkout(self, customer, lines, coupon=None):
        order = self.orders.place_order(customer, lines, coupon)
        try:
            charge_id = self.payments.charge(order.total, reference=f"order-{order.order_id}",
                                             idempotency_key=f"order-{order.order_id}")
        except PaymentDeclined:
            self.orders.cancel_order(order.order_id)
            log.warning("checkout failed order_id=%d customer=%s reason=declined", order.order_id, customer)
            raise
        except PaymentUnavailable:
            if self.metrics:
                self.metrics.record(failed=True)
            order.status = "payment_pending"
            self.orders.store.save(order)
            log.warning("checkout payment pending order_id=%d customer=%s", order.order_id, customer)
            if self.notifier:
                self.notifier.payment_delayed(customer, order)
            return order, None
        if self.metrics:
            self.metrics.record(failed=False)
        order.status = "paid"
        self.orders.store.save(order)
        log.info("checkout complete order_id=%d customer=%s charge_id=%s total=%s",
                 order.order_id, customer, charge_id, order.total)
        if self.notifier:
            self.notifier.receipt(customer, order, charge_id)
        return order, charge_id
