# SIBASTA — Database Schema v4

Dokumen ini menjadi kesepakatan struktur database awal SIBASTA. Database yang digunakan adalah SQLite dan disimpan lokal pada `instance/sibasta.db`.

## 1. Keputusan desain

- Database utama: SQLite.
- File database: `instance/sibasta.db`.
- Satu baris pada tabel `transaksi` mewakili satu transaksi setoran.
- Satu transaksi dapat memiliki banyak baris `detail_transaksi`.
- Setiap detail mengacu ke satu kategori pada `kategori_sampah`.
- `harga_per_kg` pada detail adalah snapshot harga saat transaksi, bukan harga master yang berubah-ubah.
- `harga_default_per_kg` pada kategori hanya menjadi nilai acuan untuk formulir transaksi baru. Backend boleh menyalinnya ke detail saat pengguna menyetujui harga tersebut. Jika harga tidak diketahui, simpan `NULL`; jangan diam-diam menganggapnya sebagai harga aktual.
- `sumber` berada di tabel transaksi karena semua detail dalam satu transaksi berasal dari sumber yang sama.
- Master `nasabah` menyimpan profil. Riwayat dan total nilai setoran nasabah dapat dihitung dari transaksi dan rinciannya.

## 2. Relasi tabel

```text
kategori_sampah (1) ──────< detail_transaksi >────── (1) transaksi
                                  N                         1
```

- `transaksi.id` → `detail_transaksi.transaksi_id` (one-to-many).
- `nasabah.kode` → `transaksi.kode_nasabah`. Nasabah yang mempunyai riwayat setoran dapat dinonaktifkan dan penghapusannya dibatasi oleh foreign key.
- `kategori_sampah.id` → `detail_transaksi.kategori_id` (one-to-many).
- Jika transaksi dihapus, detailnya ikut terhapus (`ON DELETE CASCADE`).
- Kategori yang masih dipakai oleh detail tidak boleh dihapus (`ON DELETE RESTRICT`). Nonaktifkan kategori dengan `aktif = 0` jika tidak ingin dipakai lagi.

## 3. Definisi tabel

### `kategori_sampah`

Kolom v4 `target_mingguan_kg` bertipe NUMERIC dan boleh `NULL`. Nilai tersimpan dibatasi 0–1.000.000.000 kg. Migrasi v3 menambah kolom ini di dalam transaksi SQLite dan membiarkan semua target lama kosong, karena sebelumnya aplikasi tidak menyimpannya. ID kategori, status, harga, dan seluruh transaksi lama tetap dipertahankan. Target kategori nonaktif tetap tersimpan untuk digunakan saat kategori diaktifkan kembali.

| Kolom | Tipe SQLite | Wajib | Keterangan |
|---|---|---:|---|
| `id` | INTEGER | Ya | Primary key, autoincrement |
| `nama` | TEXT | Ya | Nama unik, tidak membedakan huruf besar/kecil |
| `harga_default_per_kg` | INTEGER | Tidak | Harga acuan dalam rupiah/kg |
| `target_mingguan_kg` | NUMERIC | Tidak | Target dalam kg/minggu, `NULL` bila belum diatur |
| `warna` | TEXT | Ya | Warna untuk grafik, format hex |
| `aktif` | INTEGER | Ya | 1 aktif, 0 nonaktif |
| `created_at` | TEXT | Ya | Waktu pembuatan, default CURRENT_TIMESTAMP |

Kategori awal: Plastik, Kertas, Logam, Kaca, Lainnya. Harga dan warna awal tersedia pada `database/schema.sql`.

### `transaksi`

| Kolom | Tipe SQLite | Wajib | Keterangan |
|---|---|---:|---|
| `id` | INTEGER | Ya | Primary key internal |
| `id_transaksi` | TEXT | Ya | ID transaksi yang terlihat pengguna, harus unik |
| `tanggal` | TEXT | Ya | Tanggal format ISO `YYYY-MM-DD` |
| `kode_nasabah` | TEXT | Tidak | FK ke `nasabah.kode` |
| `sumber` | TEXT | Ya | `manual`, `csv`, `excel`, atau `contoh` |
| `created_at` | TEXT | Ya | Waktu dibuat |
| `updated_at` | TEXT | Ya | Waktu terakhir diubah |

### `detail_transaksi`

| Kolom | Tipe SQLite | Wajib | Keterangan |
|---|---|---:|---|
| `id` | INTEGER | Ya | Primary key internal |
| `transaksi_id` | INTEGER | Ya | FK ke `transaksi.id` |
| `kategori_id` | INTEGER | Ya | FK ke `kategori_sampah.id` |
| `berat_kg` | NUMERIC | Ya | Harus > 0 dan maksimal 10.000 per rincian |
| `harga_per_kg` | INTEGER | Tidak | NULL atau 0–10.000.000 rupiah/kg |
| `catatan` | TEXT | Ya | Default string kosong, maksimal 120 karakter |

Constraint `UNIQUE(transaksi_id, kategori_id)` mengikuti prototipe: satu kategori maksimal satu kali dalam satu transaksi. Jika kelak perlu dua rincian kategori yang sama dalam satu transaksi, keputusan ini harus direvisi bersama.

### `nasabah`

