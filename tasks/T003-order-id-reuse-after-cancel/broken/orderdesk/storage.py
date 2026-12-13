import json
import os

from .models import Order
from .logutil import get_logger

log = get_logger("storage")


class OrderStore:
    """Orders persisted as one JSON file keyed by order id."""

    def __init__(self, path):
        self.path = path
        self._orders = {}
        if os.path.exists(path):
            with open(path) as f:
                self._orders = {int(k): Order.from_dict(v) for k, v in json.load(f).items()}
        self._next_id = len(self._orders) + 1

    def _flush(self):
        with open(self.path, "w") as f:
            json.dump({str(k): o.to_dict() for k, o in self._orders.items()}, f, indent=2)

    def next_id(self):
        nid = self._next_id
        self._next_id += 1
        return nid

    def save(self, order):
        self._orders[order.order_id] = order
        self._flush()
        log.debug("saved order_id=%d", order.order_id)

    def get(self, order_id):
        return self._orders.get(order_id)

    def delete(self, order_id):
        self._orders.pop(order_id, None)
        self._flush()

    def all(self):
        return [self._orders[k] for k in sorted(self._orders)]
