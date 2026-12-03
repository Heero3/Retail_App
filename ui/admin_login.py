"""Layar login admin Algomart."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from services import AuthError

from .theme import (
    BG,
    BORDER,
    CARD,
    DANGER,
    FONT,
    MUTED,
    SIDEBAR,
    SIDEBAR_TEXT,
    TEXT,
)


class AdminLoginScreen(tk.Frame):
    def __init__(self, master, app) -> None:
        super().__init__(master, bg=BG)
        self.app = app
        self._build()

    def _build(self) -> None:
        shell = tk.Frame(self, bg=BG)
        shell.place(relx=0.5, rely=0.5, anchor="center")

        card = tk.Frame(shell, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        card.pack()

        header = tk.Frame(card, bg=SIDEBAR, padx=32, pady=24)
        header.pack(fill="x")
        tk.Label(
            header, text="ALGOMART", font=(FONT, 20, "bold"),
            bg=SIDEBAR, fg="white",
        ).pack(anchor="w")
        tk.Label(
            header, text="Panel Admin - kelola data toko",
            font=(FONT, 9), bg=SIDEBAR, fg=SIDEBAR_TEXT,
        ).pack(anchor="w", pady=(4, 0))

        form = tk.Frame(card, bg=CARD, padx=32, pady=26)
        form.pack(fill="x")

        tk.Label(
            form, text="Email Admin", font=(FONT, 9, "bold"), bg=CARD, fg=MUTED
        ).pack(anchor="w")
        self.email_var = tk.StringVar()
        self.entry_email = ttk.Entry(form, textvariable=self.email_var, width=36)
        self.entry_email.pack(fill="x", pady=(5, 14), ipady=4)

        tk.Label(
            form, text="Kata Sandi", font=(FONT, 9, "bold"), bg=CARD, fg=MUTED
        ).pack(anchor="w")
        self.password_var = tk.StringVar()
        self.entry_password = ttk.Entry(
            form, textvariable=self.password_var, show="*", width=36
        )
        self.entry_password.pack(fill="x", pady=(5, 10), ipady=4)

        tk.Label(
            form, text="Passcode Admin", font=(FONT, 9, "bold"), bg=CARD, fg=MUTED
        ).pack(anchor="w")
        self.passcode_var = tk.StringVar()
        self.entry_passcode = ttk.Entry(
            form, textvariable=self.passcode_var, show="*", width=36
        )
        self.entry_passcode.pack(fill="x", pady=(5, 10), ipady=4)

        self.error_var = tk.StringVar()
        tk.Label(
            form, textvariable=self.error_var, font=(FONT, 9),
            bg=CARD, fg=DANGER, wraplength=340, justify="left",
        ).pack(anchor="w", pady=(0, 10))

        ttk.Button(
            form, text="Masuk sebagai Admin", style="Primary.TButton",
            command=self.masuk,
        ).pack(fill="x", ipady=4)
        ttk.Button(
            form, text="< Kembali ke Toko", style="Secondary.TButton",
            command=self.app.show_user,
        ).pack(fill="x", pady=(8, 0))

        hint = tk.Frame(card, bg="#F7F7F7", padx=32, pady=14)
        hint.pack(fill="x")
        tk.Label(
            hint,
            text="Akun contoh (kata sandi / passcode):\n"
                 "rina@algomart.id  /  admin123  /  483920\n"
                 "budi@algomart.id  /  admin123  /  715346",
            font=(FONT, 8), bg="#F7F7F7", fg=MUTED, justify="left",
        ).pack(anchor="w")

        self.entry_email.bind("<Return>", lambda _event: self.entry_password.focus_set())
        self.entry_password.bind("<Return>", lambda _event: self.entry_passcode.focus_set())
        self.entry_passcode.bind("<Return>", lambda _event: self.masuk())
        self.after(60, self._fokus_email)

    def _fokus_email(self) -> None:
        try:
            self.winfo_toplevel().focus_force()
            self.entry_email.focus_force()
        except tk.TclError:
            pass

    def masuk(self) -> None:
        self.error_var.set("")
        try:
            session = self.app.auth.login(
                self.email_var.get(),
                self.password_var.get(),
                self.passcode_var.get(),
            )
        except AuthError as exc:
            self.error_var.set(str(exc))
            self.password_var.set("")
            self.passcode_var.set("")
            return
        except Exception as exc:
            self.error_var.set(f"Gagal terhubung ke database: {exc}")
            return
        self.password_var.set("")
        self.passcode_var.set("")
        self.app.show_admin_panel(session)
