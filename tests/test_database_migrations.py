"""Pengujian migrasi skema SQLite SIBASTA ke versi 4."""

import sqlite3
from contextlib import closing

from scripts.init_db import initialize_database


def create_v2_database(path):
    """Membuat database v2 kecil dengan transaksi dan detail lama."""
    with closing(sqlite3.connect(path)) as connection:
        connection.executescript("""
            PRAGMA foreign_keys = ON;

            CREATE TABLE schema_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE kategori_sampah (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nama TEXT NOT NULL COLLATE NOCASE UNIQUE,
                harga_default_per_kg INTEGER,
                warna TEXT NOT NULL DEFAULT '#89968e',
                aktif INTEGER NOT NULL DEFAULT 1 CHECK (aktif IN (0, 1)),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK (harga_default_per_kg IS NULL OR harga_default_per_kg BETWEEN 0 AND 10000000)
            );

            CREATE TABLE nasabah (
                kode TEXT NOT NULL PRIMARY KEY,
                nama TEXT NOT NULL,
                alamat TEXT NOT NULL DEFAULT '',
                telepon TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'Aktif',
                perlu_dilengkapi INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE transaksi (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                id_transaksi TEXT NOT NULL UNIQUE,
                tanggal TEXT NOT NULL,
                kode_nasabah TEXT REFERENCES nasabah(kode) ON DELETE RESTRICT,
                sumber TEXT NOT NULL DEFAULT 'manual',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE detail_transaksi (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaksi_id INTEGER NOT NULL,
                kategori_id INTEGER NOT NULL,
                berat_kg NUMERIC NOT NULL CHECK (berat_kg > 0 AND berat_kg <= 10000),
                jumlah_unit INTEGER,
                harga_per_kg INTEGER,
                catatan TEXT NOT NULL DEFAULT '',
                FOREIGN KEY (transaksi_id) REFERENCES transaksi(id) ON DELETE CASCADE,
                FOREIGN KEY (kategori_id) REFERENCES kategori_sampah(id) ON DELETE RESTRICT,
                UNIQUE (transaksi_id, kategori_id),
                CHECK (jumlah_unit IS NULL OR jumlah_unit BETWEEN 1 AND 100000),
                CHECK (harga_per_kg IS NULL OR harga_per_kg BETWEEN 0 AND 10000000),
                CHECK (length(catatan) <= 120)
            );

            CREATE INDEX idx_transaksi_tanggal ON transaksi(tanggal);
            CREATE INDEX idx_transaksi_kode_nasabah ON transaksi(kode_nasabah);
            CREATE INDEX idx_detail_transaksi_transaksi_id ON detail_transaksi(transaksi_id);
            CREATE INDEX idx_detail_transaksi_kategori_id ON detail_transaksi(kategori_id);

            INSERT INTO schema_meta (key, value) VALUES
                ('schema_version', '2'),
                ('contoh_v5', '1');
            INSERT INTO kategori_sampah (id, nama, harga_default_per_kg)
                VALUES (1, 'Plastik', 3000), (2, 'Kertas', 1500);
            INSERT INTO nasabah (kode, nama) VALUES ('NS001', 'Siti Aminah');
            INSERT INTO transaksi (id, id_transaksi, tanggal, kode_nasabah)
                VALUES (1, 'TR001', '2026-12-01', 'NS001'),
                       (2, 'TR002', '2026-12-02', 'NS001');
            INSERT INTO detail_transaksi
                (id, transaksi_id, kategori_id, berat_kg, jumlah_unit, harga_per_kg, catatan)
                VALUES (10, 1, 1, 2.5, 12, 3000, 'Botol plastik'),
                       (12, 2, 2, 1.5, NULL, 1500, 'Kertas bekas');

            UPDATE sqlite_sequence SET seq = 40 WHERE name = 'detail_transaksi';
            PRAGMA user_version = 2;
        """)
        connection.commit()


