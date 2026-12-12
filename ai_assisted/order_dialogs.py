import tkinter as tk
from datetime import date
from tkinter import ttk

from core.budget import cart_total
from core.logic import money_text, parse_delivery_date


def checkout_window(root, plan, cart, budget, submit):
    day = date.today()
    dialog = tk.Toplevel(root)
    dialog.title("Оформить заказ")
    dialog.transient(root)
    box = ttk.Frame(dialog, padding=16)
    box.pack(fill="both", expand=True)
    ttk.Label(box, text="Общий срок поставки, дней (0 — сегодня)").pack(anchor="w")
    common = tk.StringVar(value="1")
    common_entry = ttk.Entry(box, textvariable=common, width=8)
    common_entry.pack(anchor="w", pady=(3, 10))
    ttk.Label(box, text="Оставьте срок товара пустым, чтобы взять общий.").pack(anchor="w")

    area = ttk.Frame(box)
    area.pack(fill="both", expand=True, pady=8)
    canvas = tk.Canvas(area, highlightthickness=0)
    scroll = ttk.Scrollbar(area, orient="vertical", command=canvas.yview)
    canvas.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    grid = ttk.Frame(canvas, padding=4)
    canvas.create_window(0, 0, window=grid, anchor="nw")
    for column, heading in enumerate(("Товар", "Шт.", "Сумма, ₽", "Свой срок, дн.", "Приедет", "Нехватка с")):
        ttk.Label(grid, text=heading).grid(row=0, column=column, padx=6, sticky="w")

    terms = {}
    previews = {}
    needed_by = {}

    def update_dates(*args):
        for name, term in terms.items():
            try:
                due = parse_delivery_date(term.get().strip() or common.get(), day)
            except ValueError:
                previews[name].configure(text="Проверьте срок")
            else:
                text = f"{due:%d.%m.%Y}"
                color = "#162139"
                if due > needed_by[name]:
                    text += " · поздно"
                    color = "#A12723"
                previews[name].configure(text=text, foreground=color)

    for item in plan:
        quantity = cart.get(item['name'], 0)
        if not quantity:
            continue
        row = len(terms) + 1
        amount = money_text(quantity * item['price'])
        for col, value in enumerate((item['name'], quantity, amount)):
            ttk.Label(grid, text=value, wraplength=180).grid(row=row, column=col, padx=6, sticky="w")
        term = tk.StringVar()
        terms[item['name']] = term
        needed_by[item['name']] = item['shortage_day']
        ttk.Entry(grid, textvariable=term, width=8).grid(row=row, column=3, padx=6, pady=2)
        previews[item['name']] = ttk.Label(grid, width=16)
        previews[item['name']].grid(row=row, column=4, padx=6, sticky="w")
        ttk.Label(grid, text=f"{item['shortage_day']:%d.%m.%Y}").grid(row=row, column=5, padx=6)
        term.trace_add("write", update_dates)
    common.trace_add("write", update_dates)
    update_dates()
    grid.update_idletasks()
    canvas.configure(width=grid.winfo_reqwidth(), height=min(grid.winfo_reqheight(), 240),
                     scrollregion=canvas.bbox("all"))

    total = money_text(cart_total(plan, cart))
    ttk.Label(box, text=f"Итого {total} ₽ из {money_text(budget)} ₽").pack(anchor="w", pady=6)
    error = ttk.Label(box, foreground="#A12723", wraplength=460)
    error.pack(anchor="w")

    def confirm():
        try:
            if date.today() != day:
                raise ValueError("Начался новый день. Закройте окно и проверьте корзину.")
            dates = {}
            for name, term in terms.items():
                dates[name] = parse_delivery_date(term.get().strip() or common.get(), day)
            submit(dates)
        except RuntimeError:
            dialog.destroy()
        except (ValueError, OSError) as exc:
            error.configure(text=str(exc))
        else:
            dialog.destroy()

    buttons = ttk.Frame(box)
    buttons.pack(fill="x", pady=(8, 0))
    ttk.Button(buttons, text="Подтвердить заказ", command=confirm).pack(side="right")
    ttk.Button(buttons, text="Отмена", command=dialog.destroy).pack(side="right", padx=8)
    dialog.bind("<Escape>", lambda event: dialog.destroy())
    dialog.grab_set()
    common_entry.focus_set()
