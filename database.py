"""Koneksi PostgreSQL dan pengelolaan server PostgreSQL portabel Algomart.

Aplikasi memakai instance PostgreSQL sendiri di dalam folder proyek
(port 5433) supaya tidak mengganggu server PostgreSQL lain di komputer.
"""

from __future__ import annotations

import configparser
import os
import shutil
import socket
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.ini"
SQL_DIR = BASE_DIR / "sql"

DEFAULTS: dict[str, str] = {
    "host": "localhost",
    "port": "5433",
    "dbname": "algomart",
    "user": "postgres",
    "password": "algomart",
    "pg_bin": "",
    "pgdata": "pgdata",
}

Progress = Callable[[str], None]
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def load_config() -> dict[str, str]:
    values = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        parser = configparser.ConfigParser()
        parser.read(CONFIG_PATH, encoding="utf-8")
        if parser.has_section("postgres"):
            for key in values:
                if parser.has_option("postgres", key):
                    values[key] = parser.get("postgres", key).strip()
    return values


def find_pg_bin(config: dict[str, str]) -> Path:
    candidates: list[Path] = []
    if config["pg_bin"]:
        candidates.append(Path(config["pg_bin"]))
    for root in (Path(r"C:\Program Files\PostgreSQL"), Path(r"C:\Program Files (x86)\PostgreSQL")):
        if root.is_dir():
            version_dirs: list[tuple[int, Path]] = []
            for child in root.iterdir():
                if child.is_dir():
                    try:
                        version_dirs.append((int(child.name), child))
                    except ValueError:
                        continue
            for _, child in sorted(version_dirs, reverse=True):
                candidates.append(child / "bin")
    found = shutil.which("pg_ctl")
    if found:
        candidates.append(Path(found).parent)
    for candidate in candidates:
        if (candidate / "pg_ctl.exe").exists() or (candidate / "pg_ctl").exists():
            return candidate
    raise RuntimeError(
        "PostgreSQL tidak ditemukan. Pasang PostgreSQL, atau isi pg_bin di config.ini."
    )


