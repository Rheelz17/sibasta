# SIBASTA

**Sistem Informasi Bank Sampah dan Analisis Statistika**

SIBASTA adalah aplikasi web untuk membantu pengurus bank sampah tingkat RW mengelola pencatatan setoran sampah anorganik dan mengolah data historis menjadi informasi yang lebih mudah dipahami. Aplikasi menyediakan pengelolaan data setoran dan data master, dashboard, analisis komposisi serta perkembangan setoran, statistik deskriptif, analisis probabilitas pencapaian target, dan laporan.

## Latar Belakang

Pencatatan setoran sampah anorganik di tingkat RW menghasilkan data historis yang dapat digunakan untuk mengevaluasi aktivitas pengumpulan. Data tersebut dapat memberikan informasi mengenai jenis sampah yang terkumpul, variasi berat setoran, perubahan antarperiode, dan pencapaian target. Agar data tidak hanya menjadi catatan transaksi, SIBASTA mengolahnya menjadi ringkasan, tabel, grafik, dan hasil analisis yang dapat digunakan sebagai bahan pertimbangan pengelolaan bank sampah.

## Tujuan Aplikasi

1. Mengelola dan memvalidasi data historis setoran sampah anorganik.
2. Menggambarkan karakteristik dan variasi berat setoran menggunakan statistika deskriptif.
3. Menghitung peluang empiris pencapaian target berdasarkan data historis.
4. Menampilkan komposisi jenis sampah dan perkembangan pengumpulan antarperiode.
5. Menyajikan hasil analisis, penjelasan perhitungan, dan laporan yang dapat digunakan oleh pengurus bank sampah.

**Pengguna utama:** Pengurus bank sampah RW.

## Fitur Aplikasi

### 1. Dashboard

- Menampilkan ringkasan kondisi data setoran.
- Menampilkan perkembangan berat setoran dalam grafik mingguan atau bulanan.
- Menampilkan pencapaian berat mingguan dari target tersimpan per jenis sampah aktif.
- Menampilkan komposisi sampah anorganik berdasarkan berat atau frekuensi rincian setoran.
- Menyajikan informasi utama dan daftar nasabah dengan berat setoran terbesar.
- Menyediakan filter kalender bersama. Pola pilihan Mingguan/Bulanan berlaku pada layar analisis. Ringkasan, grafik Dashboard, dan halaman analisis menyimpan pilihan periode masing-masing.

### 2. Data Setoran

- Menambahkan, melihat, mengubah, dan menghapus pencatatan transaksi setoran.
- Mencari serta menyaring data berdasarkan nasabah, periode, dan kategori sampah.
- Mengimpor data setoran menggunakan file Excel (`.xlsx`).
- Mengunduh template Excel dan mengekspor data setoran ke Excel.
- Mendukung mode impor untuk mengganti data saat ini atau menambahkan data ke data yang sudah ada.

### 3. Data Nasabah

- Mengelola kode, nama, alamat, nomor telepon, dan status nasabah.
- Mencari dan menyaring nasabah berdasarkan status.
- Nasabah yang sudah memiliki transaksi tidak dapat dihapus; statusnya dapat diubah menjadi nonaktif.

### 4. Jenis Sampah

- Mengelola nama kategori, harga default per kilogram, warna grafik, dan status kategori.
- Menggunakan harga default kategori sebagai acuan saat pencatatan setoran jika harga per kilogram tidak diisi.
- Kategori yang sudah digunakan pada transaksi tidak dapat dihapus, tetapi dapat dinonaktifkan.

### 5. Analisis Komposisi Sampah

- Menghitung total berat dan frekuensi rincian setoran untuk setiap kategori.
- Menampilkan persentase kontribusi setiap kategori.
- Mengidentifikasi kategori dengan kontribusi terbesar.

### 6. Analisis Perkembangan Setoran

- Membandingkan total berat setoran secara mingguan atau bulanan.
- Menampilkan perubahan berat antarperiode dan rincian periode pengamatan.

