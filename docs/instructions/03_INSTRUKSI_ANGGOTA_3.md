# Instruksi Kerja — Anggota 3
## Statistik Deskriptif, Probabilitas, dan Laporan

**Kepemilikan utama:** fungsi analisis statistik dan halaman analisis/laporan.  
**Branch:** `feature/statistics-analytics`

---

## 1. Tujuan tugas

Menyediakan analisis yang mudah dipahami pengelola bank sampah dan dapat dipertanggungjawabkan secara statistik. Analisis harus menjelaskan data apa yang dihitung, berapa banyak observasinya, dan apa batasan interpretasinya.

Anggota 3 bertanggung jawab pada:
- statistik deskriptif;
- probabilitas empiris pencapaian target;
- probabilitas bersyarat;
- simulasi distribusi binomial;
- endpoint ringkasan laporan bersama anggota 2;
- halaman Statistik deskriptif;
- halaman Analisis probabilitas;
- halaman Ringkasan & laporan.

Korelasi Pearson pada kontrak API bersifat **opsional**. Jangan mengorbankan fitur utama untuk membuat korelasi apabila tidak diperlukan oleh tujuan proyek atau ketentuan mata kuliah.

## 2. Acuan wajib

Baca:
- `docs/instructions/00_PANDUAN_UMUM_TIM.md`;
- `docs/database_schema.md`, terutama definisi unit analisis dan minggu tanpa transaksi;
- `docs/api_contract.md`, terutama bagian analitik, probabilitas, korelasi opsional, dan laporan.

Jangan mengubah definisi observasi secara sepihak. Semua hasil harus memakai data transaksi yang sama dengan dashboard.

## 3. Prinsip dasar analisis

### 3.1 Tentukan unit observasi sebelum menghitung

Endpoint statistik deskriptif menerima `unit`:

| Parameter | Satu observasi |
|---|---|
| `weekly` | Total berat pada satu minggu kalender |
| `transaction` | Total berat satu transaksi |
| `item` | Berat pada satu detail transaksi |

Jangan mencampur baris detail, transaksi, dan minggu dalam satu sampel tanpa menyebutkan perubahan unit analisis.

Contoh: jika satu transaksi terdiri dari tiga detail, unit `item` menghasilkan tiga observasi, sedangkan unit `transaction` menghasilkan satu observasi berupa total berat tiga detail.

### 3.2 Minggu kalender dan minggu kosong

- Minggu dimulai pada Senin dan berakhir pada Minggu.
- Untuk unit `weekly`, jumlahkan berat transaksi dalam minggu tersebut.
- Versi 1 hanya menggunakan minggu dengan transaksi tercatat.
- Jangan memasukkan minggu tanpa transaksi sebagai observasi 0 kg.
- Tampilkan catatan ini pada hasil peluang target dan laporan agar pengguna tidak salah menafsirkan peluang sebagai peluang sepanjang seluruh minggu kalender.

## 4. Endpoint yang harus dibuat

### A. Statistik deskriptif

`GET /api/v1/analytics/descriptive?unit=weekly`

Parameter `unit`:
- `weekly`;
- `transaction`;
- `item`.

Statistik minimal sesuai kontrak:
- `n`;
- `mean`;
- `median`;
- `mode`;
- `min`;
- `max`;
- `range`;
- `sample_variance`;
- `sample_std_dev`;
- `q1`;
- `q3`;
- `iqr`;
- `histogram`.

Definisi:
- `n`: jumlah observasi pada unit terpilih;
- mean: jumlah seluruh observasi dibagi n;
- median: nilai tengah setelah data diurutkan;
- mode: nilai yang paling sering muncul, jika ada;
- min/max: nilai terkecil/terbesar;
- range: max − min;
- sample variance: varians sampel dengan penyebut `n − 1`;
- sample standard deviation: akar kuadrat varians sampel;
- Q1 dan Q3: kuartil pertama dan ketiga;
- IQR: Q3 − Q1.

