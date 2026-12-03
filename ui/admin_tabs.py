"""Isi panel admin: dashboard, produk, supplier, konsumen, transaksi,
keluhan, dan akun admin."""

from __future__ import annotations

import re
import tkinter as tk
from datetime import date, datetime, timedelta
from tkinter import simpledialog, ttk

import psycopg

from auth import is_valid_email, validate_passcode
from repositories import (
    AdminRepository,
    KeluhanRepository,
    KonsumenRepository,
    ProdukRepository,
    SupplierRepository,
    TransaksiRepository,
)
from .components import Card, DataTable, FormDialog, error, info, konfirmasi
from .theme import (
    BG,
    CARD,
    FONT,
    PRIMARY,
    SUCCESS,
    TEXT,
    MUTED,
    WARN,
    rupiah,
    tanggal,
)


def _angka(nilai, label: str) -> int:
    bersih = re.sub(r"[^\d]", "", str(nilai))
    if not bersih:
        raise ValueError(f"{label} wajib diisi dengan angka.")
    return int(bersih)


def _status_transaksi(status: str) -> str:
    return {"pending": "Pending", "lunas": "Lunas", "batal": "Batal"}.get(
        status, status
    )


def _parse_tanggal(teks: str, label: str) -> date | None:
    teks = (teks or "").strip()
    if not teks:
        return None
    for fmt in ("%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(teks, fmt).date()
        except ValueError:
            continue
    raise ValueError(
        f"{label} harus berformat DD-MM-YYYY (contoh: 03-12-2026)."
    )


def _tanggal_saja(value) -> str:
    if isinstance(value, datetime):
        return value.strftime("%d-%m-%Y")
    return str(value or "-")


def _jam_saja(value) -> str:
    if isinstance(value, datetime):
        return value.strftime("%H:%M")
    return "-"


class BaseTab(tk.Frame):
    title = ""
    subtitle = ""

    def __init__(self, master, app, session) -> None:
        super().__init__(master, bg=BG)
        self.app = app
        self.session = session
        self.db = app.db

        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", pady=(0, 12))
        tk.Label(
            head, text=self.title, font=(FONT, 18, "bold"), bg=BG, fg=TEXT
        ).pack(anchor="w")
        tk.Label(
            head, text=self.subtitle, font=(FONT, 9), bg=BG, fg=MUTED
        ).pack(anchor="w", pady=(2, 0))

        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill="both", expand=True)
        self.build()

    def build(self) -> None:  # pragma: no cover - diimplementasikan subclass
        raise NotImplementedError


class StatCard(Card):
    def __init__(self, master, judul: str, nilai: str, catatan: str = "", accent: str = PRIMARY) -> None:
        super().__init__(master)
        inner = tk.Frame(self, bg=CARD, padx=16, pady=14)
        inner.pack(fill="both", expand=True)
        tk.Frame(inner, bg=accent, width=4).pack(side="left", fill="y")
        texts = tk.Frame(inner, bg=CARD)
        texts.pack(side="left", padx=(12, 0))
        tk.Label(
            texts, text=judul.upper(), font=(FONT, 8, "bold"), bg=CARD, fg=MUTED
        ).pack(anchor="w")
        tk.Label(
            texts, text=nilai, font=(FONT, 16, "bold"), bg=CARD, fg=TEXT
        ).pack(anchor="w")
        if catatan:
            tk.Label(
                texts, text=catatan, font=(FONT, 8), bg=CARD, fg=MUTED
            ).pack(anchor="w")


class DashboardTab(BaseTab):
    title = "Dashboard"
    subtitle = "Ringkasan kondisi toko hari ini."

    def build(self) -> None:
        self.transaksi_repo = TransaksiRepository(self.db)
        self.produk_repo = ProdukRepository(self.db)
        stats = self.transaksi_repo.statistik()

        cards = tk.Frame(self.body, bg=BG)
        cards.pack(fill="x")
        spesifikasi = [
            ("Produk Terdaftar", str(stats["jumlah_produk"]), "jenis produk", PRIMARY),
            ("Total Stok", str(stats["total_stok"]), "unit tersedia", "#6E6E6E"),
            ("Transaksi Hari Ini", str(stats["transaksi_hari_ini"]), "nota masuk", SUCCESS),
            (
                "Pendapatan Hari Ini",
                rupiah(stats["pendapatan_hari_ini"]),
                f"Total lunas: {rupiah(stats['total_pendapatan'])}",
                WARN,
            ),
        ]
        for index, (judul, nilai, catatan, accent) in enumerate(spesifikasi):
            cards.columnconfigure(index, weight=1, uniform="stat")
            StatCard(cards, judul, nilai, catatan, accent).grid(
                row=0, column=index, sticky="nsew",
                padx=(0 if index == 0 else 10, 0),
            )

        bawah = tk.Frame(self.body, bg=BG)
        bawah.pack(fill="both", expand=True, pady=(16, 0))
        bawah.columnconfigure(0, weight=2)
        bawah.columnconfigure(1, weight=1)
        bawah.rowconfigure(0, weight=1)

        kiri = Card(bawah)
        kiri.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        tk.Label(
            kiri, text="Transaksi Terbaru", font=(FONT, 12, "bold"),
            bg=CARD, fg=TEXT,
        ).pack(anchor="w", padx=18, pady=(14, 8))
        self.table_recent = DataTable(
            kiri,
            columns=[
                {"key": "id_transaksi", "heading": "No.", "width": 55, "stretch": False},
                {"key": "tanggal_transaksi", "heading": "Waktu", "width": 130,
                 "format": lambda row: tanggal(row["tanggal_transaksi"])},
                {"key": "nama_konsumen", "heading": "Konsumen", "width": 160},
                {"key": "total_harga", "heading": "Total", "width": 110, "anchor": "e",
                 "format": lambda row: rupiah(row["total_harga"])},
                {"key": "status_transaksi", "heading": "Status", "width": 80,
                 "format": lambda row: _status_transaksi(row["status_transaksi"])},
            ],
            height=9,
            on_double=self.lihat_transaksi,
        )
        self.table_recent.pack(fill="both", expand=True, padx=18, pady=(0, 16))
        self.table_recent.set_rows(self.transaksi_repo.recent(9))

        kanan = Card(bawah)
        kanan.grid(row=0, column=1, sticky="nsew")
        tk.Label(
            kanan, text="Stok Menipis", font=(FONT, 12, "bold"),
            bg=CARD, fg=TEXT,
        ).pack(anchor="w", padx=18, pady=(14, 4))
        tk.Label(
            kanan, text="Produk dengan sisa stok 5 atau kurang.",
            font=(FONT, 8), bg=CARD, fg=MUTED,
        ).pack(anchor="w", padx=18, pady=(0, 8))
        self.table_menipis = DataTable(
            kanan,
            columns=[
                {"key": "nama_produk", "heading": "Produk", "width": 190},
                {"key": "jumlah_stok", "heading": "Sisa", "width": 55, "anchor": "center"},
            ],
            height=9,
        )
        self.table_menipis.pack(fill="both", expand=True, padx=18, pady=(0, 16))
        self.table_menipis.set_rows(self.produk_repo.stok_menipis())

    def lihat_transaksi(self) -> None:
        row = self.table_recent.selected()
        if row is None:
            return
        detail = TransaksiRepository(self.db).get_detail(row["id_transaksi"])
        if detail:
            TransaksiDetailDialog(self, detail)


