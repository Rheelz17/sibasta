"""
Layanan impor dan ekspor Excel untuk data setoran SIBASTA.

Satu baris pada sheet "Setoran" mewakili satu rincian jenis sampah.
Baris dengan ID Transaksi yang sama akan digabung menjadi satu transaksi.
"""

import io
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.workbook.defined_name import DefinedName

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from zipfile import BadZipFile

from ..extensions import begin_write, db
from ..models import Category, Customer, Transaction, TransactionDetail
from .customer_service import ensure_customer
from .errors import ConflictError, ValidationError
from .transaction_service import _resolve_transaction_items
from .capital_service import assert_can_spend, items_cost
from .validators import validate_transaction_payload


# =====================================================
# KONFIGURASI EXCEL
# =====================================================

EXCEL_MIME = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)

REQUIRED_HEADERS = {
    "tanggal",
    "id_transaksi",
    "kode_nasabah",
    "kategori_sampah",
    "berat_kg",
}

OPTIONAL_HEADERS = {
    "nama_nasabah",
    "harga_per_kg",
    "catatan",
}

HEADER_ALIASES = {
    "tanggal": {"tanggal", "date"},
    "id_transaksi": {
        "id_transaksi",
        "nomor_transaksi",
        "transaksi_id",
        "transaction_id",
        "id",
    },
    "kode_nasabah": {
        "kode_nasabah",
        "id_nasabah",
        "nasabah_id",
        "customer_id",
    },
    "nama_nasabah": {"nama_nasabah", "nama", "customer_name"},
    "kategori_sampah": {
        "kategori_sampah",
        "jenis_sampah",
        "kategori",
        "jenis",
        "category",
    },
    "berat_kg": {"berat_kg", "berat", "weight_kg", "weight"},
    "harga_per_kg": {
        "harga_per_kg",
        "harga_per_kg_rp",
        "harga_kg",
        "harga_per_kilogram",
        "price_per_kg",
    },
    "catatan": {"catatan", "keterangan", "note", "notes"},
}

ALLOWED_NORMALIZED_HEADERS = set().union(*HEADER_ALIASES.values())
MAX_IMPORT_ROWS = 20000
TEMPLATE_ROWS = 500

CATEGORY_COLORS = [
    "#2f7fbf",
    "#b5782c",
    "#6b7b8c",
    "#2f9a92",
    "#8a877d",
    "#a4527a",
    "#7a8f2e",
    "#c0603a",
]

EXPORT_HEADERS = [
    "Tanggal",
    "ID Transaksi",
    "Kode Nasabah",
    "Nama Nasabah",
    "Jenis Sampah",
    "Berat (kg)",
    "Harga per kg (Rp)",
    "Catatan",
]


# =====================================================
# HELPER PEMBACAAN DAN VALIDASI EXCEL
# =====================================================

def _normalize_header(value):
    """Normalisasi nama kolom agar spasi dan tanda baca dapat dikenali."""
    text = str(value or "").replace("\ufeff", "").strip().lower()
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")


def _cell_text(value):
    """Ubah nilai sel menjadi teks tanpa mengubah nilai kosong."""
    if value is None:
        return ""
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value).strip()


def _parse_excel_date(value):
    """Menerima tanggal Excel asli atau teks tanggal ISO/Indonesia."""
    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    if not isinstance(value, str):
        raise ValueError("Tanggal harus berupa tanggal Excel atau teks tanggal.")

    text = value.strip()
    if not text:
        raise ValueError("Tanggal wajib diisi.")

    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue

    try:
        return datetime.fromisoformat(text).date()
    except ValueError as exc:
        raise ValueError("Format tanggal tidak valid. Gunakan YYYY-MM-DD.") from exc


def _parse_decimal(value, field_name, required=False):
    """Mengubah angka Excel/teks menjadi Decimal dengan koma desimal opsional."""
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise ValueError(f"{field_name} wajib diisi.")
        return None

    try:
        number = value if isinstance(value, Decimal) else Decimal(
            str(value).strip().replace(",", ".")
        )
    except (InvalidOperation, ValueError):
        raise ValueError(f"{field_name} harus berupa angka.")

    if not number.is_finite():
        raise ValueError(f"{field_name} harus berupa angka yang valid.")

    return number


