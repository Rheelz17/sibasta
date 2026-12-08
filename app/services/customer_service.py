from sqlalchemy.dialects.sqlite import insert

from ..extensions import db
from ..models import Customer


def ensure_customer(code):
    """Daftarkan kode baru dalam transaksi database yang sama dengan setoran."""
    if code:
        statement = insert(Customer).values(
            kode=code, nama=f"Nasabah {code}", perlu_dilengkapi=1
        )
        db.session.execute(statement.on_conflict_do_nothing(index_elements=["kode"]))
