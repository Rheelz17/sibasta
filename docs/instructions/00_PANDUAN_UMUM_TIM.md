# SIBASTA — Panduan Umum Pengerjaan Tim

**Versi:** 1.0  
**Teknologi:** Python, Flask, SQLite, HTML, CSS, JavaScript  
**Cara penggunaan:** aplikasi web lokal  
**Jumlah anggota:** 3 orang

---

## 1. Tujuan dokumen

Dokumen ini menjadi pedoman kerja bersama untuk membagi tugas, mengatur integrasi kode, dan menyamakan pemahaman teknis seluruh anggota tim. Baca dokumen ini terlebih dahulu sebelum membaca instruksi tugas masing-masing anggota.

Dokumen yang harus dianggap sebagai acuan teknis bersama:

| Dokumen/file              | Fungsi                                                            |
| ------------------------- | ----------------------------------------------------------------- |
| `docs/database_schema.md` | Definisi tabel, kolom, relasi, batasan, dan aturan data           |
| `docs/api_contract.md`    | Nama endpoint, parameter, payload, bentuk respons, dan aturan API |
| `database/schema.sql`     | SQL yang benar-benar membuat skema database                       |
| `scripts/init_db.py`      | Membuat database SQLite lokal                                     |
| `prototype/`              | Referensi tampilan dan alur prototipe HTML                        |

**Aturan utama:** jangan mengubah struktur database, nama endpoint, nama kolom, atau bentuk respons API secara sepihak. Apabila ada kebutuhan perubahan, diskusikan dengan seluruh anggota yang terdampak, sepakati, lalu perbarui dokumen dan kode dalam Pull Request yang sama.

Jika ada perbedaan antara instruksi ringkas di dokumen tugas dan `api_contract.md` atau `database_schema.md`, gunakan dokumen kontrak tersebut sebagai definisi teknis utama. Laporkan perbedaan tersebut kepada tim; jangan menebak sendiri.

## 2. Gambaran dan batasan proyek

SIBASTA adalah aplikasi web lokal untuk membantu pengelola bank sampah tingkat RW mencatat setoran sampah anorganik dan memahami pola setoran melalui ringkasan, grafik, statistik deskriptif, dan analisis probabilitas sederhana.

### Fitur versi awal

1. Pencatatan transaksi setoran dan rincian jenis sampah.
2. Mengubah dan menghapus transaksi.
3. Impor dan ekspor data melalui CSV.
4. Dashboard ringkasan setoran.
5. Komposisi sampah berdasarkan kategori.
6. Tren setoran mingguan dan bulanan.
7. Statistik deskriptif.
8. Probabilitas empiris pencapaian target, probabilitas bersyarat, dan simulasi binomial.
9. Ringkasan laporan.

### Di luar ruang lingkup versi awal

Jangan menambahkan fitur berikut tanpa kesepakatan baru:

- sistem saldo atau tabungan nasabah;
- pembayaran, pencairan, atau pembukuan keuangan lengkap;
- pencatatan penjualan sampah;
- aplikasi mobile native;
- database online/hosting;
- model AI atau machine learning;
- pengelolaan akun dan hak akses kompleks.

Estimasi nilai ekonomi boleh ditampilkan sebagai **estimasi nilai kotor** dari berat dan harga per kg yang memang tercatat. Angka tersebut bukan keuntungan, saldo, atau pendapatan aktual.

## 3. Arsitektur aplikasi

Aliran data yang disepakati:

```text
Browser
(HTML, CSS, JavaScript)
        |
        | HTTP request / response
        v
Flask API
(validasi, aturan aplikasi, query, perhitungan)
        |
        | query SQL
        v
SQLite lokal
(instance/sibasta.db)
```

Ketentuan:

- Browser bertugas menampilkan halaman, formulir, tabel, grafik, dan laporan.
- Flask menangani validasi input, aturan bisnis, query database, dan perhitungan utama.
- SQLite merupakan sumber data utama.
- Jangan menjadikan `localStorage` sebagai penyimpanan permanen transaksi pada aplikasi final.
- Data contoh boleh digunakan untuk demo, tetapi sumbernya harus dapat dibedakan dari data manual dan CSV.
- Seluruh endpoint menggunakan prefix `/api/v1`.
- Base URL lokal: `http://127.0.0.1:5000/api/v1`.

Prototipe HTML di folder `prototype/` adalah referensi visual dan alur penggunaan. Penyimpanan prototipe yang memakai `localStorage` harus diganti dengan request ke Flask API pada aplikasi final.

