from datetime import date, timedelta
from typing import Optional

from core.inventory import NEED, RESERVE, OrderRow, Product


def parse_money(text):
    parts = text.strip().replace(",", ".").split(".")
    if len(parts) > 2 or not all(part.isascii() and part.isdigit() for part in parts):
        raise ValueError("Введите сумму в рублях, например 70 или 70,50.")
    kopecks = 0
    if len(parts) == 2:
        if len(parts[1]) > 2:
            raise ValueError("У суммы может быть не больше двух знаков после запятой.")
        kopecks = int(parts[1].ljust(2, "0"))
    return int(parts[0]) * 100 + kopecks


def money_text(kopecks):
    rubles, rest = divmod(kopecks, 100)
    if rest == 0:
        return str(rubles)
    return f"{rubles},{rest:02d}"


def parse_delivery_date(text: str, today: date) -> date:
    try:
        days = int(text)
    except ValueError:
        raise ValueError("Введите число дней до поставки, например 3.") from None

    if days < 0:
        raise ValueError("Срок поставки должен быть от нуля дней.")
    try:
        return today + timedelta(days=days)
    except OverflowError:
        raise ValueError("Слишком большой срок поставки.") from None


def parse_product(
    name: str, stock_text: str, sales_parts: list[str], delivery: Optional[date]
) -> Product:
    name = name.strip()
    if not name:
        raise ValueError("Введите название товара.")

    if not sales_parts:
        raise ValueError("Введите продажи хотя бы за один день.")

    try:
        stock = int(stock_text)
        sales = [int(part) for part in sales_parts]
    except ValueError:
        raise ValueError("Остаток и продажи должны быть целыми числами.") from None

    if stock < 0 or min(sales) < 0:
        raise ValueError("Остаток и продажи должны быть не меньше нуля.")

    return name, stock, sales, delivery


def parse_product_form(
    name: str, stock_text: str, sales_text: str, days_text: str, today: date
) -> Product:
    sales_text = sales_text.strip()
    sales_parts = sales_text.split(",") if sales_text else []
    delivery = parse_delivery_date(days_text, today)
    return parse_product(name, stock_text, sales_parts, delivery)


def product_name_key(name: str) -> str:
    return " ".join(name.split()).casefold()


def check_unique_name(products: list[Product], name: str, skip_index: Optional[int] = None) -> None:
    key = product_name_key(name)
    for index, (other_name, _, _, _) in enumerate(products):
        if index != skip_index and product_name_key(other_name) == key:
            raise ValueError(f"Товар «{other_name}» уже есть в списке.")


def shopping_list_text(rows: list[OrderRow], today: date) -> str:
    lines = [f"Список покупок на {today:%d.%m.%Y}"]
    for section in (NEED, RESERVE):
        lines.extend(["", section])
        items = [f"{name} — {quantity} шт." for status, name, _, _, quantity in rows
                 if status == section]
        lines.extend(items or ["Нет товаров."])
    return "\n".join(lines) + "\n"
