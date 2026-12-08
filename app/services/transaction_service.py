from sqlalchemy import select, func, or_, text
from sqlalchemy.orm import selectinload, joinedload
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import Category, Customer, Transaction, TransactionDetail
from .customer_service import ensure_customer

from .errors import (
    ValidationError,
    NotFoundError,
    ConflictError
)

from .validators import (
    validate_transaction_payload
)


def _transaction_query():
    """Query transaksi beserta detail dan kategorinya."""

    return select(Transaction).options(
        joinedload(Transaction.customer),
        selectinload(Transaction.details).joinedload(
            TransactionDetail.category
        )
    )


def _serialize_transaction(transaction):
    """Mengubah model transaksi menjadi dictionary JSON."""

    details = []

    for detail in transaction.details:
        details.append({
            "id": detail.id,
            "kategori_id": detail.kategori_id,
            "kategori_sampah": detail.category.nama,
            "warna": detail.category.warna,
            "berat_kg": float(detail.berat_kg),
            "jumlah_unit": detail.jumlah_unit,
            "harga_per_kg": detail.harga_per_kg,
            "catatan": detail.catatan
        })

    total_weight = sum(
        detail["berat_kg"] for detail in details
    )

    return {
        "id": transaction.id,
        "id_transaksi": transaction.id_transaksi,
        "tanggal": transaction.tanggal,
        "kode_nasabah": transaction.kode_nasabah,
        "nama_nasabah": transaction.customer.nama if transaction.customer else None,
        "sumber": transaction.sumber,
        "total_berat_kg": total_weight,
        "details": details
    }


def _validate_active_categories(items):
    """
    Memastikan semua kategori yang dipilih tersedia
    dan masih aktif.
    """

    category_ids = [
        item["kategori_id"]
        for item in items
    ]

    categories = db.session.execute(
        select(Category).where(
            Category.id.in_(category_ids)
        )
    ).scalars().all()

    category_map = {
        category.id: category
        for category in categories
    }

    errors = []

    for index, item in enumerate(items):
        category = category_map.get(
            item["kategori_id"]
        )

        if category is None:
            errors.append({
                "field": f"items[{index}].kategori_id",
                "message": "Kategori tidak ditemukan."
            })

        elif category.aktif != 1:
            errors.append({
                "field": f"items[{index}].kategori_id",
                "message": "Kategori sudah tidak aktif."
            })

    if errors:
        raise ValidationError(
            "Terdapat kategori yang tidak valid.",
            details=errors
        )


def get_transaction_list(filters):
    """
    Mengambil daftar transaksi berdasarkan filter
    dan pagination.
    """

    conditions = []

    # Filter tanggal awal
    if filters["start_date"]:
        conditions.append(
            Transaction.tanggal >= filters["start_date"]
        )

    # Filter tanggal akhir
    if filters["end_date"]:
        conditions.append(
            Transaction.tanggal <= filters["end_date"]
        )

    # Filter kategori
    if filters["category_id"]:
        conditions.append(
            Transaction.details.any(
                TransactionDetail.kategori_id
                == filters["category_id"]
            )
        )

    # Pencarian ID transaksi, nasabah, dan catatan
    keyword = filters["q"]

    if keyword:
        pattern = f"%{keyword}%"

        conditions.append(
            or_(
                Transaction.id_transaksi.ilike(pattern),

                Transaction.kode_nasabah.ilike(pattern),
                Transaction.customer.has(Customer.nama.ilike(pattern)),

                Transaction.details.any(
                    TransactionDetail.catatan.ilike(pattern)
                )
            )
        )

    # Menghitung total transaksi sebelum pagination
    total = db.session.scalar(
        select(func.count(Transaction.id)).where(
            *conditions
        )
    )

    # Menghitung seluruh detail dari transaksi
    # yang memenuhi filter pencarian.
    matching_transaction_ids = (
        select(Transaction.id)
        .where(*conditions)
    )

    detail_total = db.session.scalar(
        select(func.count(TransactionDetail.id)).where(
            TransactionDetail.transaksi_id.in_(
                matching_transaction_ids
            )
        )
    ) or 0

    page = filters["page"]
    per_page = filters["per_page"]

    # Mengambil data transaksi
    statement = (
        _transaction_query()
        .where(*conditions)
        .order_by(
            Transaction.tanggal.desc(),
            Transaction.id.desc()
        )
        .offset((page - 1) * per_page)
        .limit(per_page)
    )

    transactions = db.session.execute(
        statement
    ).scalars().all()

    items = [
        _serialize_transaction(transaction)
        for transaction in transactions
    ]

    pages = (
        (total + per_page - 1) // per_page
        if total else 0
    )

    return {
        "items": items,
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "pages": pages,
            "detail_total": detail_total
        }
    }