## 4. Pembagian pekerjaan

| Anggota   | Fokus pekerjaan                                        | Halaman/fitur utama                                              |
| --------- | ------------------------------------------------------ | ---------------------------------------------------------------- |
| Anggota 1 | Database, model, transaksi, kategori, impor/ekspor CSV | Data setoran                                                     |
| Anggota 2 | Dashboard, komposisi, tren                             | Dashboard, Komposisi sampah, Perkembangan setoran                |
| Anggota 3 | Statistik deskriptif, probabilitas, laporan            | Statistik deskriptif, Analisis probabilitas, Ringkasan & laporan |

Rincian tugas dan kriteria penerimaan terdapat pada:

- `01_INSTRUKSI_ANGGOTA_1.md`
- `02_INSTRUKSI_ANGGOTA_2.md`
- `03_INSTRUKSI_ANGGOTA_3.md`

Ketiga anggota tetap bertanggung jawab untuk menguji hasil pekerjaannya dan membantu integrasi. Pembagian ini membagi kepemilikan utama, bukan berarti anggota lain tidak boleh memberi masukan.

## 5. Definisi data yang wajib dipahami semua anggota

### 5.1 Satu transaksi dapat mempunyai beberapa detail

Satu baris pada tabel `transaksi` berarti satu transaksi setoran. Satu transaksi dapat mempunyai beberapa baris pada `detail_transaksi`.

Contoh:

| ID transaksi | Kategori |  Berat |
| ------------ | -------- | -----: |
| TR001        | Plastik  | 2,5 kg |
| TR001        | Kertas   | 1,5 kg |

Contoh tersebut adalah **1 transaksi, 2 detail, dan total berat 4 kg**. Jangan menghitungnya sebagai dua transaksi.

### 5.2 Kategori sampah

Kategori awal yang tersedia:

- Plastik
- Kertas
- Logam
- Kaca
- Lainnya

Versi 1 tidak menyediakan fitur tambah/ubah/hapus kategori melalui UI. Kategori yang pernah dipakai sebaiknya dinonaktifkan, bukan dihapus.

### 5.3 Berat, jumlah unit, dan harga

- Berat disimpan dalam kilogram (kg), harus lebih dari 0, dan mengikuti batas pada `database_schema.md`.
- `jumlah_unit` bersifat opsional. Nilai kosong disimpan sebagai `NULL`, bukan 0.
- `harga_per_kg` bersifat opsional dan menggunakan rupiah per kg.
- Harga di detail adalah snapshot harga pada saat transaksi. Harga default kategori hanya nilai acuan untuk form transaksi baru.
- Jangan mengisi harga aktual secara otomatis dari harga default tanpa persetujuan pengguna.

Estimasi nilai kotor hanya menghitung detail yang mempunyai harga tercatat:

`nilai_kotor_detail = berat_kg × harga_per_kg`

Jika sebagian detail tidak memiliki harga, tampilkan cakupan berat atau jumlah detail yang memiliki harga. Jangan menyebut angka tersebut keuntungan atau pendapatan aktual.

### 5.4 Unit analisis statistik

Definisi berikut harus konsisten di seluruh aplikasi:

| Unit          | Satu observasi berarti    | Nilai yang dianalisis                        |
| ------------- | ------------------------- | -------------------------------------------- |
| `item`        | Satu baris detail setoran | `berat_kg` pada detail                       |
| `transaction` | Satu transaksi setoran    | Jumlah berat seluruh detail transaksi        |
| `weekly`      | Satu minggu kalender      | Jumlah berat transaksi dalam minggu tersebut |

Minggu kalender dimulai pada Senin dan berakhir pada Minggu.

### 5.5 Arti komposisi

| `metric` | Makna                                                                |
| -------- | -------------------------------------------------------------------- |
| `weight` | Jumlah berat per kategori                                            |
| `count`  | Jumlah baris detail per kategori, bukan jumlah transaksi unik        |
| `units`  | Jumlah `jumlah_unit` per kategori; nilai NULL tidak ikut dijumlahkan |

`share_percent` harus dihitung terhadap total nilai metrik yang sedang dipilih, bukan selalu terhadap total berat.

### 5.6 Nasabah aktif

Nasabah aktif adalah jumlah `kode_nasabah` unik pada periode tersebut. Transaksi tanpa kode nasabah tidak menambah hitungan. Gunakan kode anonim, bukan nama atau data pribadi nasabah.