Ketentuan:
- Jika `n = 0`, jangan memaksakan angka statistik. Kembalikan hasil kosong/null dengan struktur response yang konsisten dan tampilkan pesan “Belum ada data untuk dianalisis”.
- Jika `n < 2`, `sample_variance` dan `sample_std_dev` harus `null`, sesuai kontrak.
- Jika modus tidak ada atau ada lebih dari satu modus, tangani secara eksplisit dan konsisten. Jangan diam-diam memilih salah satu nilai. Jelaskan di UI bila terdapat beberapa modus atau tidak ada modus.
- Tentukan satu metode kuartil/interpolasi dan gunakan secara konsisten pada semua hasil. Metode ini belum ditetapkan rinci di kontrak, sehingga diskusikan dengan tim dan catat pada dokumentasi sebelum implementasi final.
- Histogram harus dibentuk dari unit observasi yang dipilih, bukan dari data mentah yang berbeda unit. Jika tidak ada observasi, histogram kosong.

### B. Probabilitas empiris pencapaian target

`GET /api/v1/analytics/probability/target?target_kg=20`

Definisi:
- percobaan/observasi adalah minggu yang memiliki transaksi tercatat;
- sukses berarti total berat minggu tersebut **mencapai atau melebihi** `target_kg`;
- `weeks_observed`: jumlah minggu yang memiliki transaksi tercatat;
- `weeks_met`: jumlah minggu yang mencapai target;
- `weeks_not_met`: jumlah minggu tercatat yang tidak mencapai target;
- `empirical_probability = weeks_met / weeks_observed`;
- `complement_probability = weeks_not_met / weeks_observed`.

Jika `weeks_observed = 0`, probabilitas tidak dapat dihitung. Kembalikan `null` atau status yang konsisten dengan kontrak dan jelaskan keadaan kosong pada UI.

Selalu tuliskan denominator dengan jelas, misalnya:
“Peluang empiris ini dihitung dari 8 minggu yang memiliki transaksi tercatat, bukan dari seluruh minggu kalender.”

### C. Probabilitas bersyarat

`GET /api/v1/analytics/probability/conditional?target_kg=20`

Definisi kondisi sesuai kontrak:
- hitung jumlah nasabah aktif per minggu;
- cari median jumlah nasabah aktif mingguan;
- pilih minggu yang jumlah nasabah aktifnya **lebih besar atau sama dengan** median tersebut;
- hitung proporsi minggu terpilih yang mencapai target berat.

Secara konsep:

`P(mencapai target | nasabah aktif ≥ median nasabah aktif mingguan)`

Ketentuan:
- gunakan definisi nasabah aktif yang sama dengan dashboard: jumlah `kode_nasabah` unik dan non-NULL di minggu itu;
- jangan mengganti kondisi menjadi “nasabah di atas rata-rata” atau kondisi lain;
- jika kode nasabah tidak tersedia atau denominator kelompok kondisi nol, kembalikan status bahwa analisis tidak dapat dihitung;
- jelaskan bahwa ini adalah peluang empiris bersyarat pada data tercatat, bukan bukti bahwa jumlah nasabah menyebabkan berat setoran meningkat.

### D. Simulasi binomial

`GET /api/v1/analytics/probability/binomial?n=8&k=6&target_kg=20`

Parameter:
- `p`: proporsi historis minggu yang mencapai target pada data terpilih;
- `n`: jumlah percobaan simulasi, 1–30;
- `k`: batas minimum keberhasilan, 0 sampai n;
- `target_kg`: target berat mingguan.

Gunakan distribusi binomial:

Peluang tepat k keberhasilan:

`P(X = k) = C(n,k) × p^k × (1-p)^(n-k)`

Peluang minimal k keberhasilan:

`P(X ≥ k) = Σ P(X = j)` untuk j dari k sampai n.

Respons minimal:
- `p`;
- `n`;
- `k`;
- `probability_exact_k`;
- `probability_at_least_k`.

Validasi:
- `1 ≤ n ≤ 30`;
- `0 ≤ k ≤ n`;
- `target_kg` harus bernilai positif;
- `p` dihitung dari proporsi empiris data historis, bukan angka yang diinput sembarang oleh frontend.

Interpretasi wajib:
- model mengasumsikan percobaan independen;
- peluang keberhasilan p dianggap tetap pada setiap percobaan;
- hasil merupakan simulasi teoretis, bukan ramalan pasti mengenai operasional bank sampah;
- apabila data historis tidak cukup untuk mendapatkan p, jangan mengarang nilai p.

