"""Kerangka panel admin: sidebar navigasi dan area konten."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from .admin_tabs import (
    AdminTab,
    DashboardTab,
    KeluhanTab,
    KonsumenTab,
    ProdukTab,
    SupplierTab,
    TransaksiTab,
)
from .components import konfirmasi
from .theme import (
    BG,
    FONT,
    MUTED,
    SIDEBAR,
    SIDEBAR_ACTIVE,
    SIDEBAR_TEXT,
    TEXT,
)

NAV = [
    ("dashboard", "Dashboard", DashboardTab),
    ("produk", "Produk", ProdukTab),
    ("supplier", "Supplier", SupplierTab),
    ("konsumen", "Konsumen", KonsumenTab),
    ("transaksi", "Transaksi", TransaksiTab),
    ("keluhan", "Keluhan", KeluhanTab),
    ("akun", "Akun Admin", AdminTab),
]


class AdminPanelScreen(tk.Frame):
    def __init__(self, master, app, session: dict) -> None:
        super().__init__(master, bg=BG)
        self.app = app
        self.session = session
        self._nav_buttons: dict[str, ttk.Button] = {}
        self._build()
        self.show_tab("dashboard")

    def _build(self) -> None:
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        sidebar = tk.Frame(self, bg=SIDEBAR, width=238)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)

        brand = tk.Frame(sidebar, bg=SIDEBAR, padx=20, pady=20)
        brand.pack(fill="x")
        tk.Label(
            brand, text="ALGOMART", font=(FONT, 17, "bold"),
            bg=SIDEBAR, fg="white",
        ).pack(anchor="w")
        tk.Label(
            brand, text="PANEL ADMIN", font=(FONT, 8, "bold"),
            bg=SIDEBAR, fg="#9E9E9E",
        ).pack(anchor="w", pady=(2, 0))

        akun = tk.Frame(sidebar, bg=SIDEBAR_ACTIVE, padx=14, pady=10)
        akun.pack(fill="x", padx=14, pady=(6, 16))
        tk.Label(
            akun, text=self.session["nama_admin"], font=(FONT, 9, "bold"),
            bg=SIDEBAR_ACTIVE, fg="white",
        ).pack(anchor="w")
        tk.Label(
            akun, text=self.session["email_admin"], font=(FONT, 8),
            bg=SIDEBAR_ACTIVE, fg=SIDEBAR_TEXT, wraplength=180,
        ).pack(anchor="w")

        nav = tk.Frame(sidebar, bg=SIDEBAR)
        nav.pack(fill="x", padx=10)
        for key, label, _tab in NAV:
            button = ttk.Button(
                nav, text=label, style="Sidebar.TButton",
                command=lambda k=key: self.show_tab(k),
            )
            button.pack(fill="x", pady=1)
            self._nav_buttons[key] = button

        bawah = tk.Frame(sidebar, bg=SIDEBAR, padx=14, pady=16)
        bawah.pack(side="bottom", fill="x")
        ttk.Button(
            bawah, text="Keluar", style="Sidebar.TButton",
            command=self.keluar,
        ).pack(fill="x")

        self.content = tk.Frame(self, bg=BG, padx=22, pady=18)
        self.content.grid(row=0, column=1, sticky="nsew")

    def show_tab(self, key: str) -> None:
        for nav_key, button in self._nav_buttons.items():
            button.configure(
                style="SidebarActive.TButton" if nav_key == key else "Sidebar.TButton"
            )
        for child in self.content.winfo_children():
            child.destroy()
        for nav_key, _label, tab_class in NAV:
            if nav_key == key:
                tab = tab_class(self.content, self.app, self.session)
                tab.pack(fill="both", expand=True)
                return

    def keluar(self) -> None:
        if konfirmasi(self, "Keluar dari panel admin dan kembali ke mode pengguna?"):
            self.app.show_user()
