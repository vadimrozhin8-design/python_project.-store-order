import csv
from datetime import date

from core.logic import check_unique_name, money_text, parse_money, parse_product
from core.orders import make_order_line, remaining_quantity


def empty_shop():
    return {'products': [], 'prices': {}, 'orders': []}


def read_product(row):
    if len(row) < 4:
        raise ValueError(
            "Нужны название, остаток, поле даты поставки и продажи хотя бы за один день."
        )

    name, stock = row[:2]

    delivery = None
    if row[2]:
        try:
            delivery = date.fromisoformat(row[2])
        except ValueError:
            raise ValueError("Дата поставки должна быть в формате ГГГГ-ММ-ДД.")

    return parse_product(name, stock, row[3:], delivery)


def read_shop(rows):
    shop = empty_shop()
    for row in rows:
        if row[:2] == ["", "Цена"]:
            if len(row) != 4:
                raise ValueError("В строке цены нужны название и сумма.")
            name, text = row[2:]
            price = parse_money(text)
            if not name or price <= 0 or name in shop['prices']:
                raise ValueError(f"Проверьте цену товара «{name}».")
            shop['prices'][name] = price
        elif row[:2] == ["", "Заказ"]:
            if len(row) != 8:
                raise ValueError("В строке заказа неверное число полей.")
            number, name, ordered, received, price, due = row[2:]
            line = make_order_line(int(number), name, int(ordered), int(received),
                             parse_money(price), date.fromisoformat(due))
            if (not name or line['number'] < 1 or line['quantity'] < 1 or line['price'] <= 0
                    or not 0 <= line['received'] <= line['quantity']):
                raise ValueError("Проверьте номер, цену и количество в заказе.")
            shop['orders'].append(line)
        else:
            product = read_product(row)
            check_unique_name(shop['products'], product[0])
            shop['products'].append(product)

    names = {product[0] for product in shop['products']}
    for name in shop['prices']:
        if name not in names:
            raise ValueError(f"Для цены «{name}» нет товара.")
    for line in shop['orders']:
        if remaining_quantity(line) and line['name'] not in names:
            raise ValueError(f"Для открытого заказа №{line['number']} нет товара «{line['name']}».")
    return shop


def load_shop(path):
    try:
        file = open(path, encoding="utf-8-sig", newline="")
    except FileNotFoundError:
        return empty_shop()

    with file:
        rows = csv.reader(file, delimiter=";", strict=True)
        try:
            return read_shop(rows)
        except UnicodeDecodeError:
            raise ValueError(f"{path.name}. Ожидается кодировка UTF-8.")
        except csv.Error:
            raise ValueError(f"{path.name}, строка {rows.line_num}. Неверный формат CSV.")
        except ValueError as error:
            raise ValueError(f"{path.name}, строка {rows.line_num}. {error}")


def load_products(path):
    return load_shop(path)['products']


def change_product(shop, original, updated, price=None):
    products = shop['products']
    if price is not None and price <= 0:
        raise ValueError("Цена за штуку должна быть больше нуля.")
    if original is None:
        if updated is None:
            raise ValueError("Выберите товар.")
        check_unique_name(products, updated[0])
        products.append(updated)
    elif original not in products:
        raise ValueError("Товар уже изменён или удалён в другом окне. Откройте проект заново.")
    elif updated is None:
        if any(line['name'] == original[0] and remaining_quantity(line) for line in shop['orders']):
            raise ValueError("У товара есть поставка в пути. Сначала примите заказ.")
        products.remove(original)
        shop['prices'].pop(original[0], None)
    else:
        index = products.index(original)
        check_unique_name(products, updated[0], index)
        products[index] = updated
        if original[0] != updated[0]:
            old_price = shop['prices'].pop(original[0], None)
            if old_price is not None:
                shop['prices'][updated[0]] = old_price
            for line in shop['orders']:
                if line['name'] == original[0] and remaining_quantity(line):
                    line['name'] = updated[0]
    if updated is not None and price is not None:
        shop['prices'][updated[0]] = price


def write_shop(file, shop):
    writer = csv.writer(file, delimiter=";")
    for name, stock, sales, delivery in shop['products']:
        writer.writerow([name, stock, delivery] + sales)
    for name, price in shop['prices'].items():
        writer.writerow(["", "Цена", name, money_text(price)])
    for line in shop['orders']:
        writer.writerow(["", "Заказ", line['number'], line['name'], line['quantity'], line['received'],
                         money_text(line['price']), line['due']])


def save_action(path, action, *args, expected=None):
    draft = path.with_name(path.name + ".tmp")

    try:
        file = open(draft, "x", encoding="utf-8-sig", newline="")
    except FileExistsError:
        raise OSError(
            f"Уже есть {draft.name}. Если другое окно сохраняет товары, повторите попытку. "
            "Если сохранение прервалось, закройте все окна программы и удалите этот временный файл."
        )

    try:
        with file:
            shop = load_shop(path)
            if expected is not None and shop != expected:
                raise RuntimeError("Данные изменились в другом окне. Проверьте обновлённый список.")
            action(shop, *args)
            write_shop(file, shop)
        draft.replace(path)
    except BaseException:
        draft.unlink(missing_ok=True)
        raise

    return shop


def save_changes(path, original, updated):
    return save_action(path, change_product, original, updated)['products']
