-- SIBASTA database schema v6
-- Database: SQLite
-- Jalankan hanya untuk inisialisasi database baru.
-- Relasi foreign key wajib diaktifkan pada setiap koneksi: PRAGMA foreign_keys = ON;

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS akun_pengguna (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL COLLATE NOCASE UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'pengurus')),
    aktif INTEGER NOT NULL DEFAULT 1 CHECK (aktif IN (0, 1))
);

CREATE TABLE IF NOT EXISTS sesi_pengguna (
    token_hash TEXT NOT NULL PRIMARY KEY,
    akun_id INTEGER NOT NULL REFERENCES akun_pengguna(id) ON DELETE CASCADE,
    expires_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sesi_pengguna_akun ON sesi_pengguna(akun_id);
CREATE INDEX IF NOT EXISTS idx_sesi_pengguna_kedaluwarsa ON sesi_pengguna(expires_at);

CREATE TABLE IF NOT EXISTS kategori_sampah (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nama TEXT NOT NULL COLLATE NOCASE UNIQUE,
    harga_default_per_kg INTEGER,
    target_mingguan_kg NUMERIC CHECK (target_mingguan_kg BETWEEN 0 AND 1000000000),
    warna TEXT NOT NULL DEFAULT '#89968e',
    aktif INTEGER NOT NULL DEFAULT 1 CHECK (aktif IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (harga_default_per_kg IS NULL OR harga_default_per_kg BETWEEN 0 AND 10000000)
);

CREATE TABLE IF NOT EXISTS nasabah (
    kode TEXT NOT NULL PRIMARY KEY,
    nama TEXT NOT NULL CHECK (length(trim(nama)) > 0),
    alamat TEXT NOT NULL DEFAULT '',
    telepon TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Aktif' CHECK (status IN ('Aktif', 'Nonaktif')),
    perlu_dilengkapi INTEGER NOT NULL DEFAULT 0 CHECK (perlu_dilengkapi IN (0, 1)),
    CHECK (length(kode) BETWEEN 2 AND 20 AND kode NOT GLOB '*[^A-Z0-9_-]*')
);

CREATE TABLE IF NOT EXISTS transaksi (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    id_transaksi TEXT NOT NULL UNIQUE,
    tanggal TEXT NOT NULL,
    kode_nasabah TEXT REFERENCES nasabah(kode) ON DELETE RESTRICT,
    sumber TEXT NOT NULL DEFAULT 'manual'
        CHECK (sumber IN ('manual', 'csv', 'excel', 'contoh')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (length(id_transaksi) BETWEEN 2 AND 20),
    CHECK (id_transaksi NOT GLOB '*[^A-Z0-9_-]*'),
    CHECK (tanggal GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    CHECK (kode_nasabah IS NULL OR length(kode_nasabah) BETWEEN 2 AND 20),
    CHECK (kode_nasabah IS NULL OR kode_nasabah NOT GLOB '*[^A-Z0-9_-]*')
);

CREATE TABLE IF NOT EXISTS detail_transaksi (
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
);

CREATE INDEX IF NOT EXISTS idx_transaksi_tanggal
    ON transaksi(tanggal);

CREATE INDEX IF NOT EXISTS idx_transaksi_kode_nasabah
    ON transaksi(kode_nasabah);

CREATE INDEX IF NOT EXISTS idx_detail_transaksi_transaksi_id
    ON detail_transaksi(transaksi_id);

CREATE INDEX IF NOT EXISTS idx_detail_transaksi_kategori_id
    ON detail_transaksi(kategori_id);

INSERT OR IGNORE INTO kategori_sampah
    (nama, harga_default_per_kg, warna, aktif)
VALUES
    ('Plastik', 3000, '#2f7fbf', 1),
    ('Kertas', 1500, '#b5782c', 1),
    ('Logam', 5000, '#6b7b8c', 1),
    ('Kaca', 500, '#2f9a92', 1),
    ('Lainnya', 1000, '#8a877d', 1);

INSERT OR REPLACE INTO schema_meta (key, value)
VALUES ('schema_version', '6');

INSERT OR IGNORE INTO schema_meta (key, value)
VALUES ('modal_rupiah', '500000');

PRAGMA user_version = 6;
