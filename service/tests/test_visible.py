from decimal import Decimal

import pytest

from orderdesk.models import OrderLine
from orderdesk.inventory import OutOfStock
from orderdesk.pricing import line_total, price_order, PricingError


def test_line_total_small_order(catalog):
    assert line_total(catalog["SKU-MOUSE"], 2) == Decimal("1598.00")


def test_line_total_large_order_gets_bulk_discount(catalog):
    # 12 x 249.00 = 2988.00, minus 5% = 2838.60
    assert line_total(catalog["SKU-USB-C"], 12) == Decimal("2838.60")


def test_price_order_with_coupon(catalog):
    p = price_order(catalog, [OrderLine("SKU-KB", 1)], coupon="WELCOME10")
    assert p["subtotal"] == Decimal("3499.00")
    assert p["discount"] == Decimal("349.90")
    assert p["tax"] == Decimal("566.84")
    assert p["total"] == Decimal("3715.94")


def test_unknown_sku_rejected(catalog):
    with pytest.raises(PricingError):
        price_order(catalog, [OrderLine("SKU-NOPE", 1)])


def test_place_order_reserves_stock(service, inventory):
    order = service.place_order("C-1", [OrderLine("SKU-MOUSE", 3)])
    assert order.order_id == 1
    assert inventory.available("SKU-MOUSE") == 17


def test_out_of_stock(service):
    with pytest.raises(OutOfStock):
        service.place_order("C-1", [OrderLine("SKU-KB", 6)])


def test_cancel_returns_stock(service, inventory):
    order = service.place_order("C-1", [OrderLine("SKU-KB", 2)])
    service.cancel_order(order.order_id)
    assert inventory.available("SKU-KB") == 5
    assert service.store.get(order.order_id) is None
