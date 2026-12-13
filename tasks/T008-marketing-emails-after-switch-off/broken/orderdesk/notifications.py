"""Customer emails (receipts, payment problems). Delivery is best effort: failures are logged, never raised."""
from . import flags
from .logutil import get_logger

log = get_logger("notifications")


class EmailNotifier:
    def __init__(self, transport, max_attempts=2, env=None):
        """transport(to, subject, body) sends one email or raises OSError."""
        self.transport = transport
        self.marketing = flags.is_enabled("marketing_emails", env)
        self.max_attempts = max_attempts
        self.sent = 0
        self.failed = 0

    def send(self, to, subject, body):
        for attempt in range(1, self.max_attempts + 1):
            try:
                self.transport(to, subject, body)
                self.sent += 1
                return True
            except OSError as e:
                log.warning("email attempt %d failed to=%s subject=%r error=%s", attempt, to, subject, e)
        self.failed += 1
        log.error("email dropped to=%s subject=%r after %d attempts", to, subject, self.max_attempts)
        return False

    def receipt(self, customer, order, charge_id):
        ok = self.send(f"{customer.lower()}@mail.example", f"Receipt for order {order.order_id}",
                       f"Total {order.total}, payment {charge_id}")
        if self.marketing:
            log.info("marketing email queued to=%s campaign=winter-sale", customer)
            self.send(f"{customer.lower()}@mail.example", "Winter sale: 20% off with FEST20", "...")
        return ok

    def payment_delayed(self, customer, order):
        return self.send(f"{customer.lower()}@mail.example", f"Payment pending for order {order.order_id}",
                         "We could not confirm your payment yet and will retry shortly.")