### 7. Ringkasan Statistik

Statistik dapat dihitung menggunakan tiga unit analisis:

- **Total berat per minggu:** akumulasi berat pada setiap minggu.
- **Total berat per transaksi unik:** akumulasi berat untuk setiap ID transaksi.
- **Berat per rincian setoran:** berat pada setiap baris rincian transaksi.

Ukuran statistik yang ditampilkan meliputi mean, median, modus, minimum, maksimum, range, varians sampel, standar deviasi sampel, kuartil pertama (Q1), kuartil ketiga (Q3), dan interquartile range (IQR). Distribusi data juga ditampilkan melalui histogram.

### 8. Analisis Probabilitas / Peluang Capai Target

- Menghitung peluang empiris bahwa total setoran mingguan mencapai target berat.
- Menghitung peluang komplemen, yaitu peluang target tidak tercapai.
- Menghitung probabilitas bersyarat pada minggu dengan jumlah nasabah aktif minimal sebesar median jumlah nasabah aktif mingguan.
- Menghitung korelasi Pearson antara jumlah nasabah aktif dan berat setoran mingguan.
- Menampilkan simulasi distribusi binomial berdasarkan proporsi historis pencapaian target.

### 9. Laporan

- Menampilkan ringkasan indikator utama dan temuan dari data.
- Menyajikan komposisi sampah, rekapitulasi mingguan, dan statistik deskriptif mingguan.
- Menyajikan peluang pencapaian target, probabilitas bersyarat, korelasi, dan simulasi binomial.
- Menyediakan pratinjau laporan dan opsi cetak/simpan sebagai PDF melalui dialog cetak browser.

## Teknologi

| Bagian | Teknologi |
|---|---|
| Bahasa backend | Python |
| Framework web | Flask |
| ORM dan integrasi database | Flask-SQLAlchemy / SQLAlchemy |
| Database | SQLite |
| Migrasi database | Flask-Migrate |
| Pengolahan Excel | OpenPyXL |
| Frontend | HTML, CSS, dan JavaScript (ES Modules) |
| Pengujian | Pytest |

Aplikasi menggunakan SQLite lokal. Database pengembangan disimpan pada `instance/sibasta.db` dan tidak perlu menjalankan server database terpisah.

## Persyaratan

- Python 3.10 atau lebih baru disarankan.
- `pip` untuk memasang dependensi Python.
- Browser web modern.

## Instalasi dan Menjalankan Aplikasi

Jalankan perintah dari direktori utama repository, yaitu direktori yang berisi `run.py` dan `requirements.txt`.

### 1. Siapkan environment Python

**Windows PowerShell:**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Inisialisasi database

```bash
python scripts/init_db.py
```

Perintah ini membuat atau memigrasikan database lokal pada `instance/sibasta.db` ke skema v6. Pada database yang sudah dipakai, hentikan aplikasi dan siapkan salinan cadangan sebelum menjalankan migrasi. Pada instalasi database baru, skrip juga memuat data awal berupa lima kategori sampah, 15 nasabah, dan 40 setoran contoh agar aplikasi dapat langsung dicoba.

File `data/contoh_nasabah.csv` dan `data/contoh_setoran.csv` merupakan sumber data contoh untuk proses inisialisasi tersebut.

### 3. Buat akun Admin dan jalankan aplikasi

Jalankan sekali untuk membuat akun Admin pertama. Terminal akan meminta nama pengguna dan kata sandi minimal 12 karakter. Kata sandi tidak ditampilkan saat diketik.

```bash
python run.py create-admin
```

Pada versi Windows yang sudah dikemas, jalankan `SIBASTA.exe create-admin` dari terminal yang sama. Setelah masuk, buka **Kelola akun** untuk membuat, mengedit, mengaktifkan kembali, menonaktifkan, atau menghapus akun Pengurus.

Jika terminal IDE tidak menerima input kata sandi, gunakan dialog desktop dari instalasi Python yang menyediakan Tkinter:

