"""Фиолетовая палитра, скругление, иконки столбцов и заголовок."""

import sys
import tkinter as tk
from tkinter import ttk


INK = "#2c2142"
PURPLE = "#6e3abb"
SIDE = "#f1eafa"
BORDER = "#dcd0ed"
PAPER = "#ffffff"


def rounded_pixels(fill, outline, backdrop):
    colors = [tuple(bytes.fromhex(color[1:])) for color in (fill, outline, backdrop)]
    pixels = []
    for y in range(17):
        row = []
        for x in range(17):
            coverage = [0, 0, 0]
            for dy in (.125, .375, .625, .875):
                for dx in (.125, .375, .625, .875):
                    px, py = x + dx, y + dy
                    corner_x = max(0, 7 - px, px - 10)
                    corner_y = max(0, 7 - py, py - 10)
                    distance = corner_x ** 2 + corner_y ** 2
                    coverage[0 if distance <= 36 else 1 if distance <= 49 else 2] += 1
            rgb = tuple(round(sum(weight * color[i] for weight, color in zip(coverage, colors)) / 16)
                        for i in range(3))
            row.append("#%02x%02x%02x" % rgb)
        pixels.append("{" + " ".join(row) + "}")
    return " ".join(pixels)


def configure_styles(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure("Paper.TFrame", background=PAPER)
    style.configure("Side.TFrame", background=SIDE)
    style.configure("Title.TLabel", background=PAPER, foreground=INK,
                    font=("Segoe UI", 18, "bold"))
    style.configure("SideTitle.TLabel", background=SIDE, foreground=INK,
                    font=("Segoe UI", 13, "bold"))
    style.configure("Side.TLabel", background=SIDE, foreground=INK)
    style.configure("File.TLabel", background="#e5d7f7", foreground=INK,
                    font=("Segoe UI", 11, "bold"), padding=(12, 10))
    style.configure("Paper.TLabel", background=PAPER, foreground=INK,
                    font=("Segoe UI", 10))
    style.configure("Outline.TButton", background=PAPER, foreground=INK,
                    bordercolor=BORDER, lightcolor=PAPER, darkcolor=PAPER,
                    padding=(11, 8), font=("Segoe UI", 10, "bold"))
    style.map("Outline.TButton", background=[("active", SIDE)])
    style.configure("Examples.TMenubutton", background=PAPER, foreground=INK,
                    bordercolor=BORDER, lightcolor=PAPER, darkcolor=PAPER,
                    padding=(10, 8), font=("Segoe UI", 10, "bold"))
    style.map("Examples.TMenubutton", background=[("active", SIDE)])
    style.configure("Purple.TButton", background=PURPLE, foreground="white",
                    bordercolor=PURPLE, lightcolor=PURPLE, darkcolor=PURPLE,
                    padding=(12, 9), font=("Segoe UI", 10, "bold"))
    style.map("Purple.TButton", background=[("pressed", "#542b91"), ("active", "#804bd1")])
    style.configure("SQL.Treeview", background=PAPER, fieldbackground=PAPER,
                    foreground=INK, rowheight=33, bordercolor=BORDER,
                    font=("Segoe UI", 11))
    style.configure("SQL.Treeview.Heading", background=SIDE, foreground=INK,
                    font=("Segoe UI", 11, "bold"), padding=(9, 7))
    style.configure("Tab.TButton", background="#f9f6fd", foreground=INK,
                    bordercolor=BORDER, padding=(14, 8), font=("Segoe UI", 10))
    style.configure("ActiveTab.TButton", background="#e9dbfa", foreground=PURPLE,
                    bordercolor=BORDER, padding=(14, 8), font=("Segoe UI", 10, "bold"))
    for kind in ("Tab.TButton", "ActiveTab.TButton"):
        style.map(kind, background=[("active", SIDE)])
    style.configure("SQL.TPanedwindow", background="#e9def7")
    style.configure("Sash", sashthickness=8)
    images = []
    for widget, normal, hover, outline, backdrop in (
        ("Outline.TButton", PAPER, SIDE, BORDER, PAPER),
        ("Sidebar.Outline.TButton", PAPER, "#e5d7f7", BORDER, SIDE),
        ("Purple.TButton", PURPLE, "#804bd1", PURPLE, PAPER),
        ("Tab.TButton", "#f9f6fd", SIDE, BORDER, PAPER),
        ("ActiveTab.TButton", "#e9dbfa", "#e2d0f6", BORDER, PAPER),
        ("Examples.TMenubutton", PAPER, SIDE, BORDER, PAPER),
        ("Column.TButton", "#fbf8ff", "#e9dbfa", "#fbf8ff", SIDE),
    ):
        round_style(root, style, images, widget, normal, hover, outline, backdrop)
    style.configure("Column.TButton", anchor="w", padding=(10, 6),
                    font=("Consolas", 11), foreground=INK)
    column_icon = tk.PhotoImage(master=root, width=15, height=15)
    for i in (2, 7, 12):
        column_icon.put(PURPLE, to=(2, i, 13, i + 1))
        column_icon.put(PURPLE, to=(i, 2, i + 1, 13))
    return images, column_icon


def round_style(root, style, images, widget, normal, hover, outline, backdrop):
    def rounded(fill):
        image = tk.PhotoImage(master=root, width=17, height=17)
        image.put(rounded_pixels(fill, outline, backdrop))
        images.append(image)
        return image

    name = widget.rsplit(".", 1)[0] + ".rounded"
    normal_image, hover_image = rounded(normal), rounded(hover)
    style.element_create(name, "image", normal_image, ("pressed", hover_image),
                         ("active", hover_image), ("focus", hover_image),
                         border=8, padding=0, sticky="nsew")
    if widget.endswith("TMenubutton"):
        _, options = style.layout("TMenubutton")[0]
        style.layout(widget, [(name, options)])
    else:
        # Clam can put Button.label beside its background element. Preserve the label
        # as an explicit front layer instead of copying only the first layout element.
        style.layout(widget, [
            (name, {"sticky": "nsew"}),
            ("Button.padding", {"sticky": "nsew", "children": [
                ("Button.label", {"sticky": "nsew"}),
            ]}),
        ])



def hide_caption_icon(window):
    if sys.platform != "win32":
        return None

    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32")
    user32.GetAncestor.argtypes = (wintypes.HWND, wintypes.UINT)
    user32.GetAncestor.restype = wintypes.HWND
    user32.CreateIcon.argtypes = (
        wintypes.HINSTANCE, ctypes.c_int, ctypes.c_int, wintypes.BYTE, wintypes.BYTE,
        ctypes.POINTER(wintypes.BYTE), ctypes.POINTER(wintypes.BYTE),
    )
    user32.CreateIcon.restype = wintypes.HICON
    user32.SendMessageW.argtypes = (
        wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
    )
    user32.SendMessageW.restype = ctypes.c_ssize_t
    user32.DestroyIcon.argtypes = (wintypes.HICON,)
    user32.DestroyIcon.restype = wintypes.BOOL

    window.update_idletasks()
    hwnd = user32.GetAncestor(window.winfo_id(), 2)  # GA_ROOT
    if not hwnd:
        return None
    # A monochrome AND mask of ones and XOR mask of zeros preserves the background.
    bitmap = wintypes.BYTE * 32
    icon = user32.CreateIcon(None, 16, 16, 1, 1, bitmap(*([255] * 32)), bitmap())
    if not icon:
        return None
    user32.SendMessageW(hwnd, 0x0080, 0, icon)  # WM_SETICON, ICON_SMALL
    return lambda: user32.DestroyIcon(icon)
