"""Repository: semua query SQL Algomart dikelompokkan per entitas."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from auth import hash_password
from database import Database


class SupplierRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def list_all(self) -> list[dict[str, Any]]:
        return self.db.fetch_all("SELECT * FROM supplier ORDER BY id_supplier")

    def create(self, nama: str, alamat: str, kontak: str) -> int:
        row = self.db.fetch_one(
            "INSERT INTO supplier (nama_supplier, alamat_supplier, kontak_supplier) "
            "VALUES (%s, %s, %s) RETURNING id_supplier",
            (nama, alamat, kontak),
        )
        return row["id_supplier"]

    def update(self, id_supplier: int, nama: str, alamat: str, kontak: str) -> None:
        self.db.execute(
            "UPDATE supplier SET nama_supplier = %s, alamat_supplier = %s, "
            "kontak_supplier = %s WHERE id_supplier = %s",
            (nama, alamat, kontak, id_supplier),
        )

    def delete(self, id_supplier: int) -> None:
        self.db.execute("DELETE FROM supplier WHERE id_supplier = %s", (id_supplier,))


class ProdukRepository:
    BASE_SELECT = (
        "SELECT p.kode_sku, p.nama_produk, p.harga_produk, p.jumlah_stok, "
        "p.id_supplier, p.id_admin, s.nama_supplier, a.nama_admin "
        "FROM produk p "
        "JOIN supplier s ON s.id_supplier = p.id_supplier "
        "JOIN administrator a ON a.id_admin = p.id_admin "
    )

    def __init__(self, db: Database) -> None:
        self.db = db

    def list_all(self, cari: str = "") -> list[dict[str, Any]]:
        keyword = f"%{cari.strip()}%"
        return self.db.fetch_all(
            self.BASE_SELECT
            + "WHERE p.nama_produk ILIKE %s OR p.kode_sku ILIKE %s "
            "ORDER BY p.nama_produk",
            (keyword, keyword),
        )

    def get(self, kode_sku: str) -> dict[str, Any] | None:
        return self.db.fetch_one(self.BASE_SELECT + "WHERE p.kode_sku = %s", (kode_sku,))

    def create(
        self,
        kode_sku: str,
        nama: str,
        harga: float,
        stok: int,
        id_supplier: int,
        id_admin: int,
    ) -> None:
        self.db.execute(
            "INSERT INTO produk (kode_sku, nama_produk, harga_produk, jumlah_stok, "
            "id_supplier, id_admin) VALUES (%s, %s, %s, %s, %s, %s)",
            (kode_sku, nama, harga, stok, id_supplier, id_admin),
        )

    def update(
        self,
        kode_sku: str,
        nama: str,
        harga: float,
        stok: int,
        id_supplier: int,
        id_admin: int,
    ) -> None:
        self.db.execute(
            "UPDATE produk SET nama_produk = %s, harga_produk = %s, jumlah_stok = %s, "
            "id_supplier = %s, id_admin = %s WHERE kode_sku = %s",
            (nama, harga, stok, id_supplier, id_admin, kode_sku),
        )

    def delete(self, kode_sku: str) -> None:
        self.db.execute("DELETE FROM produk WHERE kode_sku = %s", (kode_sku,))

    def tambah_stok(self, kode_sku: str, jumlah: int) -> None:
        self.db.execute(
            "UPDATE produk SET jumlah_stok = jumlah_stok + %s WHERE kode_sku = %s",
            (jumlah, kode_sku),
        )

    def stok_menipis(self, batas: int = 5, limit: int = 8) -> list[dict[str, Any]]:
        return self.db.fetch_all(
            "SELECT kode_sku, nama_produk, jumlah_stok FROM produk "
            "WHERE jumlah_stok <= %s ORDER BY jumlah_stok ASC, nama_produk LIMIT %s",
            (batas, limit),
        )


class AdminRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def list_all(self) -> list[dict[str, Any]]:
        return self.db.fetch_all(
            "SELECT id_admin, nama_admin, email_admin FROM administrator "
            "ORDER BY id_admin"
        )

    def find_by_email(self, email: str) -> dict[str, Any] | None:
        return self.db.fetch_one(
            "SELECT id_admin, nama_admin, email_admin, kata_sandi, passcode_hash "
            "FROM administrator WHERE lower(email_admin) = lower(%s)",
            (email,),
        )

    def create(self, nama: str, email: str, password: str, passcode: str) -> int:
        row = self.db.fetch_one(
            "INSERT INTO administrator (nama_admin, email_admin, kata_sandi, passcode_hash) "
            "VALUES (%s, %s, %s, %s) RETURNING id_admin",
            (nama, email, hash_password(password), hash_password(passcode)),
        )
        return row["id_admin"]

    def set_passcode(self, id_admin: int, passcode: str) -> None:
        self.db.execute(
            "UPDATE administrator SET passcode_hash = %s WHERE id_admin = %s",
            (hash_password(passcode), id_admin),
        )

    def set_password(self, id_admin: int, password: str) -> None:
        self.db.execute(
            "UPDATE administrator SET kata_sandi = %s WHERE id_admin = %s",
            (hash_password(password), id_admin),
        )

    def delete(self, id_admin: int) -> None:
        row = self.db.fetch_one("SELECT COUNT(*) AS jumlah FROM administrator")
        if row and row["jumlah"] <= 1:
            raise ValueError("Minimal satu akun admin harus tersisa.")
        self.db.execute("DELETE FROM administrator WHERE id_admin = %s", (id_admin,))


class KonsumenRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def list_all(self, cari: str = "") -> list[dict[str, Any]]:
        keyword = f"%{cari.strip()}%"
        return self.db.fetch_all(
            "SELECT k.id_konsumen, k.nama_konsumen, k.email_konsumen, "
            "k.telepon_konsumen, COUNT(t.id_transaksi) AS jumlah_transaksi, "
            "COALESCE(SUM(CASE WHEN t.status_transaksi = 'lunas' "
            "THEN t.total_harga END), 0) AS total_belanja "
            "FROM konsumen k "
            "LEFT JOIN transaksi t ON t.id_konsumen = k.id_konsumen "
            "WHERE k.nama_konsumen ILIKE %s OR k.email_konsumen ILIKE %s "
            "OR k.telepon_konsumen ILIKE %s "
            "GROUP BY k.id_konsumen "
            "ORDER BY k.id_konsumen",
            (keyword, keyword, keyword),
        )


class TransaksiRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def list_all(
        self,
        status: str = "",
        cari: str = "",
        dari: date | None = None,
        sampai: date | None = None,
    ) -> list[dict[str, Any]]:
        conditions = []
        params: list[Any] = []
        if status:
            conditions.append("t.status_transaksi = %s")
            params.append(status)
        if dari is not None:
            conditions.append("t.tanggal_transaksi >= %s")
            params.append(dari)
        if sampai is not None:
            conditions.append("t.tanggal_transaksi < %s")
            params.append(sampai + timedelta(days=1))
        if cari.strip():
            keyword = f"%{cari.strip()}%"
            conditions.append(
                "(t.id_transaksi::text ILIKE %s OR k.nama_konsumen ILIKE %s "
                "OR to_char(t.tanggal_transaksi, 'DD-MM-YYYY HH24:MI') ILIKE %s)"
            )
            params.extend([keyword, keyword, keyword])
        where = "WHERE " + " AND ".join(conditions) if conditions else ""
        return self.db.fetch_all(
            "SELECT t.id_transaksi, t.tanggal_transaksi, t.total_harga, "
            "t.status_transaksi, k.nama_konsumen "
            "FROM transaksi t JOIN konsumen k ON k.id_konsumen = t.id_konsumen "
            f"{where} ORDER BY t.tanggal_transaksi DESC, t.id_transaksi DESC LIMIT 500",
            tuple(params),
        )

    def get_detail(self, id_transaksi: int) -> dict[str, Any] | None:
        trx = self.db.fetch_one(
            "SELECT t.*, k.nama_konsumen, k.email_konsumen, k.telepon_konsumen "
            "FROM transaksi t JOIN konsumen k ON k.id_konsumen = t.id_konsumen "
            "WHERE t.id_transaksi = %s",
            (id_transaksi,),
        )
        if trx is None:
            return None
        items = self.db.fetch_all(
            "SELECT r.kode_sku, p.nama_produk, r.jumlah_beli, r.harga_satuan, r.subtotal "
            "FROM rincian_transaksi r JOIN produk p ON p.kode_sku = r.kode_sku "
            "WHERE r.id_transaksi = %s ORDER BY r.id_rincian",
            (id_transaksi,),
        )
        pembayaran = self.db.fetch_one(
            "SELECT * FROM pembayaran WHERE id_transaksi = %s", (id_transaksi,)
        )
        return {"transaksi": trx, "items": items, "pembayaran": pembayaran}

    def recent(self, limit: int = 8) -> list[dict[str, Any]]:
        return self.db.fetch_all(
            "SELECT t.id_transaksi, t.tanggal_transaksi, t.total_harga, "
            "t.status_transaksi, k.nama_konsumen "
            "FROM transaksi t JOIN konsumen k ON k.id_konsumen = t.id_konsumen "
            "ORDER BY t.tanggal_transaksi DESC, t.id_transaksi DESC LIMIT %s",
            (limit,),
        )

    def statistik(self) -> dict[str, Any]:
        return self.db.fetch_one(
            "SELECT "
            "(SELECT COUNT(*) FROM produk) AS jumlah_produk, "
            "(SELECT COALESCE(SUM(jumlah_stok), 0) FROM produk) AS total_stok, "
            "(SELECT COUNT(*) FROM produk WHERE jumlah_stok <= 5) AS stok_menipis, "
            "(SELECT COUNT(*) FROM transaksi "
            " WHERE tanggal_transaksi::date = CURRENT_DATE) AS transaksi_hari_ini, "
            "(SELECT COALESCE(SUM(total_harga), 0) FROM transaksi "
            " WHERE status_transaksi = 'lunas') AS total_pendapatan, "
            "(SELECT COALESCE(SUM(total_harga), 0) FROM transaksi "
            " WHERE status_transaksi = 'lunas' "
            " AND tanggal_transaksi::date = CURRENT_DATE) AS pendapatan_hari_ini"
        )


class KeluhanRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def list_all(self) -> list[dict[str, Any]]:
        return self.db.fetch_all(
            "SELECT k.id_form, k.jenis_kendala, k.deskripsi_keluhan, "
            "k.tanggal_keluhan, k.status_keluhan, ko.nama_konsumen, a.nama_admin "
            "FROM keluhan_pelanggan k "
            "JOIN konsumen ko ON ko.id_konsumen = k.id_konsumen "
            "LEFT JOIN administrator a ON a.id_admin = k.id_admin "
            "ORDER BY k.tanggal_keluhan DESC, k.id_form DESC"
        )

    def create(
        self,
        nama: str,
        email: str,
        telepon: str,
        jenis_kendala: str,
        deskripsi: str,
    ) -> None:
        nama = (nama or "").strip()
        email = (email or "").strip().lower()
        telepon = (telepon or "").strip()
        jenis_kendala = (jenis_kendala or "").strip()
        deskripsi = (deskripsi or "").strip()
        if not nama or not email or not telepon:
            raise ValueError("Nama, email, dan telepon wajib diisi.")
        if not jenis_kendala:
            raise ValueError("Jenis kendala wajib dipilih.")
        if not deskripsi:
            raise ValueError("Deskripsi keluhan wajib diisi.")
        with self.db.transaction() as cur:
            cur.execute(
                "SELECT id_konsumen FROM konsumen "
                "WHERE lower(email_konsumen) = lower(%s)",
                (email,),
            )
            konsumen = cur.fetchone()
            if konsumen is None:
                cur.execute(
                    "SELECT id_konsumen FROM konsumen WHERE telepon_konsumen = %s",
                    (telepon,),
                )
                konsumen = cur.fetchone()
            if konsumen is None:
                cur.execute(
                    "INSERT INTO konsumen (nama_konsumen, email_konsumen, telepon_konsumen) "
                    "VALUES (%s, %s, %s) RETURNING id_konsumen",
                    (nama, email, telepon),
                )
                konsumen = cur.fetchone()
            cur.execute(
                "INSERT INTO keluhan_pelanggan "
                "(jenis_kendala, deskripsi_keluhan, id_konsumen) "
                "VALUES (%s, %s, %s)",
                (jenis_kendala, deskripsi, konsumen["id_konsumen"]),
            )

    def update_status(self, id_form: int, status: str, id_admin: int | None) -> None:
        if status not in ("baru", "diproses", "selesai"):
            raise ValueError("Status keluhan tidak dikenal.")
        self.db.execute(
            "UPDATE keluhan_pelanggan SET status_keluhan = %s, "
            "id_admin = COALESCE(%s, id_admin) WHERE id_form = %s",
            (status, id_admin, id_form),
        )
