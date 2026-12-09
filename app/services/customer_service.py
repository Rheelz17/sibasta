
import re

from sqlalchemy import select, func, or_
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from ..extensions import db
from ..models import Category, Customer, Transaction, TransactionDetail
from .errors import ValidationError, NotFoundError, ConflictError


CODE_PATTERN = re.compile(r"^[A-Z0-9_-]{2,20}$")
PHONE_PATTERN = re.compile(r"^[0-9+\s-]{8,16}$")

def customer_totals():
    price = func.coalesce(TransactionDetail.harga_per_kg, Category.harga_default_per_kg, 0)
    return (
        select(Transaction.kode_nasabah,
               func.sum(TransactionDetail.berat_kg).label("total_setor_kg"),
               func.sum(TransactionDetail.berat_kg * price).label("saldo"))
        .join_from(Transaction, TransactionDetail).join(Category)
        .where(Transaction.kode_nasabah.is_not(None))
        .group_by(Transaction.kode_nasabah)
    )

# =====================================================
# CUSTOMER SERIALIZER
# =====================================================

def _serialize_customer(customer, total_setor_kg=None, saldo=0):
    if total_setor_kg is None:
        row = db.session.execute(customer_totals().where(Transaction.kode_nasabah == customer.kode)).first()
        total_setor_kg, saldo = (row.total_setor_kg, row.saldo) if row else (0, 0)

    return {
        "kode": customer.kode,
        "nama": customer.nama,
        "alamat": customer.alamat or "",
        "telepon": customer.telepon or "",
        "status": customer.status,
        "perlu_dilengkapi": bool(customer.perlu_dilengkapi),
        "saldo": round(float(saldo or 0), 2),
        "total_setor_kg": round(float(total_setor_kg or 0), 2)
    }


# =====================================================
# GENERATE CUSTOMER CODE
# =====================================================

def get_next_customer_code():
    """
    Menghasilkan kode Nasabah berikutnya.

    Contoh:
    NS001, NS002, NS003, dan seterusnya.

    Mengikuti pola penomoran pada prototipe.
    """

    existing_codes = db.session.scalars(
        select(Customer.kode)
    ).all()

    max_number = 0

    for code in existing_codes:
        match = re.search(r"(\d+)$", code)

        if match:
            max_number = max(
                max_number,
                int(match.group(1))
            )

    next_number = max_number + 1

    while True:
        candidate = f"NS{next_number:03d}"

        existing = db.session.get(Customer, candidate)

        if existing is None:
            return candidate

        next_number += 1


# =====================================================
# READ CUSTOMERS
# =====================================================

def get_customer_list(status="all", keyword=""):
    if status not in ("all", "Aktif", "Nonaktif"):
        raise ValidationError(
            "Status harus all, Aktif, atau Nonaktif."
        )

    # Menghitung total berat berdasarkan kode nasabah.
    total_per_customer = customer_totals().subquery()

    # Mengambil data nasabah sekaligus total berat setoran.
    statement = (
        select(
            Customer,
            func.coalesce(total_per_customer.c.saldo, 0),
            func.coalesce(
                total_per_customer.c.total_setor_kg,
                0
            ).label("total_setor_kg")
        )
        .outerjoin(
            total_per_customer,
            total_per_customer.c.kode_nasabah == Customer.kode
        )
    )

    if status != "all":
        statement = statement.where(
            Customer.status == status
        )

    keyword = (keyword or "").strip()

    if keyword:
        pattern = f"%{keyword}%"

        statement = statement.where(
            or_(
                Customer.kode.ilike(pattern),
                Customer.nama.ilike(pattern),
                Customer.alamat.ilike(pattern),
                Customer.telepon.ilike(pattern)
            )
        )

    customer_rows = db.session.execute(
        statement.order_by(Customer.kode.asc())
    ).all()

    return [
        _serialize_customer(customer, total_setor_kg, saldo)
        for customer, saldo, total_setor_kg in customer_rows
    ]

def get_customer_by_code(code):
    code = code.strip().upper()

    customer = db.session.get(Customer, code)

    if customer is None:
        raise NotFoundError(
            "Nasabah tidak ditemukan."
        )

    return _serialize_customer(customer)


