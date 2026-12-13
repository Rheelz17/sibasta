"""Inisialisasi atau migrasikan SQLite lokal ke skema SIBASTA v4."""
from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

def bundle_root() -> Path:
    # PyInstaller menaruh berkas contoh di folder sementara _MEIPASS.
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parents[1]

ROOT_DIR = bundle_root()
SCHEMA_FILE = ROOT_DIR / "database" / "schema.sql"
DATA_DIR = ROOT_DIR / "data"
DB_FILE = ROOT_DIR / "instance" / "sibasta.db"


def apply_schema(db):
    # executescript() melakukan commit implisit. Jalankan DDL dalam transaksi migrasi.
    statement = ""
    for line in SCHEMA_FILE.read_text(encoding="utf-8").splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            db.execute(statement)
            statement = ""


def load_customers(db):
    with (DATA_DIR / "contoh_nasabah.csv").open(encoding="utf-8", newline="") as source:
        db.executemany("""
            INSERT INTO nasabah (kode, nama, alamat, telepon, status)
            VALUES (:kode, :nama, :alamat, :telepon, :status)
            ON CONFLICT(kode) DO NOTHING
        """, csv.DictReader(source))


def migrate_v1(db):
    # Gunakan definisi skema terbaru yang sama dengan instalasi baru.
    seq = db.execute("SELECT seq FROM sqlite_sequence WHERE name='transaksi'").fetchone()
    db.execute("CREATE TEMP TABLE transaksi_v1 AS SELECT * FROM transaksi")
    db.execute("DROP TABLE transaksi")
    apply_schema(db)
    load_customers(db)
    db.execute("""
        INSERT INTO nasabah (kode, nama, perlu_dilengkapi)
        SELECT DISTINCT kode_nasabah, 'Nasabah ' || kode_nasabah, 1
        FROM transaksi_v1 WHERE kode_nasabah IS NOT NULL
        ON CONFLICT(kode) DO NOTHING
    """)
    db.execute("""
        INSERT INTO transaksi (id, id_transaksi, tanggal, kode_nasabah, sumber, created_at, updated_at)
        SELECT id, id_transaksi, tanggal, kode_nasabah, sumber, created_at, updated_at FROM transaksi_v1
    """)
    if seq:
        db.execute("UPDATE sqlite_sequence SET seq = max(seq, ?) WHERE name='transaksi'", seq)
    db.executemany("UPDATE kategori_sampah SET warna=? WHERE nama=? AND warna=?", [
        ("#2f7fbf", "Plastik", "#348bca"),
        ("#b5782c", "Kertas", "#34a27a"),
        ("#6b7b8c", "Logam", "#dfa443"),
        ("#2f9a92", "Kaca", "#927dc4"),
        ("#8a877d", "Lainnya", "#89968e"),
    ])



def migrate_v2_to_v3(db):
    """
    Migrasikan detail_transaksi v2 ke v3 dengan menghapus jumlah_unit.

    Seluruh kolom lain, ID detail, foreign key, constraint, dan index
    dipertahankan. Migrasi dijalankan di dalam transaksi oleh
    initialize_database(), dengan foreign key sementara dinonaktifkan.
    """

    columns = {
        row[1]
        for row in db.execute("PRAGMA table_info(detail_transaksi)").fetchall()
    }

    if not columns:
        raise RuntimeError("Tabel detail_transaksi tidak ditemukan pada database v2.")

    if "jumlah_unit" not in columns:
        raise RuntimeError(
            "Database ditandai v2 tetapi kolom jumlah_unit tidak ditemukan. "
            "Periksa skema database sebelum melanjutkan migrasi."
        )

    old_sequence_row = db.execute(
        "SELECT seq FROM sqlite_sequence WHERE name = 'detail_transaksi'"
    ).fetchone()
    old_sequence = old_sequence_row[0] if old_sequence_row else 0

    db.execute("""
        CREATE TABLE detail_transaksi_v3 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            transaksi_id INTEGER NOT NULL,
            kategori_id INTEGER NOT NULL,
            berat_kg NUMERIC NOT NULL CHECK (berat_kg > 0 AND berat_kg <= 10000),
            harga_per_kg INTEGER,
            catatan TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (transaksi_id) REFERENCES transaksi(id) ON DELETE CASCADE,
            FOREIGN KEY (kategori_id) REFERENCES kategori_sampah(id) ON DELETE RESTRICT,
            UNIQUE (transaksi_id, kategori_id),
            CHECK (harga_per_kg IS NULL OR harga_per_kg BETWEEN 0 AND 10000000),
            CHECK (length(catatan) <= 120)
        )
    """)

    db.execute("""
        INSERT INTO detail_transaksi_v3
            (id, transaksi_id, kategori_id, berat_kg, harga_per_kg, catatan)
        SELECT id, transaksi_id, kategori_id, berat_kg, harga_per_kg, catatan
        FROM detail_transaksi
        ORDER BY id
    """)

    db.execute("DROP TABLE detail_transaksi")
    db.execute("ALTER TABLE detail_transaksi_v3 RENAME TO detail_transaksi")

    db.execute("""
        CREATE INDEX idx_detail_transaksi_transaksi_id
        ON detail_transaksi(transaksi_id)
    """)
    db.execute("""
        CREATE INDEX idx_detail_transaksi_kategori_id
        ON detail_transaksi(kategori_id)
    """)

    # Mempertahankan sqlite_sequence lama, termasuk bila pernah ada baris
    # detail yang dihapus sehingga seq lebih besar daripada MAX(id).
    current_sequence = db.execute(
        "SELECT seq FROM sqlite_sequence WHERE name = 'detail_transaksi'"
    ).fetchone()
    if current_sequence:
        db.execute(
            "UPDATE sqlite_sequence SET seq = max(seq, ?) WHERE name = 'detail_transaksi'",
            (old_sequence,),
        )
    elif old_sequence:
        db.execute(
            "INSERT INTO sqlite_sequence(name, seq) VALUES ('detail_transaksi', ?)",
            (old_sequence,),
        )

    db.execute(
        "INSERT OR REPLACE INTO schema_meta (key, value) VALUES ('schema_version', '3')"
    )
    db.execute("PRAGMA user_version = 3")