class ProdukTab(BaseTab):
    title = "Data Produk"
    subtitle = "Tambah, ubah, hapus, dan tambah stok produk."

    def build(self) -> None:
        self.repo = ProdukRepository(self.db)
        self.supplier_repo = SupplierRepository(self.db)
        self.admin_repo = AdminRepository(self.db)

        bar = tk.Frame(self.body, bg=BG)
        bar.pack(fill="x", pady=(0, 10))

        self.cari_var = tk.StringVar()
        entry = ttk.Entry(bar, textvariable=self.cari_var, width=26)
        entry.pack(side="left", ipady=3)
        entry.bind("<Return>", lambda _event: self.load())
        ttk.Button(
            bar, text="Cari", style="Secondary.TButton", command=self.load
        ).pack(side="left", padx=6)

        ttk.Button(
            bar, text="+ Tambah Produk", style="Primary.TButton",
            command=self.tambah,
        ).pack(side="right")
        ttk.Button(
            bar, text="Edit", style="Secondary.TButton", command=self.edit
        ).pack(side="right", padx=(0, 6))
        ttk.Button(
            bar, text="Tambah Stok", style="Secondary.TButton",
            command=self.tambah_stok,
        ).pack(side="right", padx=(0, 6))
        ttk.Button(
            bar, text="Hapus", style="Danger.TButton", command=self.hapus
        ).pack(side="right", padx=(0, 6))

        card = Card(self.body)
        card.pack(fill="both", expand=True)
        self.table = DataTable(
            card,
            columns=[
                {"key": "kode_sku", "heading": "Kode SKU", "width": 110, "stretch": False},
                {"key": "nama_produk", "heading": "Nama Produk", "width": 220},
                {"key": "harga_produk", "heading": "Harga", "width": 105, "anchor": "e",
                 "format": lambda row: rupiah(row["harga_produk"])},
                {"key": "jumlah_stok", "heading": "Stok", "width": 65, "anchor": "center"},
                {"key": "nama_supplier", "heading": "Supplier", "width": 170},
                {"key": "nama_admin", "heading": "Admin", "width": 120},
            ],
            height=14,
            on_double=self.edit,
        )
        self.table.pack(fill="both", expand=True, padx=18, pady=16)
        self.load()

    def load(self) -> None:
        try:
            self.table.set_rows(self.repo.list_all(self.cari_var.get()))
        except psycopg.Error as exc:
            error(self, f"Gagal memuat produk:\n{exc}")

    def _parse(self, values: dict) -> dict:
        kode = values["kode_sku"].strip().upper()
        nama = values["nama_produk"].strip()
        if not kode:
            raise ValueError("Kode SKU wajib diisi.")
        if not nama:
            raise ValueError("Nama produk wajib diisi.")
        harga = _angka(values["harga_produk"], "Harga")
        stok = _angka(values["jumlah_stok"], "Jumlah stok")
        if not values["id_supplier"]:
            raise ValueError("Supplier wajib dipilih.")
        if not values["id_admin"]:
            raise ValueError("Admin penanggung jawab wajib dipilih.")
        return {
            "kode_sku": kode,
            "nama": nama,
            "harga": harga,
            "stok": stok,
            "id_supplier": int(values["id_supplier"]),
            "id_admin": int(values["id_admin"]),
        }

    def tambah(self) -> None:
        if not self.supplier_repo.list_all():
            error(self, "Tambahkan supplier terlebih dahulu.")
            return

        def simpan(values: dict) -> None:
            data = self._parse(values)
            try:
                self.repo.create(**data)
            except psycopg.errors.UniqueViolation as exc:
                raise ValueError("Kode SKU sudah dipakai produk lain.") from exc
            except psycopg.Error as exc:
                raise ValueError(f"Gagal menyimpan produk: {exc}") from exc

        dialog = ProdukFormDialog(
            self, "Tambah Produk", self.supplier_repo, self.admin_repo,
            validator=simpan, id_admin_awal=self.session["id_admin"],
        )
        if dialog.show():
            self.load()

    def edit(self) -> None:
        row = self.table.selected()
        if row is None:
            info(self, "Pilih produk yang ingin diedit.")
            return

        def simpan(values: dict) -> None:
            data = self._parse(values)
            data["kode_sku"] = row["kode_sku"]
            try:
                self.repo.update(**data)
            except psycopg.Error as exc:
                raise ValueError(f"Gagal mengubah produk: {exc}") from exc

        dialog = ProdukFormDialog(
            self, f"Edit Produk {row['kode_sku']}", self.supplier_repo,
            self.admin_repo, validator=simpan, produk=row,
        )
        if dialog.show():
            self.load()

    def hapus(self) -> None:
        row = self.table.selected()
        if row is None:
            info(self, "Pilih produk yang ingin dihapus.")
            return
        if not konfirmasi(self, f"Hapus produk {row['nama_produk']}?"):
            return
        try:
            self.repo.delete(row["kode_sku"])
        except psycopg.IntegrityError:
            error(self, "Produk sudah dipakai pada transaksi sehingga tidak bisa dihapus.")
            return
        except psycopg.Error as exc:
            error(self, f"Gagal menghapus produk:\n{exc}")
            return
        self.load()

    def tambah_stok(self) -> None:
        row = self.table.selected()
        if row is None:
            info(self, "Pilih produk yang ingin ditambah stoknya.")
            return
        jumlah = simpledialog.askinteger(
            "Tambah Stok",
            f"Jumlah stok masuk untuk {row['nama_produk']}:",
            parent=self,
            minvalue=1,
            maxvalue=1_000_000,
        )
        if not jumlah:
            return
        try:
            self.repo.tambah_stok(row["kode_sku"], jumlah)
        except psycopg.Error as exc:
            error(self, f"Gagal menambah stok:\n{exc}")
            return
        self.load()


