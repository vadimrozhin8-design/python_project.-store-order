from datetime import date

from core.budget import pending_deliveries, uncovered, purchase_plan, fill_cart, cart_total
from core.orders import make_order_line
from core.storage import empty_shop

TODAY = date(2026, 12, 12)


def test_deliveries():
    line = make_order_line(1, 'Рис', 5, 2, 1000, TODAY)
    assert pending_deliveries([line]) == {'Рис': {TODAY: 3}}


def test_shortage():
    assert uncovered(6, [4], 3, {TODAY: 6}, TODAY) == (0, None)
    late = date(2026, 12, 14)
    assert uncovered(6, [4], 3, {late: 6}, TODAY) == (2, date(2026, 12, 13))


def test_budget():
    shop = empty_shop()
    shop['products'] = [('Хлеб', 6, [3], date(2026, 12, 14)), ('Рис', 6, [4], date(2026, 12, 15))]
    shop['prices'] = {'Рис': 7000, 'Хлеб': 3500}
    plan = purchase_plan(shop, TODAY)
    assert plan[0]['name'] == 'Рис'
    cart = fill_cart(plan, 35000)
    assert cart == {'Рис': 5, 'Хлеб': 0}
    assert cart_total(plan, cart) == 35000
    assert fill_cart(plan, 0) == {'Рис': 0, 'Хлеб': 0}
