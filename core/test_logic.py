from datetime import date

import pytest
from core.inventory import NEED
from core.logic import parse_money, money_text, parse_delivery_date, parse_product_form, shopping_list_text, check_unique_name

TODAY = date(2026, 12, 12)


def test_money():
    assert parse_money('35,50') == 3550
    assert money_text(3550) == '35,50'
    with pytest.raises(ValueError):
        parse_money('-1')


def test_product():
    product = parse_product_form(' Рис ', '7', '2, 3', '3', TODAY)
    assert product == ('Рис', 7, [2, 3], date(2026, 12, 15))
    with pytest.raises(ValueError):
        parse_delivery_date('-1', TODAY)
    with pytest.raises(ValueError):
        check_unique_name([product], 'рис')


def test_shopping_list():
    rows = [(NEED, 'Рис', 8, 12, 4)]
    text = shopping_list_text(rows, TODAY)
    assert 'Рис — 4 шт.' in text
    assert 'Нет товаров.' in text