def _read_excel_rows(file):
    """
    Membaca dan memvalidasi seluruh isi sheet Setoran.

    Fungsi ini belum mengubah database. Semua baris diperiksa terlebih dahulu
    agar impor dapat menerapkan aturan all-or-nothing.
    """
    raw_content = file.read()

    if not raw_content:
        raise ValidationError("File Excel kosong.")

    try:
        workbook = load_workbook(
            io.BytesIO(raw_content),
            read_only=True,
            data_only=True,
        )
    except (BadZipFile, OSError, ValueError, TypeError) as exc:
        raise ValidationError(
            "File Excel tidak dapat dibuka. Pastikan file berformat .xlsx dan tidak rusak."
        ) from exc

    try:
        if "Setoran" not in workbook.sheetnames:
            raise ValidationError(
                "Lembar kerja 'Setoran' tidak ditemukan pada file Excel."
            )

        worksheet = workbook["Setoran"]

        if worksheet.max_row < 2:
            raise ValidationError(
                "Lembar 'Setoran' belum memiliki baris data."
            )

        header_values = [
            _normalize_header(cell.value)
            for cell in next(
                worksheet.iter_rows(min_row=1, max_row=1)
            )
        ]

        # Buang sel header kosong di bagian paling kanan.
        while header_values and not header_values[-1]:
            header_values.pop()

        if not header_values:
            raise ValidationError("Header pada lembar 'Setoran' tidak ditemukan.")

        if len(header_values) != len(set(header_values)):
            raise ValidationError("Terdapat nama kolom Excel yang duplikat.")

        header_index = {}
        unknown_headers = []

        for column_index, normalized_header in enumerate(header_values, start=1):
            if not normalized_header:
                continue

            canonical_name = next(
                (
                    name
                    for name, aliases in HEADER_ALIASES.items()
                    if normalized_header in aliases
                ),
                None,
            )

            if canonical_name is None:
                unknown_headers.append(normalized_header)
                continue

            if canonical_name in header_index:
                raise ValidationError(
                    f"Kolom '{canonical_name}' ditemukan lebih dari satu kali."
                )

            header_index[canonical_name] = column_index

        if unknown_headers:
            raise ValidationError(
                "Terdapat kolom Excel yang tidak dikenal.",
                details=[
                    {
                        "field": header,
                        "message": "Kolom tidak didukung.",
                    }
                    for header in unknown_headers
                ],
            )

        missing_headers = REQUIRED_HEADERS - set(header_index)
        if missing_headers:
            raise ValidationError(
                "Kolom wajib pada lembar 'Setoran' belum lengkap.",
                details=[
                    {
                        "field": header,
                        "message": "Kolom wajib tidak ditemukan.",
                    }
                    for header in sorted(missing_headers)
                ],
            )

        if worksheet.max_row - 1 > MAX_IMPORT_ROWS:
            raise ValidationError(
                f"Jumlah baris impor melebihi batas {MAX_IMPORT_ROWS:,} baris."
            )

        categories = db.session.scalars(select(Category)).all()
        category_map = {
            category.nama.strip().casefold(): category
            for category in categories
        }

        customer_codes = set(
            db.session.scalars(select(Customer.kode)).all()
        )

        active_categories = [
            category for category in categories
            if category.aktif == 1
        ]
        # ID sementara hanya dipakai untuk menjalankan validator payload.
        # Kategori baru akan memperoleh ID sebenarnya sebelum disimpan.
        validation_category_id = (
            active_categories[0].id
            if active_categories
            else (categories[0].id if categories else 1)
        )

        groups = {}
        new_customers = {}
        new_categories = {}
        errors = []
        data_rows = 0

        for row_number, row in enumerate(
            worksheet.iter_rows(min_row=2, values_only=True),
            start=2,
        ):
            if not any(value is not None and str(value).strip() for value in row):
                continue

            data_rows += 1

            # Data di luar kolom yang memiliki header tidak diperbolehkan.
            extra_values = [
                value
                for index, value in enumerate(row, start=1)
                if index > len(header_values)
                and value is not None
                and str(value).strip()
            ]
            if extra_values:
                errors.append({
                    "row": row_number,
                    "message": "Terdapat data pada kolom yang tidak memiliki header.",
                })
                continue

            def raw(field):
                index = header_index.get(field)
                if index is None or index > len(row):
                    return None
                return row[index - 1]

            row_errors = []

            # -----------------------------
            # 1. Tanggal
            # -----------------------------
            try:
                transaction_date = _parse_excel_date(raw("tanggal"))
                if transaction_date > date.today():
                    row_errors.append({
                        "row": row_number,
                        "field": "tanggal",
                        "message": "Tanggal transaksi tidak boleh melebihi hari ini.",
                    })
                if transaction_date.year < 2000:
                    row_errors.append({
                        "row": row_number,
                        "field": "tanggal",
                        "message": "Tahun tanggal tidak valid.",
                    })
                date_text = transaction_date.isoformat()
            except ValueError as exc:
                row_errors.append({
                    "row": row_number,
                    "field": "tanggal",
                    "message": str(exc),
                })
                date_text = ""

            # -----------------------------
            # 2. ID transaksi
            # -----------------------------
            transaction_code = _cell_text(raw("id_transaksi")).upper()
            if not transaction_code:
                row_errors.append({
                    "row": row_number,
                    "field": "id_transaksi",
                    "message": "ID Transaksi wajib diisi.",
                })
            elif not re.fullmatch(r"[A-Z0-9_-]{2,20}", transaction_code):
                row_errors.append({
                    "row": row_number,
                    "field": "id_transaksi",
                    "message": (
                        "ID Transaksi harus 2-20 karakter dan hanya berisi "
                        "huruf, angka, tanda hubung, atau garis bawah."
                    ),
                })

            # -----------------------------
            # 3. Kode dan nama nasabah
            # -----------------------------
            customer_code = _cell_text(raw("kode_nasabah")).upper()
            customer_name = " ".join(_cell_text(raw("nama_nasabah")).split())

            if not customer_code:
                row_errors.append({
                    "row": row_number,
                    "field": "kode_nasabah",
                    "message": "Kode Nasabah wajib diisi.",
                })
            elif not re.fullmatch(r"[A-Z0-9_-]{2,20}", customer_code):
                row_errors.append({
                    "row": row_number,
                    "field": "kode_nasabah",
                    "message": (
                        "Kode Nasabah harus 2-20 karakter dan hanya berisi "
                        "huruf, angka, tanda hubung, atau garis bawah."
                    ),
                })

            if len(customer_name) > 120:
                row_errors.append({
                    "row": row_number,
                    "field": "nama_nasabah",
                    "message": "Nama Nasabah maksimal 120 karakter.",
                })

            if customer_code and customer_code not in customer_codes:
                if customer_code not in new_customers:
                    new_customers[customer_code] = customer_name or None
                else:
                    previous_name = new_customers[customer_code]
                    if (
                        previous_name
                        and customer_name
                        and previous_name.casefold() != customer_name.casefold()
                    ):
                        row_errors.append({
                            "row": row_number,
                            "field": "nama_nasabah",
                            "message": (
                                "Nama Nasabah harus konsisten untuk Kode Nasabah "
                                "yang sama dalam satu file."
                            ),
                        })
                    elif not previous_name and customer_name:
                        new_customers[customer_code] = customer_name

            # -----------------------------
            # 4. Jenis sampah
            # -----------------------------
            category_name = " ".join(
                _cell_text(raw("kategori_sampah")).split()
            )
            category_key = category_name.casefold()
            category = category_map.get(category_key)

            if not category_name:
                row_errors.append({
                    "row": row_number,
                    "field": "kategori_sampah",
                    "message": "Jenis Sampah wajib diisi.",
                })
            elif len(category_name) > 80:
                row_errors.append({
                    "row": row_number,
                    "field": "kategori_sampah",
                    "message": "Nama Jenis Sampah maksimal 80 karakter.",
                })
            elif category is not None and category.aktif != 1:
                row_errors.append({
                    "row": row_number,
                    "field": "kategori_sampah",
                    "message": f"Jenis Sampah '{category_name}' berstatus Nonaktif.",
                })

            # -----------------------------
            # 5. Berat dan harga
            # -----------------------------
            try:
                weight = _parse_decimal(
                    raw("berat_kg"),
                    "Berat (kg)",
                    required=True,
                )
                if weight is not None and (weight <= 0 or weight > 10000):
                    row_errors.append({
                        "row": row_number,
                        "field": "berat_kg",
                        "message": "Berat harus lebih dari 0 dan maksimal 10.000 kg.",
                    })
            except ValueError as exc:
                row_errors.append({
                    "row": row_number,
                    "field": "berat_kg",
                    "message": str(exc),
                })
                weight = None

            try:
                price = _parse_decimal(
                    raw("harga_per_kg"),
                    "Harga per kg (Rp)",
                    required=False,
                )
                if price is not None:
                    if price < 0 or price > 10000000:
                        row_errors.append({
                            "row": row_number,
                            "field": "harga_per_kg",
                            "message": "Harga harus antara Rp 0 dan Rp 10.000.000.",
                        })
                    elif price != price.to_integral_value():
                        row_errors.append({
                            "row": row_number,
                            "field": "harga_per_kg",
                            "message": "Harga per kg harus berupa bilangan bulat.",
                        })
            except ValueError as exc:
                row_errors.append({
                    "row": row_number,
                    "field": "harga_per_kg",
                    "message": str(exc),
                })
                price = None

            note = _cell_text(raw("catatan"))
            if len(note) > 120:
                row_errors.append({
                    "row": row_number,
                    "field": "catatan",
                    "message": "Catatan maksimal 120 karakter.",
                })

            if row_errors:
                errors.extend(row_errors)
                continue

            category_name = category.nama if category is not None else category_name
            category_key = category_name.casefold()
            category_id = (
                category.id if category is not None
                else validation_category_id
            )

            if category is None:
                new_category = new_categories.setdefault(
                    category_key,
                    {
                        "nama": category_name,
                        "harga_default_per_kg": 0,
                        "_has_default_price": False,
                    },
                )
                # Gunakan harga pertama yang terisi sebagai harga default
                # kategori baru. Jika semuanya kosong, harga default = 0.
                if price is not None and not new_category["_has_default_price"]:
                    new_category["harga_default_per_kg"] = int(price)
                    new_category["_has_default_price"] = True

            payload = {
                "id_transaksi": transaction_code,
                "tanggal": date_text,
                "kode_nasabah": customer_code,
                "items": [
                    {
                        "kategori_id": category_id,
                        "berat_kg": float(weight),
                        "harga_per_kg": int(price) if price is not None else None,
                        "catatan": note,
                    }
                ],
            }

            try:
                normalized = validate_transaction_payload(payload)
            except ValidationError as exc:
                if exc.details:
                    errors.extend({
                        "row": row_number,
                        **detail,
                    } for detail in exc.details)
                else:
                    errors.append({
                        "row": row_number,
                        "message": exc.message,
                    })
                continue

            transaction_code = normalized["id_transaksi"]
            group = groups.get(transaction_code)

            if group is None:
                group = {
                    "id_transaksi": transaction_code,
                    "tanggal": normalized["tanggal"],
                    "kode_nasabah": normalized["kode_nasabah"],
                    "items": [],
                    "used_categories": set(),
                    "line_numbers": [],
                }
                groups[transaction_code] = group

            if (
                group["tanggal"] != normalized["tanggal"]
                or group["kode_nasabah"] != normalized["kode_nasabah"]
            ):
                errors.append({
                    "row": row_number,
                    "field": "id_transaksi",
                    "message": (
                        "Tanggal dan Kode Nasabah harus konsisten "
                        "untuk ID Transaksi yang sama."
                    ),
                })
                continue

            if category_key in group["used_categories"]:
                errors.append({
                    "row": row_number,
                    "field": "kategori_sampah",
                    "message": (
                        "Jenis Sampah tidak boleh berulang dalam satu transaksi."
                    ),
                })
                continue

            group["used_categories"].add(category_key)
            normalized_item = normalized["items"][0]

            group["items"].append({
                "kategori_id": category.id if category is not None else None,
                "kategori_nama": category_name,
                "berat_kg": normalized_item["berat_kg"],
                "harga_per_kg": normalized_item["harga_per_kg"],
                "catatan": normalized_item.get("catatan", ""),
            })
            group["line_numbers"].append(row_number)

        if data_rows == 0:
            errors.append({
                "message": "Lembar 'Setoran' tidak memiliki baris data.",
            })

        if errors:
            raise ValidationError(
                "Impor Excel ditolak karena terdapat data yang tidak valid.",
                details=errors,
            )

        return (
            list(groups.values()),
            new_customers,
            {
                key: {
                    "nama": value["nama"],
                    "harga_default_per_kg": value["harga_default_per_kg"],
                }
                for key, value in new_categories.items()
            },
        )
    finally:
        workbook.close()


