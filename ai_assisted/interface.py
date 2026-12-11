"""Окно, таблицы и обработчики действий на Tkinter."""

from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText
from typing import Optional, Union

from core.inventory import (
    ENOUGH, EXPIRED, NEED, RESERVE, Product, assess_stock, calculate_order, days_of_cover,
)
from core.logic import parse_product_form, shopping_list_text
from core.storage import load_products, save_changes


def run_app(data_file: Path) -> None:
    """Открыть окно, загрузить сохранённые товары и запустить интерфейс."""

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

    products: list[Product] = []
    can_save = True
    try:
        products = load_products(data_file)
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
    # Цвет статуса остаётся виден у выбранной строки.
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

    body = tk.Frame(root, background=background, padx=28, pady=21)
    body.pack(fill="both", expand=True)
    label(body, "Что пора заказать в магазин?", 24, bold=True).pack(anchor="w")

    form = tk.Frame(body, background=background)
    form.pack(fill="x", pady=(14, 17))

    result_header = tk.Frame(body, background=background)
    result_header.pack(fill="x", pady=(0, 8))
    label(result_header, "Товары к заказу", 15, bold=True).pack(side="left")
    status = label(result_header, "", 10, color=muted)
    status.pack(side="right")
    orders_frame = tk.Frame(body, background=background)
    orders, orders_navigation, update_orders = make_table(orders_frame, [
        ("Товар", 150), ("Раздел", 148), ("Остаток, шт.", 110),
        ("Спрос до поставки", 145), ("Докупить, шт.", 120),
    ], status_column=1)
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
        ("Товар", 110), ("Остаток", 65), ("Дней", 48), ("Продажи по дням", 138),
        ("Дни и остаток", 110), ("Поставка", 137), ("Статус", 175), ("Действие", 81),
    ], status_column=6)
    inventory.configure(selectmode="browse")

    def refresh_inventory(limit: int, reveal: Optional[int], today: date) -> None:
        rows = []
        for product in products:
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
                days = (delivery - today).days
                if days >= 0:
                    due_text += f" · {days} дн."
            rows.append((name, stock, len(sales), preview, cover_text, due_text, state, "Удалить"))
        update_inventory(rows, limit, reveal)

    def fit_window() -> None:
        root.update_idletasks()
        root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())

    def page_sizes(order_count: int, inventory_count: int) -> tuple[int, int]:
        space = table_space
        if not order_count:
            space += orders_heading_height - empty_message.winfo_reqheight()

        # Сначала пробуем показать обе таблицы целиком.
        if (order_count + inventory_count) * row_height <= space:
            return max(1, order_count), max(1, inventory_count)

        best_score = (-1, 0, 0)
        limits = (1, 1)
        maximum = min(order_count, space // row_height)
        minimum = min(order_count, 1)
        for order_rows in range(maximum, minimum - 1, -1):
            # Кнопки занимают место только у таблиц, которым нужны страницы.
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

    def show_result(reveal: Optional[int] = None) -> None:
        nonlocal shown_day
        shown_day = date.today()
        plan = calculate_order(products, shown_day)
        rows = [(name, section, stock, demand, quantity)
                for section, name, stock, demand, quantity in plan]
        empty_message.pack_forget()
        pending = sum(1 for _, _, _, due in products if due is None or due < shown_day)
        summary = f"На {shown_day:%d.%m.%Y} · К покупке {len(rows)} из {len(products)}"
        if pending:
            summary += f" · Обновите срок: {pending}"
        if rows:
            orders_frame.pack(fill="x", before=separator)
        else:
            orders_frame.pack_forget()
            message = "Покупки не требуются."
            if not can_save:
                message = "Не удалось загрузить список товаров."
            elif not products:
                message = "Пока нет товаров. Нажмите «Добавить товар»."
            elif pending:
                message = "Список покупок пуст. Проверьте товары с пометкой «Обновите срок поставки»."
            empty_message.configure(text=message, wraplength=680, justify="left")
            empty_message.pack(anchor="w", before=separator)
        order_limit, inventory_limit = page_sizes(len(rows), len(products))
        update_orders(rows, order_limit, None)
        refresh_inventory(inventory_limit, reveal, shown_day)
        status.configure(text=summary, foreground=muted)
        fit_window()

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
                        f"Дней до поставки от {form_day:%d.%m.%Y} (0 — сегодня)"):
            label(fields, caption, bold=True).pack(anchor="w")
            entry = ttk.Entry(fields, width=39, font=("Segoe UI", 11))
            entry.pack(fill="x", pady=(4, 10), ipady=3)
            entries.append(entry)
        name_entry, stock_entry, sales_entry, days_entry = entries
        original = None
        if edit_index is not None:
            original = products[edit_index]
            name, stock, sales, delivery = original
            name_entry.insert(0, name)
            stock_entry.insert(0, str(stock))
            sales_entry.insert(0, ", ".join(map(str, sales)))
            if delivery is not None and delivery >= form_day:
                days_entry.insert(0, str((delivery - form_day).days))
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
                saved_products = save_changes(data_file, original, product)
            except ValueError as exc:
                feedback.configure(text=str(exc))
                return
            except OSError as exc:
                feedback.configure(text=f"Не удалось сохранить товар. {exc}")
                return

            products[:] = saved_products
            dialog.destroy()
            show_result(reveal=products.index(product))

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
        name, _, sales, _ = products[int(selection[0])]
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
                products[:] = save_changes(data_file, products[int(item)], None)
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
        rows = calculate_order(products, shown_day)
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
    export_button = ttk.Button(form, text="Сохранить список покупок…", command=export_list)
    export_button.pack(side="left")
    if not can_save:
        export_button.configure(state="disabled")

    # Измеряем разметку с одной строкой в каждой таблице.
    orders_frame.pack(fill="x", before=separator)
    root.update_idletasks()
    table_space = root.winfo_screenheight() - 70 - root.winfo_reqheight() + 2 * row_height
    orders_heading_height = orders.winfo_reqheight() - row_height
    orders_pager_height = orders_navigation.winfo_reqheight() + 6
    inventory_pager_height = inventory_navigation.winfo_reqheight() + 6
    show_result()
    root.after(30_000, check_day)
    root.mainloop()
