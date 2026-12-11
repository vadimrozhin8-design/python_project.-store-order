from datetime import date, timedelta

import pytest

from core.inventory import (
    ENOUGH, EXPIRED, NEED, RESERVE, assess_stock, calculate_order, days_of_cover, forecast_demand,
)


TODAY = date(2026, 12, 10)
DUE = TODAY + timedelta(days=3)


def test_forecast_rounds_up():
    assert forecast_demand([1, 2, 1, 1, 1], 4) == 5


def test_days_of_cover_and_remaining_stock():
    assert days_of_cover(10, [4, 4]) == (2, 2)
    assert days_of_cover(4, [1, 2, 1, 1, 1]) == (3, 0)
    assert days_of_cover(10, [0, 0]) is None


@pytest.mark.parametrize("stock, status, buy", [
    (8, NEED, 4), (12, RESERVE, 4), (14, RESERVE, 2), (16, ENOUGH, 0),
])
def test_one_day_reserve(stock, status, buy):
    assert assess_stock(("Молоко", stock, [4], DUE), TODAY) == (status, 12, buy)


def test_round_only_after_calculating_the_whole_period():
    # 3 дня: 3,6 -> 4. С запасом: 4,8 -> 5. Нужна одна пачка.
    assert assess_stock(("Печенье", 4, [1, 2, 1, 1, 1], DUE), TODAY) == (RESERVE, 4, 1)


def test_countdown_today_overdue_and_missing():
    item = ("Рис", 0, [2], DUE)
    assert assess_stock(item, TODAY) == (NEED, 6, 6)
    assert assess_stock(item, TODAY + timedelta(days=1)) == (NEED, 4, 4)
    assert assess_stock(item, DUE) == (RESERVE, 0, 2)
    assert assess_stock(item, DUE + timedelta(days=1))[0] == EXPIRED
    assert assess_stock(("Рис", 8, [2], None), TODAY)[0] == EXPIRED
    assert assess_stock(("Чай", 0, [0, 0], DUE), TODAY) == (ENOUGH, 0, 0)


def test_one_list_for_different_dates():
    goods = [
        ("Хлеб", 9, [5], TODAY + timedelta(days=2)),
        ("Яйца", 34, [10], DUE),
        ("Молоко", 8, [4], DUE),
        ("Чай", 5, [1], DUE),
        ("Сок", 0, [4], TODAY - timedelta(days=1)),
    ]
    assert calculate_order(goods, TODAY) == [
        (NEED, "Молоко", 8, 12, 4), (NEED, "Хлеб", 9, 10, 1),
        (RESERVE, "Яйца", 34, 30, 6),
    ]