# =====================================================
# IMPORT EXCEL
# =====================================================

def preview_transactions_excel(file):
    groups, new_customers, new_categories = _read_excel_rows(file)
    rows = []
    for group in groups:
        for item in group["items"]:
            if len(rows) == 5:
                break
            rows.append([
                group["tanggal"], group["id_transaksi"], group["kode_nasabah"],
                new_customers.get(group["kode_nasabah"]) or "", item["kategori_nama"],
                item["berat_kg"], item["harga_per_kg"], item["catatan"],
            ])
        if len(rows) == 5:
            break
    return {
        "headers": EXPORT_HEADERS, "rows": rows, "row_count": sum(len(g["items"]) for g in groups),
        "customers_created": len(new_customers), "categories_created": len(new_categories),
    }


def import_transactions_excel(file, mode, confirm_replace=False):
    """
    Import data dari Excel.

    append  = menambahkan transaksi baru.
    replace = mengganti seluruh transaksi setelah konfirmasi.

    Seluruh perubahan database dilakukan dalam satu transaksi.
    """
    mode = (mode or "").strip().lower()

    if mode not in ("append", "replace"):
        raise ValidationError("Mode impor harus append atau replace.")

    if mode == "replace" and not confirm_replace:
        raise ValidationError(
            "Mode replace membutuhkan konfirmasi eksplisit.",
            details=[
                {
                    "field": "confirm_replace",
                    "message": "Kirim confirm_replace=true untuk melanjutkan.",
                }
            ],
        )

    begin_write()
    groups, new_customers, new_categories = _read_excel_rows(file)

    transaction_codes = [group["id_transaksi"] for group in groups]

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
                    "message": "ID Transaksi sudah ada di database.",
                })

            raise ConflictError(
                "Impor append ditolak karena terdapat ID Transaksi duplikat.",
                details=conflict_details,
            )

    transactions_created = 0
    details_created = 0

    try:
        # Mode replace menghapus transaksi lama di transaksi database
        # yang sama. Jika proses berikutnya gagal, rollback memulihkannya.
        if mode == "replace":
            db.session.execute(delete(Transaction))
            db.session.flush()

        # Tambahkan kategori baru hanya setelah seluruh file lolos validasi.
        category_map = {
            category.nama.strip().casefold(): category
            for category in db.session.scalars(select(Category)).all()
        }

        for category_name, data in new_categories.items():
            category = category_map.get(category_name)
            if category is None:
                category = Category(
                    nama=data["nama"],
                    harga_default_per_kg=data["harga_default_per_kg"],
                    warna=CATEGORY_COLORS[
                        len(category_map) % len(CATEGORY_COLORS)
                    ],
                    aktif=1,
                )
                db.session.add(category)
                db.session.flush()
                category_map[category_name] = category

        # Buat profil sementara untuk kode nasabah yang belum dikenal.
        for code, supplied_name in new_customers.items():
            if db.session.get(Customer, code) is None:
                ensure_customer(code)
                customer = db.session.get(Customer, code)

                if customer is not None and supplied_name:
                    customer.nama = supplied_name
                    customer.perlu_dilengkapi = 0

        # Hubungkan semua detail dengan ID kategori yang sudah tersedia,
        # kemudian terapkan harga default jika harga Excel dikosongkan.
        for group in groups:
            resolved_items = []

            for item in group["items"]:
                category = (
                    category_map.get(item["kategori_nama"].casefold())
                )
                if category is None:
                    raise ValidationError(
                        f"Jenis Sampah '{item['kategori_nama']}' tidak dapat dibuat."
                    )

                resolved_items.append({
                    "kategori_id": category.id,
                    "berat_kg": item["berat_kg"],
                    "harga_per_kg": item["harga_per_kg"],
                    "catatan": item["catatan"],
                })

            group["items"] = _resolve_transaction_items(resolved_items)

        nilai_berkas = sum(items_cost(group["items"]) for group in groups)
        assert_can_spend(nilai_berkas, nilai_setoran=nilai_berkas)

        for group in groups:
            transaction = Transaction(
                id_transaksi=group["id_transaksi"],
                tanggal=group["tanggal"],
                kode_nasabah=group["kode_nasabah"],
                sumber="excel",
            )
            db.session.add(transaction)
            db.session.flush()

            for item in group["items"]:
                db.session.add(
                    TransactionDetail(
                        transaksi_id=transaction.id,
                        kategori_id=item["kategori_id"],
                        berat_kg=item["berat_kg"],
                        harga_per_kg=item["harga_per_kg"],
                        catatan=item["catatan"],
                    )
                )
                details_created += 1

            transactions_created += 1

        db.session.commit()

    except IntegrityError as exc:
        db.session.rollback()
        error_message = str(exc.orig).lower()

        if "transaksi.id_transaksi" in error_message:
            raise ConflictError(
                "Terjadi konflik ID Transaksi ketika menyimpan Excel."
            ) from exc

        raise ValidationError(
            "Impor Excel gagal karena data melanggar aturan database."
        ) from exc

    except Exception:
        db.session.rollback()
        raise

    return {
        "transactions_created": transactions_created,
        "details_created": details_created,
        "rows_rejected": 0,
        "customers_created": len(new_customers),
        "categories_created": len(new_categories),
    }