class PortableServer:
    """Mengelola cluster PostgreSQL yang datanya disimpan di folder proyek."""

    def __init__(self, config: dict[str, str] | None = None) -> None:
        self.config = config or load_config()
        self.bin = find_pg_bin(self.config)
        self.pgdata = (BASE_DIR / self.config["pgdata"]).resolve()
        self.log_file = self.pgdata / "server.log"

    def _exe(self, name: str) -> Path:
        filename = name + ".exe" if os.name == "nt" else name
        return self.bin / filename

    def _run(
        self,
        args: list[Any],
        env: dict[str, str] | None = None,
        timeout: int = 180,
    ) -> subprocess.CompletedProcess:
        return subprocess.run(
            [str(part) for part in args],
            capture_output=True,
            text=True,
            env=env,
            timeout=timeout,
            creationflags=CREATE_NO_WINDOW,
        )

    @property
    def initialized(self) -> bool:
        return (self.pgdata / "PG_VERSION").exists()

    def port_open(self) -> bool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.7)
            return sock.connect_ex((self.config["host"], int(self.config["port"]))) == 0

    def initialize(self, progress: Progress = print) -> None:
        if self.initialized:
            return
        progress("Menyiapkan server PostgreSQL portabel (hanya sekali)...")
        self.pgdata.parent.mkdir(parents=True, exist_ok=True)
        pwfile = BASE_DIR / ".initdb_password"
        pwfile.write_text(self.config["password"] + "\n", encoding="utf-8")
        try:
            result = self._run(
                [
                    self._exe("initdb"),
                    "-D", self.pgdata,
                    "-U", self.config["user"],
                    "-A", "scram-sha-256",
                    "--pwfile", pwfile,
                    "--encoding", "UTF8",
                    "--locale", "C",
                ]
            )
        finally:
            pwfile.unlink(missing_ok=True)
        if result.returncode != 0:
            raise RuntimeError("initdb gagal:\n" + (result.stderr or result.stdout))

    def start(self, progress: Progress = print) -> None:
        if self.port_open():
            return
        if not self.initialized:
            self.initialize(progress)
        progress("Menjalankan server PostgreSQL...")
        self.pgdata.mkdir(parents=True, exist_ok=True)
        result = self._run(
            [
                self._exe("pg_ctl"),
                "-D", self.pgdata,
                "-l", self.log_file,
                "-o", f"-p {self.config['port']}",
                "-w", "-t", "60",
                "start",
            ]
        )
        if not self.port_open():
            raise RuntimeError("Server PostgreSQL gagal dijalankan:\n" + (result.stderr or result.stdout))

    def stop(self) -> None:
        if not self.initialized or not self.port_open():
            return
        self._run(
            [self._exe("pg_ctl"), "-D", self.pgdata, "-m", "fast", "-w", "-t", "30", "stop"]
        )

    def conninfo(self, dbname: str | None = None) -> dict[str, Any]:
        return {
            "host": self.config["host"],
            "port": int(self.config["port"]),
            "dbname": dbname or self.config["dbname"],
            "user": self.config["user"],
            "password": self.config["password"],
            "connect_timeout": 10,
        }

    def ensure_running(self, progress: Progress = print) -> None:
        if not self.initialized:
            self.initialize(progress)
        if not self.port_open():
            self.start(progress)
        self._wait_until_ready()

    def _wait_until_ready(self, timeout: float = 30) -> None:
        deadline = time.time() + timeout
        last_error: Exception | None = None
        while time.time() < deadline:
            try:
                with psycopg.connect(**self.conninfo("postgres")) as conn:
                    conn.execute("SELECT 1")
                return
            except psycopg.Error as exc:
                last_error = exc
                time.sleep(0.4)
        raise RuntimeError(
            f"Tidak bisa terhubung ke PostgreSQL di port {self.config['port']}. "
            f"Lihat log {self.pgdata / 'server.log'}.\n{last_error}"
        )

    def database_exists(self) -> bool:
        with psycopg.connect(**self.conninfo("postgres")) as conn:
            row = conn.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s", (self.config["dbname"],)
            ).fetchone()
        return row is not None

    def has_schema(self) -> bool:
        with psycopg.connect(**self.conninfo()) as conn:
            row = conn.execute("SELECT to_regclass('public.produk')").fetchone()
        return row is not None and row[0] is not None

    def create_database(self) -> None:
        with psycopg.connect(**self.conninfo("postgres"), autocommit=True) as conn:
            conn.execute(
                sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.config["dbname"]))
            )

    def run_sql_file(self, filename: str, progress: Progress = print) -> None:
        env = os.environ.copy()
        env["PGPASSWORD"] = self.config["password"]
        env["PGCLIENTENCODING"] = "UTF8"
        progress(f"Memuat {filename}...")
        result = self._run(
            [
                self._exe("psql"),
                "-h", self.config["host"],
                "-p", self.config["port"],
                "-U", self.config["user"],
                "-d", self.config["dbname"],
                "-v", "ON_ERROR_STOP=1",
                "-q",
                "-f", SQL_DIR / filename,
            ],
            env=env,
        )
        if result.returncode != 0:
            raise RuntimeError(f"Gagal memuat {filename}:\n" + (result.stderr or result.stdout))

    def seed_admin_passwords(self, progress: Progress = print) -> None:
        """Mengisi hash kata sandi & passcode untuk akun admin contoh yang kosong."""
        from auth import hash_password

        accounts = {
            "rina@algomart.id": ("admin123", "483920"),
            "budi@algomart.id": ("admin123", "715346"),
        }
        updated = 0
        with psycopg.connect(**self.conninfo()) as conn:
            with conn.cursor() as cur:
                for email, (password, passcode) in accounts.items():
                    cur.execute(
                        "UPDATE administrator SET kata_sandi = %s "
                        "WHERE email_admin = %s AND kata_sandi = '' RETURNING id_admin",
                        (hash_password(password), email),
                    )
                    cur.execute(
                        "UPDATE administrator SET passcode_hash = %s "
                        "WHERE email_admin = %s AND passcode_hash = ''",
                        (hash_password(passcode), email),
                    )
                    updated += cur.rowcount
        if updated:
            progress("Kata sandi dan passcode admin contoh disiapkan.")

    def ensure_admin_schema(self) -> None:
        """Migrasi kolom passcode_hash untuk database yang dibuat sebelum fitur ini."""
        with psycopg.connect(**self.conninfo()) as conn:
            conn.execute(
                "ALTER TABLE administrator "
                "ADD COLUMN IF NOT EXISTS passcode_hash VARCHAR(255) NOT NULL DEFAULT ''"
            )

    def initialize_database(self, progress: Progress = print) -> None:
        self.ensure_running(progress)
        if not self.database_exists():
            progress("Membuat database algomart...")
            self.create_database()
        if not self.has_schema():
            self.run_sql_file("schema.sql", progress)
            self.run_sql_file("sample_data.sql", progress)
        self.ensure_admin_schema()
        self.seed_admin_passwords(progress)

    def reset_data(self, progress: Progress = print) -> None:
        self.ensure_running(progress)
        if not self.database_exists():
            self.create_database()
        self.run_sql_file("schema.sql", progress)
        self.run_sql_file("sample_data.sql", progress)
        self.seed_admin_passwords(progress)


class Database:
    """Pintu masuk query SQL untuk seluruh aplikasi."""

    def __init__(self, config: dict[str, str] | None = None) -> None:
        self.config = config or load_config()

    def connect(self) -> psycopg.Connection:
        return psycopg.connect(
            host=self.config["host"],
            port=int(self.config["port"]),
            dbname=self.config["dbname"],
            user=self.config["user"],
            password=self.config["password"],
            connect_timeout=10,
        )

    @contextmanager
    def transaction(self) -> Iterator[psycopg.Cursor]:
        with self.connect() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                yield cur

    def fetch_all(self, query: str, params: tuple = ()) -> list[dict[str, Any]]:
        with self.connect() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(query, params)
                return cur.fetchall()

    def fetch_one(self, query: str, params: tuple = ()) -> dict[str, Any] | None:
        with self.connect() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(query, params)
                return cur.fetchone()

    def execute(self, query: str, params: tuple = ()) -> int:
        with self.connect() as conn:
            with conn.cursor() as cur:
                cur.execute(query, params)
                return cur.rowcount

    def server_version(self) -> str:
        with self.connect() as conn:
            row = conn.execute("SHOW server_version").fetchone()
        return row[0] if row else "-"


def get_server(config: dict[str, str] | None = None) -> PortableServer:
    return PortableServer(config or load_config())


def ensure_database_ready(progress: Progress = print) -> None:
    get_server().initialize_database(progress)


def reset_sample_data(progress: Progress = print) -> None:
    get_server().reset_data(progress)


def stop_portable_server() -> None:
    get_server().stop()
