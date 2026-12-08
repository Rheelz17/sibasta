
import csv
import io

from datetime import datetime
from decimal import Decimal, InvalidOperation

from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import Category, Transaction, TransactionDetail

from .errors import ValidationError, ConflictError
from .customer_service import ensure_customer
from .validators import validate_transaction_payload


# =====================================================
# KONFIGURASI CSV
# =====================================================

REQUIRED_HEADERS = {
    "tanggal",
    "id_transaksi",
    "kategori_sampah",
    "berat_kg"
}

OPTIONAL_HEADERS = {
    "kode_nasabah",
    "jumlah_unit",
    "harga_per_kg",
    "catatan"
}

ALLOWED_HEADERS = (
    REQUIRED_HEADERS
    | OPTIONAL_HEADERS
    | {"sumber"}
)

EXPORT_HEADERS = [
    "tanggal",
    "id_transaksi",
    "kode_nasabah",
    "kategori_sampah",
    "berat_kg",
    "jumlah_unit",
    "harga_per_kg",
    "catatan",
    "sumber"
]


# =====================================================
# MEMBACA DAN MEMVALIDASI CSV
# =====================================================

def _read_and_validate_csv(file):
    """
    Membaca CSV, memvalidasi setiap baris,
    lalu mengelompokkan detail berdasarkan ID transaksi.

    Fungsi ini belum melakukan perubahan database.
    """

    raw_content = file.read()

    if not raw_content:
        raise ValidationError(
            "File CSV kosong."
        )

    # File harus menggunakan UTF-8.
    # utf-8-sig juga menangani file dengan BOM dari Excel.
    try:
        content = raw_content.decode("utf-8-sig")

    except UnicodeDecodeError:
        raise ValidationError(
            "File harus menggunakan encoding UTF-8."
        )

    if "\x00" in content:
        raise ValidationError(
            "File CSV mengandung karakter yang tidak valid."
        )

    reader = csv.DictReader(
        io.StringIO(content, newline=""),
        restkey="__extra_fields__",
        restval=None
    )

    raw_headers = reader.fieldnames

    if not raw_headers:
        raise ValidationError(
            "Header CSV tidak ditemukan."
        )

    # Normalisasi nama kolom.
    headers = [
        str(header).strip().lower()
        if header is not None else ""
        for header in raw_headers
    ]

    # Periksa kolom yang duplikat.
    if len(headers) != len(set(headers)):
        raise ValidationError(
            "Terdapat nama kolom CSV yang duplikat."
        )

    reader.fieldnames = headers

    missing_headers = REQUIRED_HEADERS - set(headers)

    if missing_headers:
        raise ValidationError(
            "Kolom wajib CSV belum lengkap.",
            details=[
                {
                    "field": header,
                    "message": "Kolom wajib tidak ditemukan."
                }
                for header in sorted(missing_headers)
            ]
        )

    unknown_headers = set(headers) - ALLOWED_HEADERS

    if unknown_headers:
        raise ValidationError(
            "Terdapat kolom CSV yang tidak dikenal.",
            details=[
                {
                    "field": header,
                    "message": "Kolom tidak didukung."
                }
                for header in sorted(unknown_headers)
            ]
        )

    # Ambil semua kategori untuk mencocokkan nama kategori.
    categories = db.session.execute(
        select(Category)
    ).scalars().all()

    category_map = {
        category.nama.strip().casefold(): category
        for category in categories
    }

    active_categories = [
        category
        for category in categories
        if category.aktif == 1
    ]

    fallback_category_id = (
        active_categories[0].id
        if active_categories
        else 1
    )

    groups = {}
    errors = []
    data_rows = 0

    try:
        for row in reader:

            # Nomor baris CSV, termasuk header.
            row_number = reader.line_num

            # Abaikan baris kosong.
            if not any(
                str(value or "").strip()
                for key, value in row.items()
                if key != "__extra_fields__"
            ):
                continue

            data_rows += 1

            # Periksa jumlah kolom.
            if row.get("__extra_fields__"):
                errors.append({
                    "row": row_number,
                    "message": "Jumlah kolom pada baris ini tidak sesuai header."
                })
                continue

            # Bersihkan spasi.
            cleaned_row = {
                key: (
                    value.strip()
                    if isinstance(value, str)
                    else value
                )
                for key, value in row.items()
                if key != "__extra_fields__"
            }

            row_errors = []

            # -----------------------------------------
            # 1. Validasi kategori
            # -----------------------------------------

            category_name = (
                cleaned_row.get("kategori_sampah") or ""
            ).strip()

            category = category_map.get(
                category_name.casefold()
            )

            if not category_name:
                row_errors.append({
                    "row": row_number,
                    "field": "kategori_sampah",
                    "message": "Nama kategori wajib diisi."
                })

                category_id = fallback_category_id

            elif category is None:
                row_errors.append({
                    "row": row_number,
                    "field": "kategori_sampah",
                    "message": f"Kategori '{category_name}' tidak ditemukan."
                })

                category_id = fallback_category_id

            elif category.aktif != 1:
                row_errors.append({
                    "row": row_number,
                    "field": "kategori_sampah",
                    "message": f"Kategori '{category_name}' sudah tidak aktif."
                })

                category_id = fallback_category_id

            else:
                category_id = category.id

            # -----------------------------------------
            # 2. Validasi format transaksi
            # -----------------------------------------

            payload = {
                "id_transaksi": cleaned_row.get("id_transaksi"),
                "tanggal": cleaned_row.get("tanggal"),
                "kode_nasabah": (
                    cleaned_row.get("kode_nasabah") or None
                ),
                "items": [
                    {
                        "kategori_id": category_id,
                        "berat_kg": cleaned_row.get("berat_kg"),
                        "jumlah_unit": (
                            cleaned_row.get("jumlah_unit") or None
                        ),
                        "harga_per_kg": (
                            cleaned_row.get("harga_per_kg") or None
                        ),
                        "catatan": (
                            cleaned_row.get("catatan") or ""
                        )
                    }
                ]
            }

            try:
                normalized = validate_transaction_payload(
                    payload
                )

            except ValidationError as exc:

                for detail in exc.details:
                    row_errors.append({
                        "row": row_number,
                        **detail
                    })

                if not exc.details:
                    row_errors.append({
                        "row": row_number,
                        "message": exc.message
                    })

            if row_errors:
                errors.extend(row_errors)
                continue

            # -----------------------------------------
            # 3. Kelompokkan berdasarkan ID transaksi
            # -----------------------------------------

            transaction_code = normalized["id_transaksi"]

            if transaction_code not in groups:

                groups[transaction_code] = {
                    "id_transaksi": transaction_code,
                    "tanggal": normalized["tanggal"],
                    "kode_nasabah": normalized["kode_nasabah"],
                    "items": [],
                    "used_categories": set(),
                    "line_numbers": []
                }

            group = groups[transaction_code]

            # Pastikan metadata header konsisten.
            if (
                group["tanggal"] != normalized["tanggal"]
                or group["kode_nasabah"] != normalized["kode_nasabah"]
            ):
                errors.append({
                    "row": row_number,
                    "field": "id_transaksi",
                    "message": (
                        "Tanggal dan kode nasabah harus konsisten "
                        "untuk ID transaksi yang sama."
                    )
                })
                continue

            # Pastikan kategori tidak berulang.
            if category_id in group["used_categories"]:
                errors.append({
                    "row": row_number,
                    "field": "kategori_sampah",
                    "message": (
                        "Kategori tidak boleh berulang "
                        "dalam satu transaksi."
                    )
                })
                continue

            group["used_categories"].add(category_id)

            group["items"].append(
                normalized["items"][0]
            )

            group["line_numbers"].append(
                row_number
            )

    except csv.Error as exc:
        raise ValidationError(
            f"Format CSV tidak dapat dibaca: {str(exc)}"
        )

    # ---------------------------------------------
    # 4. Pastikan file berisi data
    # ---------------------------------------------

    if data_rows == 0:
        errors.append({
            "message": "CSV tidak memiliki baris data."
        })

    # Tidak boleh ada proses simpan apabila ada error.
    if errors:
        raise ValidationError(
            "Impor CSV ditolak karena terdapat data yang tidak valid.",
            details=errors
        )

    return list(groups.values())


