from sqlalchemy import delete

from scripts.init_db import load_customers, load_sample_transactions
from ..extensions import db
from ..models import Transaction
from .capital_service import assert_outflow_within_modal


def replace_dataset(use_sample):
    """Ganti dataset dalam satu transaksi setelah konfirmasi di Data Setoran."""
    db.session.execute(delete(Transaction))
    if use_sample:
        connection = db.session.connection().connection.driver_connection
        connection.executemany("""
            INSERT INTO kategori_sampah (nama, harga_default_per_kg, warna)
            VALUES (?, ?, ?) ON CONFLICT(nama) DO NOTHING
        """, [
            ("Plastik", 3000, "#2f7fbf"), ("Kertas", 1500, "#b5782c"),
            ("Logam", 5000, "#6b7b8c"), ("Kaca", 500, "#2f9a92"),
            ("Lainnya", 1000, "#8a877d"),
        ])
        load_customers(connection)
        load_sample_transactions(connection)
        db.session.expire_all()
        assert_outflow_within_modal()
    db.session.commit()
