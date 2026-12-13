
import re

from datetime import date
from decimal import Decimal, InvalidOperation

from .jakarta_time import today
from .errors import ValidationError


CODE_PATTERN = re.compile(r"^[A-Z0-9_-]{2,20}$")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse_integer(value, field, errors, minimum, maximum,
                   optional=False):
    if value is None or (
        isinstance(value, str) and not value.strip()
    ):
        if optional:
            return None

        errors.append({
            "field": field,
            "message": "Field wajib diisi."
        })
        return None

    if isinstance(value, bool):
        valid = False

    elif isinstance(value, int):
        valid = True

    elif isinstance(value, str) and re.fullmatch(
        r"\d+", value.strip()
    ):
        value = int(value.strip())
        valid = True

    else:
        valid = False

    if not valid:
        errors.append({
            "field": field,
            "message": "Harus berupa bilangan bulat."
        })
        return None

    if not minimum <= value <= maximum:
        errors.append({
            "field": field,
            "message": f"Nilai harus antara {minimum} dan {maximum}."
        })
        return None

    return value


def _validate_weight(value, field, errors):
    if value is None or isinstance(value, bool):
        errors.append({
            "field": field,
            "message": "Berat wajib berupa angka."
        })
        return None

    try:
        weight = Decimal(str(value).strip())

        if not weight.is_finite():
            raise InvalidOperation

    except (InvalidOperation, ValueError):
        errors.append({
            "field": field,
            "message": "Berat harus berupa angka yang valid."
        })
        return None

    if weight <= 0 or weight > 10000:
        errors.append({
            "field": field,
            "message": "Berat harus lebih dari 0 dan maksimal 10.000 kg."
        })
        return None

    return float(weight)


def validate_transaction_payload(payload):
    """
    Validasi dan normalisasi payload transaksi.
    Berlaku untuk POST maupun PUT.
    """

    if not isinstance(payload, dict):
        raise ValidationError(
            "Payload harus berupa object JSON."
        )

    errors = []

    # -------------------------------------------------
    # 1. ID transaksi
    # -------------------------------------------------

    transaction_code = payload.get("id_transaksi")

    if not isinstance(transaction_code, str):
        errors.append({
            "field": "id_transaksi",
            "message": "ID transaksi wajib berupa teks."
        })
        transaction_code = ""

    else:
        transaction_code = transaction_code.strip().upper()

        if not CODE_PATTERN.fullmatch(transaction_code):
            errors.append({
                "field": "id_transaksi",
                "message": "ID harus 2-20 karakter dan hanya boleh berisi A-Z, 0-9, _ atau -."
            })

    # -------------------------------------------------
    # 2. Tanggal
    # -------------------------------------------------

    transaction_date = payload.get("tanggal")

    if not isinstance(transaction_date, str):
        errors.append({
            "field": "tanggal",
            "message": "Tanggal wajib diisi dengan format YYYY-MM-DD."
        })
        transaction_date = ""

    else:
        transaction_date = transaction_date.strip()

        try:
            if not DATE_PATTERN.fullmatch(transaction_date):
                raise ValueError

            parsed_date = date.fromisoformat(transaction_date)

            if parsed_date < date(2000, 1, 1):
                errors.append({
                    "field": "tanggal",
                    "message": "Tanggal tidak boleh sebelum tahun 2000."
                })

            if parsed_date > today():
                errors.append({
                    "field": "tanggal",
                    "message": "Tanggal tidak boleh di masa depan."
                })

        except ValueError:
            errors.append({
                "field": "tanggal",
                "message": "Tanggal tidak valid. Gunakan YYYY-MM-DD."
            })

    # -------------------------------------------------
    # 3. Kode nasabah
    # -------------------------------------------------

    customer_code = payload.get("kode_nasabah")

    if customer_code is None or (
        isinstance(customer_code, str)
        and not customer_code.strip()
    ):
        errors.append({
            "field": "kode_nasabah",
            "message": "Nasabah wajib dipilih."
        })
        customer_code = None

    elif isinstance(customer_code, str):
        customer_code = customer_code.strip().upper()

        if not CODE_PATTERN.fullmatch(customer_code):
            errors.append({
                "field": "kode_nasabah",
                "message": "Kode nasabah harus 2-20 karakter dan hanya boleh berisi A-Z, 0-9, _ atau -."
            })

    else:
        errors.append({
            "field": "kode_nasabah",
            "message": "Kode nasabah harus berupa teks."
        })
        customer_code = None

    # -------------------------------------------------
    # 4. Detail transaksi
    # -------------------------------------------------

    raw_items = payload.get("items")

    normalized_items = []
    used_categories = set()

    if not isinstance(raw_items, list) or len(raw_items) == 0:
        errors.append({
            "field": "items",
            "message": "Minimal harus memiliki satu detail transaksi."
        })

    else:
        for index, item in enumerate(raw_items):

            prefix = f"items[{index}]"

            if not isinstance(item, dict):
                errors.append({
                    "field": prefix,
                    "message": "Detail transaksi harus berupa object."
                })
                continue

            # Kategori
            category_id = _parse_integer(
                item.get("kategori_id"),
                f"{prefix}.kategori_id",
                errors,
                1,
                2147483647
            )

            if category_id is not None:
                if category_id in used_categories:
                    errors.append({
                        "field": f"{prefix}.kategori_id",
                        "message": "Kategori tidak boleh berulang dalam satu transaksi."
                    })

                used_categories.add(category_id)

            # Berat
            weight = _validate_weight(
                item.get("berat_kg"),
                f"{prefix}.berat_kg",
                errors
            )

            # Harga per kg
            price = _parse_integer(
                item.get("harga_per_kg"),
                f"{prefix}.harga_per_kg",
                errors,
                0,
                10000000,
                optional=True
            )

            # Catatan
            note = item.get("catatan", "")

            if note is None:
                note = ""

            if not isinstance(note, str):
                errors.append({
                    "field": f"{prefix}.catatan",
                    "message": "Catatan harus berupa teks."
                })
                note = ""

            elif len(note) > 120:
                errors.append({
                    "field": f"{prefix}.catatan",
                    "message": "Catatan maksimal 120 karakter."
                })

            normalized_items.append({
                "kategori_id": category_id,
                "berat_kg": weight,
                "harga_per_kg": price,
                "catatan": note.strip()
            })

    # -------------------------------------------------
    # 5. Hasil validasi
    # -------------------------------------------------

    if errors:
        raise ValidationError(
            "Data transaksi tidak memenuhi aturan validasi.",
            details=errors
        )

    return {
        "id_transaksi": transaction_code,
        "tanggal": transaction_date,
        "kode_nasabah": customer_code,
        "items": normalized_items
    }


