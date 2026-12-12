
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText
from typing import Optional, Union

from ai_assisted.order_dialogs import checkout_window
from core.budget import cart_total, fill_cart, pending_deliveries, purchase_plan
from core.inventory import ENOUGH, EXPIRED, NEED, RESERVE, assess_stock, days_of_cover
from core.logic import money_text, parse_money, parse_product_form, shopping_list_text
from core.orders import order_status, place_order, receive_goods, remaining_quantity
from core.storage import empty_shop, change_product, load_shop, save_action


def run_app(data_file: Path) -> None:

    background = "#F7F9FC"
    ink = "#162139"
    muted = "#46556B"
    line = "#DAE2ED"
    primary = "#254FC7"
    error = "#A12723"
    row_height = 27
    TableRow = tuple[Union[str, int], ...]
    UpdateTable = Callable[[Sequence[TableRow], int, Optional[int]], None]

    root = tk.Tk()
    root.title("Что пора заказать в магазин?")
    root.configure(background=background)

    def show_load_error(message: str) -> None:
        messagebox.showerror(
            "Не удалось загрузить сохранённые товары",
            f"{message}\n\nФайл: {data_file}\n\n"
            "Изменения отключены, пока файл не будет исправлен.\n"
            "Сделайте копию CSV, исправьте файл и перезапустите программу.",
            parent=root,
        )

    shop = empty_shop()
    can_save = True
    try:
        shop = load_shop(data_file)
    except (OSError, ValueError) as exc:
        can_save = False
        root.after(0, show_load_error, str(exc))

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(
        "Treeview", rowheight=row_height, borderwidth=0, background="#FFFFFF",
        fieldbackground="#FFFFFF", foreground=ink, font=("Segoe UI", 11),
        bordercolor=line, lightcolor=line, darkcolor=line,
    )
    style.configure(
        "Treeview.Heading", background="#E9EEF7", foreground=muted,
        borderwidth=0, padding=6, font=("Segoe UI", 10, "bold"),
    )
    style.map("Treeview", background=[], foreground=[("selected", primary)])
    style.map("Treeview.Heading", background=[("active", "#E9EEF7")])
    style.configure(
        "Primary.TButton", background=primary, foreground="#FFFFFF",
        padding=(17, 7), borderwidth=1, bordercolor=primary,
        lightcolor=primary, darkcolor=primary, font=("Segoe UI", 11, "bold"),
    )
    style.map(
        "Primary.TButton",
        background=[("pressed", "#16368F"), ("active", "#1F43AD")],
        bordercolor=[("focus", "#0C2058")],
    )

    def label(
        parent: tk.Frame, text: str, size: int = 11, *,
        color: str = ink, bold: bool = False,
    ) -> tk.Label:
        return tk.Label(
            parent, text=text, background=background, foreground=color,
            font=("Segoe UI", size, "bold" if bold else "normal"),
        )

    def make_table(
        parent: tk.Frame, headings: list[tuple[str, int]], status_column: int,
    ) -> tuple[ttk.Treeview, tk.Frame, UpdateTable]:
        rows: Sequence[TableRow] = []
        first = 0
        page_size = 1
        columns = list(range(len(headings)))
        navigation = tk.Frame(parent, background=background)
        table = ttk.Treeview(parent, columns=columns, show="headings", height=1)
        for index, (heading, width) in enumerate(headings):
            alignment = "w" if index == 0 else "center"
            table.heading(index, text=heading, anchor=alignment)
            table.column(index, width=width, minwidth=width, anchor=alignment)
        table.tag_configure(NEED, background="#F9D5D5", foreground="#742424")
        table.tag_configure(RESERVE, background="#FFF0AD", foreground="#634700")
        table.tag_configure(ENOUGH, background="#D5EEDC", foreground="#1F5133")
        table.tag_configure(EXPIRED, background="#E7EBF0", foreground="#3F4A58")
        table.pack(fill="x")
        if sum(width for _, width in headings) > root.winfo_screenwidth() - 50:
            scroll = ttk.Scrollbar(parent, orient="horizontal", command=table.xview)
            table.configure(xscrollcommand=scroll.set)
            scroll.pack(fill="x")

        def render_page() -> None:
            last = min(first + page_size, len(rows))
            table.delete(*table.get_children())
            for index in range(first, last):
                table.insert(
                    "", "end", iid=str(index), values=rows[index],
                    tags=(rows[index][status_column],),
                )
            table.configure(height=max(1, last - first))
            if len(rows) <= page_size:
                navigation.pack_forget()
                return
            counter.configure(text=f"{first + 1}–{last} из {len(rows)}")
            previous.configure(state="normal" if first else "disabled")
            following.configure(state="normal" if last < len(rows) else "disabled")
            navigation.pack(fill="x", before=table, pady=(0, 6))

        def turn_page(direction: int) -> None:
            nonlocal first
            first += direction * page_size
            render_page()
            fit_window()

        previous = ttk.Button(navigation, text="← Назад", command=lambda: turn_page(-1))
        following = ttk.Button(navigation, text="Дальше →", command=lambda: turn_page(1))
        counter = label(navigation, "", 10, color=muted)
        previous.pack(side="left")
        counter.pack(side="left", padx=12)
        following.pack(side="left")

        def update_rows(new_rows: Sequence[TableRow], limit: int, reveal: Optional[int]) -> None:
            nonlocal rows, first, page_size
            selection = table.selection()
            selected = int(selection[0]) if selection else None
            if reveal is not None:
                selected = reveal
            anchor = selected if selected is not None else first
            rows, page_size = new_rows, limit
            first = (min(anchor, max(0, len(rows) - 1)) // page_size) * page_size
            render_page()
            if selected is not None and table.exists(str(selected)):
                table.selection_set(str(selected))

        return table, navigation, update_rows

    tabs = ttk.Notebook(root)
    tabs.pack(fill="both", expand=True, padx=8, pady=8)
    body = tk.Frame(tabs, background=background, padx=12, pady=10)
    tracking = tk.Frame(tabs, background=background, padx=12, pady=10)
    tabs.add(body, text="Что купить")
    tabs.add(tracking, text="Мои заказы")

    form = tk.Frame(body, background=background)
    form.pack(fill="x", pady=(0, 6))
    label(form, "Бюджет на заказ, ₽", bold=True).pack(side="left")
    budget_text = tk.StringVar()
    ttk.Entry(form, textvariable=budget_text, width=12).pack(side="left", padx=8)
    checkout_button = ttk.Button(form, text="Оформить заказ", command=lambda: checkout())
    checkout_button.pack(side="right")
    cart_info = label(body, "", 10, color=muted)
    cart_info.pack(anchor="w", pady=(0, 4))

    result_header = tk.Frame(body, background=background)
    result_header.pack(fill="x", pady=(0, 8))
    label(result_header, "Товары к заказу", 15, bold=True).pack(side="left")
    quantity_button = ttk.Button(result_header, text="Изменить количество",
                                 command=lambda: edit_quantity(), state="disabled")
    quantity_button.pack(side="left", padx=8)
    status = label(result_header, "", 10, color=muted)
    status.pack(side="right")
    orders_frame = tk.Frame(body, background=background)
    orders, orders_navigation, update_orders = make_table(orders_frame, [
        ("Товар", 105), ("Запас", 154), ("Нехватка, шт.", 105), ("В пути", 146),
        ("Цена, ₽", 75), ("Ещё нужно", 94), ("В корзине", 92),
    ], status_column=1)
    orders.configure(selectmode="browse")
    details = label(orders_frame, "", 10, color=muted)
    details.configure(wraplength=790, justify="left")
    details.pack(anchor="w", pady=(3, 0))
    empty_message = label(body, "")

    separator = tk.Frame(body, height=1, background=line)
    separator.pack(fill="x", pady=16)
    history_header = tk.Frame(body, background=background)
    history_header.pack(fill="x", pady=(0, 8))
    history_title = "Остатки и продажи, шт." if can_save else "Остатки · просмотр"
    label(history_header, history_title, 15, bold=True).pack(side="left")
    inventory_frame = tk.Frame(body, background=background)
    inventory_frame.pack(fill="x")
    inventory, inventory_navigation, update_inventory = make_table(inventory_frame, [
        ("Товар", 96), ("Остаток", 68), ("Дней", 48), ("Продажи", 90), ("Хватит на", 102),
        ("План до", 140), ("Цена, ₽", 70), ("В пути", 137), ("Статус", 154), ("Действие", 80),
    ], status_column=8)
    inventory.configure(selectmode="browse")

    tracking_header = tk.Frame(tracking, background=background)
    tracking_header.pack(fill="x", pady=(0, 8))
    label(tracking_header, "Мои заказы", 15, bold=True).pack(side="left")
    receive_button = ttk.Button(tracking_header, text="Принять", command=lambda: receive(),
                                state="disabled")
    receive_button.pack(side="right")
    shipment_frame = tk.Frame(tracking, background=background)
    shipment_frame.pack(fill="x")
    shipments, _, update_shipments = make_table(shipment_frame, [
        ("Заказ", 62), ("Товар", 125), ("Заказано", 80), ("Принято", 78), ("Ещё ждём", 87),
        ("Цена, ₽", 75), ("Приедет", 165), ("Статус", 144),
    ], status_column=7)
    shipments.configure(selectmode="browse")
    tracking_note = label(tracking, "", 10, color=muted)
    tracking_note.pack(anchor="w", pady=6)

    def arrival_text(schedule, today, short=False):
        if not schedule:
            return "—"
        parts = []
        for due, quantity in sorted(schedule.items()):
            text = f"{quantity} шт. к {due:%d.%m}"
            if due < today:
                text += " (просрочено)"
            parts.append(text)
        if short and len(parts) > 1:
            return f"{sum(schedule.values())} шт. · с {min(schedule):%d.%m}"
        return ", ".join(parts)

    def refresh_inventory(limit: int, reveal: Optional[int], today: date) -> None:
        rows = []
        for product in shop['products']:
            name, stock, sales, delivery = product
            preview = ", ".join(str(units) for units in sales[-6:])
            if len(sales) > 6:
                preview = f"… {preview}"
            cover = days_of_cover(stock, sales)
            if cover is None:
                cover_text = "Нет продаж"
            else:
                full_days, remaining = cover
                cover_text = f"{full_days} дн. + {remaining} шт."
            state, _, _ = assess_stock(product, today)
            due_text = "Срок не задан"
            if delivery is not None:
                due_text = delivery.strftime("%d.%m.%Y")
                if delivery >= today:
                    due_text += f" · {(delivery - today).days} дн."
            price = money_text(shop['prices'][name]) if name in shop['prices'] else "Укажите"
            incoming = arrival_text(deliveries.get(name), today, short=True)
            rows.append((name, stock, len(sales), preview, cover_text, due_text, price,
                         incoming, state, "Удалить"))
        update_inventory(rows, limit, reveal)

    def fit_window() -> None:
        root.update_idletasks()
        root.minsize(min(root.winfo_reqwidth(), root.winfo_screenwidth() - 20),
                     min(root.winfo_reqheight(), root.winfo_screenheight() - 70))

    def page_sizes(order_count: int, inventory_count: int) -> tuple[int, int]:
        space = table_space
        if not order_count:
            space += orders_heading_height - empty_message.winfo_reqheight()

        if (order_count + inventory_count) * row_height <= space:
            return max(1, order_count), max(1, inventory_count)

        best_score = (-1, 0, 0)
        limits = (1, 1)
        maximum = min(order_count, space // row_height)
        minimum = min(order_count, 1)
        for order_rows in range(maximum, minimum - 1, -1):
            orders_paged = order_rows < order_count
            remaining = space - order_rows * row_height
            if orders_paged:
                remaining -= orders_pager_height
            inventory_rows = min(inventory_count, remaining // row_height)
            inventory_paged = inventory_rows < inventory_count
            if inventory_paged:
                inventory_rows = (remaining - inventory_pager_height) // row_height
            if inventory_rows < 1:
                continue

            score = (
                order_rows + inventory_rows,
                -(orders_paged + inventory_paged),
                min(order_rows, inventory_rows),
            )
            if score > best_score:
                best_score = score
                limits = (max(1, order_rows), inventory_rows)
        return limits

    shown_day = date.today()
    plan = []
    cart = {}
    manual = {}
    deliveries = {}
    shipment_indices = []
    budget = None

    def select_purchase(_event=None):
        selected = orders.selection()
        if not selected:
            details.configure(text="")
            quantity_button.configure(state="disabled")
            return
        item = plan[int(selected[0])]
        enabled = can_save and budget is not None and item['price'] > 0 and item['missing'] > 0
        quantity_button.configure(state="normal" if enabled else "disabled")
        notes = [item['name'], f"Остаток {item['stock']} шт.", f"Спрос до плановой даты {item['demand']} шт."]
        schedule = deliveries.get(item['name'], {})
        if schedule:
            notes.append(f"В пути: {arrival_text(schedule, shown_day)}")
        if item['shortage_day']:
            notes.append(f"Запаса не хватит с {item['shortage_day']:%d.%m.%Y}")
        elif schedule:
            notes.append("Потребность покрыта заказом")
        if not item['price']:
            notes.append("Укажите цену через «Изменить» в нижней таблице")
        details.configure(text=" · ".join(notes))

    def edit_quantity():
        selected = orders.selection()
        if not selected:
            return
        item = plan[int(selected[0])]
        if not can_save or budget is None or not item['price'] or not item['missing']:
            return
        quantity = simpledialog.askinteger("Количество в корзине",
            f"{item['name']} · сколько заказать (от 0 до {item['missing']})?",
            initialvalue=cart[item['name']], minvalue=0, maxvalue=item['missing'], parent=root)
        if quantity is not None:
            manual[item['name']] = quantity
            show_result()

    def select_shipment(_event=None):
        selected = shipments.selection()
        enabled = False
        if selected:
            line = shop['orders'][shipment_indices[int(selected[0])]]
            enabled = can_save and remaining_quantity(line) > 0
        receive_button.configure(state="normal" if enabled else "disabled")

    def refresh_shipments(reveal):
        shipment_indices[:] = sorted(range(len(shop['orders'])),
                                     key=lambda i: shop['orders'][i]['number'], reverse=True)
        rows = []
        for i in shipment_indices:
            line = shop['orders'][i]
            due = f"{line['due']:%d.%m.%Y}"
            if remaining_quantity(line) and line['due'] < shown_day:
                due += " · просрочено"
            rows.append((line['number'], line['name'], line['quantity'], line['received'], remaining_quantity(line),
                         money_text(line['price']), due, order_status(line)))
        limit = max(1, (root.winfo_screenheight() - 260) // row_height)
        update_shipments(rows, limit, reveal)
        if rows and not shipments.selection():
            shipments.selection_set(shipments.get_children()[0])
        tracking_note.configure(text="Выберите строку заказа, чтобы принять товар."
                                if rows else "Заказов пока нет. Оформите первый во вкладке «Что купить».")
        select_shipment()

    def show_result(reveal: Optional[int] = None, shipment_reveal=None) -> None:
        nonlocal shown_day, plan, cart, budget, deliveries
        if date.today() != shown_day:
            manual.clear()
        shown_day = date.today()
        deliveries = pending_deliveries(shop['orders'])
        plan = purchase_plan(shop, shown_day)
        budget = None
        problem = ""
        if budget_text.get().strip():
            try:
                budget = parse_money(budget_text.get())
            except ValueError as exc:
                problem = str(exc)
        cart = fill_cart(plan, 0 if problem else budget)
        cart.update(manual)
        total = cart_total(plan, cart)
        if budget is not None and total > budget:
            problem = f"Корзина дороже бюджета на {money_text(total - budget)} ₽. Уменьшите количество."
        if budget is None:
            info = "Введите бюджет, чтобы подобрать количество и оформить заказ."
        else:
            info = f"Итого {money_text(total)} ₽ из {money_text(budget)} ₽."
            omitted = [f"{item['name']} × {item['missing'] - cart[item['name']]}" for item in plan
                       if item['missing'] > cart[item['name']]]
            if omitted:
                info += " Вне корзины: " + ", ".join(omitted[:3])
                if len(omitted) > 3:
                    info += f" и ещё {len(omitted) - 3} поз."
        cart_info.configure(text=problem or info, wraplength=800, justify="left",
                            foreground=error if problem else muted)
        enabled = can_save and budget is not None and total > 0 and not problem
        checkout_button.configure(state="normal" if enabled else "disabled")
        export_button.configure(state="normal" if can_save and not problem else "disabled")
        rows = []
        for item in plan:
            incoming = arrival_text(deliveries.get(item['name']), shown_day, short=True)
            price = money_text(item['price']) if item['price'] else "Укажите"
            rows.append((item['name'], item['status'], item['need'], incoming, price,
                         item['missing'], cart[item['name']]))
        empty_message.pack_forget()
        pending = sum(1 for _, _, _, due in shop['products'] if due is None or due < shown_day)
        needed = sum(1 for item in plan if item['missing'])
        summary = f"На {shown_day:%d.%m.%Y} · К покупке {needed} из {len(shop['products'])}"
        if pending:
            summary += f" · Обновите срок: {pending}"
        if rows:
            orders_frame.pack(fill="x", before=separator)
        else:
            orders_frame.pack_forget()
            message = "Покупки не требуются."
            if not can_save:
                message = "Не удалось загрузить список товаров."
            elif not shop['products']:
                message = "Пока нет товаров. Нажмите «Добавить товар»."
            elif pending:
                message = "Список покупок пуст. Проверьте товары с пометкой «Обновите срок поставки»."
            empty_message.configure(text=message, wraplength=680, justify="left")
            empty_message.pack(anchor="w", before=separator)
        order_limit, inventory_limit = page_sizes(len(rows), len(shop['products']))
        update_orders(rows, order_limit, None)
        if rows and not orders.selection():
            orders.selection_set(orders.get_children()[0])
        select_purchase()
        refresh_inventory(inventory_limit, reveal, shown_day)
        refresh_shipments(shipment_reveal)
        status.configure(text=summary, foreground=muted)
        fit_window()

    def commit(action, *args):
        nonlocal shop
        try:
            shop = save_action(data_file, action, *args, expected=shop)
        except RuntimeError as exc:
            shop = load_shop(data_file)
            manual.clear()
            show_result()
            messagebox.showwarning("Магазин обновлён", str(exc), parent=root)
            raise
        manual.clear()

    def checkout():
        show_result()
        if checkout_button.instate(["disabled"]):
            return
        chosen = cart.copy()
        limit = budget

        def submit(dates):
            commit(place_order, chosen, dates, limit, date.today())
            budget_text.set("")
            show_result(shipment_reveal=0)
            tabs.select(tracking)

        checkout_window(root, plan, chosen, limit, submit)

    def receive():
        selected = shipments.selection()
        if not selected:
            return
        index = shipment_indices[int(selected[0])]
        line = shop['orders'][index]
        if not remaining_quantity(line):
            return
        quantity = simpledialog.askinteger("Принять товар", f"{line['name']} · сколько приехало?",
            initialvalue=remaining_quantity(line), minvalue=1, maxvalue=remaining_quantity(line), parent=root)
        if quantity is None:
            return
        try:
            commit(receive_goods, index, quantity)
        except RuntimeError:
            return
        except (ValueError, OSError) as exc:
            messagebox.showerror("Не удалось принять товар", str(exc), parent=root)
        else:
            show_result()

    def open_product_form(edit_index: Optional[int] = None) -> None:
        form_day = date.today()
        dialog = tk.Toplevel(root, background=background)
        dialog.title("Добавить товар" if edit_index is None else "Изменить товар")
        dialog.transient(root)
        dialog.resizable(False, False)

        fields = tk.Frame(dialog, background=background, padx=24, pady=20)
        fields.pack(fill="both", expand=True)
        entries = []
        for caption in ("Название товара", "Остаток, шт.", "Продажи по дням, шт.",
                        f"На сколько дней планируем запас от {form_day:%d.%m.%Y}",
                        "Закупочная цена за штуку, ₽"):
            label(fields, caption, bold=True).pack(anchor="w")
            entry = ttk.Entry(fields, width=39, font=("Segoe UI", 11))
            entry.pack(fill="x", pady=(4, 10), ipady=3)
            entries.append(entry)
        name_entry, stock_entry, sales_entry, days_entry, price_entry = entries
        original = None
        if edit_index is not None:
            original = shop['products'][edit_index]
            name, stock, sales, delivery = original
            name_entry.insert(0, name)
            stock_entry.insert(0, str(stock))
            sales_entry.insert(0, ", ".join(map(str, sales)))
            if delivery is not None and delivery >= form_day:
                days_entry.insert(0, str((delivery - form_day).days))
            if name in shop['prices']:
                price_entry.insert(0, money_text(shop['prices'][name]))
        hint = label(fields, "Любое число дней от старого к новому, через запятую. Например: 2, 3, 4.", 10, color=muted)
        hint.configure(wraplength=330, justify="left")
        hint.pack(anchor="w")
        feedback = label(fields, "", 10, color=error)
        feedback.configure(wraplength=330, justify="left")
        feedback.pack(anchor="w", pady=(4, 8))

        def submit(_event: Optional[tk.Event] = None) -> None:
            try:
                product = parse_product_form(
                    name_entry.get(), stock_entry.get(), sales_entry.get(), days_entry.get(), form_day,
                )
                price = parse_money(price_entry.get())
                commit(change_product, original, product, price)
            except RuntimeError:
                dialog.destroy()
                return
            except ValueError as exc:
                feedback.configure(text=str(exc))
                return
            except OSError as exc:
                feedback.configure(text=f"Не удалось сохранить товар. {exc}")
                return

            dialog.destroy()
            show_result(reveal=shop['products'].index(product))

        actions = tk.Frame(fields, background=background)
        actions.pack(fill="x")
        submit_text = "Добавить" if edit_index is None else "Сохранить"
        ttk.Button(actions, text=submit_text, command=submit, style="Primary.TButton").pack(side="right")
        ttk.Button(actions, text="Отмена", command=dialog.destroy).pack(side="right", padx=(0, 8))
        dialog.bind("<Return>", submit)
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        dialog.grab_set()
        name_entry.focus_set()

    def show_sales_history() -> None:
        selection = inventory.selection()
        if not selection:
            return
        name, _, sales, _ = shop['products'][int(selection[0])]
        dialog = tk.Toplevel(root, background=background)
        dialog.title("История продаж")
        dialog.transient(root)

        content = tk.Frame(dialog, background=background, padx=24, pady=20)
        content.pack(fill="both", expand=True)
        title = label(content, name, 15, bold=True)
        title.configure(wraplength=330, justify="left")
        title.pack(anchor="w")
        label(content, f"Дней: {len(sales)} · От старого дня к новому", color=muted).pack(anchor="w", pady=(2, 8))
        history = ScrolledText(content, width=35, height=min(len(sales), 12), font=("Segoe UI", 11), wrap="word")
        history.pack(fill="both", expand=True)
        history.insert("1.0", "\n".join(f"День {day} — {units} шт." for day, units in enumerate(sales, 1)))
        history.configure(state="disabled")
        ttk.Button(content, text="Закрыть", command=dialog.destroy).pack(anchor="e", pady=(10, 0))
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        dialog.grab_set()
        history.focus_set()

    def edit_selected_product() -> None:
        selection = inventory.selection()
        if selection:
            open_product_form(int(selection[0]))

    def update_selection_buttons(_event: tk.Event) -> None:
        state = "normal" if inventory.selection() else "disabled"
        history_button.configure(state=state)
        edit_button.configure(state=state if can_save else "disabled")

    def delete_clicked(event: tk.Event) -> Optional[str]:
        if inventory.identify_region(event.x, event.y) != "cell":
            return None
        last_column = f"#{len(inventory['columns'])}"
        if inventory.identify_column(event.x) != last_column:
            return None
        item = inventory.identify_row(event.y)
        if item and can_save:
            try:
                commit(change_product, shop['products'][int(item)], None)
            except RuntimeError:
                return "break"
            except (OSError, ValueError) as exc:
                messagebox.showerror("Не удалось удалить товар", str(exc), parent=root)
            else:
                show_result()
        return "break"

    def export_list() -> None:
        filename = filedialog.asksaveasfilename(
            parent=root, title="Сохранить список покупок", initialfile="Список покупок.txt",
            defaultextension=".txt", filetypes=[("Текстовый файл", "*.txt")],
        )
        if not filename:
            return
        path = Path(filename)
        if path.suffix.lower() != ".txt":
            messagebox.showerror("Список покупок", "Выберите файл с расширением .txt.", parent=root)
            return
        show_result()
        if export_button.instate(["disabled"]):
            return
        rows = []
        for item in plan:
            quantity = item['missing'] if budget is None else cart[item['name']]
            if quantity:
                rows.append((item['status'], item['name'], item['stock'], item['demand'], quantity))
        rows.sort(key=lambda row: row[4], reverse=True)
        try:
            path.write_text(shopping_list_text(rows, shown_day), encoding="utf-8-sig")
        except OSError as exc:
            messagebox.showerror("Не удалось сохранить список", str(exc), parent=root)
        else:
            messagebox.showinfo("Список покупок", f"Файл сохранён:\n{path}", parent=root)

    def check_day() -> None:
        if date.today() != shown_day:
            show_result()
        root.after(30_000, check_day)

    add_button = ttk.Button(history_header, text="Добавить товар", command=open_product_form)
    if not can_save:
        add_button.configure(state="disabled")
    add_button.pack(side="right")
    edit_button = ttk.Button(history_header, text="Изменить", command=edit_selected_product, state="disabled")
    edit_button.pack(side="right", padx=(0, 8))
    history_button = ttk.Button(history_header, text="Вся история", command=show_sales_history, state="disabled")
    history_button.pack(side="right", padx=(0, 8))
    inventory.bind("<<TreeviewSelect>>", update_selection_buttons)
    inventory.bind("<Button-1>", delete_clicked)
    orders.bind("<<TreeviewSelect>>", select_purchase)
    orders.bind("<Double-1>", lambda event: edit_quantity())
    shipments.bind("<<TreeviewSelect>>", select_shipment)
    export_button = ttk.Button(form, text="Сохранить список покупок…", command=export_list)
    export_button.pack(side="right", padx=8)
    if not can_save:
        export_button.configure(state="disabled")

    orders_frame.pack(fill="x", before=separator)
    root.update_idletasks()
    table_space = root.winfo_screenheight() - 70 - root.winfo_reqheight() + 2 * row_height
    orders_heading_height = orders.winfo_reqheight() - row_height
    orders_pager_height = orders_navigation.winfo_reqheight() + 6
    inventory_pager_height = inventory_navigation.winfo_reqheight() + 6
    def budget_changed(*args):
        manual.clear()
        show_result()

    budget_text.trace_add("write", budget_changed)
    show_result()
    root.after(30_000, check_day)
    root.mainloop()
