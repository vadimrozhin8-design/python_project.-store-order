from datetime import date

import pytest

from core.inventory import NEED, RESERVE
from core.logic import parse_delivery_date, parse_product_form, shopping_list_text


TODAY = date(2026, 12, 30)


def test_days_input_across_new_year():
    assert parse_delivery_date("0", TODAY) == TODAY
    assert parse_product_form(" Рис ", "7", "2, 3, 4", "3", TODAY) == (
        "Рис", 7, [2, 3, 4], date(2027, 1, 2)
    )


@pytest.mark.parametrize("text", ["", "-1", "abc", "1.5", "99999999999999"])
def test_delivery_days_must_fit_the_calendar(text):
    with pytest.raises(ValueError):
        parse_delivery_date(text, TODAY)


def test_export_has_two_sections_even_when_empty():
    assert shopping_list_text([], TODAY) == (
        "Список покупок на 30.12.2026\n\nНужно купить\nНет товаров.\n\n"
        "Желательно купить\nНет товаров.\n"
    )
    rows = [(NEED, "Молоко", 8, 12, 4), (RESERVE, "Хлеб", 14, 12, 2)]
    text = shopping_list_text(rows, TODAY)
    assert "Нужно купить\nМолоко — 4 шт." in text
    assert "Желательно купить\nХлеб — 2 шт." in text
