"""Uji cepat Algomart: koneksi database, login admin, dan semua layar GUI.

Jalankan: python uji_aplikasi.py
"""

from __future__ import annotations

import time
from datetime import date, timedelta

from database import Database
from repositories import (
    AdminRepository,
    KeluhanRepository,
    ProdukRepository,
    TransaksiRepository,
)
from services import AuthError, AuthService


ADMIN_UJI_EMAIL = "uji.akun@algomart.test"
ADMIN_UJI_SANDI = "rahasia123"
ADMIN_UJI_PASSCODE = "483920"


def siapkan_admin_uji(db: Database) -> int:
    """Akun sementara agar pengujian tidak bergantung pada data pengguna."""
    repo = AdminRepository(db)
    row = repo.find_by_email(ADMIN_UJI_EMAIL)
    if row:
        repo.set_password(row["id_admin"], ADMIN_UJI_SANDI)
        repo.set_passcode(row["id_admin"], ADMIN_UJI_PASSCODE)
        return row["id_admin"]
    return repo.create("Admin Uji", ADMIN_UJI_EMAIL, ADMIN_UJI_SANDI, ADMIN_UJI_PASSCODE)


def uji_database() -> Database:
    db = Database()
    produk = ProdukRepository(db).list_all()
    assert len(produk) >= 5, "Data produk contoh tidak lengkap."
    print(f"[OK] Database PostgreSQL {db.server_version()} - {len(produk)} produk")
    return db


def uji_login(db: Database) -> dict:
    auth = AuthService(db)
    session = auth.login(ADMIN_UJI_EMAIL, ADMIN_UJI_SANDI, ADMIN_UJI_PASSCODE)
    print(f"[OK] Login admin berhasil: {session['nama_admin']}")
    for salah in (
        (ADMIN_UJI_SANDI, "000000"),
        ("salah", ADMIN_UJI_PASSCODE),
        (ADMIN_UJI_SANDI, ""),
    ):
        try:
            auth.login(ADMIN_UJI_EMAIL, *salah)
        except AuthError:
            pass
        else:
            raise AssertionError(f"Login dengan kredensial salah {salah} harus ditolak.")
    print("[OK] Kata sandi atau passcode salah ditolak")
    return session


def uji_gui(db: Database, session: dict) -> None:
    from app import AlgomartApp

    app = AlgomartApp()
    app.update()
    layar = app.container.winfo_children()[0]
    assert layar.__class__.__name__ == "UserShopScreen", (
        "Aplikasi harus langsung membuka mode pengguna."
    )
    layar.buka_profil()
    app.update()
    assert layar._popup is not None and layar._popup.winfo_exists()
    popup = layar._popup
    popup.event_generate("<Button-1>", x=popup.winfo_width() + 40, y=20)
    app.update()
    assert layar._popup is None, "Klik di luar menu profil harus menutup menu."
    layar.buka_mode_admin()
    login = None
    for _ in range(40):
        app.update()
        time.sleep(0.02)
        kandidat = app.container.winfo_children()[0]
        if kandidat.__class__.__name__ == "AdminLoginScreen":
            login = kandidat
            break
    assert login is not None, "Menu profil harus membuka layar login admin."
    assert not hasattr(app, "admin_passcode"), "Passcode aplikasi global harus dihapus."
    login.entry_email.focus_set()
    app.update()
    for keysym in ("r", "i", "n", "a"):
        login.entry_email.event_generate("<KeyPress>", keysym=keysym, when="now")
    app.update()
    assert login.email_var.get() == "rina", "Kolom email login harus bisa diketik."
    login.email_var.set("")
    print("[OK] Mode pengguna langsung terbuka; login admin bisa diisi")

    app.withdraw()
    app.update()
    app.show_admin_login()
    app.update()
    panel = app.show_admin_panel(session)
    app.update()
    for key in ("produk", "supplier", "konsumen", "transaksi", "keluhan", "akun", "dashboard"):
        panel.show_tab(key)
        app.update()
    app.destroy()
    print("[OK] Semua layar GUI berhasil dibuka")


