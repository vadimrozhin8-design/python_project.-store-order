from datetime import date, timedelta

from core.inventory import NEED, RESERVE, assess_stock, days_of_cover, forecast_demand


def pending_deliveries(orders):
    deliveries = {}
    for line in orders:
        remaining = line['quantity'] - line['received']
        if remaining > 0:
            schedule = deliveries.setdefault(line['name'], {})
            schedule[line['due']] = schedule.get(line['due'], 0) + remaining
    return deliveries


def uncovered(stock, sales, days, schedule, today):
    stops = []
    for due, quantity in sorted(schedule.items()):
        gap = (due - today).days
        if 0 <= gap < days:
            stops.append((gap, quantity))
    stops.append((days, 0))

    available = stock
    missing = 0
    first_shortage = None
    for gap, quantity in stops:
        deficit = forecast_demand(sales, gap) - available
        if deficit > 0 and first_shortage is None:
            full_days, _ = days_of_cover(available, sales)
            first_shortage = today + timedelta(days=full_days)
        missing = max(missing, deficit)
        available += quantity
    return missing, first_shortage


def purchase_plan(shop, today):
    deliveries = pending_deliveries(shop['orders'])
    plan = []
    for product in shop['products']:
        name, stock, sales, delivery = product
        status, demand, need = assess_stock(product, today)
        if not need:
            continue
        days = (delivery - today).days
        if status == RESERVE:
            days += 1
        missing, shortage_day = uncovered(stock, sales, days, deliveries.get(name, {}), today)
        plan.append({
            'name': name, 'status': status, 'stock': stock, 'demand': demand,
            'need': need, 'missing': missing, 'price': shop['prices'].get(name, 0),
            'shortage_day': shortage_day,
        })

    plan.sort(key=lambda item: (item['status'] != NEED, item['shortage_day'] or date.max,
                                item['name'].casefold()))
    return plan


def fill_cart(plan, budget):
    cart = {}
    remaining = budget
    for item in plan:
        quantity = 0
        if item['price'] > 0:
            quantity = item['missing']
            if remaining is not None:
                quantity = min(quantity, remaining // item['price'])
                remaining -= quantity * item['price']
        cart[item['name']] = quantity
    return cart


def cart_total(plan, cart):
    return sum(item['price'] * cart.get(item['name'], 0) for item in plan)
