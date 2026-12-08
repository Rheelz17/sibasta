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
            "jumlah_unit": 12,
            "harga_per_kg": 3000,
            "catatan": "Botol plastik"
          },
          {
            "id": 12,
            "kategori_id": 2,
            "kategori_sampah": "Kertas",
            "berat_kg": 1.5,
            "jumlah_unit": 8,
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
      "jumlah_unit": 12,
      "harga_per_kg": 3000,
      "catatan": "Botol plastik"
    },
    {
      "kategori_id": 2,
      "berat_kg": 1.5,
      "jumlah_unit": 8,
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

Semua endpoint berikut menerima `start_date` dan `end_date` inklusif. Parameter opsional `weeks=4|8` memilih minggu terakhir dengan transaksi tercatat dalam rentang tersebut. Nilai `all` mencakup seluruh minggu.

### `GET /dashboard`

Mengembalikan:
- `total_berat_kg`
- `jumlah_transaksi`
- `nasabah_aktif`
- `kategori_dominan` (berdasarkan berat)
- `estimasi_nilai_kotor` (opsional; hanya dari detail dengan harga tercatat, disertai coverage harga)
- seri tren dan/atau ringkasan yang diperlukan dashboard.

Respons menyertakan `mingguan`, `bulanan`, `kategori`, `penyetor_terbanyak`, dan `berat_dengan_harga` (kg). `saldo_nasabah` menjumlahkan nilai setoran dengan kode nasabah dan harga tercatat sepanjang riwayat. Filter periode berlaku pada nilai setoran di dashboard dan peringkat penyetor.

### `GET /composition?metric=weight`

`metric`:
- `weight`: jumlah berat per kategori.
- `count`: jumlah baris detail per kategori, bukan jumlah transaksi unik.
- `units`: jumlah unit per kategori; NULL tidak dihitung.

Respons setiap kategori minimal berisi `kategori_id`, `nama`, `value`, `share_percent`, `total_berat_kg`, `jumlah_detail`, dan `jumlah_unit`.

`data` berisi daftar kategori yang memiliki rincian. Jika total metrik nol, persentase setiap kategori bernilai nol.

### `GET /trends?granularity=week`

`granularity`: `week` atau `month`.

Respons berisi titik per periode: `period_start`, `label`, `total_berat_kg`, `jumlah_transaksi`, dan `nasabah_aktif`.

`data` berupa daftar berurutan dari periode terlama. Parameter opsional `periods=4|8` membatasi hasil ke sejumlah periode tercatat terakhir setelah filter tanggal dan minggu diterapkan.

Definisi minggu: Senin–Minggu. Untuk versi pertama, periode yang muncul adalah periode yang memiliki transaksi tercatat. Jangan otomatis menganggap periode tanpa baris sebagai 0 kg tanpa kalender operasional/penanda kelengkapan data.

## 6. Statistik deskriptif dan probabilitas — Anggota 3

### `GET /analytics/descriptive?unit=weekly`

`unit`:
- `weekly`: total berat per minggu kalender.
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

### `GET /analytics/probability/target?target_kg=20`

Menghitung banyak minggu yang tercatat dan mencapai target.

Respons minimal: `target_kg`, `weeks_observed`, `weeks_met`, `weeks_not_met`, `empirical_probability`, `complement_probability`.

Peluang empiris = minggu tercatat yang mencapai target / seluruh minggu yang memiliki transaksi tercatat. Respons dan UI harus menyebutkan batasan ini.

### `GET /analytics/probability/conditional?target_kg=20`

Menghitung peluang empiris pencapaian target pada minggu dengan jumlah nasabah aktif >= median jumlah nasabah aktif mingguan. Jika kode nasabah tidak tersedia atau denominator nol, kembalikan status yang menjelaskan analisis tidak dapat dihitung.

### `GET /analytics/probability/binomial?n=8&k=6&target_kg=20`

Simulasi model binomial dengan:
- `p`: proporsi historis pencapaian target dari data yang terpilih.
- `n`: jumlah percobaan simulasi (1–30).
- `k`: batas minimum keberhasilan (0–n).

Kembalikan `p`, `n`, `k`, `probability_exact_k` (peluang tepat k keberhasilan), dan `probability_at_least_k` (peluang minimal k keberhasilan). Jelaskan asumsi independensi dan peluang keberhasilan tetap. Ini simulasi teoretis, bukan ramalan operasional.

### `GET /analytics/correlation?x=active_customers&y=weekly_weight`

Opsional mengikuti elemen korelasi pada prototipe. Pisahkan dari probabilitas bersyarat karena korelasi bukan probabilitas. Kembalikan jumlah pasangan observasi, koefisien Pearson, dan catatan interpretasi. Jangan membuat klaim sebab-akibat.

## 7. Ringkasan laporan — Anggota 3 bersama Anggota 2

### `GET /reports/summary`

Mengembalikan objek gabungan yang dibutuhkan halaman laporan: metadata periode, ringkasan dataset, komposisi, statistik mingguan, dan pencapaian target. Laporan HTML/PDF pada tahap awal boleh tetap dirender melalui frontend menggunakan data dari endpoint ini.

## 8. Filter dan konsistensi

- Dashboard, composition, trends, descriptive, probability, dan reports harus menerapkan periode yang sama jika pengguna memilih filter global.
- Filter khusus kategori hanya berlaku pada halaman/analisis yang relevan.
- Semua agregasi menggunakan transaksi dan detail dari SQLite; hindari membuat salinan data permanen di frontend.
- Data angka dikirim sebagai JSON number, bukan string berformat rupiah/kg. Format tampilan dilakukan di frontend.
- Tanggal dikirim sebagai string ISO `YYYY-MM-DD`.
- Nilai opsional yang tidak tersedia dikirim sebagai `null`, bukan angka 0.
- Error tidak boleh mengungkap traceback atau path lokal kepada pengguna.