def test_v2_to_v4_migration_preserves_transaction_details_and_ids(tmp_path):
    path = tmp_path / "sibasta_v2.db"
    create_v2_database(path)

    initialize_database(db_file=path)

    with closing(sqlite3.connect(path)) as connection:
        columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(detail_transaksi)")
        }
        assert "jumlah_unit" not in columns
        assert {"id", "transaksi_id", "kategori_id", "berat_kg", "harga_per_kg", "catatan"}.issubset(columns)

        details = connection.execute("""
            SELECT id, transaksi_id, kategori_id, berat_kg, harga_per_kg, catatan
            FROM detail_transaksi ORDER BY id
        """).fetchall()
        assert details == [
            (10, 1, 1, 2.5, 3000, "Botol plastik"),
            (12, 2, 2, 1.5, 1500, "Kertas bekas"),
        ]

        assert connection.execute("PRAGMA user_version").fetchone()[0] == 6
        assert connection.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        ).fetchone()[0] == "6"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []

        index_names = {
            row[1]
            for row in connection.execute("PRAGMA index_list(detail_transaksi)")
        }
        assert "idx_detail_transaksi_transaksi_id" in index_names
        assert "idx_detail_transaksi_kategori_id" in index_names

        # Sequence lama (40) dipertahankan, jadi ID detail berikutnya adalah 41.
        connection.execute("""
            INSERT INTO detail_transaksi
                (transaksi_id, kategori_id, berat_kg, harga_per_kg, catatan)
            VALUES (1, 2, 0.5, 1500, 'Detail tambahan')
        """)
        connection.commit()
        next_id = connection.execute(
            "SELECT MAX(id) FROM detail_transaksi"
        ).fetchone()[0]
        assert next_id == 41


def test_v6_initialization_does_not_recreate_or_downgrade_schema(tmp_path):
    path = tmp_path / "sibasta_v6.db"
    initialize_database(db_file=path)
    initialize_database(db_file=path)

    with closing(sqlite3.connect(path)) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 6
        assert connection.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        ).fetchone()[0] == "6"
        assert connection.execute(
            "SELECT COUNT(*) FROM detail_transaksi"
        ).fetchone()[0] == 40
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []


def test_v4_upgrade_adds_accounts_and_preserves_targets_and_transactions(tmp_path):
    path = tmp_path / "sibasta_v4.db"
    initialize_database(db_file=path)
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("DROP TABLE sesi_pengguna")
        connection.execute("DROP TABLE akun_pengguna")
        connection.execute("UPDATE schema_meta SET value='4' WHERE key='schema_version'")
        connection.execute("PRAGMA user_version = 4")
        connection.execute("UPDATE kategori_sampah SET target_mingguan_kg=20 WHERE id=1")

    initialize_database(db_file=path)
    with closing(sqlite3.connect(path)) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (6,)
        assert connection.execute("SELECT COUNT(*) FROM akun_pengguna").fetchone() == (0,)
        assert connection.execute("SELECT COUNT(*) FROM transaksi").fetchone() == (40,)
        assert connection.execute("SELECT target_mingguan_kg FROM kategori_sampah WHERE id=1").fetchone() == (20,)


def test_v5_upgrade_preserves_existing_accounts(tmp_path):
    path = tmp_path / "sibasta_v5.db"
    initialize_database(db_file=path)
    with closing(sqlite3.connect(path)) as connection, connection:
        connection.execute("DROP TABLE sesi_pengguna")
        connection.execute("UPDATE schema_meta SET value='5' WHERE key='schema_version'")
        connection.execute("PRAGMA user_version = 5")
        connection.execute("""
            INSERT INTO akun_pengguna (username, password_hash, role, aktif)
            VALUES ('admin-lama', 'hash-admin', 'admin', 1), ('pengurus-lama', 'hash-pengurus', 'pengurus', 0)
        """)

    initialize_database(db_file=path)
    with closing(sqlite3.connect(path)) as connection:
        assert connection.execute("PRAGMA user_version").fetchone() == (6,)
        assert connection.execute("SELECT COUNT(*) FROM sesi_pengguna").fetchone() == (0,)
        assert connection.execute(
            "SELECT username, password_hash, role, aktif FROM akun_pengguna ORDER BY id"
        ).fetchall() == [
            ("admin-lama", "hash-admin", "admin", 1),
            ("pengurus-lama", "hash-pengurus", "pengurus", 0),
        ]


def test_v3_migration_adds_unset_target_and_preserves_transactions(tmp_path):
    path = tmp_path / "sibasta_v3.db"
    create_v2_database(path)
    from scripts.init_db import migrate_v2_to_v3

    with closing(sqlite3.connect(path)) as connection, connection:
        migrate_v2_to_v3(connection)
    initialize_database(db_file=path)

    with closing(sqlite3.connect(path)) as connection, connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 6
        assert connection.execute("SELECT target_mingguan_kg FROM kategori_sampah WHERE id=1").fetchone() == (None,)
        assert connection.execute("SELECT harga_per_kg FROM detail_transaksi WHERE id=10").fetchone() == (3000,)
        connection.execute("UPDATE kategori_sampah SET target_mingguan_kg=80 WHERE id=1")

    initialize_database(db_file=path)
    with closing(sqlite3.connect(path)) as connection:
        assert connection.execute("SELECT target_mingguan_kg FROM kategori_sampah WHERE id=1").fetchone() == (80,)
        assert connection.execute("SELECT COUNT(*) FROM transaksi").fetchone() == (2,)