# =====================================================
# IMPORT CSV
# =====================================================

def import_transactions_csv(file, mode, confirm_replace=False):
    """
    Import transaksi dari CSV.

    mode:
        append  = menambahkan transaksi baru.
        replace = mengganti seluruh transaksi.

    Seluruh proses penyimpanan menggunakan
    satu database transaction.
    """

    mode = (mode or "").strip().lower()

    if mode not in ("append", "replace"):
        raise ValidationError(
            "Mode impor harus append atau replace."
        )

    # Replace membutuhkan konfirmasi eksplisit.
    if mode == "replace" and not confirm_replace:
        raise ValidationError(
            "Mode replace membutuhkan konfirmasi eksplisit.",
            details=[
                {
                    "field": "confirm_replace",
                    "message": "Kirim confirm_replace=true untuk melanjutkan."
                }
            ]
        )

    # Validasi seluruh CSV sebelum menyentuh data lama.
    groups = _read_and_validate_csv(file)

    transaction_codes = [
        group["id_transaksi"]
        for group in groups
    ]

    # ---------------------------------------------
    # Periksa konflik pada mode append
    # ---------------------------------------------

    if mode == "append":

        existing = db.session.execute(
            select(Transaction.id_transaksi).where(
                Transaction.id_transaksi.in_(transaction_codes)
            )
        ).scalars().all()

        if existing:

            conflict_details = []

            for code in existing:
                group = next(
                    item for item in groups
                    if item["id_transaksi"] == code
                )

                conflict_details.append({
                    "id_transaksi": code,
                    "rows": group["line_numbers"],
                    "message": "ID transaksi sudah ada di database."
                })

            raise ConflictError(
                "Impor append ditolak karena terdapat ID transaksi duplikat.",
                details=conflict_details
            )

    transactions_created = 0
    details_created = 0

    try:

        # -----------------------------------------
        # REPLACE: hapus seluruh transaksi lama
        # -----------------------------------------

        if mode == "replace":

            # Penghapusan belum di-commit.
            # Detail ikut terhapus melalui ON DELETE CASCADE.
            db.session.execute(
                delete(Transaction)
            )

            db.session.flush()

        # -----------------------------------------
        # Simpan seluruh transaksi hasil impor
        # -----------------------------------------

        for group in groups:

            ensure_customer(group["kode_nasabah"])
            transaction = Transaction(
                id_transaksi=group["id_transaksi"],
                tanggal=group["tanggal"],
                kode_nasabah=group["kode_nasabah"],
                sumber="csv"
            )

            db.session.add(transaction)

            # Mendapatkan primary key internal.
            db.session.flush()

            for item in group["items"]:

                detail = TransactionDetail(
                    transaksi_id=transaction.id,
                    kategori_id=item["kategori_id"],
                    berat_kg=item["berat_kg"],
                    jumlah_unit=item["jumlah_unit"],
                    harga_per_kg=item["harga_per_kg"],
                    catatan=item["catatan"]
                )

                db.session.add(detail)
                details_created += 1

            transactions_created += 1

        # Hanya satu commit untuk keseluruhan proses.
        db.session.commit()

    except IntegrityError as exc:

        db.session.rollback()

        error_message = str(exc.orig).lower()

        if "transaksi.id_transaksi" in error_message:
            raise ConflictError(
                "Terjadi konflik ID transaksi ketika menyimpan CSV."
            )

        raise ValidationError(
            "Impor CSV gagal karena data melanggar aturan database."
        )

    except Exception:
        db.session.rollback()
        raise

    return {
        "transactions_created": transactions_created,
        "details_created": details_created,
        "rows_rejected": 0
    }


