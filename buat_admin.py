"""Aplikasi terpisah untuk membuat akun admin beserta passcode masing-masing."""

from __future__ import annotations

import os
import tkinter as tk
from tkinter import ttk

import psycopg

from auth import is_valid_email, validate_new_password, validate_passcode
from database import Database
from repositories import AdminRepository
from ui.components import Card, DataTable, error, info, konfirmasi
from ui.startup import prepare_database
from ui.theme import (
    BG,
    CARD,
    DANGER,
    FONT,
    MUTED,
    SIDEBAR,
    SIDEBAR_ACTIVE,
    SIDEBAR_TEXT,
    SUCCESS,
    TEXT,
    setup_styles,
)


class BuatAdminApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Algomart - Buat Akun Admin")
        self.geometry("1000x700")
        self.minsize(940, 660)
        self.configure(bg=BG)
        setup_styles(self)

        self.db = Database()
        self.admin_repo = AdminRepository(self.db)
        self._build()
        self._muat_admin()
        self.entry_nama.focus_set()

    # ------------------------------------------------------------------
    # Tata letak
    # ------------------------------------------------------------------
    def _build(self) -> None:
        header = tk.Frame(self, bg=SIDEBAR, height=84)
        header.pack(fill="x")
        header.pack_propagate(False)
        head_inner = tk.Frame(header, bg=SIDEBAR, padx=24)
        head_inner.pack(fill="both", expand=True)

        judul = tk.Frame(head_inner, bg=SIDEBAR)
        judul.pack(side="left")
        tk.Label(
            judul, text="ALGOMART", font=(FONT, 18, "bold"),
            bg=SIDEBAR, fg="white",
        ).pack(anchor="w")
        tk.Label(
            judul, text="Pembuat Akun Admin & Passcode", font=(FONT, 9),
            bg=SIDEBAR, fg=SIDEBAR_TEXT,
        ).pack(anchor="w", pady=(2, 0))
        tk.Label(
            head_inner, text="APLIKASI TERPISAH", font=(FONT, 8, "bold"),
            bg=SIDEBAR_ACTIVE, fg="white", padx=10, pady=4,
        ).pack(side="right")

        body = tk.Frame(self, bg=BG, padx=22, pady=18)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, minsize=430)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        form_card = Card(body, width=430)
        form_card.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        form_card.grid_propagate(False)

        form_head = tk.Frame(form_card, bg=CARD, padx=24, pady=18)
        form_head.pack(fill="x")
        tk.Label(
            form_head, text="Akun Admin Baru", font=(FONT, 12, "bold"),
            bg=CARD, fg=TEXT,
        ).pack(anchor="w")
        tk.Label(
            form_head, text="Daftarkan akun untuk masuk ke panel admin.",
            font=(FONT, 8), bg=CARD, fg=MUTED,
        ).pack(anchor="w", pady=(2, 0))

        form = tk.Frame(form_card, bg=CARD, padx=24)
        form.pack(fill="both", expand=True)

        self.nama_var = tk.StringVar()
        self.email_var = tk.StringVar()
        self.sandi_var = tk.StringVar()
        self.konfirmasi_var = tk.StringVar()
        self.passcode_var = tk.StringVar()
        self.passcode_konfirmasi_var = tk.StringVar()

        self.entry_nama = self._field(form, "Nama Admin", self.nama_var)
        self.entry_email = self._field(form, "Email Admin", self.email_var)

        rahasia = tk.Frame(form, bg=CARD)
        rahasia.pack(fill="x", pady=(6, 0))
        rahasia.columnconfigure(0, weight=1, uniform="rahasia")
        rahasia.columnconfigure(1, weight=1, uniform="rahasia")
        self.entry_sandi = self._field_grille(
            rahasia, 0, 0, "Kata Sandi (min. 8)", self.sandi_var, show="*"
        )
        self.entry_konfirmasi = self._field_grille(
            rahasia, 0, 1, "Konfirmasi Sandi", self.konfirmasi_var, show="*"
        )
        self.entry_passcode = self._field_grille(
            rahasia, 1, 0, "Passcode (min. 6)", self.passcode_var, show="*"
        )
        self.entry_passcode_konfirmasi = self._field_grille(
            rahasia, 1, 1, "Konfirmasi Passcode",
            self.passcode_konfirmasi_var, show="*",
        )
        self.entry_passcode_konfirmasi.bind(
            "<Return>", lambda _event: self._simpan_admin()
        )

        self.pesan_var = tk.StringVar()
        self.pesan_label = tk.Label(
            form, textvariable=self.pesan_var, font=(FONT, 9), bg=CARD,
            fg=DANGER, wraplength=350, justify="left",
        )
        self.pesan_label.pack(anchor="w", pady=(12, 0))

        ttk.Button(
            form, text="Simpan Akun Admin", style="Primary.TButton",
            command=self._simpan_admin,
        ).pack(fill="x", pady=(10, 0), ipady=4)
        tk.Label(
            form,
            text="Login aplikasi utama memakai email + kata sandi + passcode akun ini.",
            font=(FONT, 8), bg=CARD, fg=MUTED, wraplength=370, justify="left",
        ).pack(anchor="w", pady=(8, 0))

        kanan = tk.Frame(body, bg=BG)
        kanan.grid(row=0, column=1, sticky="nsew")
        kanan.columnconfigure(0, weight=1)
        kanan.rowconfigure(1, weight=1)

        pass_card = Card(kanan)
        pass_card.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        pass_inner = tk.Frame(pass_card, bg=CARD, padx=22, pady=16)
        pass_inner.pack(fill="x")
        tk.Label(
            pass_inner, text="Kelola Akun Admin", font=(FONT, 12, "bold"),
            bg=CARD, fg=TEXT,
        ).pack(anchor="w")
        tk.Label(
            pass_inner,
            text="Pilih akun di tabel, lalu atur passcode baru (dan kata sandi bila perlu).",
            font=(FONT, 8), bg=CARD, fg=MUTED, wraplength=420, justify="left",
        ).pack(anchor="w", pady=(2, 8))
        self.admin_terpilih_var = tk.StringVar(value="Akun terpilih: -")
        tk.Label(
            pass_inner, textvariable=self.admin_terpilih_var, font=(FONT, 9, "bold"),
            bg=CARD, fg=TEXT,
        ).pack(anchor="w", pady=(0, 8))

        self.passcode_baru_var = tk.StringVar()
        self.passcode_baru = self._field(
            pass_inner, "Passcode Baru (min. 6 karakter)", self.passcode_baru_var,
            show="*",
        )
        self.sandi_baru_var = tk.StringVar()
        self.sandi_baru = self._field(
            pass_inner, "Kata Sandi Baru (opsional, min. 8 karakter)",
            self.sandi_baru_var, show="*",
        )

        self.pass_pesan_var = tk.StringVar()
        self.pass_pesan_label = tk.Label(
            pass_inner, textvariable=self.pass_pesan_var, font=(FONT, 9),
            bg=CARD, fg=DANGER, wraplength=420, justify="left",
        )
        self.pass_pesan_label.pack(anchor="w", pady=(8, 0))

        ttk.Button(
            pass_inner, text="Simpan Perubahan", style="Primary.TButton",
            command=self._simpan_passcode,
        ).pack(fill="x", pady=(8, 0), ipady=3)

        list_card = Card(kanan)
        list_card.grid(row=1, column=0, sticky="nsew")
        list_head = tk.Frame(list_card, bg=CARD, padx=22, pady=14)
        list_head.pack(fill="x")
        tk.Label(
            list_head, text="Admin Terdaftar", font=(FONT, 12, "bold"),
            bg=CARD, fg=TEXT,
        ).pack(side="left")
        self.label_jumlah = tk.Label(
            list_head, text="", font=(FONT, 9), bg=CARD, fg=MUTED
        )
        self.label_jumlah.pack(side="right")
        ttk.Button(
            list_head, text="Hapus Akun", style="Danger.TButton",
            command=self._hapus_admin,
        ).pack(side="right", padx=(0, 12))

        self.table = DataTable(
            list_card,
            columns=[
                {"key": "id_admin", "heading": "ID", "width": 50,
                 "anchor": "center", "stretch": False},
                {"key": "nama_admin", "heading": "Nama Admin", "width": 220},
                {"key": "email_admin", "heading": "Email", "width": 240},
            ],
            height=5,
        )
        self.table.pack(fill="both", expand=True, padx=22, pady=(0, 16))
        self.table.tree.bind("<<TreeviewSelect>>", self._pilih_admin)

    def _field(self, parent, label: str, var: tk.StringVar, show: str = "") -> ttk.Entry:
        tk.Label(
            parent, text=label, font=(FONT, 9, "bold"), bg=CARD, fg=MUTED
        ).pack(anchor="w", pady=(6, 3))
        entry = ttk.Entry(parent, textvariable=var, show=show)
        entry.pack(fill="x", ipady=4)
        return entry

    def _field_grille(
        self, parent, baris: int, kolom: int, label: str,
        var: tk.StringVar, show: str = "",
    ) -> ttk.Entry:
        sel = tk.Frame(parent, bg=CARD)
        sel.grid(
            row=baris, column=kolom, sticky="ew",
            padx=(0, 6) if kolom == 0 else (6, 0), pady=(0, 8),
        )
        tk.Label(
            sel, text=label, font=(FONT, 8, "bold"), bg=CARD, fg=MUTED
        ).pack(anchor="w", pady=(0, 3))
        entry = ttk.Entry(sel, textvariable=var, show=show)
        entry.pack(fill="x", ipady=3)
        return entry

    # ------------------------------------------------------------------
    # Aksi
    # ------------------------------------------------------------------
    def _muat_admin(self) -> None:
        try:
            rows = self.admin_repo.list_all()
        except psycopg.Error as exc:
            error(self, f"Gagal memuat daftar admin:\n{exc}")
            return
        self.table.set_rows(rows)
        self.label_jumlah.configure(text=f"{len(rows)} akun")
        self.admin_terpilih_var.set("Akun terpilih: -")

    def _pilih_admin(self, _event=None) -> None:
        row = self.table.selected()
        if row is None:
            self.admin_terpilih_var.set("Akun terpilih: -")
            return
        self.admin_terpilih_var.set(
            f"Akun terpilih: {row['nama_admin']} ({row['email_admin']})"
        )
        self.pass_pesan_var.set("")

    def _hapus_admin(self) -> None:
        row = self.table.selected()
        if row is None:
            error(self, "Pilih akun admin pada tabel terlebih dahulu.")
            return
        if not konfirmasi(
            self,
            f"Hapus akun admin {row['nama_admin']} ({row['email_admin']})?",
        ):
            return
        try:
            self.admin_repo.delete(row["id_admin"])
        except ValueError as exc:
            error(self, str(exc))
            return
        except psycopg.IntegrityError:
            error(
                self,
                "Admin masih menjadi penanggung jawab produk sehingga tidak bisa dihapus.",
            )
            return
        except psycopg.Error as exc:
            error(self, f"Gagal menghapus admin:\n{exc}")
            return
        self._muat_admin()
        info(self, f"Akun admin {row['email_admin']} berhasil dihapus.")

    def _pesan(self, teks: str, sukses: bool = False) -> None:
        self.pesan_var.set(teks)
        self.pesan_label.configure(fg=SUCCESS if sukses else DANGER)

    def _pesan_passcode(self, teks: str, sukses: bool = False) -> None:
        self.pass_pesan_var.set(teks)
        self.pass_pesan_label.configure(fg=SUCCESS if sukses else DANGER)

    def _simpan_admin(self) -> None:
        nama = self.nama_var.get().strip()
        email = self.email_var.get().strip().lower()
        sandi = self.sandi_var.get()
        passcode = self.passcode_var.get().strip()
        try:
            if not nama:
                raise ValueError("Nama admin wajib diisi.")
            if not is_valid_email(email):
                raise ValueError("Format email tidak valid.")
            validate_new_password(sandi, self.konfirmasi_var.get())
            validate_passcode(passcode)
            if passcode != self.passcode_konfirmasi_var.get().strip():
                raise ValueError("Konfirmasi passcode tidak sama.")
            try:
                self.admin_repo.create(nama, email, sandi, passcode)
            except psycopg.errors.UniqueViolation as exc:
                raise ValueError("Email sudah dipakai admin lain.") from exc
            except psycopg.Error as exc:
                raise ValueError(f"Gagal menyimpan akun: {exc}") from exc
        except ValueError as exc:
            self._pesan(str(exc))
            return

        self.nama_var.set("")
        self.email_var.set("")
        self.sandi_var.set("")
        self.konfirmasi_var.set("")
        self.passcode_var.set("")
        self.passcode_konfirmasi_var.set("")
        self._pesan(f"Akun {email} berhasil dibuat.", sukses=True)
        self._muat_admin()
        self.entry_nama.focus_set()

    def _simpan_passcode(self) -> None:
        row = self.table.selected()
        if row is None:
            self._pesan_passcode("Pilih akun admin pada tabel terlebih dahulu.")
            return
        passcode = self.passcode_baru_var.get().strip()
        sandi = self.sandi_baru_var.get()
        try:
            validate_passcode(passcode)
            if sandi:
                validate_new_password(sandi)
        except ValueError as exc:
            self._pesan_passcode(str(exc))
            return

        try:
            self.admin_repo.set_passcode(row["id_admin"], passcode)
            if sandi:
                self.admin_repo.set_password(row["id_admin"], sandi)
        except psycopg.Error as exc:
            self._pesan_passcode(f"Gagal menyimpan perubahan: {exc}")
            return

        self.passcode_baru_var.set("")
        self.sandi_baru_var.set("")
        pesan = f"Passcode akun {row['email_admin']} diperbarui."
        if sandi:
            pesan += " Kata sandi juga diperbarui."
        self._pesan_passcode(pesan, sukses=True)


def main() -> None:
    if not prepare_database():
        return
    app = BuatAdminApp()
    if os.environ.get("ALGOMART_SMOKE") == "1":
        app.after(1200, app.destroy)
    app.mainloop()


if __name__ == "__main__":
    main()