### E. Korelasi Pearson (opsional)

Endpoint kontrak:

`GET /api/v1/analytics/correlation?x=active_customers&y=weekly_weight`

Implementasikan hanya bila waktu dan kebutuhan proyek memungkinkan atau diwajibkan mata kuliah.

Jika dibuat:
- gunakan pasangan observasi mingguan yang selaras;
- kembalikan jumlah pasangan observasi dan koefisien Pearson;
- tangani data kurang dari dua pasangan atau variabel konstan;
- beri interpretasi hubungan linear secara hati-hati;
- jangan menyimpulkan sebab-akibat.

Korelasi bukan probabilitas bersyarat dan tidak boleh ditampilkan sebagai hal yang sama.

### F. Ringkasan laporan

`GET /api/v1/reports/summary`

Endpoint ini dikerjakan anggota 3 dengan koordinasi anggota 2 karena membutuhkan ringkasan periode, dataset, komposisi, statistik mingguan, dan pencapaian target.

Respons gabungan mengikuti `api_contract.md`. Pada tahap awal, laporan boleh dirender menjadi halaman cetak/HTML oleh frontend dengan data dari endpoint ini. Pembuatan PDF otomatis bukan syarat kecuali tim menyepakatinya.

Laporan minimal harus menjelaskan:
- periode yang dianalisis;
- ringkasan jumlah/berat setoran;
- komposisi kategori;
- statistik mingguan;
- pencapaian target;
- keterbatasan minggu yang tidak memiliki transaksi tercatat;
- estimasi nilai ekonomi sebagai estimasi nilai kotor jika ditampilkan.

## 5. Menampilkan hasil agar mudah dimengerti

Halaman statistik dan probabilitas tidak cukup hanya menampilkan angka. Berikan nama indikator dan keterangan singkat.

Contoh:
- “Rata-rata berat per transaksi: 4,2 kg”
- “Simpangan baku sampel: 1,1 kg”
- “Target tercapai pada 5 dari 8 minggu tercatat”
- “Peluang empiris: 62,5% dari minggu yang memiliki transaksi”

Pastikan satuan pada semua berat adalah kg. Format persen dan desimal boleh ditangani di frontend, tetapi angka mentah API harus berupa JSON number.

Tambahkan penjelasan metode/denominator untuk setiap peluang. Jangan menyebut peluang empiris sebagai jaminan atau prediksi pasti.

## 6. Struktur implementasi yang disarankan

```text
app/
  routes/
    descriptive.py
    probability.py
    reports.py
    correlation.py       # hanya bila fitur opsional dikerjakan
  services/
    descriptive_service.py
    probability_service.py
    report_service.py
    correlation_service.py
  templates/
  └── pages/
      ├── statistik.html
      ├── probabilitas.html
      └── laporan.html
  static/js/
  └── modules/
      ├── statistik.js
      ├── probabilitas.js
      └── laporan.js
```

Pemisahan tanggung jawab:
- service statistik: membentuk kumpulan observasi dan menghitung ukuran deskriptif;
- service probabilitas: membentuk data mingguan dan menghitung probabilitas;
- route: validasi parameter, panggil service, bentuk response;
- frontend: menampilkan data dan penjelasan.

Tambahkan ketentuan:
- Gunakan api.js bersama.
- Jangan membuat koneksi database sendiri dari JavaScript.
- Jangan mengubah app.js tanpa koordinasi.
- Halaman laporan dikerjakan bersama Anggota 2 sesuai kebutuhan ringkasan dashboard dan tren.
- Gunakan komponen/layout yang sudah disediakan.

Gunakan fungsi Python yang dapat diuji secara terpisah. Anggota 3 dapat mulai dari CSV contoh/fixture tanpa menunggu transaksi anggota 1 selesai, tetapi hasil akhir harus membaca database bersama.

## 7. Urutan pengerjaan yang disarankan

