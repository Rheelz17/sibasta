# SIBASTA — API Contract v1

Dokumen ini menjadi kesepakatan komunikasi antara frontend HTML/CSS/JavaScript dan backend Python Flask. Semua endpoint menggunakan prefix `/api/v1` dan mengirim/menerima JSON kecuali endpoint file CSV.

## 1. Aturan umum

### Base URL lokal

```text
http://127.0.0.1:5000/api/v1
```

### Format respons berhasil

```json
{
  "success": true,
  "message": "Data berhasil diproses",
  "data": {}
}
```

### Format respons gagal

```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Berat harus lebih dari 0 kg",
    "details": []
  }
}
```

### Kode HTTP

| Status | Penggunaan |
|---:|---|
| 200 | Request berhasil |
| 201 | Data berhasil dibuat |
| 400 | Parameter atau payload tidak valid |
| 404 | Data tidak ditemukan |
| 409 | Konflik, misalnya ID transaksi duplikat |
| 413 | File impor melebihi batas ukuran |
| 500 | Kesalahan internal yang tidak diharapkan |

### Format dan aturan parameter bersama

- Tanggal: `YYYY-MM-DD`.
- `start_date` dan `end_date` bersifat opsional, tetapi jika keduanya diisi maka `start_date` tidak boleh melewati `end_date`.
- Filter tanggal inklusif pada kedua batas.
- Berat menggunakan kilogram (kg).
- Harga menggunakan rupiah per kg (integer).
- ID pada path (`{transaction_id}`) adalah primary key internal SQLite (`transaksi.id`), bukan `id_transaksi` yang terlihat pengguna.
- Endpoint GET untuk daftar mendukung `page` (default 1) dan `per_page` (default 10, maksimum 100) jika relevan.
- Seluruh query analitik membaca data dari database yang sama; frontend tidak menghitung ulang indikator utama.

## 2. Health dan kategori

### `GET /health`

Memastikan backend berjalan dan database dapat diakses.

Contoh respons:

```json
{
  "success": true,
  "data": {
    "status": "ok",
    "database": "connected"
  }
}
```

### `GET /categories`

Mengambil kategori aktif untuk form dan grafik.

Contoh respons:

```json
{
  "success": true,
  "data": [
    {"id": 1, "nama": "Plastik", "harga_default_per_kg": 3000, "warna": "#2f7fbf"},
    {"id": 2, "nama": "Kertas", "harga_default_per_kg": 1500, "warna": "#b5782c"}
  ]
}
```

Versi 1 tidak menyediakan CRUD kategori dari UI; kategori awal di-seed dari `database/schema.sql`. Kategori yang pernah dipakai sebaiknya dinonaktifkan, bukan dihapus.

## 3. Transaksi dan rincian setoran — Anggota 1

### `GET /customers`

Mengembalikan `success: true` dan daftar `data` berurutan menurut kode. Setiap profil berisi `kode`, `nama`, `alamat`, `telepon`, `status`, dan boolean `perlu_dilengkapi`. Setoran manual dan impor CSV yang memakai kode baru mendaftarkan profil sementara dengan nama `Nasabah <kode>` dan `perlu_dilengkapi: true`.

### `GET /transactions`

Mengambil daftar transaksi dengan rincian bertingkat.

Query opsional:

- `start_date`, `end_date`
- `category_id`
- `q` (mencari ID transaksi/kode nasabah/catatan)
- `page`, `per_page`

Contoh respons:

```json
{
  "success": true,
  "data": {
    "items": [
      {
        "id": 1,
        "id_transaksi": "TR001",
        "tanggal": "2026-12-05",
        "kode_nasabah": "NS001",
        "sumber": "manual",
        "total_berat_kg": 4.0,
        "details": [
          {
            "id": 11,
            "kategori_id": 1,
            "kategori_sampah": "Plastik",
            "berat_kg": 2.5,
            "harga_per_kg": 3000,
            "catatan": "Botol plastik"
          },
          {
            "id": 12,
            "kategori_id": 2,
            "kategori_sampah": "Kertas",
            "berat_kg": 1.5,
            "harga_per_kg": 1500,
            "catatan": "Kertas bekas"
          }
        ]
      }
    ],
    "pagination": {"page": 1, "per_page": 10, "total": 1, "pages": 1, "detail_total": 2}
  }
}
```
Keterangan pagination:
- total: jumlah header transaksi yang sesuai filter.
- detail_total: jumlah seluruh detail dari transaksi
  yang sesuai filter.