# =====================================================
# VALIDASI FILTER EKSPOR
# =====================================================

def validate_export_filters(args):
    from .validators import validate_csv_filters

    return validate_csv_filters(args)


# =====================================================
# GENERATOR WORKBOOK
# =====================================================

def _style_header(worksheet, row_number=1, color="17684A"):
    fill = PatternFill("solid", fgColor=color)
    font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    side = Side(style="thin", color="BFC7BD")
    border = Border(top=side, bottom=side, left=side, right=side)

    row = worksheet[row_number]
    worksheet.row_dimensions[row_number].height = 26

    for cell in row:
        cell.fill = fill
        cell.font = font
        cell.border = border
        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True,
        )


def _set_column_widths(worksheet, widths):
    for column, width in widths.items():
        worksheet.column_dimensions[column].width = width


def _add_reference_sheets(workbook):
    """Tambahkan sheet daftar nasabah dan jenis sampah dari database."""
    customers_sheet = workbook.create_sheet("Daftar Nasabah")
    customers_sheet.append([
        "Kode Nasabah",
        "Nama",
        "Alamat",
        "Status",
    ])

    customers = db.session.scalars(
        select(Customer).order_by(Customer.kode.asc())
    ).all()

    for customer in customers:
        customers_sheet.append([
            customer.kode,
            customer.nama,
            customer.alamat or "",
            customer.status or "Aktif",
        ])

    _style_header(customers_sheet)
    _set_column_widths(
        customers_sheet,
        {"A": 18, "B": 30, "C": 36, "D": 14},
    )
    customers_sheet.freeze_panes = "A2"
    customers_sheet.auto_filter.ref = customers_sheet.dimensions

    categories_sheet = workbook.create_sheet("Daftar Jenis Sampah")
    categories_sheet.append([
        "Jenis Sampah",
        "Harga per kg (Rp)",
    ])

    categories = db.session.scalars(
        select(Category).order_by(Category.nama.asc())
    ).all()

    for category in categories:
        if category.aktif != 1:
            continue
        categories_sheet.append([
            category.nama,
            category.harga_default_per_kg,
        ])

    _style_header(categories_sheet)
    _set_column_widths(
        categories_sheet,
        {"A": 26, "B": 22},
    )
    categories_sheet.freeze_panes = "A2"
    categories_sheet.auto_filter.ref = categories_sheet.dimensions

    return customers, categories


