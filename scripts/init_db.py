"""Inisialisasi atau migrasikan SQLite lokal ke skema SIBASTA v6."""
from __future__ import annotations

import argparse
import csv
import os
import re
import sqlite3
import sys
from contextlib import closing
from decimal import Decimal, InvalidOperation
from pathlib import Path

def bundle_root() -> Path:
    # PyInstaller menaruh berkas contoh di folder sementara _MEIPASS.
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parents[1]

ROOT_DIR = bundle_root()
SCHEMA_FILE = ROOT_DIR / "database" / "schema.sql"
DATA_DIR = ROOT_DIR / "data"
VOLUME_PATH = os.environ.get("RAILWAY_VOLUME_MOUNT_PATH")
DB_FILE = (Path(VOLUME_PATH) if VOLUME_PATH else ROOT_DIR / "instance") / "sibasta.db"


def apply_schema(db, *, seed=True):
    # executescript() melakukan commit implisit. Jalankan DDL dalam transaksi migrasi.
    statement = ""
    for line in SCHEMA_FILE.read_text(encoding="utf-8").splitlines(keepends=True):
        if line.lstrip().startswith("--"):
            continue
        statement += line
        if sqlite3.complete_statement(statement):
            if seed or statement.lstrip().upper().startswith("CREATE "):
                db.execute(statement)
            statement = ""


CORE_COLUMNS = {
    "kategori_sampah": "id nama harga_default_per_kg warna aktif created_at",
    "transaksi": "id id_transaksi tanggal kode_nasabah sumber created_at updated_at",
    "detail_transaksi": "id transaksi_id kategori_id berat_kg harga_per_kg catatan",
    "nasabah": "kode nama alamat telepon status perlu_dilengkapi",
    "schema_meta": "key value",
}


def unsupported(reason):
    return ValueError(f"Skema database tidak dapat dikenali dengan aman ({reason}). "
                      "Periksa salinan cadangan dan struktur tabel sebelum migrasi.")


def columns_in(db, table):
    return {row[1]: row for row in db.execute("SELECT * FROM pragma_table_info(?)", (table,))}


def unique_columns(db, table):
    return {
        tuple(row[0] for row in db.execute("SELECT name FROM pragma_index_info(?) ORDER BY seqno", (name,)))
        for (name,) in db.execute('SELECT name FROM pragma_index_list(?) WHERE "unique" = 1 AND partial = 0', (table,))
    }


def foreign_keys_in(db, table):
    return set(db.execute(
        'SELECT "from", "table", "to", on_delete FROM pragma_foreign_key_list(?)', (table,)
    ))