def get_transaction_by_id(transaction_id):
    """Mengambil satu transaksi berdasarkan ID internal."""

    transaction = db.session.execute(
        _transaction_query().where(
            Transaction.id == transaction_id
        )
    ).scalar_one_or_none()

    if transaction is None:
        raise NotFoundError(
            "Transaksi tidak ditemukan."
        )

    return _serialize_transaction(transaction)


def get_next_transaction_code():
    """
    Membuat saran ID berdasarkan jumlah transaksi
    yang saat ini tersimpan di database.

    Contoh:
    0 transaksi  -> TR001
    40 transaksi -> TR041

    Transaksi manual maupun hasil impor CSV dihitung.
    """

    # Menghitung jumlah header transaksi,
    # bukan jumlah detail kategori.
    total_transactions = db.session.scalar(
        select(func.count(Transaction.id))
    ) or 0

    next_number = total_transactions + 1

    # Memastikan ID yang dihasilkan belum digunakan.
    while True:
        candidate = f"TR{next_number:03d}"

        existing = db.session.execute(
            select(Transaction.id).where(
                Transaction.id_transaksi == candidate
            )
        ).scalar_one_or_none()

        if existing is None:
            return candidate

        next_number += 1


def create_transaction(payload):
    """Membuat transaksi baru beserta seluruh detailnya."""

    data = validate_transaction_payload(payload)

    _validate_active_categories(data["items"])

    # Periksa ID transaksi duplikat
    existing = db.session.execute(
        select(Transaction).where(
            Transaction.id_transaksi == data["id_transaksi"]
        )
    ).scalar_one_or_none()

    if existing:
        raise ConflictError(
            "ID transaksi sudah digunakan."
        )

    transaction = Transaction(
        id_transaksi=data["id_transaksi"],
        tanggal=data["tanggal"],
        kode_nasabah=data["kode_nasabah"],
        sumber="manual"
    )

    try:
        # Tambahkan header
        ensure_customer(data["kode_nasabah"])
        db.session.add(transaction)

        db.session.flush()

        # Tambahkan seluruh detail
        for item in data["items"]:

            detail = TransactionDetail(
                transaksi_id=transaction.id,
                kategori_id=item["kategori_id"],
                berat_kg=item["berat_kg"],
                jumlah_unit=item["jumlah_unit"],
                harga_per_kg=item["harga_per_kg"],
                catatan=item["catatan"]
            )

            db.session.add(detail)

        # Seluruh data disimpan sekaligus
        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        raise ValidationError(
            "Transaksi tidak dapat disimpan karena melanggar aturan database."
        )

    return get_transaction_by_id(transaction.id)


def update_transaction(transaction_id, payload):
    """Memperbarui header dan seluruh detail transaksi."""

    transaction = db.session.execute(
        _transaction_query().where(
            Transaction.id == transaction_id
        )
    ).scalar_one_or_none()

    if transaction is None:
        raise NotFoundError(
            "Transaksi tidak ditemukan."
        )

    data = validate_transaction_payload(payload)

    _validate_active_categories(data["items"])

    # Periksa ID duplikat, kecuali transaksi yang sedang diedit
    existing = db.session.execute(
        select(Transaction).where(
            Transaction.id_transaksi == data["id_transaksi"],
            Transaction.id != transaction_id
        )
    ).scalar_one_or_none()

    if existing:
        raise ConflictError(
            "ID transaksi sudah digunakan oleh transaksi lain."
        )

    try:
        # Perbarui header
        ensure_customer(data["kode_nasabah"])
        transaction.id_transaksi = data["id_transaksi"]
        transaction.tanggal = data["tanggal"]
        transaction.kode_nasabah = data["kode_nasabah"]

        # Hapus seluruh detail lama
        for old_detail in list(transaction.details):
            db.session.delete(old_detail)

        # Pastikan detail lama dihapus terlebih dahulu.
        # Ini menghindari konflik UNIQUE saat kategori
        # yang sama digunakan kembali pada detail baru.
        db.session.flush()

        # Masukkan seluruh detail terbaru
        for item in data["items"]:

            new_detail = TransactionDetail(
                transaksi_id=transaction.id,
                kategori_id=item["kategori_id"],
                berat_kg=item["berat_kg"],
                jumlah_unit=item["jumlah_unit"],
                harga_per_kg=item["harga_per_kg"],
                catatan=item["catatan"]
            )

            db.session.add(new_detail)

        db.session.commit()

    except IntegrityError:
        db.session.rollback()

        raise ValidationError(
            "Perubahan transaksi melanggar aturan database."
        )

    return get_transaction_by_id(transaction_id)


def delete_transaction(transaction_id):
    """Menghapus transaksi beserta seluruh detailnya."""

    transaction = db.session.get(
        Transaction,
        transaction_id
    )

    if transaction is None:
        raise NotFoundError(
            "Transaksi tidak ditemukan."
        )

    db.session.delete(transaction)
    db.session.commit()

    return {
        "id": transaction_id
    }
