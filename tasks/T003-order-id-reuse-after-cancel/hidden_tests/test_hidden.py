from orderdesk.models import OrderLine
from orderdesk.storage import OrderStore
from orderdesk.orders import OrderService


def _place(service, customer):
    return service.place_order(customer, [OrderLine("SKU-USB-C", 1)])


def test_new_order_after_cancel_gets_fresh_id(service):
    for c in ("C-1", "C-2", "C-3"):
        _place(service, c)
    service.cancel_order(2)
    new = _place(service, "C-4")
    assert new.order_id not in (1, 2, 3)


def test_existing_order_not_overwritten(service):
    for c in ("C-1", "C-2", "C-3"):
        _place(service, c)
    service.cancel_order(2)
    _place(service, "C-4")
    assert service.store.get(3).customer == "C-3"
    assert len(service.store.all()) == 3


def test_ids_unique_after_reload(tmp_path, catalog, inventory):
    # Guards against an in-memory counter that is rebuilt wrongly when the file is reloaded.
    path = str(tmp_path / "orders.json")
    svc = OrderService(catalog, inventory, OrderStore(path))
    for c in ("C-1", "C-2", "C-3"):
        _place(svc, c)
    svc.cancel_order(1)

    svc2 = OrderService(catalog, inventory, OrderStore(path))
    new = _place(svc2, "C-4")
    customers = sorted(o.customer for o in svc2.store.all())
    assert customers == ["C-2", "C-3", "C-4"]
    assert new.order_id not in (2, 3)


def test_first_id_is_one(service):
    assert _place(service, "C-1").order_id == 1