```powershell
.\.venv\Scripts\python.exe run.py create-admin --dialog
```

```bash
python run.py
```

Buka alamat berikut pada browser:

```text
http://127.0.0.1:5000
```

Aplikasi dijalankan menggunakan server pengembangan Flask pada komputer lokal.

Tanpa `SIBASTA_SECRET_KEY`, sesi masuk berakhir saat proses aplikasi dimulai ulang. Jika aplikasi dioperasikan melalui HTTPS, atur `SIBASTA_HTTPS=1` dan sediakan `SIBASTA_SECRET_KEY` yang stabil melalui environment.

Setelah migrasi dari skema v5, pengguna yang sebelumnya masuk perlu login ulang. Logout mencabut sesi pada perangkat yang dipakai. Menonaktifkan akun mencabut semua sesi akun tersebut.

### Deploy demo di Railway

1. Pilih repo dan branch SIBASTA sebagai sumber service, dengan root di direktori repo. `railway.toml` menetapkan startup Gunicorn dan health check `/api/v1/health`.
2. Pasang satu volume persisten pada service dengan mount path `/data` dan gunakan satu replika. SIBASTA membuat atau memigrasikan `sibasta.db` pada volume sebelum membuka port.
3. Di **Variables**, isi `SIBASTA_HTTPS=1` dan `SIBASTA_SECRET_KEY` dengan nilai acak yang stabil. Untuk membuat nilainya, jalankan `python -c "import secrets; print(secrets.token_urlsafe(48))"` di terminal lokal, lalu salin hasilnya hanya ke Railway. Railway menyediakan `PORT` dan `RAILWAY_VOLUME_MOUNT_PATH`.
4. Setelah service aktif, masuk ke container dengan `railway ssh` dan jalankan `python run.py create-admin`. Buat akun Admin pertama dari prompt terminal jika database baru.
5. Buat domain HTTPS dari **Public Networking**. Uji login, logout, dan pastikan akun serta setoran tersedia kembali setelah redeploy. Gunakan data contoh untuk demo.

Startup Railway mematikan mode debug. Periksa **Deploy Logs** jika startup, migrasi, atau health check gagal.

### 4. Menjalankan pengujian

Untuk menjalankan seluruh pengujian:

```bash
python -m pytest tests/ -v
```

Pengujian menggunakan database sementara dan tidak ditujukan untuk mengubah database pengembangan pada `instance/sibasta.db`.

## Petunjuk Penggunaan

### 1. Melihat dashboard

1. Jalankan aplikasi dan buka `http://127.0.0.1:5000`.
2. Halaman Dashboard menampilkan ringkasan data setoran.
3. Pilih **Mingguan** atau **Bulanan** di Dashboard, lalu pilih **Periode analisis**. Ringkasan mulai dari minggu ini, sedangkan grafik Dashboard mulai dari 12 minggu terakhir. Keduanya dapat dipilih secara terpisah.
4. Pilih **Atur target**, isi kilogram per kategori, lalu klik **Simpan**. Kolom kosong berarti target belum diatur. Angka 0 tersimpan sebagai target nol.
5. Gunakan panah pada kartu **Pencapaian target** untuk memeriksa minggu lain. Minggu evaluasi tersendiri dari cakupan filter analisis.
5. Pilih grafik atau kategori untuk melihat rincian yang tersedia.

### 2. Mencatat transaksi setoran

1. Buka menu **Data Setoran**.
2. Pilih **Catat setoran**.
3. Isi tanggal, ID transaksi, dan kode nasabah.
4. Tambahkan satu atau beberapa rincian jenis sampah beserta beratnya.
5. Simpan transaksi. Data yang tersimpan akan digunakan pada dashboard dan halaman analisis.

Satu transaksi dapat memiliki beberapa rincian jenis sampah. Rincian-rincian tersebut menggunakan ID transaksi yang sama.

### 3. Mengelola nasabah dan jenis sampah

