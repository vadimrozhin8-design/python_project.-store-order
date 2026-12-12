from core.budget import cart_total, purchase_plan


def make_order_line(number, name, quantity, received, price, due):
    return {
        'number': number, 'name': name, 'quantity': quantity,
        'received': received, 'price': price, 'due': due,
    }


def remaining_quantity(line):
    return line['quantity'] - line['received']


def order_status(line):
    if remaining_quantity(line) == 0:
        return "Принят"
    if line['received'] > 0:
        return "Частично принят"
    return "В пути"


def place_order(shop, cart, dates, budget, today):
    plan = purchase_plan(shop, today)
    needs = {item['name']: item['missing'] for item in plan}
    number = max((line['number'] for line in shop['orders']), default=0) + 1
    new_lines = []
    for name, quantity in cart.items():
        if type(quantity) is not int or quantity < 0:
            raise ValueError("Количество должно быть целым числом от нуля.")
        if quantity == 0:
            continue
        if quantity > needs.get(name, 0):
            raise ValueError(f"Проверьте количество для товара «{name}».")
        price = shop['prices'].get(name, 0)
        if price <= 0:
            raise ValueError(f"Укажите цену товара «{name}».")
        due = dates.get(name)
        if due is None or due < today:
            raise ValueError(f"Проверьте дату поставки товара «{name}».")
        new_lines.append(make_order_line(number, name, quantity, 0, price, due))

    if not new_lines:
        raise ValueError("Корзина пуста.")
    if budget is None or cart_total(plan, cart) > budget:
        raise ValueError("Сумма заказа превышает бюджет или бюджет не указан.")
    shop['orders'].extend(new_lines)


def receive_goods(shop, index, quantity):
    if not 0 <= index < len(shop['orders']):
        raise ValueError("Выберите позицию заказа.")
    line = shop['orders'][index]
    if remaining_quantity(line) == 0:
        raise ValueError("Эта позиция уже полностью принята.")
    if type(quantity) is not int or not 1 <= quantity <= remaining_quantity(line):
        raise ValueError(f"Можно принять от 1 до {remaining_quantity(line)} шт.")
    for i, product in enumerate(shop['products']):
        name, stock, sales, delivery = product
        if name == line['name']:
            shop['products'][i] = (name, stock + quantity, sales, delivery)
            line['received'] += quantity
            return
    raise ValueError(f"В магазине нет товара «{line['name']}».")