def get_customer_history(code):
    """Riwayat setoran satu nasabah, dikelompokkan per transaksi."""

    code = (code or "").strip().upper()
    customer = db.session.get(Customer, code)

    if customer is None:
        raise NotFoundError("Nasabah tidak ditemukan.")

    transactions = db.session.scalars(
        select(Transaction)
        .where(Transaction.kode_nasabah == customer.kode)
        .options(
            selectinload(Transaction.details).selectinload(
                TransactionDetail.category
            )
        )
        .order_by(Transaction.tanggal.desc(), Transaction.id_transaksi.desc())
    ).all()

    history = []

    for transaction in transactions:
        items = []
        total = 0.0

        for detail in transaction.details:
            weight = float(detail.berat_kg or 0)
            price = detail.harga_per_kg

            if price is None and detail.category is not None:
                price = detail.category.harga_default_per_kg

            total += weight * float(price or 0)
            items.append({
                "kategori": detail.category.nama if detail.category else "Lainnya",
                "berat_kg": weight,
            })

        history.append({
            "tanggal": transaction.tanggal,
            "id_transaksi": transaction.id_transaksi,
            "items": items,
            "nilai": round(total, 2),
        })

    profile = _serialize_customer(customer)

    return {
        "kode": profile["kode"],
        "nama": profile["nama"],
        "saldo": profile["saldo"],
        "riwayat": history,
    }


# =====================================================
# VALIDATE CUSTOMER PAYLOAD
# =====================================================

def _validate_customer_payload(payload, existing=None):
    if not isinstance(payload, dict):
        raise ValidationError(
            "Payload harus berupa object JSON."
        )

    errors = []

    # ---------------------------------------------
    # Kode nasabah
    # ---------------------------------------------

    if existing is None:
        raw_code = payload.get("kode")

        if raw_code is None or (
            isinstance(raw_code, str)
            and not raw_code.strip()
        ):
            code = get_next_customer_code()

        elif isinstance(raw_code, str):
            code = raw_code.strip().upper()

            if not CODE_PATTERN.fullmatch(code):
                errors.append({
                    "field": "kode",
                    "message": (
                        "Kode harus 2-20 karakter dan hanya "
                        "boleh berisi huruf, angka, _ atau -."
                    )
                })

        else:
            code = ""
            errors.append({
                "field": "kode",
                "message": "Kode nasabah harus berupa teks."
            })

    else:
        code = existing.kode

        # Kode tidak dapat diubah setelah terdaftar.
        raw_code = payload.get("kode")

        if raw_code is not None:
            if (
                not isinstance(raw_code, str)
                or raw_code.strip().upper() != existing.kode
            ):
                errors.append({
                    "field": "kode",
                    "message": "Kode nasabah tidak dapat diubah."
                })

    # ---------------------------------------------
    # Nama
    # ---------------------------------------------

    raw_name = payload.get("nama")

    if not isinstance(raw_name, str):
        name = ""
        errors.append({
            "field": "nama",
            "message": "Nama nasabah wajib berupa teks."
        })

    else:
        name = " ".join(raw_name.split())

        if not name:
            errors.append({
                "field": "nama",
                "message": "Nama nasabah wajib diisi."
            })

        elif len(name) > 120:
            errors.append({
                "field": "nama",
                "message": "Nama maksimal 120 karakter."
            })

    # ---------------------------------------------
    # Alamat
    # ---------------------------------------------

    raw_address = payload.get("alamat", "")

    if raw_address is None:
        address = ""

    elif isinstance(raw_address, str):
        address = raw_address.strip()

        if len(address) > 255:
            errors.append({
                "field": "alamat",
                "message": "Alamat maksimal 255 karakter."
            })

    else:
        address = ""
        errors.append({
            "field": "alamat",
            "message": "Alamat harus berupa teks."
        })

    # ---------------------------------------------
    # Nomor telepon
    # ---------------------------------------------

    raw_phone = payload.get("telepon", "")

    if raw_phone is None:
        phone = ""

    elif isinstance(raw_phone, str):
        phone = raw_phone.strip()

        if phone and not PHONE_PATTERN.fullmatch(phone):
            errors.append({
                "field": "telepon",
                "message": (
                    "Nomor HP harus berisi 8-16 karakter "
                    "dan hanya boleh memakai angka, +, spasi, atau -."
                )
            })

    else:
        phone = ""
        errors.append({
            "field": "telepon",
            "message": "Nomor telepon harus berupa teks."
        })

    # ---------------------------------------------
    # Status
    # ---------------------------------------------

    default_status = (
        existing.status if existing else "Aktif"
    )

    status = payload.get("status", default_status)

    if status not in ("Aktif", "Nonaktif"):
        errors.append({
            "field": "status",
            "message": "Status harus Aktif atau Nonaktif."
        })

    if errors:
        raise ValidationError(
            "Data Nasabah tidak memenuhi aturan validasi.",
            details=errors
        )

    return {
        "kode": code,
        "nama": name,
        "alamat": address,
        "telepon": phone,
        "status": status
    }