- page: halaman transaksi yang sedang ditampilkan.
- per_page: jumlah transaksi per halaman.

Pagination dilakukan berdasarkan transaksi,
bukan jumlah baris detail yang ditampilkan frontend.

### GET `/api/v1/transactions/next-code`
Menghasilkan saran ID transaksi otomatis dengan format TR001,
TR002, dan seterusnya.

Nomor ditentukan berdasarkan jumlah transaksi yang saat ini
tersimpan di database, termasuk transaksi manual dan hasil impor CSV.

Jumlah yang dihitung adalah jumlah header transaksi unik,
bukan jumlah detail kategori.

Contoh:
- 0 transaksi: TR001
- 40 transaksi: TR041

Endpoint hanya memberikan saran ID, bukan reservasi.
Constraint UNIQUE pada database tetap menjadi pengaman duplikasi.

Respons sukses:
```json
{
  "success": true,
  "data": {
    "id_transaksi": "TR041"
  }
}
```

### `GET /transactions/{transaction_id}`

Mengambil satu transaksi beserta semua detailnya. `{transaction_id}` adalah ID internal integer.

### `POST /transactions`

Membuat satu transaksi dengan satu atau beberapa rincian. Simpan header dan seluruh detail dalam satu database transaction agar tidak ada transaksi setengah tersimpan.

Request:

```json
{
  "id_transaksi": "TR041",
  "tanggal": "2026-12-05",
  "kode_nasabah": "NS001",
  "items": [
    {
      "kategori_id": 1,
      "berat_kg": 2.5,
      "harga_per_kg": 3000,
      "catatan": "Botol plastik"
    },
    {
      "kategori_id": 2,
      "berat_kg": 1.5,
      "harga_per_kg": 1500,
      "catatan": "Kertas bekas"
    }
  ]
}
```

Backend menetapkan `sumber = manual` untuk pencatatan manual; frontend tidak boleh menentukan nilai sumber. Aturan: `items` wajib berisi minimal satu detail; `id_transaksi` harus unik; kategori tidak boleh berulang dalam satu transaksi; seluruh detail memakai tanggal dan nasabah dari header transaksi.

### `PUT /transactions/{transaction_id}`

Memperbarui transaksi secara utuh. Payload memuat header dan seluruh array `items` terbaru. Implementasi mengganti rincian lama dengan rincian baru dalam satu database transaction. Frontend harus mengirim seluruh detail transaksi, bukan hanya detail yang berubah.

### `DELETE /transactions/{transaction_id}`

Menghapus satu transaksi beserta detailnya (cascade). UI harus meminta konfirmasi pengguna.

### `GET /export/csv`

Mengunduh data dalam format satu baris per detail. Kolom ekspor harus lengkap:

```text
tanggal,id_transaksi,kode_nasabah,kategori_sampah,berat_kg,jumlah_unit,harga_per_kg,catatan,sumber
```

Ekspor mengikuti filter tanggal/kategori jika parameter diberikan.

## 4. Impor CSV — Anggota 1

### `POST /import/csv`

`Content-Type: multipart/form-data`.

Field:
- `file`: file CSV.
- `mode`: `replace` atau `append`.
- `confirm_replace`: wajib bernilai `true` jika mode `replace`.
Mode `replace` ditolak jika konfirmasi tidak diberikan.

Ketentuan:

1. UI boleh menampilkan preview file sebelum dikirim. Backend tetap melakukan validasi ulang. Endpoint hanya menyimpan jika seluruh baris valid; jika ada kesalahan, kembalikan daftar kesalahan dan jangan mengubah database.
2. CSV memiliki satu baris per detail; baris dengan `id_transaksi` sama digabung menjadi satu transaksi.
3. Metadata header untuk ID transaksi yang sama (tanggal, kode nasabah) harus konsisten.
4. Wajib: `tanggal`, `id_transaksi`, `kategori_sampah`, `berat_kg`.
5. Opsional: `kode_nasabah`, `jumlah_unit`, `harga_per_kg`, `catatan`.
6. `sumber` ditetapkan backend menjadi `csv`; jangan mempercayai nilai sumber dari file.
7. `append`: tolak konflik ID transaksi dengan database, kecuali tim nanti menyepakati mekanisme merge khusus.
8. `replace`: ganti seluruh transaksi, tetapi hanya setelah preview dan konfirmasi eksplisit.
9. Terapkan validasi all-or-nothing: jika ada baris tidak valid, tampilkan kesalahan dan jangan menyimpan sebagian file.
10. Eksekusi penggantian/penambahan dalam satu transaksi database. Untuk `replace`, hapus data lama hanya setelah seluruh file lolos validasi, dalam transaksi database yang sama.

