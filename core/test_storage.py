from datetime import date

import pytest
from core.storage import load_products, save_changes

RICE = ("Рис", 7, [2, 3], date(2026, 12, 14))
TEA = ("Чай", 5, [1, 2], date(2026, 12, 16))
BREAD = ("Хлеб", 6, [1, 3], None)

@pytest.fixture
def path(tmp_path):
    return tmp_path / "user_products.csv"

def test_new_shop_is_empty(path):
    assert load_products(path) == []
    assert not path.exists()

def test_add_edit_delete(path):
    product = ('Сыр; "Гауда"', 3, [0, 2, 1], date(2026, 12, 18))
    assert save_changes(path, None, product) == [product]
    assert load_products(path) == [product]
    save_changes(path, None, RICE)
    updated = ("Рис", 12, [2, 3], RICE[3])
    save_changes(path, RICE, updated)
    assert load_products(path) == [product, updated]
    save_changes(path, product, None)
    assert load_products(path) == [updated]
    save_changes(path, updated, None)
    assert load_products(path) == []

@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_read_and_save_without_header(path, encoding):
    path.write_text("Хлеб;6;;1;3\n", encoding=encoding)
    assert load_products(path) == [BREAD]
    save_changes(path, None, TEA)
    assert load_products(path) == [BREAD, TEA]
    assert path.read_text(encoding="utf-8-sig").splitlines() == [
        "Хлеб;6;;1;3", "Чай;5;2026-12-16;1;2"
    ]

@pytest.mark.parametrize("text, message", [
    ("Рис;7;;2\n рис ;5;;1\n", "уже есть"),
    ("Чай;5;2026-02-31;2\n", "строка 1"),
    ("Чай;5;2026-12-16\n", "продажи хотя бы за один день"),
])
def test_invalid_file(path, text, message):
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_products(path)
    with pytest.raises(ValueError, match=message):
        save_changes(path, None, RICE)
    assert path.read_text(encoding="utf-8") == text
    assert not path.with_name(path.name + ".tmp").exists()

def test_two_windows_edit_same_product(path):
    save_changes(path, None, RICE)
    updated = ("Рис", 10, [2, 3], RICE[3])
    save_changes(path, RICE, updated)
    with pytest.raises(ValueError, match="другом окне"):
        save_changes(path, RICE, None)
    assert load_products(path) == [updated]

def test_busy_file_can_be_saved_later(path):
    save_changes(path, None, RICE)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text("Первое окно ещё пишет", encoding="utf-8")
    with pytest.raises(OSError):
        save_changes(path, None, TEA)
    assert load_products(path) == [RICE]
    assert temp.read_text(encoding="utf-8") == "Первое окно ещё пишет"
    temp.unlink()
    save_changes(path, None, TEA)
    assert load_products(path) == [RICE, TEA]