class SupplierTab(BaseTab):
    title = "Data Supplier"
    subtitle = "Daftar pemasok produk Algomart."

    def build(self) -> None:
        self.repo = SupplierRepository(self.db)

        bar = tk.Frame(self.body, bg=BG)
        bar.pack(fill="x", pady=(0, 10))
        ttk.Button(
            bar, text="+ Tambah Supplier", style="Primary.TButton",
            command=self.tambah,
        ).pack(side="right")
        ttk.Button(
            bar, text="Edit", style="Secondary.TButton", command=self.edit
        ).pack(side="right", padx=(0, 6))
        ttk.Button(
            bar, text="Hapus", style="Danger.TButton", command=self.hapus
        ).pack(side="right", padx=(0, 6))

        card = Card(self.body)
        card.pack(fill="both", expand=True)
        self.table = DataTable(
            card,
            columns=[
                {"key": "id_supplier", "heading": "ID", "width": 55,
                 "anchor": "center", "stretch": False},
                {"key": "nama_supplier", "heading": "Nama Supplier", "width": 240},
                {"key": "alamat_supplier", "heading": "Alamat", "width": 340},
                {"key": "kontak_supplier", "heading": "Kontak", "width": 130},
            ],
            height=14,
            on_double=self.edit,
        )
        self.table.pack(fill="both", expand=True, padx=18, pady=16)
        self.load()

    def load(self) -> None:
        try:
            self.table.set_rows(self.repo.list_all())
        except psycopg.Error as exc:
            error(self, f"Gagal memuat supplier:\n{exc}")

    @staticmethod
    def _fields(data: dict | None = None) -> list[dict]:
        return [
            {"name": "nama", "label": "Nama Supplier",
             "default": data["nama_supplier"] if data else ""},
            {"name": "alamat", "label": "Alamat",
             "default": data["alamat_supplier"] if data else ""},
            {"name": "kontak", "label": "Kontak (telepon)",
             "default": data["kontak_supplier"] if data else ""},
        ]

    @staticmethod
    def _validasi(values: dict) -> dict:
        nama = values["nama"].strip()
        alamat = values["alamat"].strip()
        kontak = values["kontak"].strip()
        if not nama or not alamat or not kontak:
            raise ValueError("Nama, alamat, dan kontak wajib diisi.")
        return {"nama": nama, "alamat": alamat, "kontak": kontak}

    def tambah(self) -> None:
        def simpan(values: dict) -> None:
            data = self._validasi(values)
            try:
                self.repo.create(**data)
            except psycopg.Error as exc:
                raise ValueError(f"Gagal menyimpan supplier: {exc}") from exc

        hasil = FormDialog(
            self, "Tambah Supplier", self._fields(), validator=simpan
        ).show()
        if hasil:
            self.load()

    def edit(self) -> None:
        row = self.table.selected()
        if row is None:
            info(self, "Pilih supplier yang ingin diedit.")
            return

        def simpan(values: dict) -> None:
            data = self._validasi(values)
            try:
                self.repo.update(row["id_supplier"], **data)
            except psycopg.Error as exc:
                raise ValueError(f"Gagal mengubah supplier: {exc}") from exc

        hasil = FormDialog(
            self, "Edit Supplier", self._fields(row), validator=simpan
        ).show()
        if hasil:
            self.load()

    def hapus(self) -> None:
        row = self.table.selected()
        if row is None:
            info(self, "Pilih supplier yang ingin dihapus.")
            return
        if not konfirmasi(self, f"Hapus supplier {row['nama_supplier']}?"):
            return
        try:
            self.repo.delete(row["id_supplier"])
        except psycopg.IntegrityError:
            error(self, "Supplier masih dipakai produk sehingga tidak bisa dihapus.")
            return
        except psycopg.Error as exc:
            error(self, f"Gagal menghapus supplier:\n{exc}")
            return
        self.load()


