# Revisi integrasi SIBASTA

Branch `revisi/integrasi-sibasta` dimulai dari `main` pada commit `83fad84` setelah penggabungan PR #7.

## Kondisi awal dan hasil revisi

| Sebelum revisi | Hasil |
| --- | --- |
| Target dashboard dan peluang berasal dari input terpisah. Laporan membaca nilai input Dashboard. | Target kategori tersimpan di SQLite. Dashboard, peluang, laporan HTML, dan PDF memakai evaluasi mingguan yang sama. |
| Bar target Dashboard menampilkan proporsi minggu berhasil. Laporan memiliki satu target total dan kolom berat yang melebar setiap kali kategori bertambah. | Dashboard menampilkan berat aktual terhadap target, persen, selisih, serta capaian total dan simultan. Laporan menampilkan kategori sebagai baris sehingga jumlah kolom tetap. |
| Minggu tanpa setoran hilang dari penyebut, dan minggu yang belum selesai dapat dihitung gagal. | Peluang memakai minggu kalender lengkap yang memenuhi kriteria. Jeda di dalam rentang riwayat dihitung sebagai berat nol. |
| Filter periode memakai jumlah minggu tercatat. Komposisi dapat memakai pilihan periode berbeda. | Enam halaman analisis dan PDF berbagi satu rentang kalender. Pilihan pengelompokan grafik berdiri sendiri. |
| Varians dibulatkan sebelum menghitung simpangan baku. Histogram data seragam menghasilkan interval kosong. | Simpangan baku dihitung dari varians mentah. Data seragam memakai satu interval. Halaman statistik dan laporan berbagi interpretasi backend. |
| Harga kategori dapat mengubah estimasi untuk arsip tanpa harga. Pembulatan per penambahan dapat berbeda dari pembulatan saldo total. `Pakai data contoh` menghapus master. | Modal memakai harga tercatat dan pembulatan pada total arus keluar. Validasi dan penyimpanan berjalan atomik. Data contoh mempertahankan master serta target. |

## Arsitektur dan rumus

`kategori_sampah.target_mingguan_kg` menyimpan target berdasarkan ID kategori. Nilai `NULL` berarti belum diatur, sedangkan 0 berarti target nol. Perubahan nama tidak mengubah target. Kategori nonaktif dikeluarkan dari target total dan evaluasi simultan. Jika diaktifkan kembali, targetnya tersedia lagi. `PUT /api/v1/weekly-targets` memvalidasi seluruh daftar sebelum commit. Setelah penyimpanan atau perubahan data, event aplikasi meminta modul aktif mengambil ulang data. Modul lain mengambil data ketika dibuka. PDF mengambil respons laporan terbaru sebelum membangun dokumen cetak.

- **Pencapaian kategori** adalah berat aktual kategori dibagi target kategori dan dikalikan 100. Selisih adalah berat aktual dikurangi target. Lebar visual berhenti pada 100%, sementara angka dapat lebih besar. Persentase untuk target nol tidak terdefinisi.
- **Pencapaian total** adalah berat aktual semua setoran dibagi jumlah target terisi pada kategori aktif dan dikalikan 100. **Capaian simultan** mensyaratkan semua kategori aktif memiliki target dan memenuhi targetnya pada minggu yang sama.
- **Peluang empiris** adalah jumlah minggu lengkap yang berhasil dibagi jumlah minggu yang dapat dievaluasi. Untuk kejadian simultan, pembilang dihitung langsung dari minggu yang memenuhi seluruh target kategori. Jika penyebut kosong, hasil tidak tersedia. Komplemen adalah 1 dikurangi peluang empiris.
- **Peluang bersyarat** memakai minggu dengan jumlah nasabah aktif minimal median sebagai penyebut. Pembilang adalah bagian dari minggu tersebut yang mencapai target total. Pearson mengukur hubungan linear saat kedua variabel memiliki variasi. **Binomial** memakai `C(n, k) × p^k × (1−p)^(n−k)` dan menjumlahkannya dari `k` hingga `n` untuk peluang minimal `k`. Nilai `p` berasal dari peluang empiris target total. Model mengasumsikan percobaan independen dan `p` tetap.
- **Statistik deskriptif** memakai satu dari tiga unit yaitu minggu dengan setoran dalam filter, transaksi, atau rincian. Mean membagi jumlah berat dengan banyaknya observasi. Median memakai nilai tengah terurut. Modus memakai frekuensi nilai tertinggi dan dapat berisi beberapa nilai. Rentang adalah maksimum dikurangi minimum. Varians sampel membagi jumlah kuadrat simpangan terhadap mean dengan `n−1` dan bersatuan kg². Simpangan baku adalah akar varians dengan satuan kg. Histogram menyertakan maksimum di interval terakhir.
- **Periode** memakai Senin–Minggu untuk target dan kalender bulanan untuk filter. Pilihan 3, 6, dan 12 bulan mencakup bulan berjalan hingga hari ini. API juga menerima batas tanggal inklusif. Minggu berjalan dan minggu parsial dalam filter dapat ditampilkan di rekap tetapi tidak menjadi kegagalan historis.