| Kolom | Tipe SQLite | Keterangan |
|---|---|---|
| `kode` | TEXT | Primary key, format kode yang sama dengan transaksi |
| `nama` | TEXT | Nama wajib diisi |
| `alamat`, `telepon` | TEXT | Default string kosong |
| `status` | TEXT | Aktif (default) atau Nonaktif |
| `perlu_dilengkapi` | INTEGER | 1 untuk profil sementara dari kode setoran yang belum terdaftar, default 0 |

## 4. Aturan validasi aplikasi

Constraint database membantu menjaga integritas, tetapi validasi lengkap tetap dilakukan di backend Python:

1. `id_transaksi` wajib, diubah menjadi huruf kapital, 2–20 karakter, hanya huruf A–Z, angka, `_`, dan `-`, serta unik. ID transaksi yang terlihat pengguna memiliki format saran otomatis TR001, TR002, dan seterusnya. Nomor saran dihitung oleh service backend berdasarkan jumlah header transaksi yang saat ini tersimpan, termasuk hasil impor CSV. Penghitungan tersebut merupakan aturan aplikasi, bukan mekanisme autoincrement pada id_transaksi. Primary key internal transaksi.id tetap menggunakan autoincrement SQLite.
2. Tanggal wajib dalam format valid `YYYY-MM-DD`, tidak sebelum tahun 2000, dan tidak boleh di masa depan.
3. `kode_nasabah` opsional; jika diisi gunakan huruf kapital, 2–20 karakter, hanya huruf A–Z, angka, `_`, dan `-`.
4. Berat wajib angka > 0 dan maksimal 10.000 kg per rincian.
5. Target mingguan kategori boleh kosong. Nilai terisi harus nonnegatif dengan maksimum tiga angka desimal.
6. Harga per kg boleh kosong; jika diisi harus bilangan bulat 0–10.000.000.
7. Catatan maksimal 120 karakter.
8. Nama kategori harus merujuk kategori yang aktif.
9. Semua rincian dalam satu transaksi memiliki satu tanggal, satu kode nasabah, dan satu sumber yang konsisten karena metadata berada di tabel transaksi.
10. Satu transaksi harus memiliki minimal satu detail.
11. Saat impor CSV, seluruh file divalidasi dahulu. Simpan dalam satu transaksi database (atomic): jika kebijakan impor adalah all-or-nothing dan ada baris bermasalah, jangan menyimpan sebagian file.

Validasi tanggal masa depan dan format tanggal kalender dilakukan di Python, tidak hanya mengandalkan CHECK SQLite.

## 5. Definisi unit analisis statistik

- `item`: setiap baris detail transaksi; variabel berat adalah `detail_transaksi.berat_kg`.
- `transaction`: total berat seluruh detail dalam satu transaksi.
- `weekly`: total berat per minggu kalender (Senin–Minggu), berdasarkan transaksi yang tercatat.
- Komposisi `weight`: jumlah berat per kategori.
- Komposisi `count`: jumlah baris detail per kategori (bukan jumlah transaksi unik).
- Nasabah aktif: jumlah `kode_nasabah` unik dalam periode; transaksi tanpa kode nasabah tidak menambah hitungan.

**Minggu tanpa transaksi:** peluang historis mengasumsikan masa pengamatan berada di antara minggu setoran pertama dan terakhir. Jeda tanpa setoran di dalam rentang itu dihitung sebagai nol. Minggu berjalan dan potongan minggu dikeluarkan dari penyebut. Statistik deskriptif mingguan memakai minggu yang memiliki observasi di dalam filter. Kalender operasional resmi belum tersedia.

## 6. Estimasi nilai ekonomi

Estimasi nilai kotor dihitung dari `berat_kg × harga_per_kg` hanya untuk detail yang memiliki harga tercatat. Tampilkan jumlah/rentang berat yang memiliki harga, serta beri label bahwa nilai tersebut adalah estimasi, bukan pendapatan atau keuntungan aktual. Jangan mencampur harga default yang belum dikonfirmasi dengan harga historis aktual.

## 7. Inisialisasi database

Skema SQL awal berada di `database/schema.sql`. Untuk membuat file database pertama kali, jalankan:

```bash
python scripts/init_db.py
```

Skrip membuat `instance/sibasta.db` atau memigrasikan skema yang dikenali ke v4, termasuk database lama dengan `user_version = 0`. Data contoh dimuat saat membuat database baru. Migrasi mempertahankan target yang sudah disimpan. Opsi `--reset` menghapus database lama dan membuat ulang.

## 8. Kesepakatan teknis penting

- Jangan commit `instance/sibasta.db` atau file `-wal` / `-shm` ke GitHub.
- Setiap anggota membuat database pengembangan lokal sendiri dengan skrip yang sama.
- Aktifkan `PRAGMA foreign_keys = ON` pada setiap koneksi SQLite dari SQLAlchemy; pengaturan ini bersifat per-koneksi.
- `schema.sql` adalah baseline skema v4. Jangan mengubah nama kolom/relasi tanpa memperbarui dokumen, API contract, SQL, model SQLAlchemy, dan pengujian dalam satu Pull Request.
- Untuk perubahan skema berikutnya, tim harus memakai satu jalur migrasi yang konsisten. Jika Flask-Migrate/Alembic dipakai, jangan mengubah database produksi/pengguna dengan menjalankan ulang `schema.sql`.
