from datetime import date

import pytest
from core.storage import load_products, load_shop, save_changes, save_action, change_product
from core.orders import place_order, receive_goods

RICE = ('Рис', 2, [3], date(2026, 12, 14))


def test_save_and_load(tmp_path):
    path = tmp_path / 'shop.csv'
    assert load_products(path) == []
    save_changes(path, None, RICE)
    assert load_products(path) == [RICE]
    updated = ('Рис', 5, [3], RICE[3])
    save_changes(path, RICE, updated)
    assert load_products(path) == [updated]
    save_changes(path, updated, None)
    assert load_products(path) == []


def test_invalid_file(tmp_path):
    path = tmp_path / 'shop.csv'
    path.write_text('Рис;abc;;3\n', encoding='utf-8')
    with pytest.raises(ValueError):
        save_changes(path, None, RICE)
    assert path.read_text(encoding='utf-8') == 'Рис;abc;;3\n'


def test_busy_file(tmp_path):
    path = tmp_path / 'shop.csv'
    temp = tmp_path / 'shop.csv.tmp'
    temp.write_text('busy')
    with pytest.raises(OSError):
        save_changes(path, None, RICE)
    assert temp.read_text() == 'busy'


def test_saved_order(tmp_path):
    path = tmp_path / 'shop.csv'
    today = date(2026, 12, 12)
    save_action(path, change_product, None, RICE, 1250)
    save_action(path, place_order, {'Рис': 4}, {'Рис': today}, 5000, today)
    save_action(path, receive_goods, 0, 3)
    shop = load_shop(path)
    assert shop['products'][0][1] == 5
    assert shop['prices']['Рис'] == 1250
    assert shop['orders'][0]['received'] == 3
