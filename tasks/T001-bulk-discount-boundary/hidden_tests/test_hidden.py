from decimal import Decimal

from orderdesk import config
from orderdesk.models import OrderLine
from orderdesk.pricing import line_total, price_order


def test_exactly_threshold_gets_discount(catalog):
    # 10 x 249.00 = 2490.00, minus 5% = 2365.50
    assert line_total(catalog["SKU-USB-C"], 10) == Decimal("2365.50")


def test_just_below_threshold_pays_full_price(catalog):
    # Guards against "fixing" it by lowering the threshold to 9.
    assert line_total(catalog["SKU-USB-C"], 9) == Decimal("2241.00")


def test_above_threshold_still_discounted(catalog):
    assert line_total(catalog["SKU-USB-C"], 11) == Decimal("2602.05")


def test_threshold_config_unchanged():
    assert config.BULK_THRESHOLD == 10
    assert config.BULK_DISCOUNT == Decimal("0.05")


def test_order_total_at_threshold(catalog):
    p = price_order(catalog, [OrderLine("SKU-USB-C", 10)])
    assert p["subtotal"] == Decimal("2365.50")
    assert p["total"] == Decimal("2791.29")
