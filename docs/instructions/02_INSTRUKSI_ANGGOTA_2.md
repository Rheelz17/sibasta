# Instruksi Kerja — Anggota 2
## Dashboard, Komposisi Sampah, dan Tren Setoran

**Kepemilikan utama:** endpoint agregasi dashboard dan halaman visualisasi ringkasan data.  
**Branch:** `feature/dashboard-trends`

---

## 1. Tujuan tugas

Membuat pengelola bank sampah dapat memahami kondisi setoran dari data yang sudah dicatat: berapa berat yang terkumpul, berapa transaksi, berapa nasabah aktif, kategori apa yang dominan, bagaimana komposisinya, dan bagaimana perubahan setoran dari waktu ke waktu.

Anggota 2 bertanggung jawab pada:
- endpoint dashboard;
- endpoint komposisi;
- endpoint tren mingguan/bulanan;
- halaman Dashboard;
- halaman Komposisi sampah;
- halaman Perkembangan setoran;
- visualisasi yang diperlukan pada halaman tersebut.

Data harus dibaca dari SQLite melalui backend. Jangan menggunakan data demo statis sebagai hasil final jika database sudah tersedia.

## 2. Acuan wajib

Baca:
- `docs/instructions/00_PANDUAN_UMUM_TIM.md`;
- `docs/database_schema.md`, khususnya definisi unit analisis, kategori, nasabah aktif, dan estimasi nilai ekonomi;
- `docs/api_contract.md`, bagian dashboard, composition, trends, serta aturan filter.

Ikuti nama endpoint, parameter, dan response di `api_contract.md`. Jangan membuat response baru yang tidak disetujui.

## 3. Endpoint yang harus dibuat

Semua endpoint menerima `start_date` dan `end_date` opsional sesuai kontrak. Jika keduanya dipakai, rentang tanggal harus valid dan batas tanggal inklusif.

### A. Dashboard

`GET /api/v1/dashboard`

Data minimal:
- `total_berat_kg`: jumlah berat seluruh detail pada periode;
- `jumlah_transaksi`: jumlah transaksi unik, bukan jumlah detail;
- `nasabah_aktif`: jumlah kode nasabah unik;
- `kategori_dominan`: kategori dengan jumlah berat paling besar;
- `estimasi_nilai_kotor`: opsional, dihitung hanya dari detail yang memiliki harga tercatat;
- seri tren atau ringkasan yang dibutuhkan komponen dashboard, mengikuti kontrak API.

Definisi penting:
- Berat total adalah `SUM(detail_transaksi.berat_kg)`.
- Jumlah transaksi menghitung transaksi unik pada tabel `transaksi`.
- Jika satu transaksi memiliki tiga detail, tetap dihitung satu transaksi.
- Nasabah aktif menghitung `kode_nasabah` unik yang tidak NULL.
- Kategori dominan dipilih berdasarkan total berat, bukan jumlah baris detail.

Jika belum ada data, kembalikan nilai numerik yang wajar sesuai kontrak (misalnya total 0) dan nilai kategori dominan yang tidak tersedia sebagai `null`. Jangan menyebabkan halaman gagal hanya karena database masih kosong.

#### Estimasi nilai kotor

Jika diimplementasikan:
- hitung `berat_kg × harga_per_kg` hanya untuk detail yang `harga_per_kg`-nya tersedia;
- jangan menggunakan `harga_default_per_kg` sebagai harga aktual otomatis;
- sertakan informasi cakupan data yang mempunyai harga, sehingga pengguna tahu estimasi tidak mencakup semua berat jika ada harga kosong;
- tampilkan label “Estimasi nilai kotor”, bukan “Keuntungan” atau “Pendapatan”.

### B. Komposisi sampah

`GET /api/v1/composition?metric=weight`

Parameter `metric`:
- `weight`: jumlah berat per kategori;
- `count`: jumlah baris detail per kategori, bukan jumlah transaksi unik;
- `units`: jumlah `jumlah_unit` per kategori; nilai NULL tidak dihitung.

Setiap kategori minimal memiliki:
- `kategori_id`;
- `nama`;
- `value`;
- `share_percent`;
- `total_berat_kg`;
- `jumlah_detail`;
- `jumlah_unit`.

Makna `value` mengikuti `metric` yang dipilih. Persentase bagian harus menggunakan total nilai dari metrik tersebut.

