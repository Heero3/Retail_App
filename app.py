"""Algomart - aplikasi stok & kasir mini market (Python + PostgreSQL).

Jalankan lewat jalankan_algomart.bat, atau: python app.py
"""

from __future__ import annotations

import os
import tkinter as tk

from database import Database
from services import AuthService
from ui.admin_login import AdminLoginScreen
from ui.admin_panel import AdminPanelScreen
from ui.startup import prepare_database
from ui.theme import BG, setup_styles
from ui.user_shop import UserShopScreen


class AlgomartApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Algomart - Sistem Stok & Kasir Mini Market")
        self.geometry("1280x780")
        self.minsize(1120, 700)
        self.configure(bg=BG)
        setup_styles(self)

        self.db = Database()
        self.auth = AuthService(self.db)

        self.container = tk.Frame(self, bg=BG)
        self.container.pack(fill="both", expand=True)
        self.show_user()

    def _show(self, screen_class, **kwargs):
        if self.grab_current() is not None:
            try:
                self.grab_release()
            except tk.TclError:
                pass
        for child in self.container.winfo_children():
            child.destroy()
        screen = screen_class(self.container, self, **kwargs)
        screen.pack(fill="both", expand=True)
        self.lift()
        self.focus_force()
        return screen

    def show_user(self):
        return self._show(UserShopScreen)

    def show_admin_login(self):
        return self._show(AdminLoginScreen)

    def show_admin_panel(self, session: dict):
        return self._show(AdminPanelScreen, session=session)


def main() -> None:
    if not prepare_database():
        return
    app = AlgomartApp()
    if os.environ.get("ALGOMART_SMOKE") == "1":
        app.after(1200, app.destroy)
    app.mainloop()


if __name__ == "__main__":
    main()
