"""Persiapan database Algomart: server portabel, skema, dan data contoh.

Pemakaian:
    python setup_database.py            # siapkan database (aman dijalankan ulang)
    python setup_database.py --reset    # kembalikan data ke contoh awal
    python setup_database.py --stop     # hentikan server PostgreSQL portabel
    python setup_database.py --status   # cek status server
"""

from __future__ import annotations

import sys

from database import (
    ensure_database_ready,
    get_server,
    reset_sample_data,
    stop_portable_server,
)


def main() -> None:
    args = sys.argv[1:]

    if "--stop" in args:
        stop_portable_server()
        print("Server PostgreSQL portabel dihentikan.")
        return

    server = get_server()
    if "--status" in args:
        print(f"Data server : {server.pgdata}")
        print(f"Terinisiasi : {server.initialized}")
        print(f"Berjalan    : {server.port_open()}")
        return

    print("=" * 58)
    print(" ALGOMART - Persiapan Database")
    print("=" * 58)

    if "--reset" in args:
        reset_sample_data(print)
        print("Data dikembalikan ke data contoh awal.")
    else:
        ensure_database_ready(print)

    print("-" * 58)
    print(f" Host     : {server.config['host']}:{server.config['port']}")
    print(f" Database : {server.config['dbname']}")
    print(f" User     : {server.config['user']}")
    print(f" Data     : {server.pgdata}")
    print(" Akun admin contoh (email / kata sandi / passcode):")
    print("   rina@algomart.id / admin123 / 483920")
    print("   budi@algomart.id / admin123 / 715346")
    print("-" * 58)
    print(" Selesai. Buka aplikasi dengan jalankan_algomart.bat")


if __name__ == "__main__":
    main()