Contoh perhitungan:
- `metric=weight`: value kategori = total kg kategori; share = value / total kg seluruh kategori × 100%.
- `metric=count`: value kategori = jumlah baris detail kategori; share = value / seluruh baris detail × 100%.
- `metric=units`: value kategori = jumlah unit non-NULL kategori; share = value / seluruh unit non-NULL × 100%.

Jika total metrik adalah 0, hindari pembagian dengan nol. Kembalikan persentase 0 atau null secara konsisten dan dokumentasikan perilakunya.

Penting: kategori dengan nol data tetap dapat ditampilkan bila kontrak/UX membutuhkannya, tetapi jangan membuat nilai fiktif.

### C. Tren setoran

`GET /api/v1/trends?granularity=week`

Parameter `granularity`:
- `week`: agregasi minggu kalender Senin–Minggu;
- `month`: agregasi bulan kalender.

Tiap titik periode minimal berisi:
- `period_start`;
- `label`;
- `total_berat_kg`;
- `jumlah_transaksi`;
- `nasabah_aktif`.

Definisi:
- berat: jumlah berat semua detail pada periode;
- transaksi: jumlah transaksi unik pada periode;
- nasabah aktif: jumlah kode nasabah unik pada periode;
- minggu dimulai Senin dan berakhir Minggu;
- bulan mengikuti bulan kalender.

Versi pertama hanya menampilkan periode yang memiliki transaksi tercatat. Jangan membuat baris periode kosong sebagai 0 kg secara otomatis. Data tidak cukup untuk membedakan tidak ada setoran dari tidak ada pencatatan.

## 4. Filter periode dan konsistensi

- `start_date` dan `end_date` bersifat opsional.
- Jika keduanya terisi, `start_date` tidak boleh melewati `end_date`.
- Kedua batas tanggal bersifat inklusif.
- Filter dashboard, komposisi, tren, dan modul analitik harus memakai definisi periode yang sama.
- Gunakan zona/tanggal secara konsisten sesuai format tanggal yang disimpan (`YYYY-MM-DD`).
- Jangan memfilter data setelah mengambil semua baris di browser. Filter utama harus dilakukan di backend/query.

Jangan membuat filter kategori global tanpa kesepakatan. Filter kategori pada endpoint tertentu hanya digunakan jika kontrak endpoint tersebut menyediakannya.

## 5. Halaman frontend

Gunakan prototipe di folder `prototype/` sebagai referensi tampilan dan alur, bukan sebagai kode backend.

### A. Dashboard

Minimal tampilkan:
- total berat setoran;
- jumlah transaksi;
- jumlah nasabah aktif;
- kategori dominan;
- grafik tren yang relevan;
- estimasi nilai kotor jika data harga cukup dan fitur diimplementasikan.

Setiap kartu angka harus menggunakan satuan yang jelas. Contoh: `125,5 kg`, `24 transaksi`, `8 nasabah aktif`.

### B. Komposisi sampah

Sediakan pilihan metrik:
- berdasarkan berat;
- berdasarkan jumlah detail;
- berdasarkan jumlah unit.

Tampilkan grafik (misalnya diagram donat atau batang) dan tabel/ringkasan sehingga nilai kategori tetap dapat dibaca. Pastikan label grafik dan satuan berubah sesuai metrik yang dipilih.

Jangan menyebut `count` sebagai jumlah transaksi. Gunakan istilah “jumlah detail”.

### C. Perkembangan setoran

Sediakan pilihan periode:
- mingguan;
- bulanan.

Tampilkan berat total per periode dan, jika relevan, jumlah transaksi atau nasabah aktif. Label sumbu dan tooltip harus menunjukkan satuan dan rentang waktu dengan jelas.

Tambahkan keterangan bahwa periode tanpa transaksi tercatat tidak otomatis dianggap sebagai periode 0 kg.

## 6. Struktur implementasi yang disarankan

Contoh struktur, sesuaikan dengan struktur repository:

```text
app/
  routes/
    dashboard.py
    composition.py
    trends.py
  services/
    dashboard_service.py
    composition_service.py
    trends_service.py
  templates/
  └── pages/
      ├── dashboard.html
      ├── komposisi.html
      └── perkembangan.html
  static/js/
  └── modules/
      ├── dashboard.js
      ├── komposisi.js
      └── perkembangan.js
```

Prinsip:
- pisahkan query/agregasi di service;
- route menerima parameter dan mengembalikan response standar;
- frontend memanggil endpoint melalui `fetch`;
- tangani respons sukses, error, dan dataset kosong;
- jangan menanam seluruh perhitungan ke JavaScript.

