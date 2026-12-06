# Instruksi Kerja — Anggota 1
## Database, API Transaksi, CSV, dan Frontend Data Setoran.

**Kepemilikan utama:** fondasi data dan API pengelolaan transaksi.  
**Branch:** `feature/database-crud-api`

---

## 1. Tujuan tugas

Membangun fondasi backend SIBASTA agar data setoran dapat disimpan secara konsisten di SQLite dan diakses oleh modul lain melalui Flask API.

Anggota 1 menjadi pemilik utama:
- koneksi database SQLite;
- model/tabel aplikasi;
- endpoint health dan kategori;
- operasi tambah, lihat, ubah, hapus transaksi;
- impor CSV dan ekspor CSV;
- validasi data transaksi;
- integrasi awal Blueprint ke aplikasi Flask.

Anggota 2 dan 3 akan membaca data melalui database/API ini. Karena itu, perubahan struktur data oleh anggota 1 dapat memengaruhi semua modul dan harus dibicarakan terlebih dahulu.

## 2. Acuan wajib

Baca dan ikuti:
- `docs/database_schema.md`;
- `docs/api_contract.md`;
- `database/schema.sql`;
- `scripts/init_db.py`;
- `docs/instructions/00_PANDUAN_UMUM_TIM.md`.

Jangan membuat tabel atau kolom baru hanya berdasarkan perkiraan. Jika suatu kebutuhan belum didefinisikan, tandai sebagai pertanyaan dan sepakati bersama.

## 3. Ruang lingkup dan hasil akhir

### A. Koneksi dan model database

Gunakan SQLite lokal di:

`instance/sibasta.db`

Tabel versi 1:
1. `kategori_sampah`
2. `transaksi`
3. `detail_transaksi`
4. `schema_meta`

Relasi:
- satu transaksi memiliki satu atau beberapa detail;
- setiap detail mengacu pada satu kategori;
- penghapusan transaksi menghapus detail terkait melalui cascade;
- kategori yang telah digunakan tidak boleh dihapus.

Jika proyek menggunakan SQLAlchemy, model ORM harus merepresentasikan skema yang sudah ditetapkan, bukan membuat desain tabel alternatif.

**Wajib:** aktifkan foreign key pada setiap koneksi SQLite. Pada SQLAlchemy, pastikan `PRAGMA foreign_keys = ON` dijalankan untuk setiap koneksi, bukan hanya ketika skrip inisialisasi membuat database.

Jangan mengubah `database/schema.sql` secara sepihak. Jika model dan skema tidak cocok, diskusikan dan perbaiki bersama sebelum lanjut.

### B. Health check dan kategori

Implementasikan:

| Method | Endpoint | Tujuan |
|---|---|---|
| GET | `/api/v1/health` | Memastikan Flask dan database dapat diakses |
| GET | `/api/v1/categories` | Mengambil daftar kategori aktif |

Versi 1 tidak menyediakan CRUD kategori melalui UI. Data kategori awal berasal dari `database/schema.sql`.

Respons kategori mengikuti contoh dalam `api_contract.md`. Jangan mengembalikan kategori yang tidak aktif untuk formulir transaksi baru.

### C. API transaksi

Implementasikan endpoint berikut:

| Method | Endpoint | Tujuan |
|---|---|---|
| GET | `/api/v1/transactions` | Daftar transaksi beserta detail |
| GET | `/api/v1/transactions/{transaction_id}` | Satu transaksi beserta detail |
| POST | `/api/v1/transactions` | Membuat transaksi |
| PUT | `/api/v1/transactions/{transaction_id}` | Memperbarui transaksi secara utuh |
| DELETE | `/api/v1/transactions/{transaction_id}` | Menghapus transaksi beserta detail |

`{transaction_id}` pada URL adalah ID integer internal SQLite (`transaksi.id`), bukan `id_transaksi` yang terlihat di tabel UI.

#### Aturan POST

- Satu transaksi wajib mempunyai minimal satu detail.
- `id_transaksi` wajib dan harus unik.
- Satu kategori hanya boleh muncul satu kali di dalam satu transaksi.
- Header transaksi menyimpan tanggal dan kode nasabah.
- Backend menentukan `sumber = manual`; frontend tidak boleh mengirim atau mengendalikan sumber.
- Simpan header dan seluruh detail dalam satu transaksi database. Jika satu detail gagal, jangan meninggalkan header atau detail lain yang tersimpan sebagian.

#### Aturan PUT

PUT mengganti transaksi secara utuh:
- payload harus berisi header dan seluruh `items` terbaru;
- backend mengganti rincian lama dengan rincian baru;
- operasi dilakukan dalam satu transaksi database;
- jangan memperlakukan PUT sebagai perubahan satu field saja.

#### Aturan DELETE

- hapus transaksi berdasarkan ID internal;
- detail terkait ikut terhapus melalui cascade;
- jika ID tidak ditemukan, kembalikan 404;
- UI pemanggil wajib meminta konfirmasi sebelum penghapusan.

