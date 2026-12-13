"""Modal kas untuk membayar nilai setoran.

Dana keluar adalah jumlah berat kali harga yang sudah tercatat.
Sisa modal = modal disiapkan - dana keluar.
"""

from sqlalchemy import func, select

from ..extensions import begin_read, begin_write, db
from ..models import SchemaMeta, TransactionDetail
from .errors import ValidationError

MODAL_KEY = "modal_rupiah"
DEFAULT_MODAL = 500_000
LOW_RATIO = 0.20
MAX_MODAL = 1_000_000_000_000


def rupiah(amount) -> str:
    return "Rp " + f"{int(round(amount)):,}".replace(",", ".")


def items_cost(items) -> float:
    return sum(float(item["berat_kg"]) * (item["harga_per_kg"] or 0) for item in items)


def transaction_cost(transaction) -> float:
    return items_cost([
        {"berat_kg": detail.berat_kg, "harga_per_kg": detail.harga_per_kg}
        for detail in transaction.details
    ])


def _modal_amount() -> int:
    row = db.session.get(SchemaMeta, MODAL_KEY)
    return int(row.value) if row is not None else DEFAULT_MODAL


def _outflow() -> float:
    # Harga kosong pada arsip lama tidak memiliki nilai terverifikasi.
    raw = db.session.scalar(select(func.sum(TransactionDetail.berat_kg * TransactionDetail.harga_per_kg)))
    return float(raw or 0)


def get_status() -> dict:
    begin_read()
    modal = _modal_amount()
    keluar = round(_outflow())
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
    begin_write()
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
    if additional <= 0:
        return
    raw = _outflow()
    modal = _modal_amount()
    if round(raw + additional) <= modal:
        return
    sisa = modal - round(raw)
    if sisa <= 0:
        raise ValidationError(
            "Modal sudah habis. Setoran baru tidak bisa dicatat sampai modal ditambah."
        )
    nilai = additional if nilai_setoran is None else nilai_setoran
    raise ValidationError(
        f"Sisa modal {rupiah(sisa)} tidak cukup untuk nilai setoran {rupiah(nilai)}."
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