- Buka menu **Nasabah** untuk menambah atau memperbarui identitas dan status nasabah.
- Buka menu **Jenis Sampah** untuk mengelola kategori, harga default per kilogram, warna grafik, dan status kategori.
- Pastikan data master sudah sesuai sebelum mencatat transaksi atau mengimpor data.

### 4. Mengimpor data setoran melalui Excel

1. Buka **Data Setoran** lalu pilih tab **Impor dan Ekspor Excel**.
2. Unduh template Excel SIBASTA.
3. Isi data pada sheet **Setoran** mulai baris kedua.
4. Satu baris mewakili satu rincian jenis sampah dalam suatu transaksi. Gunakan ID Transaksi yang sama jika satu transaksi memiliki beberapa jenis sampah.
5. Isi kolom wajib: **Tanggal**, **ID Transaksi**, **Kode Nasabah**, **Jenis Sampah**, dan **Berat (kg)**.
6. Kolom **Nama Nasabah**, **Harga per kg (Rp)**, dan **Catatan** bersifat opsional. Nama nasabah digunakan ketika kode nasabah belum terdaftar. Harga kosong memakai harga default kategori jika tersedia. Tanpa harga default, nilai rupiah tetap tidak tersedia. Isi 0 jika setoran memang tidak dibayar.
7. Unggah file `.xlsx`, periksa preview dan hasil validasi, lalu pilih mode impor:
   - **Ganti seluruh data saat ini** untuk mengganti data setoran yang tersimpan.
   - **Tambahkan ke data saat ini** untuk menambahkan data baru ke data yang sudah ada.
8. Selesaikan proses impor setelah memastikan data dan mode yang dipilih sudah benar.

Sheet **Daftar Nasabah** dan **Daftar Jenis Sampah** pada template berfungsi sebagai referensi pilihan. Perubahan pada kedua sheet tersebut tidak diimpor sebagai perubahan master data.

### 5. Mengekspor data setoran

Gunakan tombol **Ekspor Excel** pada halaman Data Setoran atau tombol **Ekspor CSV** yang tersedia di bagian bawah sidebar. Berkas yang dihasilkan oleh aplikasi adalah workbook Excel (`.xlsx`).

### 6. Membaca hasil analisis

- **Komposisi Sampah:** pilih periode dan dasar perhitungan, yaitu berat atau frekuensi rincian setoran.
- **Perkembangan Setoran:** pilih tampilan mingguan atau bulanan dan cakupan periode.
- **Ringkasan Statistik:** pilih unit analisis untuk mengubah kumpulan observasi yang dihitung.
- **Peluang Capai Target:** lihat peluang total berat, peluang simultan, dan peluang tiap kategori berdasarkan target tersimpan. Gunakan **Simulasi total sementara** untuk membandingkan ambang total alternatif tanpa menyimpannya.

### 7. Membuat laporan PDF

1. Atur jenis dan rentang periode pada halaman **Laporan**. Pilihan awal adalah Minggu ini dan juga berlaku untuk tombol PDF pada Dashboard.
2. Simpan target kategori pada Dashboard. Untuk parameter simulasi binomial, buka halaman **Peluang Capai Target** dan sesuaikan nilai `n` serta `k`.
3. Buka menu **Laporan** dan tunggu sampai pratinjau diperbarui.
4. Klik **Unduh laporan PDF** atau gunakan tombol cetak/simpan PDF dari Dashboard.
5. Pada dialog cetak browser, pilih **Save as PDF / Simpan sebagai PDF**, lalu tentukan lokasi penyimpanan.

## Catatan Perhitungan dan Interpretasi