#### GET daftar transaksi

Dukung filter yang didefinisikan dalam kontrak:
- `start_date`;
- `end_date`;
- `category_id`;
- `q` untuk pencarian ID transaksi/kode nasabah/catatan;
- `page`;
- `per_page`.

Jika `start_date` dan `end_date` diisi, tanggal awal tidak boleh melewati tanggal akhir. Kedua batas tanggal bersifat inklusif. Batas default dan maksimum pagination ikuti `api_contract.md`.

### D. Validasi transaksi

Terapkan validasi backend sesuai `database_schema.md`:

| Field | Ketentuan |
|---|---|
| `id_transaksi` | Wajib; kapital; 2–20 karakter; huruf A–Z, angka, `_`, `-`; unik |
| `tanggal` | Wajib; format kalender `YYYY-MM-DD`; tidak sebelum tahun 2000; tidak di masa depan |
| `kode_nasabah` | Opsional; jika diisi kapital; 2–20 karakter; huruf A–Z, angka, `_`, `-` |
| `berat_kg` | Wajib; angka > 0 dan maksimal 10.000 per detail |
| `jumlah_unit` | Opsional; jika diisi bilangan bulat 1–100.000 |
| `harga_per_kg` | Opsional; jika diisi bilangan bulat 0–10.000.000 |
| `catatan` | Maksimal 120 karakter |
| `kategori` | Harus mengacu pada kategori yang aktif |
| `items` | Minimal satu detail; kategori tidak boleh berulang pada transaksi yang sama |

Validasi tanggal kalender dan tanggal masa depan harus dilakukan di Python, bukan hanya mengandalkan constraint SQL.

Jangan mengubah nilai kosong menjadi 0 untuk field opsional. Simpan sebagai NULL.

### E. Impor CSV

Implementasikan:

`POST /api/v1/import/csv`

Request memakai `multipart/form-data` dengan:
- `file`: file CSV;
- `mode`: `append` atau `replace`.

Format satu baris per detail. Header yang sama digabung menjadi satu transaksi.

Kolom wajib:
`tanggal,id_transaksi,kategori_sampah,berat_kg`

Kolom opsional:
`kode_nasabah,jumlah_unit,harga_per_kg,catatan`

Ketentuan wajib:
1. Backend harus memvalidasi seluruh file. Validasi di browser tidak cukup.
2. Untuk satu `id_transaksi`, metadata tanggal dan kode nasabah harus konsisten di seluruh barisnya.
3. Kategori tidak boleh berulang di dalam satu transaksi karena constraint versi 1.
4. Nilai `sumber` dari file tidak boleh dipercaya. Backend menetapkan `sumber = csv`.
5. Mode `append` menambahkan transaksi baru. Jika ID transaksi sudah ada di database, tolak konflik; jangan menimpa data diam-diam.
6. Mode `replace` mengganti seluruh transaksi dalam database, tetapi hanya setelah file lolos validasi dan pengguna mengonfirmasi tindakan tersebut.
7. Terapkan prinsip **all-or-nothing**: jika ada satu baris tidak valid, tidak ada bagian file yang disimpan.
8. Untuk `replace`, penghapusan data lama dan penyimpanan data baru harus berada dalam satu transaksi database. Jika proses gagal, rollback agar data lama tetap ada.
9. Berikan pesan kesalahan yang menyebut nomor baris dan alasan penolakan sejauh memungkinkan.

Jangan menghapus data lama sebelum semua baris lolos validasi.

### F. Ekspor CSV

Implementasikan:

`GET /api/v1/export/csv`

Kolom ekspor:

`tanggal,id_transaksi,kode_nasabah,kategori_sampah,berat_kg,jumlah_unit,harga_per_kg,catatan,sumber`

Satu baris ekspor mewakili satu detail. Jika filter tanggal/kategori tersedia, perilakunya harus konsisten dengan daftar transaksi. File yang dihasilkan harus dapat dibaca kembali oleh fitur impor, dengan memperhatikan bahwa `sumber` saat impor ditetapkan ulang menjadi `csv`.

## 4. Panduan implementasi

Struktur file berikut merupakan rekomendasi, bukan keharusan untuk mengganti struktur repository yang sudah ada:

```text
app/
├── models.py
├── routes/
│   ├── health.py
│   ├── categories.py
│   ├── transactions.py
│   └── csv_io.py
│
├── services/
│   ├── errors.py
│   ├── validators.py
│   ├── transaction_service.py
│   └── csv_service.py
│
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── components/
│   └── pages/
│       └── data_setoran.html
│
└── static/
    ├── css/
    │   └── style.css
    └── js/
        ├── api.js
        ├── app.js
        └── modules/
            ├── navigation.js
            ├── data-setoran.js
            ├── data-state.js
            ├── data-table.js
            ├── transaction-forms.js
            └── csv.js

tests/
├── conftest.py
├── test_health_categories.py
├── test_transactions.py
└── test_csv.py
```

