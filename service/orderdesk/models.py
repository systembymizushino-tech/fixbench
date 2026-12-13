from dataclasses import dataclass, field, asdict
from decimal import Decimal
from typing import List, Optional


@dataclass(frozen=True)
class Product:
    sku: str
    name: str
    unit_price: Decimal


@dataclass(frozen=True)
class OrderLine:
    sku: str
    qty: int


@dataclass
class Order:
    order_id: int
    customer: str
    lines: List[OrderLine]
    subtotal: Decimal
    discount: Decimal
    tax: Decimal
    total: Decimal
    coupon: Optional[str] = None
    status: str = "placed"

    def to_dict(self):
        d = asdict(self)
        for k in ("subtotal", "discount", "tax", "total"):
            d[k] = str(d[k])
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(
            order_id=int(d["order_id"]),
            customer=d["customer"],
            lines=[OrderLine(**l) for l in d["lines"]],
            subtotal=Decimal(d["subtotal"]),
            discount=Decimal(d["discount"]),
            tax=Decimal(d["tax"]),
            total=Decimal(d["total"]),
            coupon=d.get("coupon"),
            status=d.get("status", "placed"),
        )
