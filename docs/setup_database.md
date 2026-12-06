# SIBASTA — Cara Memasang Database Lokal

Panduan untuk Windows PowerShell dan VS Code. SQLite sudah tersedia melalui modul `sqlite3` bawaan Python; tidak perlu menginstal server database terpisah.

## 1. Pastikan struktur folder

Salin folder/file dari paket ini ke repository SIBASTA sehingga hasilnya memiliki:

```text
sibasta/
├── app/
├── database/
│   └── schema.sql
├── docs/
│   ├── database_schema.md
│   ├── api_contract.md
│   └── setup_database.md
├── instance/
├── scripts/
│   └── init_db.py
├── run.py
└── requirements.txt
```

Buat folder `instance` jika belum ada. Folder ini menjadi lokasi database lokal.

## 2. Aktifkan virtual environment

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

Mac/Linux:

```bash
source .venv/bin/activate
```

## 3. Buat database pertama kali

Pastikan terminal berada di root repository (folder yang memiliki `run.py`), lalu jalankan:

```bash
python scripts/init_db.py
```

Jika berhasil, skrip menampilkan lokasi database dan jumlah kategori awal. File berikut akan dibuat:

```text
instance/sibasta.db
```

Skrip menggunakan Python `sqlite3` bawaan dan menjalankan `database/schema.sql`. Kategori awal Plastik, Kertas, Logam, Kaca, dan Lainnya akan otomatis dimasukkan.

## 4. Verifikasi database

Cara paling mudah:

- Buka folder `instance` di VS Code.
- Pastikan `sibasta.db` ada.
- Gunakan ekstensi SQLite Viewer/Database Client untuk melihat tabel jika diperlukan.
- Pastikan ada tabel `kategori_sampah`, `transaksi`, `detail_transaksi`, dan `schema_meta`.
- Pastikan tabel kategori berisi lima kategori awal.

Alternatif menggunakan Python:

```bash
python -c "import sqlite3; c=sqlite3.connect('instance/sibasta.db'); print(c.execute(\"SELECT name FROM sqlite_master WHERE type='table' ORDER BY name\").fetchall()); print(c.execute('SELECT nama FROM kategori_sampah').fetchall()); c.close()"
```

## 5. Hubungkan Flask-SQLAlchemy

Pastikan konfigurasi aplikasi memakai lokasi database yang sama. Dengan `instance_relative_config=True`, URI yang disarankan:

```python
SQLALCHEMY_DATABASE_URI = "sqlite:///sibasta.db"
```

Pada pola Flask-SQLAlchemy, URI relatif ini mengarah ke `instance/sibasta.db`.

Model ORM di `app/models.py` harus memetakan nama tabel dan kolom yang sama persis dengan `database/schema.sql`. Jangan membuat database kedua dengan nama/lokasi berbeda.

### Aktifkan foreign key untuk setiap koneksi SQLAlchemy

SQLite tidak mengaktifkan foreign key secara default pada setiap koneksi. Tambahkan listener berikut satu kali pada modul ekstensi/database (misalnya `app/extensions.py`):

```python
from sqlalchemy import event
from sqlalchemy.engine import Engine

@event.listens_for(Engine, "connect")
def enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    module_name = dbapi_connection.__class__.__module__
    if module_name.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
```

Jangan memanggil `db.create_all()` untuk membuat ulang tabel yang sama jika database sudah dibuat dari `schema.sql`. Pilih satu sumber skema dan jaga model SQLAlchemy tetap sinkron. Untuk baseline proyek ini, `schema.sql` adalah acuan skema awal; perubahan struktur berikutnya harus dilakukan melalui prosedur migrasi yang disepakati tim.

## 6. Jalankan Flask

```bash
python run.py
```

Buka browser di:

```text
http://127.0.0.1:5000
```

Pada tahap database saja, halaman belum otomatis membaca data transaksi sampai model dan endpoint transaksi dibuat. Database awal baru berisi master kategori dan tabel kosong untuk transaksi.

## 7. Dataset contoh untuk pengujian

File `data/contoh_setoran.csv` berisi data sintetis 40 baris yang meniru struktur data demonstrasi pada prototipe. Gunakan file ini untuk menguji impor CSV dan modul analitik setelah endpoint impor tersedia. Data ini bukan data lapangan.

## 8. Setiap anggota membuat database pengembangan sendiri

Setiap anggota menjalankan `python scripts/init_db.py` pada clone repository masing-masing. Dengan demikian, setiap laptop memiliki file `instance/sibasta.db` sendiri tetapi skema dan kategori awalnya sama.

Jangan mengirim file database ke GitHub. Yang dibagikan melalui Git adalah `database/schema.sql`, `scripts/init_db.py`, model, routes, services, serta dokumentasi.

## 9. Backup dan reset

Backup sederhana: tutup aplikasi atau pastikan tidak ada penulisan yang berjalan, lalu salin `instance/sibasta.db` ke lokasi backup terpisah.

Untuk membuat ulang database pengembangan dari nol:

```bash
python scripts/init_db.py --reset
```

PERINGATAN: `--reset` menghapus database lokal yang ada sebelum membuat ulang. Semua transaksi dalam database tersebut akan hilang. Jangan jalankan pada database berisi data yang ingin dipertahankan.

## 10. Catatan penting

- Jangan meletakkan file SQLite di folder sinkronisasi cloud atau network drive untuk diakses langsung oleh beberapa komputer.
- Untuk akses beberapa perangkat, satu komputer menjalankan Flask dan SQLite; perangkat lain mengakses Flask lewat jaringan lokal. Jangan biarkan setiap perangkat membuka file `.db` yang sama secara langsung.
- Jangan commit `.db`, `.db-wal`, atau `.db-shm` ke GitHub.

## 11. Menjalankan pengujian

Pengujian menggunakan pytest dan database sementara
yang dibuat dari database/schema.sql.

Jalankan seluruh pengujian:

python -m pytest tests/ -v

Database pengujian tidak menggunakan
instance/sibasta.db sehingga data pengembangan
tidak terpengaruh.

Struktur folder pengujian:

tests/
├── conftest.py
├── test_health_categories.py
├── test_transactions.py
└── test_csv.py