def test_v3_migration_preserves_saved_targets_without_restoring_cleared_targets(tmp_path):
    path = tmp_path / "sibasta_v3_legacy_targets.db"
    create_v2_database(path)
    from scripts.init_db import migrate_v2_to_v3

    with closing(sqlite3.connect(path)) as connection, connection:
        migrate_v2_to_v3(connection)
        connection.execute("INSERT INTO schema_meta VALUES ('target_mingguan_kg:1', '17.25')")

    initialize_database(db_file=path)
    with closing(sqlite3.connect(path)) as connection, connection:
        assert connection.execute("SELECT target_mingguan_kg FROM kategori_sampah WHERE id=1").fetchone() == (17.25,)
        connection.execute("UPDATE kategori_sampah SET target_mingguan_kg=NULL WHERE id=1")

    initialize_database(db_file=path)
    with closing(sqlite3.connect(path)) as connection:
        assert connection.execute("SELECT target_mingguan_kg FROM kategori_sampah WHERE id=1").fetchone() == (None,)


def test_unversioned_migration_preserves_archive_with_and_without_manual_target(tmp_path):
    from scripts.init_db import migrate_v2_to_v3

    for manual_target in (False, True):
        path = tmp_path / f"archive-{manual_target}.db"
        create_v2_database(path)
        with closing(sqlite3.connect(path)) as db, db:
            migrate_v2_to_v3(db)
            db.execute("PRAGMA user_version = 0")
            db.execute("DELETE FROM schema_meta WHERE key='contoh_v5'")
            db.execute("INSERT INTO schema_meta VALUES ('modal_rupiah', '234567')")
            if manual_target:
                db.execute("""
                    ALTER TABLE kategori_sampah ADD COLUMN target_mingguan_kg NUMERIC
                    CHECK (target_mingguan_kg BETWEEN 0 AND 1000000000)
                """)
                db.execute("UPDATE kategori_sampah SET target_mingguan_kg=104.5 WHERE id=1")
            records = db.execute("SELECT * FROM detail_transaksi ORDER BY id").fetchall()

        initialize_database(db_file=path)
        initialize_database(db_file=path)

        with closing(sqlite3.connect(path)) as db:
            assert db.execute("PRAGMA user_version").fetchone() == (6,)
            assert db.execute("SELECT value FROM schema_meta WHERE key='schema_version'").fetchone() == ("6",)
            assert db.execute("SELECT value FROM schema_meta WHERE key='modal_rupiah'").fetchone() == ("234567",)
            assert db.execute("SELECT * FROM detail_transaksi ORDER BY id").fetchall() == records
            assert db.execute("SELECT COUNT(*) FROM nasabah").fetchone() == (1,)
            assert db.execute("SELECT COUNT(*) FROM transaksi").fetchone() == (2,)
            assert db.execute("SELECT COUNT(*) FROM kategori_sampah").fetchone() == (2,)
            expected = 104.5 if manual_target else None
            assert db.execute("SELECT target_mingguan_kg FROM kategori_sampah WHERE id=1").fetchone() == (expected,)


def test_unrecognized_version_zero_and_failed_migration_leave_data_intact(tmp_path):
    import pytest

    path = tmp_path / "unknown.db"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE kategori_sampah(id INTEGER PRIMARY KEY, nama TEXT)")
        db.execute("INSERT INTO kategori_sampah VALUES (1, 'Arsip')")
    with pytest.raises(ValueError, match="tidak dapat dikenali.*kategori_sampah"):
        initialize_database(db_file=path)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (0,)
        assert db.execute("SELECT * FROM kategori_sampah").fetchall() == [(1, "Arsip")]

    from scripts.init_db import migrate_v2_to_v3

    path = tmp_path / "orphan.db"
    create_v2_database(path)
    with closing(sqlite3.connect(path)) as db, db:
        migrate_v2_to_v3(db)
        db.execute("PRAGMA user_version = 0")
        db.execute("UPDATE detail_transaksi SET kategori_id=123 WHERE id=10")
    with pytest.raises(RuntimeError, match="Foreign key"):
        initialize_database(db_file=path)
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (0,)
        assert db.execute("SELECT value FROM schema_meta WHERE key='schema_version'").fetchone() == ("3",)
        assert "target_mingguan_kg" not in {row[1] for row in db.execute("PRAGMA table_info(kategori_sampah)")}
        assert db.execute("SELECT kategori_id FROM detail_transaksi WHERE id=10").fetchone() == (123,)
