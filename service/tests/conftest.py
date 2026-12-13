from decimal import Decimal

import pytest

from orderdesk.models import Product
from orderdesk.inventory import Inventory
from orderdesk.storage import OrderStore
from orderdesk.orders import OrderService


@pytest.fixture
def catalog():
    return {
        "SKU-USB-C": Product("SKU-USB-C", "USB-C cable", Decimal("249.00")),
        "SKU-MOUSE": Product("SKU-MOUSE", "Wireless mouse", Decimal("799.00")),
        "SKU-KB": Product("SKU-KB", "Mechanical keyboard", Decimal("3499.00")),
    }


@pytest.fixture
def inventory():
    return Inventory({"SKU-USB-C": 100, "SKU-MOUSE": 20, "SKU-KB": 5})


@pytest.fixture
def service(tmp_path, catalog, inventory):
    return OrderService(catalog, inventory, OrderStore(str(tmp_path / "orders.json")))