def _add_instructions_sheet(workbook):
    worksheet = workbook.create_sheet("Petunjuk")
    worksheet.merge_cells("A1:C1")
    worksheet["A1"] = "Petunjuk pengisian template setoran SIBASTA"
    worksheet["A1"].font = Font(
        name="Calibri",
        size=15,
        bold=True,
        color="17684A",
    )
    worksheet["A1"].alignment = Alignment(vertical="center")
    worksheet.row_dimensions[1].height = 30

    steps = [
        '1. Isi data pada lembar "Setoran" mulai baris 2.',
        "2. Satu baris mewakili satu jenis sampah dalam satu transaksi.",
        "3. Jika satu transaksi memiliki beberapa jenis sampah, gunakan ID Transaksi yang sama.",
        "4. Kode Nasabah wajib diisi. Kode yang belum terdaftar akan dibuat otomatis.",
        "5. Nama Nasabah opsional dan hanya digunakan untuk kode nasabah baru.",
        "6. Jenis Sampah baru yang diketik akan ditambahkan ke master Jenis Sampah.",
        "7. Harga per kg boleh dikosongkan untuk menggunakan harga default kategori.",
        "8. Simpan sebagai .xlsx, lalu unggah melalui menu Data Setoran > Impor dan Ekspor Excel.",
        "9. Sheet Daftar Nasabah dan Daftar Jenis Sampah hanya referensi; perubahan di sheet tersebut tidak diimpor.",
    ]

    for index, step in enumerate(steps, start=3):
        worksheet.merge_cells(start_row=index, start_column=1, end_row=index, end_column=3)
        cell = worksheet.cell(index, 1, step)
        cell.alignment = Alignment(wrap_text=True, vertical="top")
        worksheet.row_dimensions[index].height = 24

    worksheet["A14"] = "Kolom"
    worksheet["B14"] = "Ketentuan"
    worksheet["C14"] = "Keterangan"
    _style_header(worksheet, row_number=14, color="55625B")

    guide_rows = [
        ("Tanggal", "Wajib", "Tanggal transaksi tidak boleh melebihi hari ini."),
        ("ID Transaksi", "Wajib", "ID unik untuk satu transaksi."),
        ("Kode Nasabah", "Wajib", "Gunakan kode yang ada pada daftar atau masukkan kode baru."),
        ("Nama Nasabah", "Opsional", "Digunakan saat Kode Nasabah belum terdaftar."),
        ("Jenis Sampah", "Wajib", "Pilih jenis yang tersedia atau ketik jenis baru."),
        ("Berat (kg)", "Wajib", "Angka lebih dari 0 dan maksimal 10.000 kg."),
        ("Harga per kg (Rp)", "Opsional", "Kosong berarti menggunakan harga default jenis sampah."),
        ("Catatan", "Opsional", "Catatan untuk masing-masing rincian setoran."),
    ]

    for row_index, values in enumerate(guide_rows, start=15):
        for column_index, value in enumerate(values, start=1):
            cell = worksheet.cell(row_index, column_index, value)
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            cell.border = Border(
                top=Side(style="thin", color="BFC7BD"),
                bottom=Side(style="thin", color="BFC7BD"),
                left=Side(style="thin", color="BFC7BD"),
                right=Side(style="thin", color="BFC7BD"),
            )
        worksheet.row_dimensions[row_index].height = 32

    _set_column_widths(worksheet, {"A": 26, "B": 20, "C": 82})
    return worksheet


