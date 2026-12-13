import pytest

from orderdesk.models import OrderLine
from orderdesk.pricing import PricingError


def test_rejected_coupon_leaves_stock_unchanged(service, inventory):
    with pytest.raises(PricingError):
        service.place_order("C-1", [OrderLine("SKU-KB", 2)], coupon="BOGUS")
    assert inventory.available("SKU-KB") == 5


def test_repeated_rejections_do_not_drain_stock(service, inventory):
    for _ in range(3):
        with pytest.raises(PricingError):
            service.place_order("C-1", [OrderLine("SKU-KB", 2)], coupon="EXPIRED50")
    # Full stock must still be orderable afterwards.
    order = service.place_order("C-2", [OrderLine("SKU-KB", 5)])
    assert order.order_id == 1
    assert inventory.available("SKU-KB") == 0


def test_multi_line_rejection_releases_every_line(service, inventory):
    with pytest.raises(PricingError):
        service.place_order("C-1", [OrderLine("SKU-KB", 1), OrderLine("SKU-MOUSE", 4)], coupon="BOGUS")
    assert inventory.available("SKU-KB") == 5
    assert inventory.available("SKU-MOUSE") == 20


def test_rejection_does_not_inflate_stock(service, inventory):
    # Guards against releasing twice (e.g. in both the except block and a finally).
    with pytest.raises(PricingError):
        service.place_order("C-1", [OrderLine("SKU-MOUSE", 4)], coupon="BOGUS")
    service.place_order("C-2", [OrderLine("SKU-MOUSE", 1)])
    assert inventory.available("SKU-MOUSE") == 19


def test_no_order_saved_on_rejection(service):
    with pytest.raises(PricingError):
        service.place_order("C-1", [OrderLine("SKU-KB", 1)], coupon="BOGUS")
    assert service.store.all() == []