Tambahkan aturan bahwa setiap modul menggunakan api.js yang sudah tersedia dan menyediakan fungsi inisialisasi untuk dipanggil dari app.js.
Anggota 2 tidak perlu membuat base.html, sidebar, topbar, atau aplikasi Flask baru.

Koordinasikan dengan anggota 1 untuk pola akses database dan dengan anggota 3 untuk fungsi agregasi mingguan agar hasilnya sama.

## 7. Urutan pengerjaan

1. Baca definisi tabel dan API contract.
2. Buat fungsi agregasi untuk dashboard menggunakan fixture/CSV contoh.
3. Uji bahwa transaksi multi-detail dihitung sebagai satu transaksi.
4. Buat endpoint dashboard.
5. Buat endpoint komposisi untuk ketiga jenis metrik.
6. Buat endpoint tren mingguan dan bulanan.
7. Uji filter tanggal dan dataset kosong.
8. Hubungkan halaman dashboard, komposisi, dan tren ke API.
9. Bandingkan angka pada kartu dengan hasil query/rekap manual dari dataset uji.
10. Buat PR dengan screenshot dan cara pengujian.

Anggota 2 dapat mengembangkan fungsi agregasi menggunakan CSV contoh sambil menunggu modul transaksi anggota 1, tetapi jangan membuat struktur tabel sendiri.

## 8. Test case minimum

| ID | Skenario | Hasil yang diharapkan |
|---|---|---|
| A2-01 | Satu transaksi memiliki dua detail | Berat keduanya dijumlahkan; jumlah transaksi tetap 1 |
| A2-02 | Dua transaksi dengan kode nasabah sama | Jumlah nasabah aktif = 1 |
| A2-03 | Transaksi tanpa kode nasabah | Tidak menambah jumlah nasabah aktif |
| A2-04 | Kategori dengan total berat tertinggi | Dipilih sebagai kategori dominan |
| A2-05 | Komposisi `weight` | Value berupa total kg per kategori |
| A2-06 | Komposisi `count` | Value berupa jumlah detail, bukan transaksi unik |
| A2-07 | Komposisi `units` dengan nilai NULL | NULL tidak dihitung sebagai unit |
| A2-08 | Total komposisi 0 | Tidak terjadi pembagian dengan nol |
| A2-09 | Tren mingguan | Minggu dihitung Senin–Minggu |
| A2-10 | Tren bulanan | Data dikelompokkan menurut bulan kalender |
| A2-11 | Filter tanggal awal dan akhir | Kedua tanggal batas ikut dihitung |
| A2-12 | Rentang tanggal terbalik | API mengembalikan 400 |
| A2-13 | Dataset kosong | UI menampilkan keadaan kosong, bukan error |
| A2-14 | Harga hanya tersedia sebagian | Estimasi hanya menghitung detail yang mempunyai harga dan menampilkan cakupan |

## 9. Kriteria tugas dianggap selesai

- [ ] Endpoint dashboard, composition, dan trends sesuai kontrak.
- [ ] Semua angka dihitung dari database yang sama.
- [ ] Jumlah transaksi tidak tertukar dengan jumlah detail.
- [ ] Definisi nasabah aktif konsisten.
- [ ] Ketiga metrik komposisi menghasilkan makna yang benar.
- [ ] Tren mingguan dimulai Senin; tren bulanan memakai bulan kalender.
- [ ] Minggu tanpa transaksi tidak dibuat sebagai 0 kg tanpa dasar.
- [ ] Filter tanggal konsisten dan inklusif.
- [ ] Halaman frontend tersambung ke API dan menangani kondisi kosong/error.
- [ ] Grafik memiliki label dan satuan yang jelas.
- [ ] Estimasi ekonomi, bila ada, diberi disclaimer yang benar.
- [ ] Test case minimum sudah dijalankan.
- [ ] PR berisi screenshot dan instruksi pengujian.

## 10. Hal yang harus dikoordinasikan

- Dengan anggota 1: struktur model, cara membuka koneksi/query, dan format response.
- Dengan anggota 3: definisi minggu, transaksi unik, nasabah aktif, serta filter periode untuk analitik.
- Dengan seluruh tim: perubahan endpoint, nama field, atau tampilan yang mengubah makna metrik.

Jangan menghitung ulang indikator utama di frontend dengan rumus yang berbeda dari backend.