class ProdukFormDialog(tk.Toplevel):
    """Form produk dengan pencarian supplier dinamis (tidak lagi daftar tetap)."""

    def __init__(
        self, parent, judul: str, supplier_repo: SupplierRepository,
        admin_repo: AdminRepository, validator, produk: dict | None = None,
        id_admin_awal: int | None = None,
    ) -> None:
        super().__init__(parent.winfo_toplevel())
        self.title(judul)
        self.configure(bg=CARD)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self.result: dict | None = None
        self.validator = validator
        self.supplier_repo = supplier_repo
        self.suppliers = supplier_repo.list_all()
        self.supplier_id = produk["id_supplier"] if produk else None
        self._tampil: list[dict] = []
        self._isi_otomatis = False

        wrapper = tk.Frame(self, bg=CARD, padx=26, pady=22)
        wrapper.pack(fill="both", expand=True)
        wrapper.columnconfigure(0, weight=1)
        wrapper.columnconfigure(1, weight=1)

        tk.Label(
            wrapper, text=judul, font=(FONT, 13, "bold"), bg=CARD, fg=TEXT
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 14))

        def label(teks: str, baris: int, kolom: int = 0, span: int = 1) -> None:
            tk.Label(
                wrapper, text=teks, font=(FONT, 9, "bold"), bg=CARD, fg=MUTED
            ).grid(row=baris, column=kolom, columnspan=span, sticky="w", pady=(0, 4))

        def entry(baris: int, kolom: int, var: tk.StringVar, span: int = 1,
                  state: str = "normal") -> ttk.Entry:
            widget = ttk.Entry(wrapper, textvariable=var, state=state)
            widget.grid(
                row=baris, column=kolom, columnspan=span, sticky="ew",
                pady=(0, 12), ipady=4,
                padx=(0, 10) if kolom == 0 and span == 1 else (10, 0) if kolom == 1 else 0,
            )
            return widget

        self.sku_var = tk.StringVar(value=produk["kode_sku"] if produk else "")
        self.nama_var = tk.StringVar(value=produk["nama_produk"] if produk else "")
        self.harga_var = tk.StringVar(
            value=str(int(produk["harga_produk"])) if produk else ""
        )
        self.stok_var = tk.StringVar(
            value=str(produk["jumlah_stok"]) if produk else "0"
        )

        label("Kode SKU", 1)
        self.entry_sku = entry(
            2, 0, self.sku_var, span=2,
            state="readonly" if produk else "normal",
        )
        label("Nama Produk", 3)
        entry(4, 0, self.nama_var, span=2)
        label("Harga (Rp)", 5, 0)
        label("Jumlah Stok", 5, 1)
        entry(6, 0, self.harga_var)
        entry(6, 1, self.stok_var)

        label("Supplier (ketik untuk mencari)", 7, span=2)
        supplier_box = tk.Frame(wrapper, bg=CARD)
        supplier_box.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(0, 4))
        self.supplier_var = tk.StringVar(
            value=produk["nama_supplier"] if produk else ""
        )
        self.entry_supplier = ttk.Entry(supplier_box, textvariable=self.supplier_var)
        self.entry_supplier.pack(side="left", fill="x", expand=True, ipady=4)
        ttk.Button(
            supplier_box, text="+ Supplier Baru", style="Secondary.TButton",
            command=self._supplier_baru,
        ).pack(side="left", padx=(8, 0))

        list_frame = tk.Frame(wrapper, bg=CARD)
        list_frame.grid(row=9, column=0, columnspan=2, sticky="ew")
        self.list_supplier = tk.Listbox(
            list_frame, height=4, font=(FONT, 9), activestyle="none",
            highlightthickness=1, highlightbackground="#D6D6D6",
            selectbackground="#E8E8E8", selectforeground=TEXT,
        )
        scroll = ttk.Scrollbar(
            list_frame, orient="vertical", command=self.list_supplier.yview
        )
        self.list_supplier.configure(yscrollcommand=scroll.set)
        self.list_supplier.pack(side="left", fill="x", expand=True)
        scroll.pack(side="right", fill="y")
        self.list_supplier.bind("<<ListboxSelect>>", self._pilih_supplier)

        tk.Label(
            wrapper,
            text="Klik salah satu supplier di daftar. Jika belum terdaftar, "
                 "gunakan tombol + Supplier Baru.",
            font=(FONT, 8), bg=CARD, fg=MUTED, justify="left", wraplength=500,
        ).grid(row=10, column=0, columnspan=2, sticky="w", pady=(4, 12))

        self.admins = admin_repo.list_all()
        self.admin_map = {
            f"{a['nama_admin']} ({a['email_admin']})": a["id_admin"] for a in self.admins
        }
        label("Penanggung Jawab (Admin)", 11, span=2)
        default_admin = produk["id_admin"] if produk else id_admin_awal
        default_label = ""
        for teks, id_admin in self.admin_map.items():
            if id_admin == default_admin:
                default_label = teks
                break
        self.admin_var = tk.StringVar(value=default_label)
        self.combo_admin = ttk.Combobox(
            wrapper, textvariable=self.admin_var, state="readonly",
            values=list(self.admin_map),
        )
        self.combo_admin.grid(
            row=12, column=0, columnspan=2, sticky="ew", pady=(0, 10), ipady=4
        )

        self.pesan_var = tk.StringVar()
        tk.Label(
            wrapper, textvariable=self.pesan_var, font=(FONT, 9), bg=CARD,
            fg="#3C3C3C", wraplength=500, justify="left",
        ).grid(row=13, column=0, columnspan=2, sticky="w", pady=(0, 8))

        buttons = tk.Frame(wrapper, bg=CARD)
        buttons.grid(row=14, column=0, columnspan=2, sticky="e", pady=(4, 0))
        ttk.Button(
            buttons, text="Batal", style="Secondary.TButton", command=self.destroy
        ).pack(side="right", padx=(8, 0))
        ttk.Button(
            buttons, text="Simpan", style="Primary.TButton", command=self._submit
        ).pack(side="right")

        self.supplier_var.trace_add("write", lambda *_: self._filter_supplier())
        self._filter_supplier()
        if produk:
            self._pilih_id(self.supplier_id)

        self.bind("<Escape>", lambda _event: self.destroy())
        self.bind("<Return>", self._on_enter)
        self.update_idletasks()
        width = max(560, self.winfo_reqwidth())
        self.geometry(f"{width}x{self.winfo_reqheight()}")
        parent_top = parent.winfo_toplevel()
        x = parent_top.winfo_rootx() + (parent_top.winfo_width() - width) // 2
        y = parent_top.winfo_rooty() + max(
            0, (parent_top.winfo_height() - self.winfo_height()) // 2
        )
        self.geometry(f"+{x}+{y}")
        self.entry_supplier.focus_set()

    def _on_enter(self, event) -> None:
        if isinstance(event.widget, tk.Listbox):
            return
        self._submit()

    def _filter_supplier(self) -> None:
        if self._isi_otomatis:
            return
        self.supplier_id = None
        kata = self.supplier_var.get().strip().lower()
        if kata:
            self._tampil = [
                s for s in self.suppliers if kata in s["nama_supplier"].lower()
            ]
        else:
            self._tampil = list(self.suppliers)
        self.list_supplier.delete(0, "end")
        for s in self._tampil[:50]:
            self.list_supplier.insert("end", s["nama_supplier"])

    def _pilih_supplier(self, _event=None) -> None:
        pilihan = self.list_supplier.curselection()
        if not pilihan:
            return
        supplier = self._tampil[pilihan[0]]
        self.supplier_id = supplier["id_supplier"]
        self._isi_otomatis = True
        self.supplier_var.set(supplier["nama_supplier"])
        self._isi_otomatis = False
        self.pesan_var.set("")

    def _pilih_id(self, id_supplier: int | None) -> None:
        for s in self.suppliers:
            if s["id_supplier"] == id_supplier:
                self.supplier_id = id_supplier
                self._isi_otomatis = True
                self.supplier_var.set(s["nama_supplier"])
                self._isi_otomatis = False
                return

    def _supplier_baru(self) -> None:
        nama_awal = self.supplier_var.get().strip()

        def simpan(values: dict) -> None:
            nama = values["nama"].strip()
            alamat = values["alamat"].strip()
            kontak = values["kontak"].strip()
            if not nama or not alamat or not kontak:
                raise ValueError("Nama, alamat, dan kontak wajib diisi.")
            try:
                self.baru_id = self.supplier_repo.create(nama, alamat, kontak)
            except psycopg.Error as exc:
                raise ValueError(f"Gagal menyimpan supplier: {exc}") from exc

        fields = [
            {"name": "nama", "label": "Nama Supplier", "default": nama_awal},
            {"name": "alamat", "label": "Alamat", "default": ""},
            {"name": "kontak", "label": "Kontak (telepon)", "default": ""},
        ]
        self.baru_id = None
        hasil = FormDialog(
            self, "Supplier Baru", fields, validator=simpan, submit_text="Simpan Supplier"
        ).show()
        if not hasil:
            return
        self.suppliers = self.supplier_repo.list_all()
        self._filter_supplier()
        self._pilih_id(self.baru_id)

    def _kumpulkan(self) -> dict:
        kode = self.sku_var.get().strip().upper()
        nama = self.nama_var.get().strip()
        if not kode:
            raise ValueError("Kode SKU wajib diisi.")
        if not nama:
            raise ValueError("Nama produk wajib diisi.")
        if not self.harga_var.get().strip():
            raise ValueError("Harga wajib diisi.")
        if not self.stok_var.get().strip():
            raise ValueError("Jumlah stok wajib diisi.")

        id_supplier = self.supplier_id
        if id_supplier is None:
            kata = self.supplier_var.get().strip().lower()
            cocok = [s for s in self.suppliers if s["nama_supplier"].lower() == kata]
            if cocok:
                id_supplier = cocok[0]["id_supplier"]
        if id_supplier is None:
            raise ValueError(
                "Pilih supplier dari daftar, atau tambahkan lewat + Supplier Baru."
            )

        id_admin = self.admin_map.get(self.admin_var.get())
        if not id_admin:
            raise ValueError("Admin penanggung jawab wajib dipilih.")
        return {
            "kode_sku": kode,
            "nama_produk": nama,
            "harga_produk": self.harga_var.get(),
            "jumlah_stok": self.stok_var.get(),
            "id_supplier": str(id_supplier),
            "id_admin": str(id_admin),
        }

    def _submit(self) -> None:
        self.pesan_var.set("")
        try:
            values = self._kumpulkan()
            self.validator(values)
        except ValueError as exc:
            self.pesan_var.set(str(exc))
            return
        self.result = values
        self.destroy()

    def show(self) -> dict | None:
        self.wait_window(self)
        return self.result