1. Baca schema dan API contract.
2. Buat fungsi pembentukan observasi untuk `item`, `transaction`, dan `weekly`.
3. Uji fungsi tersebut pada dataset kecil yang hasilnya dapat dihitung manual.
4. Sepakati metode kuartil dan representasi modus dengan tim.
5. Buat endpoint statistik deskriptif.
6. Buat fungsi dan endpoint probabilitas target.
7. Buat fungsi dan endpoint probabilitas bersyarat.
8. Buat fungsi dan endpoint binomial.
9. Putuskan bersama apakah korelasi opsional dikerjakan.
10. Buat endpoint laporan ringkasan bersama anggota 2.
11. Hubungkan halaman frontend ke API.
12. Uji hasil terhadap perhitungan manual atau kalkulasi independen.
13. Buat PR dengan contoh response, test, dan screenshot.

## 8. Test case minimum

| ID | Skenario | Hasil yang diharapkan |
|---|---|---|
| A3-01 | Satu transaksi terdiri atas tiga detail | Unit item = 3 observasi; transaction = 1 observasi |
| A3-02 | Data beberapa transaksi dalam satu minggu | Unit weekly menggabungkan berat per minggu |
| A3-03 | Minggu dimulai Senin | Transaksi pada Minggu dan Senin masuk minggu yang benar |
| A3-04 | Dataset kosong | Statistik tidak mengarang angka; UI menyebut belum ada data |
| A3-05 | n = 1 | Varians dan simpangan baku sampel = null |
| A3-06 | Dataset memiliki satu modus unik | Modus ditampilkan benar |
| A3-07 | Dataset memiliki beberapa modus | Semua modus atau keterangan multimodus ditampilkan konsisten |
| A3-08 | Target tepat sama dengan berat minggu | Minggu dihitung mencapai target |
| A3-09 | Tidak ada minggu tercatat | Probabilitas target tidak dihitung |
| A3-10 | Tidak ada kode nasabah tersedia | Analisis bersyarat menyatakan tidak dapat dihitung |
| A3-11 | Tidak ada minggu pada kelompok kondisi | Denominator nol ditangani, tidak terjadi pembagian dengan nol |
| A3-12 | n di luar 1–30 | Parameter ditolak dengan 400 |
| A3-13 | k kurang dari 0 atau lebih dari n | Parameter ditolak dengan 400 |
| A3-14 | p = 0 atau p = 1 | Rumus binomial tetap menghasilkan nilai benar |
| A3-15 | Nilai peluang minimal k | Sama dengan penjumlahan peluang tepat j untuk j = k sampai n |
| A3-16 | Laporan pada dataset dengan minggu kosong di antaranya | Tidak menganggap minggu kosong sebagai 0 kg |
| A3-17 | Filter periode berubah | Semua statistik/probabilitas menggunakan periode terpilih |

## 9. Kriteria tugas dianggap selesai

- [ ] Unit `item`, `transaction`, dan `weekly` dibentuk dengan benar.
- [ ] Statistik deskriptif minimal sesuai kontrak.
- [ ] Varians dan simpangan baku menggunakan definisi sampel.
- [ ] Perilaku modus dan metode kuartil disepakati dan konsisten.
- [ ] Probabilitas target memakai minggu tercatat sebagai denominator.
- [ ] Probabilitas bersyarat memakai batas median nasabah aktif mingguan.
- [ ] Binomial menghitung tepat k dan minimal k dengan benar.
- [ ] Asumsi model binomial dijelaskan di UI/laporan.
- [ ] Korelasi tidak dianggap wajib; jika dibuat, tidak mengklaim sebab-akibat.
- [ ] Laporan menyertakan periode dan batasan data.
- [ ] Halaman menangani data kosong dan parameter tidak valid.
- [ ] Test case minimum sudah dijalankan.
- [ ] PR menyertakan contoh input/output dan screenshot.

## 10. Hal yang harus dikoordinasikan

- Dengan anggota 1: cara membaca model dan data transaksi dari database.
- Dengan anggota 2: definisi periode mingguan, total berat, transaksi unik, komposisi, dan nasabah aktif.
- Dengan seluruh tim: metode kuartil, format modus, serta apakah korelasi opsional akan dibuat.

Jika metode statistik belum ditentukan dalam kontrak, jangan menyajikan pilihan pribadi sebagai keputusan tim. Usulkan metode, diskusikan, lalu catat keputusan.