Respons sukses contoh:

```json
{
  "success": true,
  "message": "Impor CSV berhasil",
  "data": {"transactions_created": 12, "details_created": 24, "rows_rejected": 0}
}
```

## 5. Dashboard, komposisi, dan tren — Anggota 2

Semua endpoint berikut memakai definisi kalender yang sama dan menerima `start_date` serta `end_date` inklusif. Lihat bagian Filter dan konsistensi.

### `GET /dashboard`

Mengembalikan:
- `total_berat_kg`
- `jumlah_transaksi`
- `nasabah_aktif`
- `kategori_dominan` (berdasarkan berat)
- `estimasi_nilai_kotor` menjumlahkan rincian dengan harga tercatat. Nilainya `null` jika tidak ada rincian berharga. `jumlah_rincian` dan `rincian_berharga` menunjukkan cakupan harga, termasuk harga nol.
- seri tren dan/atau ringkasan yang diperlukan dashboard.

Gunakan `include_monthly=0` untuk menghilangkan seri bulanan jika klien memiliki grafik tersendiri. Respons standar menyertakan `mingguan`, `bulanan`, `kategori`, `penyetor_terbanyak`, dan `berat_dengan_harga` (kg). `saldo_nasabah` menjumlahkan nilai setoran dengan kode nasabah dan harga tercatat sepanjang riwayat. Filter periode berlaku pada nilai setoran di dashboard dan peringkat penyetor.

### `GET /composition?metric=weight`

`metric`:
- `weight`: jumlah berat per kategori.
- `count`: jumlah baris detail per kategori, bukan jumlah transaksi unik.

Respons setiap kategori minimal berisi `kategori_id`, `nama`, `value`, `share_percent`, `total_berat_kg`, dan `jumlah_detail`.

`data` berisi daftar kategori yang memiliki rincian. Jika total metrik nol, persentase setiap kategori bernilai nol.

### `GET /trends?granularity=week`

`granularity`: `week` atau `month`.

Respons berisi titik per periode: `period_start`, `label`, `total_berat_kg`, `jumlah_transaksi`, dan `nasabah_aktif`. Gunakan `breakdown=1` untuk menyertakan berat per kategori dan nama kategori dominan pada setiap titik.

`data` berupa daftar berurutan dari periode terlama. Parameter opsional `periods=4|8` membatasi hasil ke sejumlah periode tercatat terakhir setelah filter tanggal dan minggu diterapkan.

Definisi minggu: Senin–Minggu. Untuk versi pertama, periode yang muncul adalah periode yang memiliki transaksi tercatat. Jangan otomatis menganggap periode tanpa baris sebagai 0 kg tanpa kalender operasional/penanda kelengkapan data.

## 6. Statistik deskriptif dan probabilitas — Anggota 3

### `GET /analytics/descriptive?unit=weekly`

`unit`:
- `weekly`: total berat dalam filter per minggu kalender yang memiliki setoran.
- `transaction`: total berat per transaksi.
- `item`: berat per baris detail.

Respons minimal:

```json
{
  "success": true,
  "data": {
    "unit": "weekly",
    "n": 8,
    "mean": 22.5,
    "median": 23.0,
    "mode": null,
    "min": 15.0,
    "max": 30.0,
    "range": 15.0,
    "sample_variance": 22.8571,
    "sample_std_dev": 4.781,
    "q1": 19.5,
    "q3": 25.25,
    "iqr": 5.75,
    "histogram": []
  }
}
```

Catatan: angka di atas hanya ilustrasi bentuk response. `sample_variance` dan `sample_std_dev` bernilai `null` jika jumlah observasi kurang dari dua. Jika modus tidak ada atau terdapat lebih dari satu modus, jelaskan bentuk hasilnya secara konsisten.

### `GET /weekly-targets` dan `PUT /weekly-targets`

GET mengembalikan kategori aktif (`category_id`, `name`, `target_kg`), `total_target_kg`, `configured_count`, dan `category_count`. PUT memperbarui daftar berdasarkan ID secara atomik.

```json
{"targets": [{"category_id": 12, "target_kg": 80}, {"category_id": 14, "target_kg": null}]}
```

`null` mengosongkan target, sementara `0` menetapkan target nol. Target dibatasi 0–1.000.000.000 kg dengan maksimum tiga angka desimal. Kategori yang tidak disebut tetap mengikuti nilai tersimpan. Duplikasi ID dan kategori yang tidak aktif ditolak.

