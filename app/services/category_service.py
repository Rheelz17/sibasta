
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import Category, TransactionDetail
from .errors import ValidationError, NotFoundError, ConflictError


# Palet warna dari prototipe v5.
CATEGORY_COLORS = {
    "#2f7fbf",
    "#b5782c",
    "#6b7b8c",
    "#2f9a92",
    "#8a877d",
    "#a4527a",
    "#7a8f2e",
    "#c0603a"
}


# =====================================================
# CATEGORY SERIALIZER
# =====================================================

def _serialize_category(
    category,
    total_weight=0,
    detail_count=0
):
    return {
        "id": category.id,
        "nama": category.nama,
        "harga_default_per_kg": category.harga_default_per_kg,
        "warna": category.warna,
        "aktif": bool(category.aktif),
        "status": "Aktif" if category.aktif else "Nonaktif",
        "total_berat_kg": round(float(total_weight or 0), 2),
        "jumlah_rincian": int(detail_count or 0)
    }


# =====================================================
# READ CATEGORIES
# =====================================================

def get_category_list(status="Aktif", keyword=""):
    if status not in ("all", "Aktif", "Nonaktif"):
        raise ValidationError(
            "Status kategori harus all, Aktif, atau Nonaktif."
        )

    statement = (
        select(
            Category,
            func.coalesce(
                func.sum(TransactionDetail.berat_kg),
                0
            ).label("total_berat_kg"),
            func.count(
                TransactionDetail.id
            ).label("jumlah_rincian")
        )
        .outerjoin(
            TransactionDetail,
            TransactionDetail.kategori_id == Category.id
        )
        .group_by(Category.id)
        .order_by(Category.id.asc())
    )

    if status != "all":
        active_value = 1 if status == "Aktif" else 0

        statement = statement.where(
            Category.aktif == active_value
        )

    keyword = (keyword or "").strip()

    if keyword:
        statement = statement.where(
            Category.nama.ilike(f"%{keyword}%")
        )

    rows = db.session.execute(statement).all()

    return [
        _serialize_category(
            category,
            total_weight,
            detail_count
        )
        for category, total_weight, detail_count in rows
    ]


def get_category_by_id(category_id):
    row = db.session.execute(
        select(
            Category,
            func.coalesce(
                func.sum(TransactionDetail.berat_kg),
                0
            ),
            func.count(TransactionDetail.id)
        )
        .outerjoin(
            TransactionDetail,
            TransactionDetail.kategori_id == Category.id
        )
        .where(Category.id == category_id)
        .group_by(Category.id)
    ).one_or_none()

    if row is None:
        raise NotFoundError(
            "Jenis sampah tidak ditemukan."
        )

    category, total_weight, detail_count = row

    return _serialize_category(
        category,
        total_weight,
        detail_count
    )


# =====================================================
# VALIDATE CATEGORY PAYLOAD
# =====================================================

