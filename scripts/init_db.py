"""Initialize the local SIBASTA SQLite database from database/schema.sql.

Usage:
    python scripts/init_db.py
    python scripts/init_db.py --reset   # DELETES the existing DB and recreates it
"""
from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
SCHEMA_FILE = ROOT_DIR / "database" / "schema.sql"
INSTANCE_DIR = ROOT_DIR / "instance"
DB_FILE = INSTANCE_DIR / "sibasta.db"


def initialize_database(reset: bool = False) -> None:
    if not SCHEMA_FILE.is_file():
        raise FileNotFoundError(f"File schema tidak ditemukan: {SCHEMA_FILE}")

    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)

    if DB_FILE.exists():
        if not reset:
            print(f"Database sudah ada: {DB_FILE}")
            print("Tidak ada perubahan dilakukan. Gunakan --reset hanya jika ingin menghapus dan membuat ulang database.")
            return
        DB_FILE.unlink()
        # Bersihkan file samping SQLite jika ada.
        for suffix in ("-wal", "-shm"):
            sidecar = Path(str(DB_FILE) + suffix)
            if sidecar.exists():
                sidecar.unlink()

    connection = sqlite3.connect(DB_FILE)
    try:
        connection.execute("PRAGMA foreign_keys = ON;")
        schema_sql = SCHEMA_FILE.read_text(encoding="utf-8")
        connection.executescript(schema_sql)

        integrity_errors = connection.execute("PRAGMA foreign_key_check;").fetchall()
        if integrity_errors:
            raise RuntimeError(f"Foreign key check gagal: {integrity_errors}")

        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table';"
            ).fetchall()
        }
        expected = {"schema_meta", "kategori_sampah", "transaksi", "detail_transaksi"}
        missing = expected - tables
        if missing:
            raise RuntimeError(f"Tabel tidak berhasil dibuat: {sorted(missing)}")

        category_count = connection.execute(
            "SELECT COUNT(*) FROM kategori_sampah;"
        ).fetchone()[0]

        print("Database SIBASTA berhasil dibuat.")
        print(f"Lokasi : {DB_FILE}")
        print(f"Tabel  : {', '.join(sorted(expected))}")
        print(f"Kategori awal: {category_count}")
    finally:
        connection.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Inisialisasi database SQLite SIBASTA")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Hapus database lokal yang sudah ada lalu buat ulang (data lama hilang).",
    )
    args = parser.parse_args()
    initialize_database(reset=args.reset)