class KonsumenTab(BaseTab):
    title = "Data Konsumen"
    subtitle = "Konsumen tercatat otomatis saat pengguna melakukan pembayaran."

    def build(self) -> None:
        self.repo = KonsumenRepository(self.db)

        bar = tk.Frame(self.body, bg=BG)
        bar.pack(fill="x", pady=(0, 10))
        self.cari_var = tk.StringVar()
        entry = ttk.Entry(bar, textvariable=self.cari_var, width=30)
        entry.pack(side="left", ipady=3)
        entry.bind("<Return>", lambda _event: self.load())
        ttk.Button(
            bar, text="Cari", style="Secondary.TButton", command=self.load
        ).pack(side="left", padx=6)
        tk.Label(
            bar, text="Cari berdasarkan nama, email, atau telepon.",
            font=(FONT, 8), bg=BG, fg=MUTED,
        ).pack(side="right")

        card = Card(self.body)
        card.pack(fill="both", expand=True)
        self.table = DataTable(
            card,
            columns=[
                {"key": "id_konsumen", "heading": "ID", "width": 50,
                 "anchor": "center", "stretch": False},
                {"key": "nama_konsumen", "heading": "Nama", "width": 190},
                {"key": "email_konsumen", "heading": "Email", "width": 210},
                {"key": "telepon_konsumen", "heading": "Telepon", "width": 140},
                {"key": "jumlah_transaksi", "heading": "Transaksi", "width": 85,
                 "anchor": "center"},
                {"key": "total_belanja", "heading": "Total Belanja", "width": 130,
                 "anchor": "e", "format": lambda row: rupiah(row["total_belanja"])},
            ],
            height=14,
        )
        self.table.pack(fill="both", expand=True, padx=18, pady=16)
        self.load()

    def load(self) -> None:
        try:
            self.table.set_rows(self.repo.list_all(self.cari_var.get()))
        except psycopg.Error as exc:
            error(self, f"Gagal memuat konsumen:\n{exc}")