def _validate_category_payload(payload, existing=None):
    if not isinstance(payload, dict):
        raise ValidationError(
            "Payload harus berupa object JSON."
        )

    errors = []

    # ---------------------------------------------
    # Nama kategori
    # ---------------------------------------------

    raw_name = payload.get("nama")

    if not isinstance(raw_name, str):
        name = ""
        errors.append({
            "field": "nama",
            "message": "Nama jenis sampah wajib berupa teks."
        })

    else:
        name = " ".join(raw_name.split())

        if not name:
            errors.append({
                "field": "nama",
                "message": "Nama jenis sampah wajib diisi."
            })

        elif len(name) > 80:
            errors.append({
                "field": "nama",
                "message": "Nama jenis sampah maksimal 80 karakter."
            })

    # ---------------------------------------------
    # Harga default per kg
    # ---------------------------------------------

    raw_price = payload.get("harga_default_per_kg")

    if raw_price is None or (
        isinstance(raw_price, str)
        and not raw_price.strip()
    ):
        price = None
        errors.append({
            "field": "harga_default_per_kg",
            "message": "Harga default per kg wajib diisi."
        })

    elif isinstance(raw_price, bool):
        price = None
        errors.append({
            "field": "harga_default_per_kg",
            "message": "Harga harus berupa angka."
        })

    else:
        try:
            decimal_price = Decimal(str(raw_price).strip())

            if not decimal_price.is_finite():
                raise InvalidOperation

            if decimal_price < 0 or decimal_price > 10000000:
                raise InvalidOperation

            price = int(
                decimal_price.quantize(
                    Decimal("1"),
                    rounding=ROUND_HALF_UP
                )
            )

        except (InvalidOperation, ValueError):
            price = None
            errors.append({
                "field": "harga_default_per_kg",
                "message": (
                    "Harga harus berupa angka antara "
                    "0 sampai 10.000.000."
                )
            })

    # ---------------------------------------------
    # Warna grafik
    # ---------------------------------------------

    default_color = (
        existing.warna if existing else None
    )

    raw_color = payload.get("warna", default_color)

    if not isinstance(raw_color, str):
        color = ""
    else:
        color = raw_color.strip().lower()

    if color not in CATEGORY_COLORS:
        errors.append({
            "field": "warna",
            "message": "Pilih warna yang tersedia pada palet."
        })

    # ---------------------------------------------
    # Status
    # ---------------------------------------------

    default_status = (
        ("Aktif" if existing.aktif else "Nonaktif")
        if existing else "Aktif"
    )

    status = payload.get("status", default_status)

    if status not in ("Aktif", "Nonaktif"):
        errors.append({
            "field": "status",
            "message": "Status harus Aktif atau Nonaktif."
        })

    if errors:
        raise ValidationError(
            "Data jenis sampah tidak memenuhi aturan validasi.",
            details=errors
        )

    return {
        "nama": name,
        "harga_default_per_kg": price,
        "warna": color,
        "status": status
    }


# =====================================================
# CREATE CATEGORY
# =====================================================

def create_category(payload):
    data = _validate_category_payload(payload)

    duplicate = db.session.scalar(
        select(Category.id).where(
            func.lower(Category.nama) == data["nama"].lower()
        )
    )

    if duplicate is not None:
        raise ConflictError(
            f'Jenis sampah "{data["nama"]}" sudah terdaftar.'
        )

    category = Category(
        nama=data["nama"],
        harga_default_per_kg=data["harga_default_per_kg"],
        warna=data["warna"],
        aktif=1 if data["status"] == "Aktif" else 0
    )

    try:
        db.session.add(category)
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        raise ConflictError(
            "Nama jenis sampah sudah digunakan."
        )

    return get_category_by_id(category.id)


# =====================================================
# UPDATE CATEGORY
# =====================================================

def update_category(category_id, payload):
    category = db.session.get(
        Category,
        category_id
    )

    if category is None:
        raise NotFoundError(
            "Jenis sampah tidak ditemukan."
        )

    data = _validate_category_payload(
        payload,
        existing=category
    )

    duplicate = db.session.scalar(
        select(Category.id).where(
            func.lower(Category.nama) == data["nama"].lower(),
            Category.id != category_id
        )
    )

    if duplicate is not None:
        raise ConflictError(
            f'Jenis sampah "{data["nama"]}" sudah digunakan kategori lain.'
        )

    category.nama = data["nama"]
    category.harga_default_per_kg = data["harga_default_per_kg"]
    category.warna = data["warna"]
    category.aktif = (
        1 if data["status"] == "Aktif" else 0
    )

    try:
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        raise ConflictError(
            "Perubahan jenis sampah tidak dapat disimpan."
        )

    return get_category_by_id(category_id)


# =====================================================
# DELETE CATEGORY
# =====================================================

def delete_category(category_id):
    category = db.session.get(
        Category,
        category_id
    )

    if category is None:
        raise NotFoundError(
            "Jenis sampah tidak ditemukan."
        )

    detail_count = db.session.scalar(
        select(func.count(TransactionDetail.id)).where(
            TransactionDetail.kategori_id == category_id
        )
    ) or 0

    if detail_count > 0:
        raise ConflictError(
            f'Jenis sampah "{category.nama}" sudah digunakan '
            f'pada {detail_count} rincian setoran. '
            "Ubah statusnya menjadi Nonaktif jika tidak digunakan lagi."
        )

    try:
        db.session.delete(category)
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        raise ConflictError(
            "Jenis sampah tidak dapat dihapus karena masih digunakan."
        )

    return {
        "id": category_id,
        "deleted": True
    }
