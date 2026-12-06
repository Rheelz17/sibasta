# SIBASTA — Alur Kerja, Integrasi, dan Pemeriksaan Bersama

Dokumen pendamping untuk tiga instruksi anggota. Gunakan untuk mengatur urutan kerja dan mencegah konflik saat menyatukan kode.

## 1. Tahapan pengerjaan tim

### Tahap 1 — Samakan baseline

Seluruh anggota:
- membaca `00_PANDUAN_UMUM_TIM.md`;
- membaca database schema dan API contract;
- melakukan pull repository terbaru;
- menyiapkan virtual environment;
- menjalankan skrip inisialisasi database lokal;
- memastikan aplikasi dapat dijalankan atau mencatat blocker.

Hasil tahap ini: semua anggota memakai baseline dokumen dan struktur proyek yang sama.

### Tahap 2 — Kembangkan modul secara terpisah

- Anggota 1 mengerjakan fondasi database dan API transaksi.
- Anggota 2 mengerjakan fungsi agregasi dashboard/komposisi/tren.
- Anggota 3 mengerjakan fungsi statistik/probabilitas.

Anggota 2 dan 3 boleh menggunakan file CSV contoh atau fixture untuk menguji fungsi perhitungan sebelum API transaksi selesai. Jangan membuat skema database alternatif untuk kebutuhan sementara.

### Tahap 3 — Integrasi backend

1. Pastikan model dan koneksi database anggota 1 sudah dapat digunakan.
2. Setiap anggota menyediakan Blueprint route dan service modulnya.
3. Daftarkan seluruh Blueprint pada aplikasi Flask melalui titik registrasi yang disepakati.
4. Pastikan prefix route menjadi `/api/v1`.
5. Uji endpoint menggunakan database lokal yang sudah diinisialisasi dan diisi dataset uji.

### Tahap 4 — Integrasi frontend

- Anggota 1 menyediakan layout utama, sidebar, topbar, dan struktur template.
- Setiap anggota membuat HTML halaman di folder pages/.
- Setiap anggota membuat JavaScript modul masing-masing di static/js/modules/.
- Setiap modul mengekspor fungsi inisialisasi.
- Integrasi fungsi modul dilakukan melalui app.js.
- Seluruh request API menggunakan api.js.
- CSS global dikelola bersama dengan koordinasi.

### Tahap 5 — Pengujian alur lengkap

Uji perjalanan data berikut:
1. Input transaksi melalui form.
2. Periksa transaksi pada daftar.
3. Ubah transaksi dan pastikan detail diperbarui.
4. Hapus transaksi uji.
5. Impor CSV valid.
6. Periksa dashboard, komposisi, dan tren.
7. Periksa statistik deskriptif dan probabilitas.
8. Buat/lihat ringkasan laporan.
9. Ekspor CSV dan pastikan formatnya sesuai.

## 2. Contoh skenario integrasi

Gunakan dataset uji kecil yang mudah dihitung manual. Contoh berikut bersifat ilustrasi, bukan data operasional:

| Tanggal | ID transaksi | Kode nasabah | Kategori | Berat |
|---|---|---|---|---:|
| 2026-11-02 | TR001 | NS001 | Plastik | 2 |
| 2026-11-02 | TR001 | NS001 | Kertas | 1 |
| 2026-11-04 | TR002 | NS002 | Plastik | 3 |
| 2026-11-10 | TR003 | NS001 | Logam | 4 |

Dari empat baris detail tersebut:
- jumlah detail = 4;
- jumlah transaksi = 3;
- total berat = 10 kg;
- nasabah aktif unik = 2;
- berat Plastik = 5 kg;
- berat Kertas = 1 kg;
- berat Logam = 4 kg.

Gunakan contoh ini untuk mengecek apakah anggota 1, 2, dan 3 memakai definisi hitung yang sama. Angka ini bukan expected result untuk dataset lain.

## 3. Kontrak antaranggota

| Pengguna data | Membutuhkan dari | Hal yang harus sama |
|---|---|---|
| Anggota 2 | Anggota 1 | tabel transaksi/detail, kategori, filter tanggal |
| Anggota 3 | Anggota 1 | tabel transaksi/detail, tanggal, kode nasabah, berat |
| Anggota 3 | Anggota 2 | definisi minggu, nasabah aktif, ringkasan tren |
| Frontend transaksi | Anggota 1 | payload POST/PUT, bentuk response transaksi |
| Frontend dashboard | Anggota 2 | nama field dashboard, komposisi, tren |
| Frontend analitik/laporan | Anggota 3 | nama field statistik dan probabilitas |

## 4. Perubahan kontrak

Jika ada perubahan:
1. tulis perubahan yang diusulkan;
2. sebutkan alasan;
3. identifikasi semua modul yang terdampak;
4. dapatkan persetujuan anggota terkait;
5. perbarui dokumen kontrak;
6. ubah kode dan test dalam PR yang sama;
7. informasikan perubahan setelah merge.

Contoh perubahan yang harus disepakati:
- menambah/menghapus kolom;
- mengganti nama field JSON;
- mengubah satuan;
- mengubah definisi minggu;
- mengubah denominator peluang;
- mengubah cara menghitung komposisi;
- mengubah aturan CSV.

## 5. Daftar pemeriksaan demo

- [ ] Database dapat diinisialisasi.
- [ ] Aplikasi berjalan dari instruksi README.
- [ ] API health memberi status database terhubung.
- [ ] Kategori awal tampil pada form.
- [ ] Transaksi multi-detail tersimpan dengan benar.
- [ ] Dashboard membedakan transaksi dan detail.
- [ ] Komposisi menampilkan metrik sesuai pilihan.
- [ ] Tren memakai batas minggu Senin–Minggu.
- [ ] Statistik menyebutkan unit observasi.
- [ ] Probabilitas menyebutkan denominator dan asumsi.
- [ ] Laporan menunjukkan periode dan keterbatasan data.
- [ ] CSV valid dapat diimpor dan diekspor.
- [ ] CSV tidak valid tidak menyebabkan penyimpanan sebagian.
- [ ] Tidak ada database/secret lokal di Git.

## 6. Keputusan terbuka yang harus disepakati tim

Hal berikut tidak boleh ditentukan diam-diam oleh satu anggota:
- metode kuartil/interpolasi untuk Q1 dan Q3;
- representasi modus jika ada beberapa modus;
- apakah fitur korelasi opsional akan diimplementasikan;
- detail cakupan estimasi nilai kotor pada dashboard/laporan;
- jika dibutuhkan migrasi skema setelah versi awal.

Catat keputusan akhir pada dokumen proyek atau README agar dapat dirujuk semua anggota.
