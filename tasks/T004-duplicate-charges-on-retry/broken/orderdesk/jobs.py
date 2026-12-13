"""Background job: finish payments for orders whose checkout could not confirm payment.

When the provider is unreachable, checkout leaves the order in status "payment_pending"
instead of failing it. This job retries those payments later.
"""
from .payments import PaymentDeclined, PaymentUnavailable
from .logutil import get_logger

log = get_logger("jobs.payment_recovery")


class PaymentRecoveryJob:
    def __init__(self, store, payments, orders, notifier=None, max_runs=5):
        self.store = store
        self.payments = payments
        self.orders = orders
        self.notifier = notifier
        self.max_runs = max_runs
        self.runs = {}            # order_id -> recovery attempts so far

    def pending(self):
        return [o for o in self.store.all() if o.status == "payment_pending"]

    def run_once(self):
        """One pass over pending orders. Returns (recovered, failed, still_pending)."""
        recovered = failed = 0
        for order in self.pending():
            n = self.runs.get(order.order_id, 0) + 1
            self.runs[order.order_id] = n
            log.info("recovering payment order_id=%d run=%d total=%s", order.order_id, n, order.total)
            try:
                charge_id = self.payments.charge(order.total, reference=f"order-{order.order_id}",
                                                 idempotency_key=f"order-{order.order_id}-recovery-{n}")
            except PaymentDeclined:
                self.orders.cancel_order(order.order_id)
                failed += 1
                continue
            except PaymentUnavailable:
                if n >= self.max_runs:
                    log.error("giving up payment recovery order_id=%d after %d runs", order.order_id, n)
                    self.orders.cancel_order(order.order_id)
                    failed += 1
                continue
            order.status = "paid"
            self.store.save(order)
            recovered += 1
            log.info("payment recovered order_id=%d charge_id=%s", order.order_id, charge_id)
            if self.notifier:
                self.notifier.receipt(order.customer, order, charge_id)
        return recovered, failed, len(self.pending())