def validate_transaction_filters(args):
    """
    Validasi parameter GET daftar transaksi.
    """

    errors = []

    def parse_filter_date(name):
        value = args.get(name)

        if not value:
            return None

        try:
            if not DATE_PATTERN.fullmatch(value):
                raise ValueError

            date.fromisoformat(value)
            return value

        except ValueError:
            errors.append({
                "field": name,
                "message": "Gunakan tanggal valid dengan format YYYY-MM-DD."
            })
            return None

    start_date = parse_filter_date("start_date")
    end_date = parse_filter_date("end_date")

    if start_date and end_date and start_date > end_date:
        errors.append({
            "field": "start_date",
            "message": "Tanggal awal tidak boleh melewati tanggal akhir."
        })

    category_id = None
    raw_category = args.get("category_id")

    if raw_category:
        if raw_category.isdigit() and int(raw_category) > 0:
            category_id = int(raw_category)
        else:
            errors.append({
                "field": "category_id",
                "message": "ID kategori harus berupa bilangan bulat positif."
            })

    # Filter berdasarkan kode nasabah
    customer_code = (
        args.get("kode_nasabah") or ""
    ).strip().upper() or None

    if (
        customer_code
        and not CODE_PATTERN.fullmatch(customer_code)
    ):
        errors.append({
            "field": "kode_nasabah",
            "message": "Kode nasabah tidak valid."
        })

    def parse_page(name, default, maximum=None):
        raw_value = args.get(name)

        if raw_value is None:
            return default

        if not raw_value.isdigit() or int(raw_value) < 1:
            errors.append({
                "field": name,
                "message": "Parameter harus berupa bilangan bulat positif."
            })
            return default

        value = int(raw_value)

        if maximum and value > maximum:
            errors.append({
                "field": name,
                "message": f"Nilai maksimal adalah {maximum}."
            })
            return default

        return value

    page = parse_page("page", 1)
    per_page = parse_page("per_page", 10, 100)

    keyword = (args.get("q") or "").strip()

    if errors:
        raise ValidationError(
            "Parameter pencarian tidak valid.",
            details=errors
        )

    return {
        "start_date": start_date,
        "end_date": end_date,
        "category_id": category_id,
        "kode_nasabah": customer_code,
        "q": keyword,
        "page": page,
        "per_page": per_page
    }


def validate_csv_filters(args):
    """
    Memvalidasi filter tanggal dan kategori
    untuk endpoint ekspor Excel.
    """

    errors = []

    def parse_date(name):
        value = args.get(name)

        if not value:
            return None

        try:
            if not DATE_PATTERN.fullmatch(value):
                raise ValueError

            return date.fromisoformat(value).isoformat()

        except ValueError:
            errors.append({
                "field": name,
                "message": "Tanggal harus valid dengan format YYYY-MM-DD."
            })
            return None

    start_date = parse_date("start_date")
    end_date = parse_date("end_date")

    if (
        start_date
        and end_date
        and start_date > end_date
    ):
        errors.append({
            "field": "start_date",
            "message": "Tanggal awal tidak boleh melewati tanggal akhir."
        })

    category_id = None
    raw_category_id = args.get("category_id")

    if raw_category_id:
        if (
            raw_category_id.isdigit()
            and int(raw_category_id) > 0
        ):
            category_id = int(raw_category_id)

        else:
            errors.append({
                "field": "category_id",
                "message": "ID kategori harus berupa bilangan bulat positif."
            })

    if errors:
        raise ValidationError(
            "Filter ekspor tidak valid.",
            details=errors
        )

    return {
        "start_date": start_date,
        "end_date": end_date,
        "category_id": category_id
    }
