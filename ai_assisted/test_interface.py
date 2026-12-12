
import tkinter as tk
from datetime import date, timedelta
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

import pytest

from ai_assisted.interface import run_app
from core.storage import load_products, load_shop


@pytest.fixture
def window(tmp_path, monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"Для проверки окна нужен работающий Tkinter: {error}")

    monkeypatch.setattr(tk, "Tk", lambda: root)
    monkeypatch.setattr(root, "mainloop", lambda: None)
    try:
        run_app(tmp_path / "user_products.csv")
        root.update()
        yield root
    finally:
        root.destroy()


def widgets(parent, kind):
    result = []
    for child in parent.winfo_children():
        if isinstance(child, kind):
            result.append(child)
        result.extend(widgets(child, kind))
    return result


def click_button(parent, text):
    for button in widgets(parent, ttk.Button):
        if button.cget("text") == text:
            button.invoke()
            return
    pytest.fail(f"В окне нет кнопки «{text}»")


def add_product(root, name, stock, sales, days, price="50"):
    click_button(root, "Добавить товар")
    dialog = widgets(root, tk.Toplevel)[0]
    entries = widgets(dialog, ttk.Entry)
    assert len(entries) == 5
    for field, value in zip(entries, (name, stock, sales, days, price)):
        field.insert(0, value)
    click_button(dialog, "Добавить")
    root.update()


def test_empty_window_and_stock_colors(window):
    purchases, inventory, shipments = widgets(window, ttk.Treeview)
    assert not shipments.get_children()
    assert not purchases.get_children()
    assert not inventory.get_children()

    examples = [
        ("Молоко", "8", "Нужно купить", "#F9D5D5"),
        ("Хлеб", "14", "Желательно купить", "#FFF0AD"),
        ("Рис", "16", "Хватит с запасом", "#D5EEDC"),
    ]
    for name, stock, status, color in examples:
        add_product(window, name, stock, "4, 4", "3")
        item = inventory.selection()[0]
        assert inventory.item(item, "values")[0] == name
        assert status in inventory.item(item, "tags")
        assert str(inventory.tag_configure(status, "background")) == color


def test_edit_updates_order_automatically(window):
    buttons = [button.cget("text") for button in widgets(window, ttk.Button)]
    assert "Рассчитать" not in buttons

    add_product(window, "Молоко", "8", "4", "3")
    purchases, inventory, _ = widgets(window, ttk.Treeview)
    assert int(purchases.item("0", "values")[-1]) == 4
    click_button(window, "Изменить")
    dialog = widgets(window, tk.Toplevel)[0]
    stock = widgets(dialog, ttk.Entry)[1]
    stock.delete(0, tk.END)
    stock.insert(0, "16")
    click_button(dialog, "Сохранить")
    window.update()

    assert not purchases.get_children()
    assert "Хватит с запасом" in inventory.item("0", "tags")


def test_delete_with_one_click(window, tmp_path):
    add_product(window, "Рис", "1", "3", "2")
    purchases, inventory, _ = widgets(window, ttk.Treeview)
    assert purchases.get_children()
    item = inventory.get_children()[0]
    column = f"#{len(inventory['columns'])}"
    x, y, width, height = inventory.bbox(item, column)
    for event in ("<ButtonPress-1>", "<ButtonRelease-1>"):
        inventory.event_generate(event, x=x + width // 2, y=y + height // 2)
    window.update()

    assert not inventory.get_children()
    assert not purchases.get_children()
    assert load_products(tmp_path / "user_products.csv") == []


def test_export_from_window(window, tmp_path: Path, monkeypatch):
    add_product(window, "Молоко", "8", "4", "3")
    add_product(window, "Хлеб", "7", "3", "2")
    file = tmp_path / "Список покупок.txt"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(file))
    monkeypatch.setattr(messagebox, "showinfo", lambda *args, **options: None)
    click_button(window, "Сохранить список покупок…")

    text = file.read_text(encoding="utf-8-sig")
    assert "Нужно купить\nМолоко — 4 шт." in text
    assert "Желательно купить\nХлеб — 2 шт." in text


def test_budget_order_and_receipt_from_window(window, tmp_path, monkeypatch):
    add_product(window, "Молоко", "6", "4", "3", "70")
    add_product(window, "Хлеб", "6", "3", "2", "35")
    purchases, inventory, shipments = widgets(window, ttk.Treeview)
    budget = widgets(window, ttk.Entry)[0]
    budget.insert(0, "350")
    assert int(purchases.item("0", "values")[-1]) == 5

    for row, quantity in [("1", 2), ("0", 4)]:
        purchases.selection_set(row)
        window.update()
        monkeypatch.setattr(simpledialog, "askinteger", lambda *a, **kw: quantity)
        click_button(window, "Изменить количество")
        if row == "1":
            checkout = next(b for b in widgets(window, ttk.Button) if b.cget("text") == "Оформить заказ")
            assert checkout.instate(["disabled"])
    file = tmp_path / "корзина.txt"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **options: str(file))
    monkeypatch.setattr(messagebox, "showinfo", lambda *args, **options: None)
    click_button(window, "Сохранить список покупок…")
    text = file.read_text(encoding="utf-8-sig")
    assert "Молоко — 4 шт." in text and "Хлеб — 2 шт." in text
    click_button(window, "Оформить заказ")
    dialog = widgets(window, tk.Toplevel)[0]
    common, milk, bread = widgets(dialog, ttk.Entry)
    common.delete(0, tk.END)
    common.insert(0, "0")
    bread.insert(0, "2")
    click_button(dialog, "Подтвердить заказ")
    window.update()

    path = tmp_path / "user_products.csv"
    shop = load_shop(path)
    assert [(line['name'], line['quantity'], line['due']) for line in shop['orders']] == [
        ("Молоко", 4, date.today()), ("Хлеб", 2, date.today() + timedelta(days=2)),
    ]
    assert shop['products'][0][1] == 6
    assert "4 шт. к" in purchases.item("0", "values")[3]
    assert int(purchases.item("0", "values")[-2]) == 2
    assert widgets(window, ttk.Notebook)[0].index("current") == 1
    assert shipments.item("0", "values")[-1] == "В пути"

    for quantity, expected_stock, status in [(3, 9, "Частично принят"), (1, 10, "Принят")]:
        monkeypatch.setattr(simpledialog, "askinteger", lambda *a, **kw: quantity)
        click_button(window, "Принять")
        window.update()
        assert load_products(path)[0][1] == expected_stock
        assert int(inventory.item("0", "values")[1]) == expected_stock
        assert shipments.item("0", "values")[-1] == status
    button = next(b for b in widgets(window, ttk.Button) if b.cget("text") == "Принять")
    assert button.instate(["disabled"])