def _build_workbook(data_rows=None):
    """Membuat workbook ekspor atau template Excel SIBASTA."""
    workbook = Workbook()
    workbook.properties.creator = "SIBASTA"
    workbook.properties.title = "Data Setoran SIBASTA"

    worksheet = workbook.active
    worksheet.title = "Setoran"
    worksheet.append(EXPORT_HEADERS)

    _style_header(worksheet)
    _set_column_widths(
        worksheet,
        {
            "A": 16,
            "B": 18,
            "C": 18,
            "D": 30,
            "E": 24,
            "F": 14,
            "G": 22,
            "H": 36,
        },
    )
    worksheet.freeze_panes = "A2"

    if data_rows:
        for row_data in data_rows:
            worksheet.append([
                row_data["tanggal"],
                row_data["id_transaksi"],
                row_data["kode_nasabah"],
                row_data["nama_nasabah"],
                row_data["kategori_sampah"],
                float(row_data["berat_kg"]),
                row_data["harga_per_kg"],
                row_data["catatan"],
            ])

    _style_header(worksheet)
    max_data_row = max(1, worksheet.max_row)
    if not data_rows:
        max_data_row = TEMPLATE_ROWS + 1
    worksheet.auto_filter.ref = f"A1:H{max_data_row}"

    # Format kolom pada baris yang sudah ada.
    for row in worksheet.iter_rows(
        min_row=2,
        max_row=worksheet.max_row,
        min_col=1,
        max_col=8,
    ):
        row[0].number_format = "yyyy-mm-dd"
        row[1].number_format = "@"
        row[2].number_format = "@"
        row[3].number_format = "@"
        row[4].number_format = "@"
        row[5].number_format = "0.00"
        row[6].number_format = '#,##0'
        row[7].number_format = "@"

    # Siapkan format teks pada template kosong untuk menjaga kode
    # Nasabah/Transaksi yang mengandung angka nol di depan.
    if not data_rows:
        for row_number in range(2, TEMPLATE_ROWS + 2):
            worksheet[f"A{row_number}"].number_format = "yyyy-mm-dd"
            for column_letter in ("B", "C", "D", "E", "H"):
                worksheet[f"{column_letter}{row_number}"].number_format = "@"
            worksheet[f"F{row_number}"].number_format = "0.00"
            worksheet[f"G{row_number}"].number_format = '#,##0'

    # Urutan sheet mengikuti prototipe v5:
    # Setoran, Petunjuk, Daftar Nasabah, Daftar Jenis Sampah.
    _add_instructions_sheet(workbook)
    customers, categories = _add_reference_sheets(workbook)

    # Named range memungkinkan dropdown mengambil data dari sheet lain.
    max_customer_row = max(2, len(customers) + 1)
    max_category_row = max(2, sum(
        1 for category in categories if category.aktif == 1
    ) + 1)

    workbook.defined_names.add(
        DefinedName(
            "DaftarKodeNasabah",
            attr_text=f"'Daftar Nasabah'!$A$2:$A${max_customer_row}",
        )
    )
    workbook.defined_names.add(
        DefinedName(
            "DaftarJenisSampah",
            attr_text=f"'Daftar Jenis Sampah'!$A$2:$A${max_category_row}",
        )
    )

    # Dropdown kode nasabah dan jenis sampah. Pesan error dimatikan agar
    # pengguna tetap dapat mengetik kode/jenis baru sesuai aturan prototipe.
    customer_validation = DataValidation(
        type="list",
        formula1="=DaftarKodeNasabah",
        allow_blank=False,
    )
    customer_validation.showErrorMessage = False
    customer_validation.promptTitle = "Kode Nasabah"
    customer_validation.prompt = "Pilih kode yang tersedia atau ketik kode baru."
    worksheet.add_data_validation(customer_validation)
    customer_validation.add(f"C2:C{TEMPLATE_ROWS + 1}")

    category_validation = DataValidation(
        type="list",
        formula1="=DaftarJenisSampah",
        allow_blank=False,
    )
    category_validation.showErrorMessage = False
    category_validation.promptTitle = "Jenis Sampah"
    category_validation.prompt = "Pilih jenis yang tersedia atau ketik jenis baru."
    worksheet.add_data_validation(category_validation)
    category_validation.add(f"E2:E{TEMPLATE_ROWS + 1}")

    date_validation = DataValidation(
        type="date",
        operator="between",
        formula1="DATE(2000,1,1)",
        formula2="TODAY()",
        allow_blank=False,
    )
    date_validation.showErrorMessage = True
    date_validation.errorTitle = "Tanggal tidak valid"
    date_validation.error = "Masukkan tanggal mulai 1 Januari 2000."
    worksheet.add_data_validation(date_validation)
    date_validation.add(f"A2:A{TEMPLATE_ROWS + 1}")

    weight_validation = DataValidation(
        type="decimal",
        operator="between",
        formula1="0.000001",
        formula2="10000",
        allow_blank=False,
    )
    weight_validation.showErrorMessage = True
    weight_validation.errorTitle = "Berat tidak valid"
    weight_validation.error = "Berat harus lebih dari 0 dan maksimal 10.000 kg."
    worksheet.add_data_validation(weight_validation)
    weight_validation.add(f"F2:F{TEMPLATE_ROWS + 1}")

    price_validation = DataValidation(
        type="whole",
        operator="between",
        formula1="0",
        formula2="10000000",
        allow_blank=True,
    )
    price_validation.showErrorMessage = True
    price_validation.errorTitle = "Harga tidak valid"
    price_validation.error = "Harga harus berupa bilangan bulat 0 atau lebih."
    worksheet.add_data_validation(price_validation)
    price_validation.add(f"G2:G{TEMPLATE_ROWS + 1}")

    # Hindari cell comments agar workbook kompatibel dengan ExcelJS 4.4.0
    # yang digunakan pada preview impor di browser. Petunjuk kolom tersedia
    # pada sheet "Petunjuk" sehingga komentar sel tidak diperlukan.

    # Jadikan Setoran sebagai sheet yang langsung dibuka.
    workbook.active = 0

    output = io.BytesIO()
    workbook.save(output)
    output.seek(0)
    return output


