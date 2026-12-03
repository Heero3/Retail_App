"""Logika bisnis Algomart: login admin dan checkout pengguna."""

from __future__ import annotations

from datetime import date
from typing import Any

import psycopg

from auth import is_valid_email, verify_password
from database import Database
from repositories import AdminRepository


class AuthError(Exception):
    """Login admin gagal."""


class CheckoutError(Exception):
    """Checkout pengguna gagal (stok, data pembeli, dll.)."""


class AuthService:
    def __init__(self, db: Database) -> None:
        self.admins = AdminRepository(db)

    def login(self, email: str, password: str, passcode: str) -> dict[str, Any]:
        email = (email or "").strip()
        password = password or ""
        passcode = (passcode or "").strip()
        if not email or not password or not passcode:
            raise AuthError("Email, kata sandi, dan passcode wajib diisi.")
        admin = self.admins.find_by_email(email)
        if not admin or not admin["kata_sandi"]:
            raise AuthError("Email, kata sandi, atau passcode salah.")
        if not verify_password(password, admin["kata_sandi"]):
            raise AuthError("Email, kata sandi, atau passcode salah.")
        if not admin["passcode_hash"]:
            raise AuthError(
                "Akun ini belum memiliki passcode. Atur passcode melalui aplikasi pembuat admin."
            )
        if not verify_password(passcode, admin["passcode_hash"]):
            raise AuthError("Email, kata sandi, atau passcode salah.")
        return {
            "id_admin": admin["id_admin"],
            "nama_admin": admin["nama_admin"],
            "email_admin": admin["email_admin"],
        }


class CheckoutService:
    """Proses belanja pengguna: konsumen, transaksi, rincian, pembayaran, stok."""

    METODE = ("tunai", "transfer", "e-wallet", "kartu")

    def __init__(self, db: Database) -> None:
        self.db = db

    def checkout(
        self,
        cart: dict[str, dict[str, Any]],
        nama: str,
        email: str,
        telepon: str,
        metode: str,
    ) -> dict[str, Any]:
        items = [
            (kode_sku, int(data.get("qty", 0)))
            for kode_sku, data in cart.items()
            if int(data.get("qty", 0)) > 0
        ]
        if not items:
            raise CheckoutError("Keranjang masih kosong. Tambahkan produk dulu.")

        nama = nama.strip()
        email = email.strip().lower()
        telepon = telepon.strip()

        if not nama:
            raise CheckoutError("Nama pembeli wajib diisi.")
        if not is_valid_email(email):
            raise CheckoutError("Format email tidak valid. Contoh: nama@mail.com")
        if not telepon:
            raise CheckoutError("Nomor telepon wajib diisi.")
        if metode not in self.METODE:
            raise CheckoutError("Metode pembayaran tidak valid.")

        try:
            with self.db.transaction() as cur:
                baris: list[tuple[dict[str, Any], int]] = []
                for kode_sku, jumlah in items:
                    cur.execute(
                        "SELECT kode_sku, nama_produk, harga_produk, jumlah_stok "
                        "FROM produk WHERE kode_sku = %s FOR UPDATE",
                        (kode_sku,),
                    )
                    produk = cur.fetchone()
                    if produk is None:
                        raise CheckoutError(f"Produk {kode_sku} tidak ditemukan.")
                    if jumlah > produk["jumlah_stok"]:
                        raise CheckoutError(
                            f"Stok {produk['nama_produk']} tidak cukup. "
                            f"Tersisa {produk['jumlah_stok']}."
                        )
                    baris.append((produk, jumlah))

                cur.execute(
                    "SELECT id_konsumen FROM konsumen "
                    "WHERE lower(email_konsumen) = lower(%s)",
                    (email,),
                )
                konsumen = cur.fetchone()
                if konsumen:
                    id_konsumen = konsumen["id_konsumen"]
                else:
                    cur.execute(
                        "INSERT INTO konsumen (nama_konsumen, email_konsumen, telepon_konsumen) "
                        "VALUES (%s, %s, %s) RETURNING id_konsumen",
                        (nama, email, telepon),
                    )
                    id_konsumen = cur.fetchone()["id_konsumen"]

                cur.execute(
                    "INSERT INTO transaksi (id_konsumen, status_transaksi) "
                    "VALUES (%s, 'pending') RETURNING id_transaksi, tanggal_transaksi",
                    (id_konsumen,),
                )
                transaksi = cur.fetchone()
                id_transaksi = transaksi["id_transaksi"]

                rincian = []
                for produk, jumlah in baris:
                    cur.execute(
                        "INSERT INTO rincian_transaksi "
                        "(id_transaksi, kode_sku, jumlah_beli, harga_satuan) "
                        "VALUES (%s, %s, %s, %s)",
                        (id_transaksi, produk["kode_sku"], jumlah, produk["harga_produk"]),
                    )
                    cur.execute(
                        "UPDATE produk SET jumlah_stok = jumlah_stok - %s "
                        "WHERE kode_sku = %s",
                        (jumlah, produk["kode_sku"]),
                    )
                    rincian.append(
                        {
                            "kode_sku": produk["kode_sku"],
                            "nama_produk": produk["nama_produk"],
                            "jumlah_beli": jumlah,
                            "harga_satuan": produk["harga_produk"],
                            "subtotal": produk["harga_produk"] * jumlah,
                        }
                    )

                cur.execute(
                    "SELECT total_harga FROM transaksi WHERE id_transaksi = %s",
                    (id_transaksi,),
                )
                total = cur.fetchone()["total_harga"]

                cur.execute(
                    "SELECT COUNT(*) AS jumlah FROM pembayaran "
                    "WHERE tanggal_pembayaran::date = CURRENT_DATE"
                )
                urutan = cur.fetchone()["jumlah"] + 1
                no_pembayaran = f"PAY-{date.today():%Y%m%d}-{urutan:04d}"

                cur.execute(
                    "INSERT INTO pembayaran (id_transaksi, no_pembayaran, "
                    "jenis_pembayaran, jumlah_pembayaran) VALUES (%s, %s, %s, %s)",
                    (id_transaksi, no_pembayaran, metode, total),
                )
                cur.execute(
                    "UPDATE transaksi SET status_transaksi = 'lunas' "
                    "WHERE id_transaksi = %s",
                    (id_transaksi,),
                )
        except psycopg.errors.UniqueViolation as exc:
            raise CheckoutError(
                "Email atau nomor telepon sudah dipakai konsumen lain."
            ) from exc
        except psycopg.errors.CheckViolation as exc:
            raise CheckoutError("Data pembeli tidak valid (periksa format email).") from exc

        return {
            "id_transaksi": id_transaksi,
            "tanggal": transaksi["tanggal_transaksi"],
            "nama_konsumen": nama,
            "email": email,
            "telepon": telepon,
            "metode": metode,
            "no_pembayaran": no_pembayaran,
            "total": total,
            "items": rincian,
            "status": "lunas",
        }