Skema v4 menambahkan satu kolom nullable dan mempertahankan data lama. API baru dan perubahan respons didokumentasikan dalam [kontrak API](api_contract.md). Jalur migrasi dan lokasi database tercantum dalam [panduan database](setup_database.md).

## File untuk review

| Perubahan | File | Tujuan |
| --- | --- | --- |
| Baru | `app/services/targets.py`, `app/services/periods.py` | Menyimpan dan mengevaluasi target per kategori serta menyelesaikan filter bersama. |
| Baru | `app/static/js/modules/weekly-targets.js`, `app/static/img/sibasta.svg` | Menghubungkan editor dan menampilkan hasil target serta menyediakan ikon tab aplikasi. |
| Baru | `tests/test_weekly_targets.py`, `docs/revisi-integrasi.md` | Menguji target lintas API dan mendokumentasikan review. |
| Diubah | `app/models.py`, `database/schema.sql`, `scripts/init_db.py` | Menambah target nullable serta jalur migrasi v1–v4. |
| Diubah | `app/extensions.py`, `app/routes/analytics.py`, `app/routes/reports.py`, `app/routes/pages.py` | Menetapkan snapshot SQLite dan mengekspos target, filter, peluang, dan laporan ke aplikasi. |
| Diubah | `app/services/analytics.py`, `descriptive_service.py`, `probability_service.py`, `report_service.py` di direktori yang sama | Berbagi basis setoran terfilter, perhitungan dan interpretasi. |
| Diubah | `app/services/capital_service.py`, `csv_service.py`, `sample_service.py`, `transaction_service.py` di direktori yang sama | Mempertahankan harga historis, validasi kas atomik, pertukaran Excel, dan target saat memuat contoh. |
| Diubah | `app/static/js/api.js`, `app/static/css/style.css` | Memvalidasi respons API dan menata tampilan target. |
| Diubah | `app/static/js/modules/analytics.js`, `analytics-charts.js`, `capital.js`, `data-setoran.js`, `probabilitas.js`, `reports.js`, `statistik.js` di direktori modul | Menghubungkan event, menyatukan statistik dan cetak, memberi label grafik, dan menyelaraskan pesan modal. |
| Diubah | `app/templates/base.html`, `app/templates/index.html`, `app/templates/pages/{dashboard,komposisi,laporan,perkembangan,probabilitas,statistik}.html` | Menyediakan filter bersama, editor target, grafik, tabel, dan status. |
| Diubah | `tests/{test_capital,test_csv,test_database_migrations,test_descriptive,test_integration,test_prototype_database,test_reports}.py` | Memperbarui dan menambah cakupan migrasi, harga, modal, impor, statistik, dan laporan. |
| Diubah | `README.md`, `docs/{api_contract,database_schema,setup_database}.md` | Menyelaraskan petunjuk menjalankan aplikasi, kontrak API, dan dokumentasi skema. |

Tidak ada file yang dihapus.

## Menjalankan dan menguji

Dari root repository di Linux atau macOS, hentikan aplikasi dan cadangkan database jika sedang memperbarui instalasi yang sudah dipakai. Lalu jalankan:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/init_db.py
python run.py
```

Buka `http://127.0.0.1:5000`. Jalankan `python -m pytest tests/ -q` dari terminal terpisah. Untuk pengujian manual yang mencakup perubahan data, gunakan checkout dan database pengujian yang terpisah.