class TransaksiTab(BaseTab):
    title = "Riwayat Transaksi"
    subtitle = "Riwayat pembelian urut dari yang terbaru. Atur rentang tanggal untuk memeriksa transaksi."

    def build(self) -> None:
        self.repo = TransaksiRepository(self.db)

        bar = tk.Frame(self.body, bg=BG)
        bar.pack(fill="x", pady=(0, 6))

        tk.Label(
            bar, text="Dari", font=(FONT, 9, "bold"), bg=BG, fg=MUTED,
        ).pack(side="left")
        self.dari_var = tk.StringVar()
        entry_dari = ttk.Entry(bar, textvariable=self.dari_var, width=12)
        entry_dari.pack(side="left", padx=(6, 4), ipady=3)
        tk.Label(
            bar, text="s.d.", font=(FONT, 9), bg=BG, fg=MUTED,
        ).pack(side="left")
        self.sampai_var = tk.StringVar()
        entry_sampai = ttk.Entry(bar, textvariable=self.sampai_var, width=12)
        entry_sampai.pack(side="left", padx=(4, 8), ipady=3)
        entry_dari.bind("<Return>", lambda _event: self.load())
        entry_sampai.bind("<Return>", lambda _event: self.load())

        ttk.Button(
            bar, text="Hari Ini", style="Secondary.TButton",
            command=lambda: self._rentang("hari"),
        ).pack(side="left", padx=(0, 4))
        ttk.Button(
            bar, text="7 Hari", style="Secondary.TButton",
            command=lambda: self._rentang("7hari"),
        ).pack(side="left", padx=(0, 4))
        ttk.Button(
            bar, text="Bulan Ini", style="Secondary.TButton",
            command=lambda: self._rentang("bulan"),
        ).pack(side="left", padx=(0, 4))
        ttk.Button(
            bar, text="Semua", style="Secondary.TButton",
            command=lambda: self._rentang("semua"),
        ).pack(side="left", padx=(0, 8))

        ttk.Button(
            bar, text="Lihat Detail", style="Primary.TButton",
            command=self.detail,
        ).pack(side="right")

        bar2 = tk.Frame(self.body, bg=BG)
        bar2.pack(fill="x", pady=(0, 4))
        self.cari_var = tk.StringVar()
        entry = ttk.Entry(bar2, textvariable=self.cari_var, width=40)
        entry.pack(side="left", ipady=3)
        entry.bind("<Return>", lambda _event: self.load())
        ttk.Button(
            bar2, text="Cari", style="Secondary.TButton", command=self.load
        ).pack(side="left", padx=6)

        self.status_var = tk.StringVar(value="Semua")
        combo = ttk.Combobox(
            bar2, textvariable=self.status_var, state="readonly", width=9,
            values=["Semua", "pending", "lunas", "batal"],
        )
        combo.pack(side="left", padx=(8, 6))
        combo.bind("<<ComboboxSelected>>", lambda _event: self.load())
        ttk.Button(
            bar2, text="Terapkan", style="Secondary.TButton", command=self.load
        ).pack(side="left")

        self.ringkasan_var = tk.StringVar()
        tk.Label(
            bar2, textvariable=self.ringkasan_var, font=(FONT, 9), bg=BG, fg=MUTED,
        ).pack(side="right")

        tk.Label(
            self.body,
            text="Isi tanggal berformat DD-MM-YYYY. Kolom cari mencakup nama konsumen, "
                 "nomor transaksi, dan tanggal/jam.",
            font=(FONT, 8), bg=BG, fg=MUTED,
        ).pack(anchor="w", pady=(0, 10))

        card = Card(self.body)
        card.pack(fill="both", expand=True)
        self.table = DataTable(
            card,
            columns=[
                {"key": "id_transaksi", "heading": "No.", "width": 55,
                 "anchor": "center", "stretch": False},
                {"key": "tanggal_transaksi", "heading": "Tanggal", "width": 100,
                 "format": lambda row: _tanggal_saja(row["tanggal_transaksi"])},
                {"key": "jam", "heading": "Jam", "width": 65, "anchor": "center",
                 "format": lambda row: _jam_saja(row["tanggal_transaksi"])},
                {"key": "nama_konsumen", "heading": "Konsumen", "width": 200},
                {"key": "total_harga", "heading": "Total", "width": 130, "anchor": "e",
                 "format": lambda row: rupiah(row["total_harga"])},
                {"key": "status_transaksi", "heading": "Status", "width": 95,
                 "format": lambda row: _status_transaksi(row["status_transaksi"])},
            ],
            height=15,
            on_double=self.detail,
        )
        self.table.pack(fill="both", expand=True, padx=18, pady=16)
        self.load()

    def _rentang(self, pilihan: str) -> None:
        hari_ini = date.today()
        if pilihan == "hari":
            teks = hari_ini.strftime("%d-%m-%Y")
            self.dari_var.set(teks)
            self.sampai_var.set(teks)
        elif pilihan == "7hari":
            self.dari_var.set((hari_ini - timedelta(days=6)).strftime("%d-%m-%Y"))
            self.sampai_var.set(hari_ini.strftime("%d-%m-%Y"))
        elif pilihan == "bulan":
            self.dari_var.set(hari_ini.replace(day=1).strftime("%d-%m-%Y"))
            self.sampai_var.set(hari_ini.strftime("%d-%m-%Y"))
        else:
            self.dari_var.set("")
            self.sampai_var.set("")
        self.load()

    def load(self) -> None:
        status = "" if self.status_var.get() == "Semua" else self.status_var.get()
        try:
            dari = _parse_tanggal(self.dari_var.get(), "Tanggal awal")
            sampai = _parse_tanggal(self.sampai_var.get(), "Tanggal akhir")
            if dari and sampai and dari > sampai:
                raise ValueError("Tanggal awal tidak boleh melewati tanggal akhir.")
            rows = self.repo.list_all(status, self.cari_var.get(), dari, sampai)
        except (ValueError, psycopg.Error) as exc:
            error(self, f"Gagal memuat transaksi:\n{exc}")
            return
        self.table.set_rows(rows)
        total = sum((row["total_harga"] or 0) for row in rows)
        self.ringkasan_var.set(
            f"{len(rows)} transaksi  •  Total {rupiah(total)}"
        )

    def detail(self) -> None:
        row = self.table.selected()
        if row is None:
            info(self, "Pilih transaksi terlebih dahulu.")
            return
        data = self.repo.get_detail(row["id_transaksi"])
        if data:
            TransaksiDetailDialog(self, data)