def uji_edit_produk(session: dict) -> None:
    from app import AlgomartApp
    from ui.admin_tabs import ProdukTab

    app = AlgomartApp()
    app.withdraw()
    app.update()
    panel = app.show_admin_panel(session)
    panel.show_tab("produk")
    app.update()
    tab = panel.content.winfo_children()[0]
    assert isinstance(tab, ProdukTab)

    supplier = tab.supplier_repo.list_all()[0]
    admin = tab.admin_repo.list_all()[0]
    dasar = {
        "kode_sku": "uji-edit-001",
        "nama_produk": "Produk Uji Edit",
        "harga_produk": "12.500",
        "jumlah_stok": "7",
        "id_supplier": str(supplier["id_supplier"]),
        "id_admin": str(admin["id_admin"]),
    }
    try:
        tab.repo.create(**tab._parse(dasar))
        ubah = dict(
            dasar,
            nama_produk="Produk Uji Edit Baru",
            harga_produk="15000",
            jumlah_stok="9",
        )
        tab.repo.update(**tab._parse(ubah))
        hasil = tab.repo.get("UJI-EDIT-001")
        assert hasil["nama_produk"] == "Produk Uji Edit Baru"
        assert int(hasil["harga_produk"]) == 15000
        assert hasil["jumlah_stok"] == 9
    finally:
        tab.repo.delete("UJI-EDIT-001")
        app.destroy()
    print("[OK] Tambah dan edit produk tersimpan ke database")


def uji_hapus_admin(db: Database, session: dict) -> None:
    from app import AlgomartApp
    from ui import admin_tabs

    repo = AdminRepository(db)
    email = "uji.hapus@algomart.test"
    lama = repo.find_by_email(email)
    if lama:
        repo.delete(lama["id_admin"])
    id_admin = repo.create("Admin Hapus Uji", email, "rahasia123", "998877")

    app = AlgomartApp()
    app.withdraw()
    app.update()
    panel = app.show_admin_panel(session)
    panel.show_tab("akun")
    app.update()
    tab = panel.content.winfo_children()[0]
    tab.load()
    app.update()

    index = next(
        i for i, row in enumerate(tab.table._rows) if row["id_admin"] == id_admin
    )
    tab.table.tree.selection_set(str(index))
    asli_konfirmasi = admin_tabs.konfirmasi
    admin_tabs.konfirmasi = lambda *args, **kwargs: True
    try:
        tab.hapus()
    finally:
        admin_tabs.konfirmasi = asli_konfirmasi
        app.destroy()
    assert repo.find_by_email(email) is None
    print("[OK] Hapus akun admin dari panel admin berfungsi")


def uji_passcode_admin(db: Database) -> None:
    repo = AdminRepository(db)
    auth = AuthService(db)
    email = "uji.passcode@algomart.test"
    lama = repo.find_by_email(email)
    if lama:
        repo.delete(lama["id_admin"])
    id_admin = repo.create("Admin Passcode Uji", email, "rahasia123", "111222")
    try:
        auth.login(email, "rahasia123", "111222")
        try:
            auth.login(email, "rahasia123", "333444")
        except AuthError:
            pass
        else:
            raise AssertionError("Passcode lama/salah harus ditolak.")

        repo.set_passcode(id_admin, "555666")
        try:
            auth.login(email, "rahasia123", "111222")
        except AuthError:
            pass
        else:
            raise AssertionError("Passcode lama harus tidak berlaku setelah diubah.")
        auth.login(email, "rahasia123", "555666")

        row = repo.find_by_email(email)
        assert row["passcode_hash"].startswith("pbkdf2_sha256$"), (
            "Passcode harus disimpan sebagai hash PBKDF2."
        )
        assert "555666" not in row["passcode_hash"]
    finally:
        repo.delete(id_admin)
    print("[OK] Passcode per akun tersimpan sebagai hash dan bisa diganti")


