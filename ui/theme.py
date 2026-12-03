"""Tema warna, font, dan helper tampilan Algomart.

Palet monokrom (hitam-putih-abu) dengan tampilan flat tanpa warna aksen.
"""

from __future__ import annotations

import tkinter as tk
from datetime import datetime
from decimal import Decimal
from tkinter import ttk

FONT = "Segoe UI"

BG = "#F4F4F4"
CARD = "#FFFFFF"
BORDER = "#D6D6D6"
TEXT = "#141414"
MUTED = "#6A6A6A"
PRIMARY = "#1C1C1C"
PRIMARY_DARK = "#000000"
PRIMARY_SOFT = "#E8E8E8"
SIDEBAR = "#141414"
SIDEBAR_ACTIVE = "#2E2E2E"
SIDEBAR_TEXT = "#C9C9C9"
DANGER = "#3C3C3C"
DANGER_SOFT = "#ECECEC"
WARN = "#5A5A5A"
WARN_SOFT = "#F0F0F0"
SUCCESS = "#1C1C1C"


def rupiah(value) -> str:
    if value is None:
        value = 0
    try:
        number = int(Decimal(str(value)))
    except Exception:
        number = 0
    return "Rp " + f"{number:,}".replace(",", ".")


def tanggal(value) -> str:
    if isinstance(value, datetime):
        return value.strftime("%d-%m-%Y %H:%M")
    return str(value or "-")


def setup_styles(root: tk.Misc) -> None:
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    root.option_add("*Font", (FONT, 10))

    style.configure(
        "Treeview",
        background=CARD,
        fieldbackground=CARD,
        foreground=TEXT,
        rowheight=30,
        borderwidth=0,
        bordercolor=BORDER,
    )
    style.configure(
        "Treeview.Heading",
        background="#EDEDED",
        foreground=TEXT,
        font=(FONT, 10, "bold"),
        padding=(8, 8),
        relief="flat",
        borderwidth=0,
    )
    style.map(
        "Treeview",
        background=[("selected", PRIMARY_SOFT)],
        foreground=[("selected", TEXT)],
    )
    style.map("Treeview.Heading", background=[("active", "#E2E2E2")])

    style.configure("TButton", font=(FONT, 10, "bold"), padding=(12, 7))
    style.configure("Primary.TButton", background=PRIMARY, foreground="white", borderwidth=0)
    style.map(
        "Primary.TButton",
        background=[("active", PRIMARY_DARK), ("disabled", "#B5B5B5")],
        foreground=[("disabled", "#F4F4F4")],
    )
    style.configure("Secondary.TButton", background="#ECECEC", foreground=TEXT, borderwidth=0)
    style.map("Secondary.TButton", background=[("active", "#DFDFDF")])
    style.configure("Danger.TButton", background=DANGER, foreground="white", borderwidth=0)
    style.map("Danger.TButton", background=[("active", "#2A2A2A")])
    style.configure(
        "Sidebar.TButton",
        background=SIDEBAR,
        foreground=SIDEBAR_TEXT,
        anchor="w",
        padding=(18, 12),
        font=(FONT, 10, "bold"),
        borderwidth=0,
    )
    style.map(
        "Sidebar.TButton",
        background=[("active", SIDEBAR_ACTIVE), ("pressed", SIDEBAR_ACTIVE)],
        foreground=[("active", "white"), ("pressed", "white")],
    )
    style.configure(
        "SidebarActive.TButton",
        background=SIDEBAR_ACTIVE,
        foreground="white",
        anchor="w",
        padding=(18, 12),
        font=(FONT, 10, "bold"),
        borderwidth=0,
    )
    style.map("SidebarActive.TButton", background=[("active", SIDEBAR_ACTIVE)])
    style.configure("TEntry", padding=6, fieldbackground="white")
    style.configure("TCombobox", padding=4)
    style.configure("TLabel", background=BG, foreground=TEXT)