### 5.7 Minggu tanpa transaksi

Data transaksi saja tidak cukup untuk memastikan bahwa minggu tanpa catatan berarti tidak ada setoran. Minggu tersebut bisa berarti bank sampah tidak beroperasi atau data belum dicatat.

Untuk versi 1:

- tren dan peluang mingguan hanya menggunakan minggu yang mempunyai transaksi tercatat;
- jangan menambahkan minggu tanpa transaksi sebagai 0 kg secara otomatis;
- UI/laporan harus menjelaskan batasan tersebut saat menampilkan peluang empiris mingguan.

## 6. Persiapan lingkungan kerja

Setiap anggota menyiapkan lingkungan lokal masing-masing setelah melakukan clone atau pull repository.

```bash
python -m venv .venv
```

Aktifkan virtual environment:

**Windows PowerShell**

```powershell
.venv\Scripts\Activate.ps1
```

**macOS/Linux**

```bash
source .venv/bin/activate
```

Instal dependensi:

```bash
pip install -r requirements.txt
```

Buat database lokal:

```bash
python scripts/init_db.py
```

Kemudian jalankan aplikasi sesuai perintah yang ditulis di `README.md` repository.

Catatan penting:

- Setiap anggota mempunyai `instance/sibasta.db` sendiri.
- Jangan commit file `instance/sibasta.db`, `instance/sibasta.db-wal`, atau `instance/sibasta.db-shm`.
- Jangan menjalankan `python scripts/init_db.py --reset` pada database yang berisi data yang masih dibutuhkan. Opsi itu menghapus database lokal dan membuat ulang.
- Jangan mengirim file database lewat GitHub untuk menyamakan data. Gunakan file CSV contoh atau fixture pengujian.

Jika `requirements.txt` atau perintah menjalankan aplikasi belum tersedia, anggota 1 mengoordinasikan pembuatannya bersama tim sebelum seluruh anggota memulai setup.

## 7. Aturan Git dan GitHub

### 7.1 Branch

Jangan mengerjakan fitur langsung pada branch `main`.

Nama branch yang disarankan:

- Anggota 1: `feat/database-crud-api`
- Anggota 2: `feat/dashboard-trends`
- Anggota 3: `feat/statistics-analytics`

### 7.2 Alur kerja setiap kali mulai bekerja

```bash
git checkout main
git pull origin main
git checkout -b nama-branch
```

Jika branch sudah pernah dibuat, gunakan `git checkout nama-branch` dan tarik pembaruannya sesuai kondisi branch tim.

### 7.3 Setelah pekerjaan siap

```bash
git status
git add file-yang-diubah
git commit -m "feat: jelaskan perubahan"
git push -u origin nama-branch
```

Buat Pull Request (PR) ke `main`. Jelaskan:

- apa yang ditambahkan/diubah;
- endpoint atau halaman yang terdampak;
- cara menjalankan dan menguji;
- screenshot jika perubahan UI;
- apakah ada perubahan database atau API contract.

Jangan merge PR yang mengubah kontrak bersama sebelum anggota yang terdampak menyetujuinya.

### 7.4 Konflik file

File seperti `run.py`, `app/__init__.py`, konfigurasi aplikasi, CSS global, dan template layout bersama dapat menimbulkan konflik. Jangan mengubahnya bersamaan tanpa koordinasi.

Usahakan setiap fitur berada pada file route, service, template, atau script terpisah. Gunakan Blueprint Flask untuk memisahkan route per modul, lalu daftarkan Blueprint melalui satu titik integrasi yang disepakati.

## 8. Aturan komunikasi dan perubahan

Setiap anggota wajib:

1. memberi tahu tim sebelum mengubah skema database atau API contract;
2. menjelaskan alasan perubahan dan dampaknya terhadap modul lain;
3. memperbarui dokumentasi yang terpengaruh;
4. menyediakan contoh request/response atau hasil pengujian;
5. memberi tahu tim jika ada blocker atau asumsi yang belum jelas.

Jangan mengubah nama field hanya karena menurut pribadi lebih mudah. Nama field harus konsisten dengan API contract.

## 9. Aturan umum API

Format respons sukses:

```json
{
  "success": true,
  "message": "Data berhasil diproses",
  "data": {}
}
```

Format respons gagal:

```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Penjelasan kesalahan",
    "details": []
  }
}
```

Gunakan kode HTTP sesuai `api_contract.md`:

