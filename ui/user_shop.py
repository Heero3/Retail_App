"""Layar mode pengguna: katalog produk, keranjang, dan pembayaran."""

from __future__ import annotations

import tkinter as tk
from decimal import Decimal
from pathlib import Path
from tkinter import filedialog, simpledialog, ttk

import psycopg

from auth import is_valid_email
from repositories import KeluhanRepository, ProdukRepository
from services import CheckoutError, CheckoutService

from .components import Card, DataTable, FormDialog, error, info, konfirmasi
from .theme import (
    BG,
    BORDER,
    CARD,
    FONT,
    MUTED,
    PRIMARY,
    PRIMARY_SOFT,
    TEXT,
    rupiah,
    tanggal,
)


class UserShopScreen(tk.Frame):
    def __init__(self, master, app) -> None:
        super().__init__(master, bg=BG)
        self.app = app
        self.produk_repo = ProdukRepository(app.db)
        self.checkout_service = CheckoutService(app.db)
        self.keluhan_repo = KeluhanRepository(app.db)
        self.cart: dict[str, dict] = {}
        self._pending_receipt: dict | None = None
        self._keluhan_terkirim = False
        self._popup: tk.Toplevel | None = None
        self._build()
        self.refresh_produk()
        self.render_cart()

    # ------------------------------------------------------------------
    # Tata letak
    # ------------------------------------------------------------------
    def _build(self) -> None:
        topbar = tk.Frame(self, bg=CARD, height=66, highlightbackground=BORDER, highlightthickness=1)
        topbar.pack(fill="x")
        topbar.pack_propagate(False)
        inner = tk.Frame(topbar, bg=CARD, padx=20)
        inner.pack(fill="both", expand=True)

        judul = tk.Frame(inner, bg=CARD)
        judul.pack(side="left")
        tk.Label(
            judul, text="A", font=(FONT, 12, "bold"), bg=PRIMARY, fg="white",
            width=2, pady=5,
        ).pack(side="left", padx=(0, 10))
        teks = tk.Frame(judul, bg=CARD)
        teks.pack(side="left")
        tk.Label(
            teks, text="Algomart Mini Market", font=(FONT, 14, "bold"),
            bg=CARD, fg=TEXT,
        ).pack(anchor="w")
        tk.Label(
            teks, text="Pilih produk, masukkan ke keranjang, lalu bayar.",
            font=(FONT, 9), bg=CARD, fg=MUTED,
        ).pack(anchor="w")

        self.profil_chip = tk.Frame(
            inner, bg="#F0F0F0", padx=10, pady=6, cursor="hand2"
        )
        self.profil_chip.pack(side="right")
        avatar = tk.Label(
            self.profil_chip, text="P", font=(FONT, 10, "bold"),
            bg=PRIMARY, fg="white", width=3, pady=3, cursor="hand2",
        )
        avatar.pack(side="left")
        info_profil = tk.Frame(self.profil_chip, bg="#F0F0F0", cursor="hand2")
        info_profil.pack(side="left", padx=(9, 4))
        nama = tk.Label(
            info_profil, text="Pengunjung", font=(FONT, 9, "bold"),
            bg="#F0F0F0", fg=TEXT, cursor="hand2",
        )
        nama.pack(anchor="w")
        mode = tk.Label(
            info_profil, text="Mode Pengguna", font=(FONT, 8),
            bg="#F0F0F0", fg=MUTED, cursor="hand2",
        )
        mode.pack(anchor="w")
        for widget in (self.profil_chip, avatar, info_profil, nama, mode):
            widget.bind("<Button-1>", lambda _event: self.buka_profil())

        body = tk.Frame(self, bg=BG, padx=18, pady=16)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, minsize=430)
        body.rowconfigure(0, weight=1)

        # ---------- panel produk ----------
        produk_card = Card(body)
        produk_card.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
        produk_card.columnconfigure(0, weight=1)
        produk_card.rowconfigure(2, weight=1)

        head = tk.Frame(produk_card, bg=CARD, padx=18, pady=14)
        head.grid(row=0, column=0, sticky="ew")
        tk.Label(
            head, text="Daftar Produk", font=(FONT, 12, "bold"), bg=CARD, fg=TEXT
        ).pack(side="left")

        self.search_var = tk.StringVar()
        search = ttk.Entry(head, textvariable=self.search_var, width=24)
        search.pack(side="right")
        search.bind("<Return>", lambda _event: self.refresh_produk())
        ttk.Button(
            head, text="Cari", style="Secondary.TButton",
            command=self.refresh_produk,
        ).pack(side="right", padx=(0, 8))

        self.table_produk = DataTable(
            produk_card,
            columns=[
                {"key": "kode_sku", "heading": "Kode SKU", "width": 110, "stretch": False},
                {"key": "nama_produk", "heading": "Nama Produk", "width": 230},
                {"key": "harga_produk", "heading": "Harga", "width": 110, "anchor": "e",
                 "format": lambda row: rupiah(row["harga_produk"])},
                {"key": "jumlah_stok", "heading": "Stok", "width": 70, "anchor": "center",
                 "format": lambda row: "Habis" if row["jumlah_stok"] == 0 else row["jumlah_stok"]},
            ],
            height=15,
            on_double=self.tambah_ke_keranjang,
        )
        self.table_produk.grid(row=2, column=0, sticky="nsew", padx=18)

        produk_footer = tk.Frame(produk_card, bg=CARD, padx=18, pady=12)
        produk_footer.grid(row=3, column=0, sticky="ew")
        tk.Label(
            produk_footer, text="Klik dua kali produk untuk menambah ke keranjang.",
            font=(FONT, 8), bg=CARD, fg=MUTED,
        ).pack(side="left")
        ttk.Button(
            produk_footer, text="Tambah ke Keranjang", style="Primary.TButton",
            command=self.tambah_ke_keranjang,
        ).pack(side="right")

        # ---------- panel keranjang ----------
        cart_card = Card(body, width=430)
        cart_card.grid(row=0, column=1, sticky="nsew")
        cart_card.grid_propagate(False)
        cart_card.columnconfigure(0, weight=1)
        cart_card.rowconfigure(2, weight=1)

        cart_head = tk.Frame(cart_card, bg=CARD, padx=18, pady=14)
        cart_head.grid(row=0, column=0, sticky="ew")
        tk.Label(
            cart_head, text="Keranjang Belanja", font=(FONT, 12, "bold"),
            bg=CARD, fg=TEXT,
        ).pack(side="left")
        self.label_jumlah_item = tk.Label(
            cart_head, text="0 item", font=(FONT, 9), bg=CARD, fg=MUTED
        )
        self.label_jumlah_item.pack(side="right")

        self.table_cart = DataTable(
            cart_card,
            columns=[
                {"key": "nama", "heading": "Produk", "width": 140},
                {"key": "harga", "heading": "Harga", "width": 78, "anchor": "e",
                 "format": lambda row: rupiah(row["harga"])},
                {"key": "qty", "heading": "Qty", "width": 40, "anchor": "center",
                 "stretch": False},
                {"key": "subtotal", "heading": "Total", "width": 90, "anchor": "e",
                 "format": lambda row: rupiah(row["subtotal"])},
            ],
            height=10,
        )
        self.table_cart.grid(row=2, column=0, sticky="nsew", padx=18)

        aksi = tk.Frame(cart_card, bg=CARD, padx=18, pady=10)
        aksi.grid(row=3, column=0, sticky="ew")
        ttk.Button(aksi, text="+", style="Secondary.TButton", width=3,
                   command=self.tambah_qty).pack(side="left")
        ttk.Button(aksi, text="-", style="Secondary.TButton", width=3,
                   command=self.kurangi_qty).pack(side="left", padx=6)
        ttk.Button(aksi, text="Hapus", style="Secondary.TButton",
                   command=self.hapus_item).pack(side="left")
        ttk.Button(aksi, text="Kosongkan", style="Danger.TButton",
                   command=self.kosongkan).pack(side="right")

        ringkas = tk.Frame(cart_card, bg=CARD, padx=18, pady=14)
        ringkas.grid(row=4, column=0, sticky="ew")
        tk.Frame(ringkas, bg=BORDER, height=1).pack(fill="x", pady=(0, 12))
        total_row = tk.Frame(ringkas, bg=CARD)
        total_row.pack(fill="x")
        tk.Label(
            total_row, text="Total Pembayaran", font=(FONT, 10, "bold"),
            bg=CARD, fg=TEXT,
        ).pack(side="left")
        self.label_total = tk.Label(
            total_row, text=rupiah(0), font=(FONT, 16, "bold"),
            bg=CARD, fg=PRIMARY,
        )
        self.label_total.pack(side="right")

        self.tombol_bayar = ttk.Button(
            ringkas, text="Bayar Sekarang", style="Primary.TButton",
            command=self.bayar,
        )
        self.tombol_bayar.pack(fill="x", pady=(14, 0), ipady=6)

    # ------------------------------------------------------------------
    # Profil dan akses mode admin
    # ------------------------------------------------------------------
    def buka_profil(self) -> None:
        if self._popup is not None and self._popup.winfo_exists():
            self._tutup_profil()
            return

        popup = tk.Toplevel(self)
        self._popup = popup
        popup.overrideredirect(True)
        popup.configure(bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        popup.transient(self.winfo_toplevel())

        body = tk.Frame(popup, bg=CARD, padx=18, pady=16)
        body.pack(fill="both", expand=True)

        atas = tk.Frame(body, bg=CARD)
        atas.pack(fill="x")
        tk.Label(
            atas, text="Profil Pengunjung", font=(FONT, 11, "bold"),
            bg=CARD, fg=TEXT,
        ).pack(side="left")
        tombol_tutup = tk.Label(
            atas, text="x", font=(FONT, 9, "bold"), bg=CARD, fg=MUTED,
            cursor="hand2",
        )
        tombol_tutup.pack(side="right")
        tombol_tutup.bind("<Button-1>", lambda _event: self._tutup_profil())

        tk.Label(
            body,
            text="Anda berbelanja tanpa login.\nAkses admin hanya untuk akun toko.",
            font=(FONT, 8), bg=CARD, fg=MUTED, justify="left",
        ).pack(anchor="w", pady=(4, 12))

        status = tk.Frame(body, bg=PRIMARY_SOFT, padx=10, pady=7)
        status.pack(fill="x", pady=(0, 12))
        tk.Label(
            status, text="Mode Pengguna aktif", font=(FONT, 8, "bold"),
            bg=PRIMARY_SOFT, fg=PRIMARY,
        ).pack(side="left")

        ttk.Button(
            body, text="Mode Admin", style="Primary.TButton",
            command=self.buka_mode_admin,
        ).pack(fill="x", ipady=3)
        ttk.Button(
            body, text="Kirim Keluhan", style="Secondary.TButton",
            command=self.kirim_keluhan,
        ).pack(fill="x", pady=(8, 0), ipady=3)
        ttk.Button(
            body, text="Tutup Aplikasi", style="Secondary.TButton",
            command=self.tutup_aplikasi,
        ).pack(fill="x", pady=(8, 0), ipady=3)

        popup.update_idletasks()
        x = (
            self.profil_chip.winfo_rootx()
            + self.profil_chip.winfo_width()
            - popup.winfo_reqwidth()
        )
        y = self.profil_chip.winfo_rooty() + self.profil_chip.winfo_height() + 8
        popup.lift()
        popup.geometry(f"+{x}+{y}")
        popup.update_idletasks()
        popup.grab_set()
        popup.focus_force()
        popup.bind("<Escape>", lambda _event: self._tutup_profil())
        popup.bind("<Button-1>", self._klik_di_luar_profil)

    def _klik_di_luar_profil(self, event) -> None:
        if self._popup is None:
            return
        popup = self._popup
        dalam = (
            popup.winfo_rootx() <= event.x_root < popup.winfo_rootx() + popup.winfo_width()
            and popup.winfo_rooty() <= event.y_root < popup.winfo_rooty() + popup.winfo_height()
        )
        if not dalam:
            self._tutup_profil()

    def _tutup_profil(self) -> None:
        if self._popup is not None and self._popup.winfo_exists():
            try:
                self._popup.grab_release()
            except tk.TclError:
                pass
            self._popup.destroy()
        self._popup = None

    def buka_mode_admin(self) -> None:
        self._tutup_profil()
        # Beri waktu event klik selesai supaya layar login langsung bisa diketik.
        self.after(20, self.app.show_admin_login)

    def tutup_aplikasi(self) -> None:
        self._tutup_profil()
        if konfirmasi(self, "Tutup aplikasi Algomart?"):
            self.winfo_toplevel().destroy()

    # ------------------------------------------------------------------
    # Keluhan pelanggan
    # ------------------------------------------------------------------
    def kirim_keluhan(self) -> None:
        self._tutup_profil()
        fields = [
            {"name": "nama", "label": "Nama Anda", "default": ""},
            {"name": "email", "label": "Email", "default": ""},
            {"name": "telepon", "label": "Nomor Telepon", "default": ""},
            {
                "name": "jenis", "label": "Jenis Kendala", "kind": "combo",
                "default": "Produk rusak",
                "options": [
                    ("Produk rusak", "Produk rusak"),
                    ("Harga tidak sesuai", "Harga tidak sesuai"),
                    ("Pelayanan", "Pelayanan"),
                    ("Pembayaran", "Pembayaran"),
                    ("Lainnya", "Lainnya"),
                ],
            },
            {
                "name": "deskripsi", "label": "Deskripsi Keluhan",
                "kind": "text", "height": 4, "default": "",
            },
        ]
        self._keluhan_terkirim = False
        dialog = FormDialog(
            self, "Kirim Keluhan", fields,
            validator=self._simpan_keluhan, submit_text="Kirim Keluhan",
        )
        dialog.show()
        if self._keluhan_terkirim:
            info(self, "Keluhan Anda sudah tersimpan. Admin akan menindaklanjuti.")

    def _simpan_keluhan(self, values: dict) -> None:
        nama = values["nama"].strip()
        email = values["email"].strip()
        telepon = values["telepon"].strip()
        deskripsi = values["deskripsi"].strip()
        if not nama:
            raise ValueError("Nama wajib diisi.")
        if not is_valid_email(email):
            raise ValueError("Format email tidak valid. Contoh: nama@mail.com")
        if not telepon:
            raise ValueError("Nomor telepon wajib diisi.")
        if not deskripsi:
            raise ValueError("Deskripsi keluhan wajib diisi.")
        try:
            self.keluhan_repo.create(
                nama, email, telepon, values["jenis"], deskripsi
            )
        except psycopg.Error as exc:
            raise ValueError(f"Gagal menyimpan keluhan: {exc}") from exc
        self._keluhan_terkirim = True

    # ------------------------------------------------------------------
    # Data produk
    # ------------------------------------------------------------------
    def refresh_produk(self) -> None:
        rows = self.produk_repo.list_all(self.search_var.get())
        self.table_produk.set_rows(rows)

    def tambah_ke_keranjang(self) -> None:
        row = self.table_produk.selected()
        if row is None:
            info(self, "Pilih produk terlebih dahulu.")
            return
        if row["jumlah_stok"] <= 0:
            info(self, f"Stok {row['nama_produk']} sedang habis.")
            return

        jumlah = simpledialog.askinteger(
            "Jumlah Beli",
            f"Berapa {row['nama_produk']}? (stok {row['jumlah_stok']})",
            parent=self,
            minvalue=1,
            maxvalue=row["jumlah_stok"],
            initialvalue=1,
        )
        if not jumlah:
            return

        kode = row["kode_sku"]
        sekarang = self.cart.get(kode, {}).get("qty", 0)
        total_jumlah = sekarang + jumlah
        if total_jumlah > row["jumlah_stok"]:
            info(self, f"Jumlah melebihi stok. Tersisa {row['jumlah_stok']}.")
            return

        self.cart[kode] = {
            "nama_produk": row["nama_produk"],
            "harga_produk": row["harga_produk"],
            "stok": row["jumlah_stok"],
            "qty": total_jumlah,
        }
        self.render_cart()

    # ------------------------------------------------------------------
    # Keranjang
    # ------------------------------------------------------------------
    def render_cart(self) -> None:
        rows = []
        total = Decimal(0)
        for kode, data in self.cart.items():
            subtotal = Decimal(str(data["harga_produk"])) * data["qty"]
            total += subtotal
            rows.append(
                {
                    "kode": kode,
                    "nama": data["nama_produk"],
                    "harga": data["harga_produk"],
                    "qty": data["qty"],
                    "subtotal": subtotal,
                }
            )
        self.table_cart.set_rows(rows)
        self.label_total.configure(text=rupiah(total))
        jumlah_item = sum(data["qty"] for data in self.cart.values())
        self.label_jumlah_item.configure(text=f"{jumlah_item} item")
        self.tombol_bayar.configure(
            state="normal" if self.cart else "disabled"
        )

    def _item_terpilih(self) -> dict | None:
        row = self.table_cart.selected()
        if row is None:
            info(self, "Pilih item di keranjang terlebih dahulu.")
        return row

    def tambah_qty(self) -> None:
        row = self._item_terpilih()
        if row is None:
            return
        data = self.cart[row["kode"]]
        if data["qty"] >= data["stok"]:
            info(self, f"Stok maksimal {data['stok']}.")
            return
        data["qty"] += 1
        self.render_cart()

    def kurangi_qty(self) -> None:
        row = self._item_terpilih()
        if row is None:
            return
        data = self.cart[row["kode"]]
        if data["qty"] > 1:
            data["qty"] -= 1
        else:
            del self.cart[row["kode"]]
        self.render_cart()

    def hapus_item(self) -> None:
        row = self._item_terpilih()
        if row is None:
            return
        del self.cart[row["kode"]]
        self.render_cart()

    def kosongkan(self) -> None:
        if not self.cart:
            return
        if konfirmasi(self, "Kosongkan seluruh keranjang?"):
            self.cart.clear()
            self.render_cart()

    # ------------------------------------------------------------------
    # Pembayaran
    # ------------------------------------------------------------------
    def bayar(self) -> None:
        if not self.cart:
            info(self, "Keranjang masih kosong.")
            return
        total = sum(
            (Decimal(str(data["harga_produk"])) * data["qty"] for data in self.cart.values()),
            Decimal(0),
        )
        fields = [
            {"name": "nama", "label": "Nama Pembeli", "default": ""},
            {"name": "email", "label": "Email", "default": ""},
            {"name": "telepon", "label": "Nomor Telepon", "default": ""},
            {
                "name": "metode",
                "label": "Metode Pembayaran",
                "kind": "combo",
                "default": "tunai",
                "options": [
                    ("tunai", "Tunai"),
                    ("transfer", "Transfer Bank"),
                    ("e-wallet", "E-Wallet"),
                    ("kartu", "Kartu Debit/Kredit"),
                ],
            },
        ]

        self._pending_receipt = None
        dialog = FormDialog(
            self,
            f"Pembayaran - {rupiah(total)}",
            fields,
            validator=self._proses_bayar,
            submit_text="Bayar Sekarang",
        )
        dialog.show()

        if self._pending_receipt:
            receipt, self._pending_receipt = self._pending_receipt, None
            show_receipt(self, receipt)

    def _proses_bayar(self, values: dict) -> None:
        try:
            receipt = self.checkout_service.checkout(
                self.cart,
                values["nama"],
                values["email"],
                values["telepon"],
                values["metode"],
            )
        except CheckoutError as exc:
            raise ValueError(str(exc)) from exc
        except psycopg.Error as exc:
            raise ValueError(f"Gagal menyimpan transaksi: {exc}") from exc

        self.cart.clear()
        self.refresh_produk()
        self.render_cart()
        self._pending_receipt = receipt


class ReceiptDialog(tk.Toplevel):
    def __init__(self, parent, receipt: dict) -> None:
        super().__init__(parent.winfo_toplevel())
        self.receipt = receipt
        self.title(f"Struk Transaksi #{receipt['id_transaksi']}")
        self.configure(bg=CARD)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        header = tk.Frame(self, bg=PRIMARY, padx=24, pady=18)
        header.pack(fill="x")
        tk.Label(
            header, text="Pembayaran Berhasil", font=(FONT, 14, "bold"),
            bg=PRIMARY, fg="white",
        ).pack(anchor="w")
        tk.Label(
            header, text=f"Total {rupiah(receipt['total'])}",
            font=(FONT, 11), bg=PRIMARY, fg="#E0E0E0",
        ).pack(anchor="w", pady=(2, 0))

        self.struk_text = self._format_struk()
        text = tk.Text(
            self, width=52, height=24, font=("Consolas", 10), bg="#FAFAFA",
            relief="flat", padx=18, pady=14,
        )
        text.insert("1.0", self.struk_text)
        text.configure(state="disabled")
        text.pack(fill="both", expand=True)

        buttons = tk.Frame(self, bg=CARD, padx=18, pady=14)
        buttons.pack(fill="x")
        ttk.Button(
            buttons, text="Selesai", style="Primary.TButton", command=self.destroy
        ).pack(side="right")
        ttk.Button(
            buttons, text="Simpan Struk", style="Secondary.TButton",
            command=self.simpan,
        ).pack(side="right", padx=(0, 8))

        self.update_idletasks()
        parent_top = parent.winfo_toplevel()
        x = parent_top.winfo_rootx() + (parent_top.winfo_width() - self.winfo_width()) // 2
        y = parent_top.winfo_rooty() + max(
            0, (parent_top.winfo_height() - self.winfo_height()) // 2
        )
        self.geometry(f"+{x}+{y}")

    def _format_struk(self) -> str:
        r = self.receipt
        garis = "-" * 46
        lines = [
            "        ALGOMART MINI MARKET",
            "          Sistem Kasir & Stok",
            garis,
            f"No. Transaksi   : {r['id_transaksi']}",
            f"Tanggal         : {tanggal(r['tanggal'])}",
            f"Pembeli         : {r['nama_konsumen']}",
            f"Kontak          : {r['telepon']}",
            f"Metode bayar    : {r['metode'].title()}",
            garis,
        ]
        for item in r["items"]:
            lines.append(item["nama_produk"])
            kiri = f"  {item['jumlah_beli']} x {rupiah(item['harga_satuan'])}"
            lines.append(kiri.ljust(30) + rupiah(item["subtotal"]).rjust(16))
        lines += [
            garis,
            "TOTAL".ljust(30) + rupiah(r["total"]).rjust(16),
            f"No. Pembayaran  : {r['no_pembayaran']}",
            f"Status          : {r['status'].upper()}",
            garis,
            "    Terima kasih telah berbelanja!",
            "       Barang yang sudah dibeli",
            "       tidak dapat dikembalikan.",
        ]
        return "\n".join(lines)

    def simpan(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Simpan Struk",
            defaultextension=".txt",
            initialfile=f"struk-{self.receipt['id_transaksi']}.txt",
            filetypes=[("Text file", "*.txt")],
            initialdir=str(Path.home() / "Documents"),
        )
        if not path:
            return
        Path(path).write_text(self.struk_text, encoding="utf-8")
        info(self, f"Struk disimpan di:\n{path}")


def show_receipt(parent, receipt: dict) -> None:
    dialog = ReceiptDialog(parent, receipt)
    dialog.wait_window(dialog)