### `GET /weekly-targets/achievement`

Gunakan `week_start=YYYY-MM-DD` dengan tanggal Senin tanpa melebihi minggu berjalan. Jika dihilangkan, endpoint mengembalikan minggu berjalan hingga hari ini. Respons mencakup `week`, `settings`, `current_week`, serta `earliest_week` untuk navigasi. Minggu evaluasi dihitung terpisah dari filter analisis. Klien yang mengambil kartu ini secara terpisah dapat memakai `include_targets=0` pada Dashboard.

### `GET /analytics/probability`

Menggabungkan `target_achievement`, `conditional_probability`, `binomial_probability`, dan komposisi pada satu snapshot SQLite. Rute `/analytics/probability/target`, `/conditional`, dan `/binomial` tetap tersedia di bawah prefiks probabilitas. Parameter opsional `target_kg` pada rute probabilitas menjalankan simulasi total sementara. Target per kategori dan kejadian simultan tetap berasal dari konfigurasi operasional.

- `target_achievement` memuat target total, hasil per kategori dan simultan (`joint`), awal dan akhir observasi, serta `weekly_series` untuk minggu lengkap. `weeks_observed`, `weeks_met`, `weeks_not_met`, `empirical_probability`, dan komplemennya dilaporkan untuk setiap kejadian.
- `weekly_recap` memuat berat, target, persen, selisih, status, dan kategori per minggu. Dashboard menyediakan data yang sama di `target_achievement`. Ketika penyebut nol atau target belum terisi, persen dikirim sebagai `null`.
- Probabilitas bersyarat memakai minggu pengamatan dengan jumlah nasabah aktif minimal median sebagai penyebut. Korelasi Pearson tersedia jika kedua variabel bervariasi.
- Distribusi binomial memakai `p` empiris target total, `1 ≤ n ≤ 30` dan `0 ≤ k ≤ n`. Jika `p` tidak tersedia, peluang tepat/minimal `k` adalah `null` dan distribusinya kosong. Model mengasumsikan peluang tetap dan percobaan independen.

## 7. Ringkasan laporan

### `GET /reports/summary`

Mengembalikan ringkasan periode, komposisi, statistik, rekap kategori per minggu, dan peluang berdasarkan target operasional. Parameter `target_kg` ditolak karena laporan memakai sumber target tersimpan. Halaman laporan dan dokumen cetak PDF merender respons yang sama. `descriptive_weekly.interpretation` juga digunakan pada halaman statistik.

## 8. Filter dan konsistensi

- `period` berlaku pada Dashboard, komposisi, tren, statistik, probabilitas, dan laporan. Nilai mingguan: `week`, `last-week`, `4w`, `8w`, `12w`, `26w`, `52w`. Nilai bulanan: `month`, `last-month`, `3m`, `6m`, `12m`, `24m`, `36m`. `all` mencakup seluruh data aktual. Rentang mingguan memakai Senin–Minggu. Rentang terakhir mencakup periode berjalan hingga hari ini dalam zona waktu Asia/Jakarta. Batas tanggal ISO opsional memotong rentang tersebut.
- Pada laporan, minggu terpotong memuat berat yang ada dalam rentang. Persentase, selisih, dan hasil pencapaian mingguan tidak dinilai pada potongan minggu.
- Setiap komponen menyimpan pilihan sendiri. Jenis periode mengelompokkan grafik tren. Unit statistik dan minggu evaluasi target tetap dipilih secara terpisah.
- `weeks=4|8` tetap tersedia untuk pemanggil lama tanpa filter bulan. Pemotongan tren `periods=4|8` hanya membatasi kelompok yang ditampilkan. Parameter `granularity=week|month` menentukan pengelompokan, bukan rentang data.
- Peluang mencakup minggu lengkap di antara minggu dengan setoran pertama dan terakhir. Berat kategori pada minggu tanpa setoran dalam rentang tersebut adalah nol. Kondisi operasi di luar rentang setoran belum tercatat.
- Filter khusus kategori hanya berlaku pada halaman/analisis yang relevan.
- Semua agregasi menggunakan transaksi dan detail dari SQLite; hindari membuat salinan data permanen di frontend.
- Data angka dikirim sebagai JSON number, bukan string berformat rupiah/kg. Format tampilan dilakukan di frontend.
- Tanggal dikirim sebagai string ISO `YYYY-MM-DD`.
- Nilai opsional yang tidak tersedia dikirim sebagai `null`, bukan angka 0.
- Error tidak boleh mengungkap traceback atau path lokal kepada pengguna.