| Area | Cara menguji | Hasil yang diharapkan |
| --- | --- | --- |
| Target dan penyimpanan | Isi Plastik 80, Logam 65, Kertas 40, Kaca 25. Simpan, muat ulang, dan buka kembali setelah restart. | Total 210 kg. Ubah Plastik menjadi 100 kg untuk menghasilkan 230 kg. Uji kolom kosong dan nol. Keduanya tampil berbeda. |
| Capaian dan periode | Pada minggu lengkap, masukkan 60, 70, 20, dan 25 kg pada urutan kategori di atas dan pilih minggu tersebut. Ubah atau hapus setoran. | Persen kategori 75%, 107,69%, 50%, dan 100%. Total 175 kg atau 83,33%. Lebar Logam tetap 100%. Nilai berubah setelah transaksi berubah. |
| Peluang | Buat sepuluh minggu lengkap dengan enam keberhasilan dan sisipkan jeda nol di dalam rentang. Tambahkan minggu berjalan dan jalankan simulasi total. | Peluang kategori 60%. Minggu berjalan tidak masuk penyebut. Simulasi tidak mengubah target operasional. Ubah `n` dan `k` untuk memeriksa hasil binomial. |
| Master dan modal | Ubah nama, status, atau harga kategori. Uji setoran baru melebihi kas, ubah berat, dan hapus setoran. | Target mengikuti ID dan status aktif. Harga tercatat tetap. Transaksi gagal tidak mengubah kas. Penghapusan memperbarui kas. |
| Excel | Unduh template. Impor setoran dengan modal cukup, lalu coba impor file di atas modal pada mode append dan replace. Ekspor data yang tersimpan. | File valid tersimpan. File di atas modal ditolak atomik dan ekspor memuat data yang benar-benar tersimpan. |
| Filter, tren, dan komposisi | Ganti semua periode, bulan ini, 3, 6, dan 12 bulan terakhir. Ganti granularitas mingguan dan bulanan. Ubah komposisi dari berat ke frekuensi. | Semua halaman memakai rentang yang sama. Berat total tetap saat pengelompokan grafik berubah. Satuan komposisi mengikuti metrik. |
| Statistik | Pilih minggu, transaksi, lalu rincian. Coba rentang kosong, satu pengamatan, dan berat seragam. Buka tabel distribusi. | Unit, penjelasan, dan histogram mengikuti pilihan. Varians satu pengamatan belum tersedia. Frekuensi total sama dengan jumlah observasi. |
| Laporan, PDF, dan navigasi | Ubah target lalu buka laporan. Cetak PDF, periksa kategori dengan target berbeda, ganti filter, dan ulangi dari dashboard. Buka halaman analisis dari layar sempit. | Kedua jalur PDF menggunakan laporan terbaru. Periode, target, berat, statistik, dan peluang konsisten. Kontrol aplikasi tidak ikut tercetak. |

## Keputusan dan keterbatasan

- Riwayat target menurut tanggal mulai berlaku belum diadakan. Semua periode historis diberi keterangan bahwa evaluasi memakai target kategori aktif saat ini.
- Rentang operasional historis diperkirakan dari minggu setoran pertama hingga terakhir. Jeda di tengah dapat berarti tidak ada setoran atau catatan belum lengkap. Minggu sebelum atau setelah rentang itu tidak otomatis dihitung sebagai kegagalan.
- Tanggal acuan filter mengikuti waktu lokal server. Tampilan tabel dapat digulir pada layar sempit. Uji PDF memakai cetak Chromium, sehingga tata letak dialog cetak pada browser dan sistem operasi lain belum diperiksa.
- Harga arsip yang kosong tetap kosong. Data tersebut menyumbang berat, sementara nilai rupiah tidak bisa ditentukan tanpa harga yang tercatat. `Pakai data contoh` menambahkan master contoh yang belum ada dan dapat menambah kategori contoh dengan nama lama jika kategori sejenis sudah berganti nama.

## Bukti pengujian

- **84 tes pytest lulus.** Cakupan mencakup migrasi v2 dan v3, pengaturan atomik, persistensi setelah pembuatan ulang aplikasi, filter lintas tahun, minggu kosong/parsial/berjalan, statistik tiga unit, riwayat harga, impor Excel, dan dua setoran serentak yang bersaing untuk modal yang sama.
- **Migrasi v1 terverifikasi** memakai skema asli dari riwayat Git dan satu setoran uji. ID detail, berat, harga, profil nasabah hasil migrasi, dan foreign key dicek.
- **Integrasi Chromium/Playwright lulus** pada database terpisah. Editor dan progress Dashboard, perubahan target setelah muat ulang, simulasi, navigasi, filter, grafik, statistik, master, modal, unduhan Excel, dan tampilan 390 piksel diperiksa tanpa error JavaScript.
- **PDF A4 terverifikasi.** Dokumen reguler lima halaman memuat target Plastik 100 kg, total 230 kg, rekap, statistik, dan grafik. Kasus 20 kategori aktif dengan nama panjang menghasilkan 14 halaman tanpa luapan horizontal. Dokumen cetak diperiksa melalui Chromium headless.
- **Database kerja dicadangkan, lalu dimigrasikan ke v4.** Isi 5 kategori, 15 nasabah, 40 header setoran, 40 rincian, dan pengaturan yang sudah ada cocok sebelum dan sesudah migrasi. Startup dari `run:app` dan respons HTTP dashboard, laporan, serta health diperiksa pada database kerja.