# =====================================================
# VALIDASI FILTER EKSPOR
# =====================================================

def validate_export_filters(args):

    from .validators import validate_csv_filters

    return validate_csv_filters(args)


# =====================================================
# EXPORT CSV
# =====================================================

def export_transactions_csv(filters):
    """
    Mengekspor transaksi menjadi CSV.

    Satu baris mewakili satu detail transaksi.
    """

    statement = (
        select(
            Transaction,
            TransactionDetail,
            Category
        )
        .join(
            TransactionDetail,
            TransactionDetail.transaksi_id == Transaction.id
        )
        .join(
            Category,
            Category.id == TransactionDetail.kategori_id
        )
    )

    # Filter tanggal awal.
    if filters["start_date"]:
        statement = statement.where(
            Transaction.tanggal >= filters["start_date"]
        )

    # Filter tanggal akhir.
    if filters["end_date"]:
        statement = statement.where(
            Transaction.tanggal <= filters["end_date"]
        )

    # Filter kategori.
    if filters["category_id"]:
        statement = statement.where(
            TransactionDetail.kategori_id
            == filters["category_id"]
        )

    statement = statement.order_by(
        Transaction.tanggal.desc(),
        Transaction.id.desc(),
        TransactionDetail.id.asc()
    )

    results = db.session.execute(
        statement
    ).all()

    # StringIO digunakan untuk menyusun CSV di memory.
    output = io.StringIO(newline="")

    writer = csv.DictWriter(
        output,
        fieldnames=EXPORT_HEADERS,
        lineterminator="\r\n"
    )

    writer.writeheader()

    for transaction, detail, category in results:

        # Menjaga format berat tetap rapi.
        weight = format(
            Decimal(str(detail.berat_kg)).normalize(),
            "f"
        )

        writer.writerow({
            "tanggal": transaction.tanggal,
            "id_transaksi": transaction.id_transaksi,
            "kode_nasabah": transaction.kode_nasabah or "",
            "kategori_sampah": category.nama,
            "berat_kg": weight,
            "jumlah_unit": (
                detail.jumlah_unit
                if detail.jumlah_unit is not None
                else ""
            ),
            "harga_per_kg": (
                detail.harga_per_kg
                if detail.harga_per_kg is not None
                else ""
            ),
            "catatan": detail.catatan or "",
            "sumber": transaction.sumber
        })

    # Menggunakan UTF-8 BOM agar lebih kompatibel dengan Excel.
    content = output.getvalue().encode("utf-8-sig")

    return io.BytesIO(content)