# =====================================================
# TEMPLATE EXCEL
# =====================================================

def create_transactions_template_excel():
    """Membuat template kosong beserta daftar referensi master data."""
    return _build_workbook(data_rows=[])


# =====================================================
# EXPORT EXCEL
# =====================================================

def export_transactions_excel(filters):
    """
    Mengekspor data setoran menjadi workbook Excel.

    Satu baris mewakili satu rincian transaksi.
    """
    statement = (
        select(
            Transaction,
            TransactionDetail,
            Category,
            Customer.nama,
        )
        .join(
            TransactionDetail,
            TransactionDetail.transaksi_id == Transaction.id,
        )
        .join(
            Category,
            Category.id == TransactionDetail.kategori_id,
        )
        .outerjoin(
            Customer,
            Customer.kode == Transaction.kode_nasabah,
        )
    )

    if filters.get("start_date"):
        statement = statement.where(
            Transaction.tanggal >= filters["start_date"]
        )

    if filters.get("end_date"):
        statement = statement.where(
            Transaction.tanggal <= filters["end_date"]
        )

    if filters.get("category_id"):
        statement = statement.where(
            TransactionDetail.kategori_id == filters["category_id"]
        )

    statement = statement.order_by(
        Transaction.tanggal.desc(),
        Transaction.id.desc(),
        TransactionDetail.id.asc(),
    )

    results = db.session.execute(statement).all()
    rows = []

    for transaction, detail, category, customer_name in results:
        try:
            transaction_date = date.fromisoformat(transaction.tanggal)
        except (TypeError, ValueError):
            transaction_date = transaction.tanggal

        rows.append({
            "tanggal": transaction_date,
            "id_transaksi": transaction.id_transaksi,
            "kode_nasabah": transaction.kode_nasabah or "",
            "nama_nasabah": customer_name or "",
            "kategori_sampah": category.nama,
            "berat_kg": detail.berat_kg,
            "harga_per_kg": detail.harga_per_kg,
            "catatan": detail.catatan or "",
        })

    return _build_workbook(data_rows=rows)