# =====================================================
# CREATE CUSTOMER
# =====================================================

def create_customer(payload):
    data = _validate_customer_payload(payload)

    if db.session.get(Customer, data["kode"]):
        raise ConflictError(
            f"Kode nasabah {data['kode']} sudah digunakan."
        )

    customer = Customer(
        kode=data["kode"],
        nama=data["nama"],
        alamat=data["alamat"],
        telepon=data["telepon"],
        status=data["status"],
        perlu_dilengkapi=0
    )

    try:
        db.session.add(customer)
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        raise ConflictError(
            "Kode nasabah sudah digunakan atau data tidak memenuhi aturan database."
        )

    return _serialize_customer(customer)


# =====================================================
# UPDATE CUSTOMER
# =====================================================

def update_customer(code, payload):
    code = code.strip().upper()

    customer = db.session.get(Customer, code)

    if customer is None:
        raise NotFoundError(
            "Nasabah tidak ditemukan."
        )

    data = _validate_customer_payload(
        payload,
        existing=customer
    )

    customer.nama = data["nama"]
    customer.alamat = data["alamat"]
    customer.telepon = data["telepon"]
    customer.status = data["status"]

    # Profil sementara ditandai lengkap setelah
    # nama placeholder diganti dengan nama sebenarnya.
    placeholder_name = f"Nasabah {customer.kode}"

    if (
        customer.perlu_dilengkapi
        and customer.nama.casefold() != placeholder_name.casefold()
    ):
        customer.perlu_dilengkapi = 0

    try:
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        raise ValidationError(
            "Data Nasabah tidak dapat diperbarui."
        )

    return _serialize_customer(customer)


# =====================================================
# DELETE CUSTOMER
# =====================================================

def delete_customer(code):
    code = code.strip().upper()

    customer = db.session.get(Customer, code)

    if customer is None:
        raise NotFoundError(
            "Nasabah tidak ditemukan."
        )

    transaction_count = db.session.scalar(
        select(func.count(Transaction.id)).where(
            Transaction.kode_nasabah == code
        )
    ) or 0

    if transaction_count > 0:
        raise ConflictError(
            "Nasabah sudah memiliki riwayat setoran. "
            "Ubah statusnya menjadi Nonaktif jika tidak digunakan lagi."
        )

    try:
        db.session.delete(customer)
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        raise ConflictError(
            "Nasabah tidak dapat dihapus karena masih digunakan."
        )

    return {
        "kode": code,
        "deleted": True
    }


# =====================================================
# IMPORT SUPPORT
# =====================================================

def ensure_customer(code):
    """
    Digunakan khusus oleh proses impor.

    Kode baru dibuat sebagai profil sementara.
    Fungsi ini tidak digunakan untuk transaksi manual.
    """

    if code:
        statement = insert(Customer).values(
            kode=code,
            nama=f"Nasabah {code}",
            perlu_dilengkapi=1
        )

        db.session.execute(
            statement.on_conflict_do_nothing(
                index_elements=["kode"]
            )
        )