- 200: request berhasil;
- 201: data berhasil dibuat;
- 400: parameter atau payload tidak valid;
- 404: data tidak ditemukan;
- 409: konflik, misalnya ID transaksi duplikat;
- 413: file impor melebihi batas;
- 500: kesalahan internal yang tidak diharapkan.

Ketentuan umum:

- tanggal memakai `YYYY-MM-DD`;
- filter tanggal inklusif pada batas awal dan akhir;
- berat dalam kg;
- harga berupa integer rupiah per kg;
- angka dikirim sebagai JSON number, bukan string dengan pemisah ribuan;
- data opsional yang tidak tersedia dikirim sebagai `null`, bukan 0;
- error kepada pengguna tidak boleh menampilkan traceback atau path file lokal.

## 10. Integrasi antarmodul

Urutan integrasi yang disarankan:

1. Anggota 1 menyiapkan koneksi database, model, health check, kategori, dan transaksi dasar.
2. Anggota 2 dan 3 dapat mulai mengembangkan fungsi perhitungan dengan CSV contoh atau fixture, tanpa menunggu UI/backend transaksi selesai.
3. Setiap anggota membuat route sesuai API contract dan menguji route secara terpisah.
4. Anggota 1 memastikan semua Blueprint terdaftar pada aplikasi.
5. Anggota 2 dan 3 menghubungkan halaman frontend ke endpoint masing-masing.
6. Tim menjalankan pengujian alur lengkap dari input transaksi hingga dashboard, analisis, dan laporan.

**Sumber data tunggal:** semua ringkasan dan analisis harus membaca database SQLite melalui backend. Jangan membuat perhitungan utama yang berbeda di frontend.

## 11. Kriteria proyek siap didemonstrasikan

- Aplikasi dapat dijalankan lokal dari petunjuk README.
- Database dapat dibuat dari skrip inisialisasi.
- Transaksi dapat ditambah, dilihat, diperbarui, dan dihapus.
- CSV valid dapat diimpor dan diekspor.
- CSV tidak valid ditolak tanpa menyimpan sebagian data.
- Dashboard, komposisi, dan tren menampilkan nilai yang berasal dari database.
- Statistik dan probabilitas menggunakan definisi unit analisis yang benar.
- Laporan menjelaskan periode dan keterbatasan data.
- Kesalahan input ditangani dengan pesan yang dapat dimengerti.
- Tidak ada database lokal, secret, atau file environment pribadi yang ikut di-commit.

## 12. Checklist sebelum merge

- [ ] Fitur hanya mengubah file yang relevan.
- [ ] Tidak ada file `instance/*.db` yang ikut di-commit.
- [ ] Nama endpoint dan field sesuai `api_contract.md`.
- [ ] Struktur database sesuai `database_schema.md`.
- [ ] Validasi input tersedia.
- [ ] Fungsi utama sudah diuji.
- [ ] UI memiliki keadaan kosong/loading/error yang wajar jika relevan.
- [ ] Dokumentasi diperbarui jika ada perubahan.
- [ ] PR menjelaskan perubahan dan cara menguji.

## Struktur frontend

app/
├── templates/
│ ├── base.html
│ ├── index.html
│ ├── components/
│ │ ├── sidebar.html
│ │ ├── topbar.html
│ │ └── modals/
│ └── pages/
│ ├── dashboard.html
│ ├── data_setoran.html
│ ├── komposisi.html
│ ├── perkembangan.html
│ ├── statistik.html
│ ├── probabilitas.html
│ └── laporan.html
│
└── static/
├── css/
│ └── style.css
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

File & Tanggung jawab
base.html: Kerangka HTML utama
index.html: Menggabungkan komponen dan halaman menggunakan Jinja
components/: Komponen bersama seperti sidebar, topbar, dan modal
pages/: HTML masing-masing modul
style.css: CSS global aplikasi
api.js: Komunikasi frontend dengan Flask API
app.js: Inisialisasi seluruh modul
modules/: Logika JavaScript masing-masing modul

Aturan kepemilikan file:

- Anggota 1 bertanggung jawab atas Data Setoran.
- Anggota 2 bertanggung jawab atas Dashboard, Komposisi, dan Perkembangan.
- Anggota 3 bertanggung jawab atas Statistik, Probabilitas, dan Laporan.
- base.html, index.html, sidebar.html, topbar.html, style.css, app.js, dan api.js merupakan file bersama yang perubahannya harus dikoordinasikan.