def uji_form_keluhan(db: Database) -> None:
    from app import AlgomartApp

    repro = KeluhanRepository(db)
    email = "uji.keluhan@algomart.test"

    def bersihkan() -> None:
        with db.connect() as conn:
            conn.execute(
                "DELETE FROM keluhan_pelanggan WHERE id_konsumen IN "
                "(SELECT id_konsumen FROM konsumen WHERE email_konsumen = %s)",
                (email,),
            )
            conn.execute(
                "DELETE FROM konsumen WHERE email_konsumen = %s", (email,)
            )

    bersihkan()
    app = AlgomartApp()
    app.withdraw()
    app.update()
    layar = app.container.winfo_children()[0]
    assert layar.__class__.__name__ == "UserShopScreen"
    try:
        layar._simpan_keluhan(
            {
                "nama": "Konsumen Uji Keluhan",
                "email": email,
                "telepon": "08900011122",
                "jenis": "Lainnya",
                "deskripsi": "Keluhan otomatis dari uji aplikasi.",
            }
        )
        terkirim = layar._keluhan_terkirim
        try:
            layar._simpan_keluhan(
                {
                    "nama": "Konsumen Uji Keluhan",
                    "email": "bukan-email",
                    "telepon": "08900011122",
                    "jenis": "Lainnya",
                    "deskripsi": "Harus ditolak.",
                }
            )
        except ValueError:
            salah_ditolak = True
        else:
            salah_ditolak = False
    finally:
        app.destroy()
    assert terkirim, "Keluhan valid harus tersimpan."
    assert salah_ditolak, "Email tidak valid harus ditolak."
    rows = [
        row for row in repro.list_all()
        if row["nama_konsumen"] == "Konsumen Uji Keluhan"
    ]
    assert rows and rows[0]["status_keluhan"] == "baru"
    bersihkan()
    print("[OK] Form keluhan pengguna tersimpan sebagai status baru")


def uji_filter_transaksi(db: Database) -> None:
    repo = TransaksiRepository(db)
    hari_ini = date.today()
    semua = repo.list_all()
    assert semua, "Data transaksi contoh tidak ada."
    rentang = repo.list_all(dari=hari_ini, sampai=hari_ini)
    assert all(row["tanggal_transaksi"].date() == hari_ini for row in rentang)
    kosong = repo.list_all(
        dari=hari_ini + timedelta(days=365),
        sampai=hari_ini + timedelta(days=400),
    )
    assert kosong == [], "Rentang tanpa transaksi harus kosong."
    kata = semua[0]["nama_konsumen"].split()[0]
    hasil_cari = repo.list_all(cari=kata)
    assert any(row["id_transaksi"] == semua[0]["id_transaksi"] for row in hasil_cari)
    print("[OK] Riwayat transaksi: filter tanggal, rentang kosong, dan pencarian nama")


def uji_dialog_produk(session: dict) -> None:
    from app import AlgomartApp
    from ui.admin_tabs import ProdukFormDialog, ProdukTab

    app = AlgomartApp()
    app.withdraw()
    app.update()
    panel = app.show_admin_panel(session)
    panel.show_tab("produk")
    app.update()
    tab = panel.content.winfo_children()[0]
    assert isinstance(tab, ProdukTab)

    dialog = ProdukFormDialog(
        tab, "Uji Supplier", tab.supplier_repo, tab.admin_repo,
        validator=lambda values: None,
    )
    app.update()
    assert dialog.list_supplier.size() >= 1, "Daftar supplier harus tampil."
    supplier = tab.supplier_repo.list_all()[0]
    dialog.supplier_var.set(supplier["nama_supplier"].upper())
    app.update()
    assert dialog.list_supplier.size() == 1
    dialog.list_supplier.selection_set(0)
    dialog._pilih_supplier()
    assert dialog.supplier_id == supplier["id_supplier"]
    dialog.destroy()
    app.destroy()
    print("[OK] Form produk memakai pencarian supplier dinamis")


def uji_buat_admin() -> None:
    from buat_admin import BuatAdminApp

    app = BuatAdminApp()
    app.withdraw()
    app.update()
    assert app.table.count() >= 2, "Daftar admin tidak termuat."
    app.destroy()
    print("[OK] Aplikasi terpisah pembuat akun admin berhasil dibuka")


def main() -> None:
    db = uji_database()
    id_admin_uji = siapkan_admin_uji(db)
    try:
        session = uji_login(db)
        uji_gui(db, session)
        uji_edit_produk(session)
        uji_dialog_produk(session)
        uji_form_keluhan(db)
        uji_filter_transaksi(db)
        uji_hapus_admin(db, session)
        uji_passcode_admin(db)
        uji_buat_admin()
    finally:
        AdminRepository(db).delete(id_admin_uji)
    print("Semua pengujian selesai.")


if __name__ == "__main__":
    main()