Pisahkan tanggung jawab:
- route: membaca request, memanggil service, membangun response;
- service: validasi dan aturan bisnis;

Gunakan Blueprint untuk route agar modul anggota 2 dan 3 bisa didaftarkan tanpa menumpuk seluruh route dalam satu file besar.

Jangan menyimpan seluruh logika validasi, impor, query, dan response dalam satu fungsi panjang.

Komponen & Ketentuan
ID otomatis:	Menggunakan endpoint next-code
Tabel:	Menampilkan kolom Catatan
Pagination:	Default 10 transaksi
Multi-item:	Satu header dapat memiliki beberapa detail
Edit:	Mengganti keseluruhan rincian transaksi
Hapus:	Menghapus satu transaksi dan seluruh detailnya
Counter:	Membedakan jumlah transaksi dan detail
Harga default:	Hanya referensi, bukan harga aktual otomatis
CSV:	Preview, append, replace, konfirmasi dan export

## 5. Urutan pengerjaan yang disarankan

1. Periksa skema SQL dan skrip inisialisasi dapat dijalankan.
2. Pastikan path database yang digunakan aplikasi sama dengan `instance/sibasta.db`.
3. Buat koneksi/extension dan konfigurasi foreign key setiap koneksi.
4. Buat model yang sesuai dengan skema.
5. Buat `GET /health`.
6. Buat `GET /categories`.
7. Implementasikan POST dan GET transaksi.
8. Implementasikan GET satu transaksi.
9. Implementasikan PUT dan DELETE.
10. Implementasikan ekspor CSV.
11. Implementasikan impor CSV dengan validasi all-or-nothing.
12. Uji kasus normal, kasus batas, dan kasus gagal.
13. Dokumentasikan cara menjalankan API dan buka PR.

Jangan menunggu seluruh UI selesai untuk menguji endpoint. Gunakan curl, Postman, atau alat pengujian HTTP lain.

## 6. Test case minimum

| ID | Skenario | Hasil yang diharapkan |
|---|---|---|
| A1-01 | Membuat transaksi dengan satu detail valid | 201; transaksi tersimpan |
| A1-02 | Membuat transaksi dengan beberapa kategori valid | 201; satu header dan beberapa detail |
| A1-03 | `id_transaksi` duplikat | 409; data tidak berubah |
| A1-04 | `items` kosong | 400; tidak ada data tersimpan |
| A1-05 | Berat 0 atau negatif | 400 |
| A1-06 | Tanggal dengan format salah atau tanggal masa depan | 400 |
| A1-07 | Kategori tidak aktif/tidak ditemukan | 400 |
| A1-08 | Mengambil transaksi yang ada | 200; detail lengkap |
| A1-09 | Mengambil ID internal yang tidak ada | 404 |
| A1-10 | PUT dengan rincian terbaru | 200; rincian lama terganti secara utuh |
| A1-11 | DELETE transaksi | 200; header dan detail terhapus |
| A1-12 | Impor CSV valid mode append | Semua baris valid tersimpan |
| A1-13 | Impor CSV memiliki satu baris invalid | Ditolak seluruhnya; database tidak berubah |
| A1-14 | Impor append dengan ID transaksi konflik | Ditolak; data lama tidak tertimpa |
| A1-15 | Impor replace valid | Data diganti setelah validasi dan konfirmasi |
| A1-16 | Impor replace gagal di tengah proses | Rollback; data sebelumnya tetap utuh |
| A1-17 | Ekspor CSV | Kolom dan baris detail sesuai kontrak |
| A1-18 | Foreign key kategori tidak valid | Ditolak; tidak ada orphan detail |

## 7. Kriteria tugas dianggap selesai

- [ ] Aplikasi dapat tersambung ke database SQLite lokal.
- [ ] Foreign key aktif pada setiap koneksi.
- [ ] Semua endpoint anggota 1 di `api_contract.md` berfungsi.
- [ ] Satu transaksi dapat memuat beberapa detail.
- [ ] CRUD mengikuti aturan validasi.
- [ ] Impor CSV menerapkan all-or-nothing dan append/replace sesuai aturan.
- [ ] Ekspor CSV mempunyai kolom sesuai kontrak.
- [ ] Format sukses dan gagal konsisten.
- [ ] Test case minimum telah dijalankan.
- [ ] Tidak ada database lokal yang di-commit.
- [ ] Instruksi menjalankan dan menguji endpoint dicantumkan pada PR.

## 8. Hal yang harus dikoordinasikan

Sebelum merge, koordinasikan dengan:
- Anggota 2: definisi query transaksi untuk dashboard, komposisi, dan tren.
- Anggota 3: definisi agregasi mingguan, transaksi, dan detail untuk analisis.
- Seluruh tim: setiap perubahan skema, nama field, bentuk JSON, atau aturan validasi.

Anggota 1 tidak boleh mengubah response API yang sudah disepakati tanpa memberi tahu anggota pemakai endpoint.