class TransaksiDetailDialog(tk.Toplevel):
    def __init__(self, parent, data: dict) -> None:
        super().__init__(parent.winfo_toplevel())
        transaksi = data["transaksi"]
        self.title(f"Detail Transaksi #{transaksi['id_transaksi']}")
        self.configure(bg=CARD)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        header = tk.Frame(self, bg="#141414", padx=24, pady=18)
        header.pack(fill="x")
        tk.Label(
            header, text=f"Transaksi #{transaksi['id_transaksi']}",
            font=(FONT, 14, "bold"), bg="#141414", fg="white",
        ).pack(anchor="w")
        tk.Label(
            header,
            text=f"{tanggal(transaksi['tanggal_transaksi'])}  -  "
                 f"Status: {_status_transaksi(transaksi['status_transaksi'])}",
            font=(FONT, 9), bg="#141414", fg="#C9C9C9",
        ).pack(anchor="w", pady=(2, 0))

        info_frame = tk.Frame(self, bg=CARD, padx=24, pady=14)
        info_frame.pack(fill="x")
        baris = [
            ("Konsumen", transaksi["nama_konsumen"]),
            ("Email", transaksi["email_konsumen"]),
            ("Telepon", transaksi["telepon_konsumen"]),
            ("Total", rupiah(transaksi["total_harga"])),
        ]
        for index, (label, nilai) in enumerate(baris):
            tk.Label(
                info_frame, text=label, font=(FONT, 9), bg=CARD, fg=MUTED,
            ).grid(row=index // 2, column=(index % 2) * 2, sticky="w", pady=2)
            tk.Label(
                info_frame, text=nilai, font=(FONT, 9, "bold"), bg=CARD, fg=TEXT,
            ).grid(row=index // 2, column=(index % 2) * 2 + 1, sticky="w", padx=(6, 30))

        tk.Label(
            self, text="Rincian Barang", font=(FONT, 11, "bold"), bg=CARD, fg=TEXT
        ).pack(anchor="w", padx=24, pady=(6, 6))
        table = DataTable(
            self,
            columns=[
                {"key": "kode_sku", "heading": "SKU", "width": 100, "stretch": False},
                {"key": "nama_produk", "heading": "Produk", "width": 210},
                {"key": "harga_satuan", "heading": "Harga", "width": 100, "anchor": "e",
                 "format": lambda row: rupiah(row["harga_satuan"])},
                {"key": "jumlah_beli", "heading": "Qty", "width": 50, "anchor": "center"},
                {"key": "subtotal", "heading": "Subtotal", "width": 110, "anchor": "e",
                 "format": lambda row: rupiah(row["subtotal"])},
            ],
            height=6,
        )
        table.pack(fill="both", expand=True, padx=24)
        table.set_rows(data["items"])

        pembayaran = data["pembayaran"]
        pay_frame = tk.Frame(self, bg="#F7F7F7", padx=24, pady=12)
        pay_frame.pack(fill="x", pady=(14, 0))
        if pembayaran:
            teks = (
                f"Pembayaran {pembayaran['jenis_pembayaran']}  -  "
                f"{pembayaran['no_pembayaran']}  -  "
                f"{rupiah(pembayaran['jumlah_pembayaran'])}  -  "
                f"{tanggal(pembayaran['tanggal_pembayaran'])}"
            )
        else:
            teks = "Belum ada pembayaran untuk transaksi ini."
        tk.Label(
            pay_frame, text=teks, font=(FONT, 9), bg="#F7F7F7", fg=TEXT,
            wraplength=560, justify="left",
        ).pack(anchor="w")

        buttons = tk.Frame(self, bg=CARD, padx=24, pady=14)
        buttons.pack(fill="x")
        ttk.Button(
            buttons, text="Tutup", style="Primary.TButton", command=self.destroy
        ).pack(side="right")

        self.update_idletasks()
        parent_top = parent.winfo_toplevel()
        x = parent_top.winfo_rootx() + (parent_top.winfo_width() - self.winfo_width()) // 2
        y = parent_top.winfo_rooty() + max(
            0, (parent_top.winfo_height() - self.winfo_height()) // 2
        )
        self.geometry(f"+{x}+{y}")


class KeluhanTab(BaseTab):
    title = "Keluhan Pelanggan"
    subtitle = "Tindak lanjuti keluhan yang masuk dari konsumen."

    def build(self) -> None:
        self.repo = KeluhanRepository(self.db)

        bar = tk.Frame(self.body, bg=BG)
        bar.pack(fill="x", pady=(0, 10))
        ttk.Button(
            bar, text="Lihat Detail", style="Secondary.TButton",
            command=self.lihat,
        ).pack(side="right")
        ttk.Button(
            bar, text="Proses", style="Secondary.TButton", command=self.proses
        ).pack(side="right", padx=(0, 6))
        ttk.Button(
            bar, text="Selesaikan", style="Primary.TButton",
            command=self.selesai,
        ).pack(side="right", padx=(0, 6))

        card = Card(self.body)
        card.pack(fill="both", expand=True)
        self.table = DataTable(
            card,
            columns=[
                {"key": "id_form", "heading": "ID", "width": 50,
                 "anchor": "center", "stretch": False},
                {"key": "tanggal_keluhan", "heading": "Tanggal", "width": 150,
                 "format": lambda row: tanggal(row["tanggal_keluhan"])},
                {"key": "jenis_kendala", "heading": "Jenis Kendala", "width": 170},
                {"key": "nama_konsumen", "heading": "Konsumen", "width": 170},
                {"key": "status_keluhan", "heading": "Status", "width": 100},
                {"key": "nama_admin", "heading": "Ditangani", "width": 140,
                 "format": lambda row: row["nama_admin"] or "-"},
            ],
            height=14,
            on_double=self.lihat,
        )
        self.table.pack(fill="both", expand=True, padx=18, pady=16)
        self.load()

    def load(self) -> None:
        try:
            self.table.set_rows(self.repo.list_all())
        except psycopg.Error as exc:
            error(self, f"Gagal memuat keluhan:\n{exc}")

    def _pilih(self) -> dict | None:
        row = self.table.selected()
        if row is None:
            info(self, "Pilih keluhan terlebih dahulu.")
        return row

    def lihat(self) -> None:
        row = self._pilih()
        if row is None:
            return
        dialog = tk.Toplevel(self)
        dialog.title(f"Keluhan #{row['id_form']}")
        dialog.configure(bg=CARD)
        dialog.resizable(False, False)
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()

        tk.Label(
            dialog, text=row["jenis_kendala"], font=(FONT, 13, "bold"),
            bg=CARD, fg=TEXT,
        ).pack(anchor="w", padx=24, pady=(20, 4))
        tk.Label(
            dialog,
            text=f"{row['nama_konsumen']}  -  {tanggal(row['tanggal_keluhan'])}  -  "
                 f"Status: {row['status_keluhan']}",
            font=(FONT, 9), bg=CARD, fg=MUTED,
        ).pack(anchor="w", padx=24)
        body = tk.Text(
            dialog, width=56, height=7, font=(FONT, 10), bg="#F7F7F7",
            relief="flat", padx=12, pady=10, wrap="word",
        )
        body.insert("1.0", row["deskripsi_keluhan"] or "-")
        body.configure(state="disabled")
        body.pack(padx=24, pady=14)
        ttk.Button(
            dialog, text="Tutup", style="Primary.TButton", command=dialog.destroy
        ).pack(anchor="e", padx=24, pady=(0, 18))
        dialog.geometry(
            f"+{self.winfo_toplevel().winfo_rootx() + 180}"
            f"+{self.winfo_toplevel().winfo_rooty() + 120}"
        )

    def _ubah(self, status: str) -> None:
        row = self._pilih()
        if row is None:
            return
        if row["status_keluhan"] == status:
            info(self, f"Keluhan sudah berstatus {status}.")
            return
        try:
            self.repo.update_status(row["id_form"], status, self.session["id_admin"])
        except (psycopg.Error, ValueError) as exc:
            error(self, f"Gagal mengubah keluhan:\n{exc}")
            return
        self.load()

    def proses(self) -> None:
        self._ubah("diproses")

    def selesai(self) -> None:
        self._ubah("selesai")


class AdminTab(BaseTab):
    title = "Akun Admin"
    subtitle = "Admin yang terdaftar untuk mengakses panel pengelolaan."

    def build(self) -> None:
        self.repo = AdminRepository(self.db)

        bar = tk.Frame(self.body, bg=BG)
        bar.pack(fill="x", pady=(0, 10))
        ttk.Button(
            bar, text="+ Tambah Admin", style="Primary.TButton",
            command=self.tambah,
        ).pack(side="right")
        ttk.Button(
            bar, text="Hapus Admin", style="Danger.TButton",
            command=self.hapus,
        ).pack(side="right", padx=(0, 6))
        tk.Label(
            bar, text="Kelola akun pengelola toko Algomart.",
            font=(FONT, 8), bg=BG, fg=MUTED,
        ).pack(side="left")

        card = Card(self.body)
        card.pack(fill="both", expand=True)
        self.table = DataTable(
            card,
            columns=[
                {"key": "id_admin", "heading": "ID", "width": 55,
                 "anchor": "center", "stretch": False},
                {"key": "nama_admin", "heading": "Nama Admin", "width": 260},
                {"key": "email_admin", "heading": "Email", "width": 300},
            ],
            height=12,
        )
        self.table.pack(fill="both", expand=True, padx=18, pady=16)
        self.load()

    def load(self) -> None:
        try:
            self.table.set_rows(self.repo.list_all())
        except psycopg.Error as exc:
            error(self, f"Gagal memuat akun admin:\n{exc}")

    def tambah(self) -> None:
        def simpan(values: dict) -> None:
            nama = values["nama"].strip()
            email = values["email"].strip().lower()
            if not nama:
                raise ValueError("Nama admin wajib diisi.")
            if not is_valid_email(email):
                raise ValueError("Format email tidak valid.")
            sandi = values["sandi"]
            if len(sandi) < 8:
                raise ValueError("Kata sandi minimal 8 karakter.")
            if sandi != values["konfirmasi"]:
                raise ValueError("Konfirmasi kata sandi tidak sama.")
            passcode = values["passcode"].strip()
            validate_passcode(passcode)
            if passcode != values["passcode_konfirmasi"].strip():
                raise ValueError("Konfirmasi passcode tidak sama.")
            try:
                self.repo.create(nama, email, sandi, passcode)
            except psycopg.errors.UniqueViolation as exc:
                raise ValueError("Email sudah dipakai admin lain.") from exc
            except psycopg.Error as exc:
                raise ValueError(f"Gagal menyimpan admin: {exc}") from exc

        fields = [
            {"name": "nama", "label": "Nama Admin", "default": ""},
            {"name": "email", "label": "Email", "default": ""},
            {"name": "sandi", "label": "Kata Sandi (min. 8 karakter)", "kind": "password"},
            {"name": "konfirmasi", "label": "Konfirmasi Kata Sandi", "kind": "password"},
            {"name": "passcode", "label": "Passcode Admin (min. 6 karakter)",
             "kind": "password"},
            {"name": "passcode_konfirmasi", "label": "Konfirmasi Passcode",
             "kind": "password"},
        ]
        hasil = FormDialog(
            self, "Tambah Akun Admin", fields, validator=simpan,
            submit_text="Tambah Admin",
        ).show()
        if hasil:
            self.load()

    def hapus(self) -> None:
        row = self.table.selected()
        if row is None:
            info(self, "Pilih akun admin yang ingin dihapus.")
            return
        if row["id_admin"] == self.session["id_admin"]:
            error(self, "Tidak bisa menghapus akun yang sedang dipakai.")
            return
        if not konfirmasi(
            self,
            f"Hapus akun admin {row['nama_admin']} ({row['email_admin']})?",
        ):
            return
        try:
            self.repo.delete(row["id_admin"])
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
        self.load()
