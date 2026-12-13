from decimal import Decimal, ROUND_HALF_UP

from . import config
from .logutil import get_logger

log = get_logger("pricing")


class PricingError(Exception):
    pass


def _money(x):
    return Decimal(x).quantize(config.CENT, rounding=ROUND_HALF_UP)


def line_total(product, qty):
    base = product.unit_price * qty
    if qty >= config.BULK_THRESHOLD:
        base -= base * config.BULK_DISCOUNT
    return _money(base)


def price_order(catalog, lines, coupon=None):
    subtotal = Decimal("0")
    for line in lines:
        product = catalog.get(line.sku)
        if product is None:
            raise PricingError(f"unknown sku {line.sku}")
        subtotal += line_total(product, line.qty)
    subtotal = _money(subtotal)

    rate = Decimal("0")
    if coupon is not None:
        if coupon not in config.COUPONS:
            raise PricingError(f"unknown coupon {coupon}")
        rate = config.COUPONS[coupon]
    discount = _money(subtotal * rate)
    tax = _money((subtotal - discount) * config.TAX_RATE)
    total = subtotal - discount + tax
    log.debug("priced subtotal=%s discount=%s tax=%s total=%s", subtotal, discount, tax, total)
    return {"subtotal": subtotal, "discount": discount, "tax": tax, "total": total}
