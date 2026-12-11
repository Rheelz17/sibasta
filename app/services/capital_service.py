"""Modal kas untuk membayar nilai setoran.

Dana keluar adalah jumlah berat kali harga yang sudah tercatat.
Sisa modal = modal disiapkan - dana keluar.
"""

from sqlalchemy import func, select

from ..extensions import db
from ..models import Category, SchemaMeta, TransactionDetail
from .errors import ValidationError

MODAL_KEY = "modal_rupiah"
DEFAULT_MODAL = 500_000
LOW_RATIO = 0.20
MAX_MODAL = 1_000_000_000_000


def rupiah(amount) -> str:
    return "Rp " + f"{int(round(amount)):,}".replace(",", ".")


def items_cost(items) -> int:
    total = 0.0
    for item in items:
        price = item.get("harga_per_kg")
        if price is None:
            price = item.get("harga_default") or 0
        total += float(item["berat_kg"]) * int(price)
    return int(round(total))


def transaction_cost(transaction) -> int:
    return items_cost([
        {
            "berat_kg": detail.berat_kg,
            "harga_per_kg": (
                detail.harga_per_kg
                if detail.harga_per_kg is not None
                else (detail.category.harga_default_per_kg or 0)
            ),
        }
        for detail in transaction.details
    ])


def _modal_amount() -> int:
    row = db.session.get(SchemaMeta, MODAL_KEY)
    if row is None:
        row = SchemaMeta(key=MODAL_KEY, value=str(DEFAULT_MODAL))
        db.session.add(row)
        db.session.flush()
    return int(row.value)


def _outflow() -> int:
    price = func.coalesce(
        TransactionDetail.harga_per_kg,
        Category.harga_default_per_kg,
        0,
    )
    raw = db.session.scalar(
        select(func.coalesce(func.sum(TransactionDetail.berat_kg * price), 0))
        .select_from(TransactionDetail)
        .join(Category, Category.id == TransactionDetail.kategori_id)
    )
    return int(round(float(raw or 0)))


def get_status() -> dict:
    modal = _modal_amount()
    keluar = _outflow()
    sisa = modal - keluar
    if sisa <= 0:
        level = "habis"
    elif modal > 0 and sisa <= modal * LOW_RATIO:
        level = "menipis"
    else:
        level = "aman"
    return {
        "modal": modal,
        "dana_keluar": keluar,
        "sisa": sisa,
        "level": level,
        "batas_menipis_persen": int(LOW_RATIO * 100),
    }


def set_modal(raw_amount) -> dict:
    if isinstance(raw_amount, bool) or not isinstance(raw_amount, (int, float)):
        raise ValidationError("Modal harus diisi angka rupiah.")
    if isinstance(raw_amount, float) and not raw_amount.is_integer():
        raise ValidationError("Modal diisi dalam rupiah utuh.")
    amount = int(raw_amount)
    if amount < 0:
        raise ValidationError("Modal tidak boleh negatif.")
    if amount > MAX_MODAL:
        raise ValidationError("Modal yang diisi terlalu besar.")
    row = db.session.get(SchemaMeta, MODAL_KEY)
    if row is None:
        row = SchemaMeta(key=MODAL_KEY, value=str(amount))
        db.session.add(row)
    else:
        row.value = str(amount)
    db.session.commit()
    return get_status()


def assert_can_spend(additional, nilai_setoran=None) -> None:
    """Tolak pencatatan yang membuat dana keluar melewati modal."""
    extra = int(round(additional))
    if extra <= 0:
        return
    info = get_status()
    if extra <= info["sisa"]:
        return
    if info["sisa"] <= 0:
        raise ValidationError(
            "Modal sudah habis. Setoran baru tidak bisa dicatat sampai modal ditambah."
        )
    nilai = extra if nilai_setoran is None else int(round(nilai_setoran))
    raise ValidationError(
        f"Sisa modal {rupiah(info['sisa'])} tidak cukup untuk nilai setoran {rupiah(nilai)}."
    )


def assert_outflow_within_modal() -> None:
    """Dipakai setelah data contoh dimuat, sebelum commit."""
    info = get_status()
    if info["dana_keluar"] <= info["modal"]:
        return
    raise ValidationError(
        f"Data contoh membutuhkan dana {rupiah(info['dana_keluar'])}, "
        f"sedangkan modal yang disiapkan {rupiah(info['modal'])}. Tambah modal dulu."
    )
