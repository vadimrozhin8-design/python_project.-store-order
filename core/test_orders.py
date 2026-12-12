from datetime import date

from core.orders import make_order_line, remaining_quantity, order_status, place_order, receive_goods
from core.storage import empty_shop

TODAY = date(2026, 12, 12)


def test_order_status():
    line = make_order_line(1, 'Рис', 4, 0, 1250, TODAY)
    assert order_status(line) == 'В пути'
    assert remaining_quantity(line) == 4


def test_order_and_receipt():
    shop = empty_shop()
    shop['products'] = [('Рис', 2, [3], date(2026, 12, 14))]
    shop['prices'] = {'Рис': 1250}
    try:
        place_order(shop, {'Рис': 4}, {'Рис': TODAY}, 1000, TODAY)
    except ValueError:
        pass
    else:
        assert False
    assert shop['orders'] == []
    place_order(shop, {'Рис': 4}, {'Рис': TODAY}, 5000, TODAY)
    line = shop['orders'][0]
    receive_goods(shop, 0, 3)
    assert shop['products'][0][1] == 5
    assert remaining_quantity(line) == 1
    assert order_status(line) == 'Частично принят'
    try:
        receive_goods(shop, 0, 2)
    except ValueError:
        pass
    else:
        assert False
    receive_goods(shop, 0, 1)
    assert shop['products'][0][1] == 6
    assert order_status(line) == 'Принят'
    try:
        receive_goods(shop, 0, 1)
    except ValueError:
        pass
    else:
        assert False