def migrate_v3_to_v4(db):
    db.execute("""
        ALTER TABLE kategori_sampah ADD COLUMN target_mingguan_kg NUMERIC
        CHECK (target_mingguan_kg BETWEEN 0 AND 1000000000)
    """)
    db.execute("UPDATE schema_meta SET value = '4' WHERE key = 'schema_version'")
    db.execute("PRAGMA user_version = 4")


def load_sample_transactions(db):
    categories = dict(db.execute("SELECT lower(nama), id FROM kategori_sampah"))
    with (DATA_DIR / "contoh_setoran.csv").open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source):
            code = row["id_transaksi"]
            category = categories[row["kategori_sampah"].lower()]
            weight = float(row["berat_kg"])
            price = int(row["harga_per_kg"])
            # Kenali juga setoran contoh yang sudah diimpor dari CSV versi lama.
            existing = db.execute("""
                SELECT t.tanggal, t.kode_nasabah, d.kategori_id, d.berat_kg, d.harga_per_kg, d.catatan
                FROM transaksi t LEFT JOIN detail_transaksi d ON d.transaksi_id=t.id
                WHERE t.id_transaksi=?
            """, (code,)).fetchall()
            if existing == [(row["tanggal"], row["kode_nasabah"], category, weight, price, row["catatan"])]:
                continue
            if existing:
                code = f"CONTOH-{code}"
                suffix = 1
                while db.execute("SELECT 1 FROM transaksi WHERE id_transaksi=?", (code,)).fetchone():
                    suffix += 1
                    code = f"CONTOH-{row['id_transaksi']}-{suffix}"
                print(f"Kode contoh {row['id_transaksi']} sudah dipakai. Contoh disimpan sebagai {code}.")
            header = db.execute("""
                INSERT INTO transaksi (id_transaksi, tanggal, kode_nasabah, sumber)
                VALUES (?, ?, ?, 'contoh')
            """, (code, row["tanggal"], row["kode_nasabah"]))
            db.execute("""
                INSERT INTO detail_transaksi (transaksi_id, kategori_id, berat_kg, harga_per_kg, catatan)
                VALUES (?, ?, ?, ?, ?)
            """, (header.lastrowid, category, weight, price, row["catatan"]))


def initialize_database(reset: bool = False, db_file: Path = DB_FILE) -> None:
    db_file.parent.mkdir(parents=True, exist_ok=True)
    if reset:
        for suffix in ("", "-wal", "-shm"):
            Path(str(db_file) + suffix).unlink(missing_ok=True)

    with closing(sqlite3.connect(db_file)) as db, db:
        # SQLite wajib menonaktifkan FK sebelum membangun ulang tabel induk.
        # Validasi semua relasi sebelum commit, termasuk detail lama.
        db.execute("PRAGMA foreign_keys = OFF")
        db.execute("BEGIN IMMEDIATE")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0 and not db.execute("SELECT 1 FROM sqlite_master WHERE type='table'").fetchone():
            apply_schema(db)
        elif version == 1:
            migrate_v1(db)
            migrate_v2_to_v3(db)
            # CREATE TABLE IF NOT EXISTS tidak menambah kolom pada kategori v1.
            migrate_v3_to_v4(db)
        elif version == 2:
            migrate_v2_to_v3(db)
            migrate_v3_to_v4(db)
        elif version == 3:
            migrate_v3_to_v4(db)
        elif version != 4:
            raise ValueError(f"Versi skema database tidak dikenali: {version}")

        seeded = db.execute("SELECT 1 FROM schema_meta WHERE key='contoh_v5'").fetchone()
        if not seeded:
            if version != 1:  # Migrasi v1 telah mencocokkan nasabah pada riwayat lama.
                load_customers(db)
            load_sample_transactions(db)
            db.execute("INSERT INTO schema_meta VALUES ('contoh_v5', '1')")

        errors = db.execute("PRAGMA foreign_key_check").fetchall()
        if errors:
            raise RuntimeError(f"Foreign key check gagal: {errors}")

    print(f"Database SIBASTA v4 siap digunakan: {db_file}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Inisialisasi database SQLite SIBASTA")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Hapus database lokal yang sudah ada lalu buat ulang (data lama hilang).",
    )
    initialize_database(reset=parser.parse_args().reset)