def infer_schema_version(db, tables, version):
    """Kenali struktur lama dari kolom dan constraint sebelum memilih migrasi."""
    columns = {table: columns_in(db, table) for table in CORE_COLUMNS}
    optional = {"nasabah", "schema_meta"}
    for table, required in CORE_COLUMNS.items():
        if table in optional and table not in tables:
            continue
        missing = set(required.split()) - columns[table].keys()
        if missing:
            raise unsupported(f"{table} tidak memiliki {', '.join(sorted(missing))}")

    primary_keys = {"kategori_sampah": "id", "transaksi": "id", "detail_transaksi": "id",
                    "nasabah": "kode", "schema_meta": "key"}
    for table, key in primary_keys.items():
        if table not in tables:
            continue
        pk_columns = [row[1] for row in columns[table].values() if row[5]]
        expected_type = "INTEGER" if key == "id" else "TEXT"
        if pk_columns != [key] or columns[table][key][2].upper() != expected_type:
            raise unsupported(f"primary key {table}")
    for table, keys in (("kategori_sampah", ("nama",)), ("transaksi", ("id_transaksi",)),
                        ("detail_transaksi", ("transaksi_id", "kategori_id"))):
        if keys not in unique_columns(db, table):
            raise unsupported(f"constraint unik {table}")

    detail_fk = {("transaksi_id", "transaksi", "id", "CASCADE"),
                 ("kategori_id", "kategori_sampah", "id", "RESTRICT")}
    if not detail_fk.issubset(foreign_keys_in(db, "detail_transaksi")):
        raise unsupported("foreign key detail_transaksi")
    transaction_fk = foreign_keys_in(db, "transaksi")
    has_customers = "nasabah" in tables
    if has_customers != (("kode_nasabah", "nasabah", "kode", "RESTRICT") in transaction_fk):
        raise unsupported("relasi nasabah pada transaksi")

    has_units = "jumlah_unit" in columns["detail_transaksi"]
    target = columns["kategori_sampah"].get("target_mingguan_kg")
    if (not has_customers and not has_units) or (has_units and target):
        raise unsupported("kombinasi nasabah, jumlah_unit, dan target tidak sesuai skema SIBASTA")
    if target:
        # Workaround yang didukung menambah kolom nullable dengan constraint resmi.
        sql = re.sub(r'[\s"`\[\]]+', "", tables["kategori_sampah"].lower())
        if target[2].upper() != "NUMERIC" or target[3] or "check(target_mingguan_kgbetween0and1000000000)" not in sql:
            raise unsupported("definisi target_mingguan_kg")
    inferred = 1 if not has_customers else 2 if has_units else 4 if target else 3
    if "akun_pengguna" in tables:
        account_columns = columns_in(db, "akun_pengguna")
        if (inferred != 4
                or set(account_columns) != {"id", "username", "password_hash", "role", "aktif"}
                or [row[1] for row in account_columns.values() if row[5]] != ["id"]
                or ("username",) not in unique_columns(db, "akun_pengguna")):
            raise unsupported("struktur akun pengguna")
        inferred = 5
    if "sesi_pengguna" in tables:
        session_columns = columns_in(db, "sesi_pengguna")
        if (inferred != 5
                or set(session_columns) != {"token_hash", "akun_id", "expires_at"}
                or [row[1] for row in session_columns.values() if row[5]] != ["token_hash"]
                or ("akun_id", "akun_pengguna", "id", "CASCADE") not in foreign_keys_in(db, "sesi_pengguna")):
            raise unsupported("struktur sesi pengguna")
        inferred = 6

    metadata = None
    if "schema_meta" in tables:
        row = db.execute("SELECT value FROM schema_meta WHERE key='schema_version'").fetchone()
        metadata = row[0] if row else None
    allowed = {inferred, 3} if inferred == 4 else {inferred}
    if (version != 0 and version not in allowed) or (metadata is not None and metadata not in {str(v) for v in allowed}):
        raise unsupported(f"versi PRAGMA {version} atau metadata bertentangan dengan struktur v{inferred}")

    # Migrasi v1/v2 membangun ulang tabel. Tolak ekstensi yang berisiko hilang.
    rebuild = []
    if inferred < 3:
        rebuild.append("detail_transaksi")
    if inferred == 1:
        rebuild.append("transaksi")
    standard_indexes = {
        "transaksi": ("idx_transaksi_tanggal", "idx_transaksi_kode_nasabah"),
        "detail_transaksi": ("idx_detail_transaksi_transaksi_id", "idx_detail_transaksi_kategori_id"),
    }
    for table in rebuild:
        allowed_columns = set(CORE_COLUMNS[table].split())
        if table == "detail_transaksi":
            allowed_columns.add("jumlah_unit")
        custom_objects = db.execute("""
            SELECT name FROM sqlite_master WHERE tbl_name=? AND sql IS NOT NULL
            AND type IN ('trigger', 'index') AND name NOT IN (?, ?)
        """, (table, *standard_indexes[table])).fetchall()
        if set(columns[table]) != allowed_columns or custom_objects:
            raise unsupported(f"ekstensi pada tabel lama {table}")
    return inferred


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
    apply_schema(db, seed=False)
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
    saved_targets = db.execute("""
        SELECT kategori.id, meta.value
        FROM kategori_sampah AS kategori
        JOIN schema_meta AS meta ON meta.key = 'target_mingguan_kg:' || kategori.id
    """)
    for category_id, value in saved_targets:
        try:
            amount = Decimal(value)
            if not amount.is_finite() or not 0 <= amount <= 1_000_000_000:
                raise InvalidOperation
        except InvalidOperation as error:
            raise ValueError(f"Target lama untuk kategori {category_id} tidak valid.") from error
        db.execute(
            "UPDATE kategori_sampah SET target_mingguan_kg = ? WHERE id = ?",
            (str(amount), category_id),
        )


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
        tables = dict(db.execute("""
            SELECT name, sql FROM sqlite_master WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%'
        """))
        if version == 0 and not tables:
            apply_schema(db)
            load_customers(db)
            load_sample_transactions(db)
            db.execute("INSERT INTO schema_meta VALUES ('contoh_v5', '1')")
        else:
            inferred = infer_schema_version(db, tables, version)
            db.execute("CREATE TABLE IF NOT EXISTS schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            if inferred == 1:
                migrate_v1(db)
            if inferred <= 2:
                migrate_v2_to_v3(db)
            if inferred <= 3:
                migrate_v3_to_v4(db)
            if inferred <= 5:
                apply_schema(db, seed=False)
            db.execute("""
                INSERT INTO schema_meta (key, value) VALUES ('schema_version', '6')
                ON CONFLICT(key) DO UPDATE SET value=excluded.value WHERE value <> excluded.value
            """)
            db.execute("PRAGMA user_version = 6")

        errors = db.execute("PRAGMA foreign_key_check").fetchall()
        if errors:
            raise RuntimeError(f"Foreign key check gagal: {errors}")

    print(f"Database SIBASTA v6 siap digunakan: {db_file}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Inisialisasi database SQLite SIBASTA")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Hapus database lokal yang sudah ada lalu buat ulang (data lama hilang).",
    )
    try:
        initialize_database(reset=parser.parse_args().reset)
    except (ValueError, RuntimeError, sqlite3.Error) as error:
        parser.exit(1, f"Migrasi SIBASTA gagal: {error}\n")
