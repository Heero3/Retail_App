"""Layar persiapan database sebelum aplikasi Algomart dibuka."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox

from database import ensure_database_ready

from .theme import FONT, SIDEBAR


def prepare_database() -> bool:
    window = tk.Tk()
    window.withdraw()

    splash = tk.Toplevel(window)
    splash.overrideredirect(True)
    splash.configure(bg=SIDEBAR)
    splash.update_idletasks()
    x = (splash.winfo_screenwidth() - 440) // 2
    y = (splash.winfo_screenheight() - 168) // 2
    splash.geometry(f"440x168+{x}+{y}")

    tk.Label(
        splash, text="ALGOMART", font=(FONT, 18, "bold"), bg=SIDEBAR, fg="white"
    ).pack(pady=(30, 2))
    status = tk.StringVar(value="Menyiapkan database...")
    tk.Label(
        splash, textvariable=status, font=(FONT, 9), bg=SIDEBAR, fg="#B0B0B0"
    ).pack()
    splash.update()

    def progress(message: str) -> None:
        status.set(message)
        splash.update_idletasks()

    berhasil = True
    try:
        ensure_database_ready(progress)
    except Exception as exc:  # tampilkan pesan yang bisa dibaca pengguna
        berhasil = False
        splash.destroy()
        messagebox.showerror(
            "Gagal menyiapkan database",
            f"{exc}\n\n"
            "Periksa apakah PostgreSQL terpasang, lalu jalankan "
            "setup_database.bat dan coba lagi.",
            parent=window,
        )
    finally:
        if berhasil:
            splash.destroy()
        window.destroy()
    return berhasil
