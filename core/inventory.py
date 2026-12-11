from datetime import date
from typing import Optional

# Название, остаток, продажи по дням, дата поставки.
# У товаров из старого CSV дата ещё не задана.
Product = tuple[str, int, list[int], Optional[date]]

NEED = "Нужно купить"
RESERVE = "Желательно купить"
ENOUGH = "Хватит с запасом"
EXPIRED = "Обновите срок поставки"
OrderRow = tuple[str, str, int, int, int]  # раздел, название, остаток, прогноз, докупить


def forecast_demand(sales: list[int], delivery_days: int) -> int:
    scaled_sales = sum(sales) * delivery_days
    history_days = len(sales)
    demand = scaled_sales // history_days
    if scaled_sales % history_days > 0:
        demand += 1
    return demand


def days_of_cover(stock: int, sales: list[int]) -> Optional[tuple[int, int]]:
    total_sales = sum(sales)
    if total_sales == 0:
        return None
    full_days = stock * len(sales) // total_sales
    remaining = stock - forecast_demand(sales, full_days)
    return full_days, remaining


def assess_stock(product: Product, today: date) -> tuple[str, int, int]:
    """Вернуть статус, спрос до поставки и количество для списка покупок."""
    _, stock, sales, delivery = product
    if delivery is None or delivery < today:
        return EXPIRED, 0, 0

    days = (delivery - today).days
    demand = forecast_demand(sales, days)
    if stock < demand:
        return NEED, demand, demand - stock

    # Округляем спрос за весь период сразу, включая дополнительный день.
    with_reserve = forecast_demand(sales, days + 1)
    if stock < with_reserve:
        return RESERVE, demand, with_reserve - stock
    return ENOUGH, demand, 0


def calculate_order(products: list[Product], today: date) -> list[OrderRow]:
    required = []
    recommended = []
    for product in products:
        name, stock, _, _ = product
        status, demand, quantity = assess_stock(product, today)
        if status == NEED:
            required.append((status, name, stock, demand, quantity))
        elif status == RESERVE:
            recommended.append((status, name, stock, demand, quantity))
    required.sort(key=lambda row: row[4], reverse=True)
    recommended.sort(key=lambda row: row[4], reverse=True)
    return required + recommended
