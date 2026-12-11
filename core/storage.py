import csv
from datetime import date

from core.logic import check_unique_name, parse_product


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


def read_rows(rows):
    products = []

    for row in rows:
        product = read_product(row)
        check_unique_name(products, product[0])
        products.append(product)

    return products


def load_products(path):
    try:
        file = open(path, encoding="utf-8-sig", newline="")
    except FileNotFoundError:
        return []

    with file:
        rows = csv.reader(file, delimiter=";", strict=True)
        try:
            return read_rows(rows)
        except UnicodeDecodeError:
            raise ValueError(f"{path.name}. Ожидается кодировка UTF-8.")
        except csv.Error:
            raise ValueError(f"{path.name}, строка {rows.line_num}. Неверный формат CSV.")
        except ValueError as error:
            raise ValueError(f"{path.name}, строка {rows.line_num}. {error}")


def change_product(products, original, updated):
    if original is None:
        if updated is None:
            raise ValueError("Выберите товар.")
        check_unique_name(products, updated[0])
        products.append(updated)
    elif original not in products:
        raise ValueError("Товар уже изменён или удалён в другом окне. Откройте проект заново.")
    elif updated is None:
        products.remove(original)
    else:
        index = products.index(original)
        check_unique_name(products, updated[0], index)
        products[index] = updated


def write_products(file, products):
    writer = csv.writer(file, delimiter=";")
    for name, stock, sales, delivery in products:
        # csv.writer запишет дату как ГГГГ-ММ-ДД, а None оставит пустой ячейкой.
        writer.writerow([name, stock, delivery] + sales)


def save_changes(path, original, updated):
    """При добавлении original равен None, при удалении updated равен None."""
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
            products = load_products(path)
            change_product(products, original, updated)
            write_products(file, products)
        draft.replace(path)
    except BaseException:
        # Даже при прерывании записи убираем свой черновик и передаём ошибку дальше.
        draft.unlink(missing_ok=True)
        raise

    return products
