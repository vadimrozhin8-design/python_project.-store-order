from datetime import date

from core.inventory import NEED, RESERVE, ENOUGH, EXPIRED, forecast_demand, days_of_cover, assess_stock, calculate_order

TODAY = date(2026, 12, 12)
DUE = date(2026, 12, 15)


def test_demand():
    assert forecast_demand([3, 5], 3) == 12
    assert forecast_demand([1, 2], 3) == 5
    assert days_of_cover(10, [4]) == (2, 2)
    assert days_of_cover(10, [0]) is None


def test_status():
    assert assess_stock(('Рис', 8, [4], DUE), TODAY) == (NEED, 12, 4)
    assert assess_stock(('Рис', 14, [4], DUE), TODAY) == (RESERVE, 12, 2)
    assert assess_stock(('Рис', 16, [4], DUE), TODAY) == (ENOUGH, 12, 0)
    assert assess_stock(('Рис', 8, [4], None), TODAY) == (EXPIRED, 0, 0)
    assert assess_stock(('Рис', 8, [4], DUE), date(2026, 12, 16)) == (EXPIRED, 0, 0)


def test_order():
    products = [('Хлеб', 14, [4], DUE), ('Рис', 8, [4], DUE)]
    rows = calculate_order(products, TODAY)
    assert rows == [(NEED, 'Рис', 8, 12, 4), (RESERVE, 'Хлеб', 14, 12, 2)]
