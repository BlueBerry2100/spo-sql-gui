"""Окно SQL-лаборатории и связь редактора, CSV и результатов."""

import csv
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from csv_data import load_csv
from sql_engine import query
from sql_parser import KEYWORDS, TOKEN, QuerySyntaxError, quote_identifier
from sql_theme import BORDER, INK, PAPER, PURPLE, SIDE, configure_styles


EXAMPLE = "SELECT name, score\nFROM students\nWHERE score >= 60\nORDER BY score DESC;"


class App:
    def __init__(self, root):
        root.title("Лаборатория SQL")
        root.geometry("1060x680")
        root.minsize(730, 470)
        root.configure(bg=PAPER)
        self.style_images, self.column_icon = configure_styles(root)
        self.table = None
        self.job = None

        sidebar = ttk.Frame(root, style="Side.TFrame", padding=(20, 22))
        sidebar.pack(side="left", fill="y")
        self.build_sidebar(sidebar)
        main = ttk.Frame(root, style="Paper.TFrame", padding=(20, 18))
        main.pack(fill="both", expand=True)
        panes = ttk.Panedwindow(main, orient="vertical", style="SQL.TPanedwindow")
        panes.pack(fill="both", expand=True)
        request = ttk.Frame(panes, style="Paper.TFrame", padding=(0, 0, 0, 8))
        results = ttk.Frame(panes, style="Paper.TFrame", padding=(0, 5, 0, 0))
        panes.add(request, weight=1)
        panes.add(results, weight=3)
        self.split_binding = panes.bind("<Configure>", self.initialize_split)
        self.build_editor(request)
        self.build_results(results)
        root.bind("<Control-Return>", self.execute)
        if self.load(Path(__file__).with_name("students.csv")):
            self.replace_query(EXAMPLE)
            self.execute()

    def initialize_split(self, event):
        if event.height >= 260:
            panes = event.widget
            panes.unbind("<Configure>", self.split_binding)
            panes.after_idle(lambda: panes.sashpos(0, round(panes.winfo_height() / 3)))

    def build_sidebar(self, parent):
        ttk.Label(parent, text="Таблица", style="SideTitle.TLabel").pack(anchor="w")
        ttk.Button(parent, text="Открыть CSV", command=self.open,
                   style="Sidebar.Outline.TButton").pack(fill="x", pady=(12, 12))
        self.file_info = ttk.Label(parent, style="File.TLabel", wraplength=175, justify="left",
                                   text="CSV не открыт")
        self.file_info.pack(fill="x", pady=(0, 16))
        ttk.Separator(parent).pack(fill="x", pady=(0, 12))
        ttk.Label(parent, text="Столбцы", style="SideTitle.TLabel").pack(anchor="w")
        box = ttk.Frame(parent, style="Side.TFrame")
        box.pack(fill="x", pady=8)
        self.fields = tk.Canvas(box, width=176, height=1, bg=SIDE, highlightthickness=0)
        self.column_cards = ttk.Frame(self.fields, style="Side.TFrame")
        window = self.fields.create_window(0, 0, anchor="nw", window=self.column_cards)
        self.column_scroll = ttk.Scrollbar(box, command=self.fields.yview)
        self.fields.configure(yscrollcommand=self.column_scroll.set)
        self.fields.pack(side="left", fill="both", expand=True)
        self.fields.bind("<Configure>", lambda event: self.fields.itemconfigure(window, width=event.width))
        self.column_cards.bind("<Configure>", self.resize_columns)
        ttk.Label(parent, text="Двойной щелчок вставляет\nстолбец в запрос.",
                  style="Side.TLabel").pack(anchor="w")

    def build_editor(self, parent):
        toolbar = ttk.Frame(parent, style="Paper.TFrame")
        toolbar.pack(fill="x", pady=(0, 8))
        ttk.Label(toolbar, text="Запрос SQL", style="Title.TLabel").pack(side="left")
        ttk.Button(toolbar, text="Выполнить запрос  ·  Ctrl+Enter", command=self.execute,
                   style="Purple.TButton").pack(side="right")
        button = ttk.Menubutton(toolbar, text="Примеры", style="Examples.TMenubutton")
        button.pack(side="right", padx=8)
        menu = tk.Menu(button, tearoff=False)
        button.configure(menu=menu)
        for label in ("Вся таблица", "Сортировка", "Фильтр", "Фильтр с AND и OR"):
            menu.add_command(label=label, command=lambda selected=label: self.example(selected))
        frame = ttk.Frame(parent, style="Paper.TFrame")
        frame.pack(fill="both", expand=True)
        self.gutter = tk.Canvas(frame, width=44, height=1, bg=SIDE, highlightthickness=0)
        self.gutter.pack(side="left", fill="y")
        self.editor = tk.Text(frame, height=5, wrap="none", undo=True, font=("Consolas", 14),
                              bg="#faf7fe", fg=INK, insertbackground=INK,
                              padx=9, pady=7, relief="flat", highlightthickness=0)
        scroll = ttk.Scrollbar(frame, command=self.editor.yview)
        scroll.pack(side="right", fill="y")
        self.editor.pack(fill="both", expand=True)

        def scroll_changed(first, last):
            scroll.set(first, last)
            self.editor.after_idle(self.draw_numbers)

        self.editor.configure(yscrollcommand=scroll_changed)
        for tag, color in {"keyword": PURPLE, "number": "#9a3768",
                           "string": "#704c19", "quoted": "#4e5286", "op": "#645774"}.items():
            self.editor.tag_configure(tag, foreground=color)
        self.editor.tag_configure("error", background="#ffd9e2", underline=True)
        self.editor.bind("<<Modified>>", self.editor_changed)
        self.editor.bind("<Control-Return>", self.execute)
        self.editor.bind("<Configure>", lambda event: self.draw_numbers())

    def build_results(self, parent):
        footer = ttk.Frame(parent, style="Paper.TFrame")
        footer.pack(side="bottom", fill="x", pady=(12, 0))
        ttk.Separator(footer).pack(fill="x", pady=(0, 10))
        actions = ttk.Frame(footer, style="Paper.TFrame")
        actions.pack(fill="x")
        self.details_button = ttk.Button(actions, text="⌄  Как выполнен запрос",
                                         command=self.toggle_details, style="Outline.TButton")
        self.details_button.pack(side="left")
        self.summary = ttk.Label(actions, style="Paper.TLabel", wraplength=400)
        self.summary.pack(side="left", padx=(14, 0))
        self.details = ttk.Label(footer, style="Paper.TLabel", justify="left", padding=(2, 4))
        self.details_visible = False
        self.stages = []

        self.status = ttk.Label(parent, style="Paper.TLabel", justify="left", wraplength=580)
        bar = ttk.Frame(parent, style="Paper.TFrame")
        bar.pack(fill="x", pady=(15, 8))
        self.count = ttk.Label(bar, style="Paper.TLabel")
        self.count.pack(side="right")
        self.tab_buttons = {}
        for key, title in (("original", "Исходные данные"), ("result", "Результат")):
            button = ttk.Button(bar, text=title, command=lambda tab=key: self.select_tab(tab))
            button.pack(side="left", padx=(0, 5))
            self.tab_buttons[key] = button
        tables = ttk.Frame(parent, style="Paper.TFrame")
        tables.pack(fill="both", expand=True)
        tables.columnconfigure(0, weight=1)
        tables.rowconfigure(0, weight=1)
        self.original, self.original_tab = self.make_table(tables)
        self.result, self.result_tab = self.make_table(tables)
        self.select_tab("original")

    def select_tab(self, key):
        frame = self.original_tab if key == "original" else self.result_tab
        frame.tkraise()
        for name, button in self.tab_buttons.items():
            button.configure(style="ActiveTab.TButton" if name == key else "Tab.TButton")

    def make_table(self, parent):
        frame = ttk.Frame(parent, style="Paper.TFrame")
        frame.grid(row=0, column=0, sticky="nsew")
        table = ttk.Treeview(frame, show="headings", style="SQL.Treeview")
        sy = ttk.Scrollbar(frame, command=table.yview)
        sx = ttk.Scrollbar(frame, orient="horizontal", command=table.xview)
        table.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        sy.pack(side="right", fill="y")
        sx.pack(side="bottom", fill="x")
        table.pack(fill="both", expand=True)
        table.tag_configure("alternate", background="#faf6ff")
        return table, frame

    def load(self, path):
        try:
            headers, rows = load_csv(path)
        except (OSError, ValueError, csv.Error) as error:
            self.show_message(f"Ошибка CSV: {error}")
            return False
        file = Path(path)
        self.table, self.headers, self.rows = file.stem, headers, rows
        self.file_info.configure(text=f"{file.name}\nСтрок: {len(rows)}")
        self.show_columns(headers)
        self.show(self.original, headers, (tuple(row[col] for col in headers) for row in rows))
        self.replace_query(f"SELECT *\nFROM {quote_identifier(self.table)};")
        self.clear_result()
        self.select_tab("original")
        self.status.pack_forget()
        return True

    def open(self):
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv"), ("Все файлы", "*.*")])
        if path:
            self.load(path)

    def replace_query(self, text):
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", text)
        self.editor.mark_set("insert", "end-1c")
        self.editor.focus_set()

    def resize_columns(self, event):
        self.fields.configure(scrollregion=(0, 0, event.width, event.height),
                              height=min(220, event.height))
        if event.height > 220:
            self.column_scroll.pack(side="right", fill="y", before=self.fields)
        else:
            self.column_scroll.pack_forget()

    def show_columns(self, columns):
        for widget in self.column_cards.winfo_children():
            widget.destroy()
        for column in columns:
            card = ttk.Button(self.column_cards, text=f"  {column}", image=self.column_icon,
                              compound="left", style="Column.TButton")
            card.pack(fill="x", pady=(0, 5))
            for sequence in ("<Double-Button-1>", "<Return>", "<space>"):
                card.bind(sequence, lambda event, name=column: self.insert_column(name))
        self.fields.yview_moveto(0)

    def insert_column(self, column):
        self.editor.insert("insert", quote_identifier(column))
        self.editor.focus_set()
        return "break"

    def example(self, label):
        if self.table is None:
            self.show_message("Сначала откройте CSV.")
            return
        table = quote_identifier(self.table)
        column = quote_identifier(self.headers[0])
        sort_column = quote_identifier("score") if "score" in self.headers else column
        text = f"SELECT *\nFROM {table}"
        if label == "Сортировка":
            text += f"\nORDER BY {sort_column} DESC"
        elif label == "Фильтр":
            text += f"\nWHERE {sort_column} >= 60" if "score" in self.headers else f"\nWHERE {column} <> ''"
        elif label == "Фильтр с AND и OR":
            if "score" in self.headers:
                text += '\nWHERE ("score" >= 60 AND "score" < 90) OR "score" = 100'
            else:
                text += f"\nWHERE ({column} >= 'A' AND {column} < 'N') OR {column} = ''"
        self.replace_query(text + ";")

    def editor_changed(self, event):
        if not self.editor.edit_modified():
            return
        self.editor.edit_modified(False)
        self.editor.tag_remove("error", "1.0", "end")
        if self.job is not None:
            self.editor.after_cancel(self.job)
        self.job = self.editor.after_idle(self.highlight)

    def highlight(self):
        self.job = None
        source = self.editor.get("1.0", "end-1c")
        colored = {"keyword", "number", "string", "quoted", "op"}
        for tag in colored:
            self.editor.tag_remove(tag, "1.0", "end")
        for match in TOKEN.finditer(source):
            tag = match.lastgroup
            if tag == "name" and match[0].upper() in KEYWORDS:
                tag = "keyword"
            if tag in colored:
                self.editor.tag_add(tag, f"1.0+{match.start()}c", f"1.0+{match.end()}c")
        self.draw_numbers()

    def draw_numbers(self):
        self.gutter.delete("all")
        index = self.editor.index("@0,0 linestart")
        while (info := self.editor.dlineinfo(index)) is not None:
            line = index.split(".")[0]
            self.gutter.create_text(27, info[1] + info[3] / 2, text=line, anchor="e",
                                    fill="#766489", font=("Consolas", 11))
            following = self.editor.index(f"{index} + 1 line")
            if following == index or self.editor.compare(following, ">=", "end"):
                break
            index = following

    def show(self, table, columns, values):
        table.delete(*table.get_children())
        ids = [f"c{index}" for index in range(len(columns))]
        table.configure(columns=ids)
        for key, title in zip(ids, columns):
            table.heading(key, text=title, anchor="w")
            table.column(key, minwidth=90, width=140)
        for index, row in enumerate(values):
            table.insert("", "end", values=row, tags=("alternate",) if index % 2 else ())

    def clear_result(self):
        self.show(self.result, (), ())
        self.count.configure(text="")
        self.stages = []
        self.update_details()

    def toggle_details(self):
        self.details_visible = not self.details_visible
        self.update_details()

    def update_details(self):
        names = {"WHERE": "Фильтрация", "ORDER": "Сортировка", "SELECT": "Выбор столбцов"}
        stages = (names[line.split()[0]] for line in self.stages if line.split()[0] in names)
        self.summary.configure(text=" → ".join(stages))
        if self.details_visible:
            self.details.configure(text="\n".join(self.stages) or "Сначала выполните запрос.",
                                   wraplength=580)
            self.details.pack(anchor="w", fill="x")
            self.details_button.configure(text="⌃  Скрыть этапы запроса")
        else:
            self.details.pack_forget()
            self.details_button.configure(text="⌄  Как выполнен запрос")

    def show_message(self, text):
        self.status.configure(text=text, foreground="#a22556")
        self.status.pack(before=self.count.master, anchor="w", pady=(6, 0))

    def execute(self, event=None):
        if self.table is None:
            self.show_message("Сначала откройте CSV.")
            return "break"
        self.editor.tag_remove("error", "1.0", "end")
        stages = []
        source = self.editor.get("1.0", "end-1c")
        try:
            columns, values = query(source, self.table, self.headers, self.rows, stages=stages)
        except (ValueError, RecursionError) as error:
            self.clear_result()
            self.show_message(f"Ошибка запроса: {error}")
            if isinstance(error, QuerySyntaxError):
                index = f"1.0+{error.position - 1}c"
                start = index if error.position <= len(source) else f"{index}-1c"
                self.editor.tag_add("error", start, f"{index}+1c")
                self.editor.mark_set("insert", index)
                self.editor.see(index)
            return "break"
        self.show(self.result, columns, values)
        self.select_tab("result")
        self.status.pack_forget()
        self.count.configure(text=f"Найдено {len(values)} из {len(self.rows)} строк")
        self.stages = stages
        self.update_details()
        return "break"