- Periode mingguan dihitung dari **Senin sampai Minggu**. Analisis statistik dan probabilitas menggunakan minggu yang memiliki transaksi tercatat.
- Varians dan standar deviasi pada statistik deskriptif menggunakan rumus sampel dengan pembagi `n - 1`. Jika observasi tidak mencukupi, nilai tersebut tidak dihitung.
- Kuartil dihitung menggunakan interpolasi linear.
- Frekuensi kategori menunjukkan jumlah **rincian setoran**, bukan jumlah unit barang.
- Estimasi nilai ekonomi merupakan nilai kotor dari berat dikalikan harga per kilogram. Modal dan laporan memakai harga yang tercatat pada rincian setoran. Rincian lama tanpa harga tetap dihitung beratnya, dengan nilai rupiah belum tersedia. Harga default digunakan saat mengisi setoran baru atau impor.
- Peluang empiris memakai minggu kalender Senin–Minggu yang lengkap dalam rentang minggu setoran pertama hingga terakhir. Jeda di dalam rentang itu dihitung sebagai nol. Minggu yang terpotong filter dan minggu berjalan dikeluarkan.
- Analisis arsip memakai target kategori aktif yang berlaku saat ini. Sistem belum menyimpan riwayat target. Peluang historis tidak menjamin pencapaian mendatang.
- Target total menjumlahkan target aktif yang terisi dan dibandingkan dengan berat semua setoran. Peluang seluruh kategori tersedia setelah setiap kategori aktif memiliki target.
- Statistik deskriptif mingguan merangkum observasi dengan setoran dalam filter. Pilihan beberapa minggu atau bulan mencakup periode berjalan hingga hari ini dalam zona waktu Asia/Jakarta.
- Simulasi binomial menggunakan peluang historis sebagai parameter `p` dan asumsi peluang sukses yang tetap pada setiap percobaan. Hasilnya merupakan ilustrasi, bukan prediksi operasional.
- Korelasi Pearson menggambarkan hubungan linear antara jumlah nasabah aktif dan berat setoran mingguan; korelasi tidak dengan sendirinya menunjukkan hubungan sebab-akibat.
- Metode lanjutan seperti interval kepercayaan, uji hipotesis, dan regresi disebut pada dokumen konsep *Probstat*, tetapi belum menjadi fitur analisis aktif pada repository ini.

## Penyimpanan dan Pengelolaan Database

- Database lokal berada pada `instance/sibasta.db`.
- Folder `instance/` dan berkas database SQLite diabaikan oleh Git. Jangan mengunggah database berisi data pengguna ke repository.
- Untuk mencadangkan data, hentikan aplikasi terlebih dahulu kemudian salin `instance/sibasta.db` ke lokasi backup yang aman.
- Untuk membuat ulang database pengembangan dari awal, jalankan:

  ```bash
  python scripts/init_db.py --reset
  ```

  **Peringatan:** opsi `--reset` menghapus database lokal sebelum membuat ulang database dan data contoh. Seluruh data yang tersimpan pada database tersebut akan hilang.

## Dokumentasi Tambahan

- [Panduan setup database](docs/setup_database.md)
- [Skema database](docs/database_schema.md)
- [Kontrak API](docs/api_contract.md)
- [Prototipe antarmuka](prototype/readme.md)
- [Panduan kerja dan instruksi tim](docs/instructions/README.md)

## Struktur Repository

```text
sibasta-main/
├── app/
│   ├── routes/          # Halaman dan endpoint API
│   ├── services/        # Logika CRUD, analisis, impor/ekspor, dan laporan
│   ├── static/          # CSS dan JavaScript frontend
│   └── templates/       # Template halaman dan komponen HTML
├── data/                # Dataset contoh untuk inisialisasi
├── database/            # Skema SQLite
├── docs/                # Dokumentasi database, API, dan panduan tim
├── prototype/           # Prototipe antarmuka
├── scripts/             # Skrip inisialisasi database
├── tests/               # Pengujian aplikasi
├── requirements.txt
└── run.py               # Entry point aplikasi Flask
```

---

**SIBASTA — Sistem Informasi Bank Sampah dan Analisis Statistika**  
Aplikasi pendukung pengelolaan data dan analisis historis setoran sampah anorganik pada tingkat bank sampah RW.
