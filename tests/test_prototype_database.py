import sqlite3
from contextlib import closing

from app import create_app
from app.extensions import db
from scripts.init_db import initialize_database
from conftest import authenticated_client


def test_sample_v5_and_repeat_initialization(tmp_path):
    path = tmp_path / "sibasta.db"
    initialize_database(db_file=path)
    with closing(sqlite3.connect(path)) as conn:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("""
            SELECT COUNT(*), ROUND(SUM(berat_kg), 2), SUM(berat_kg * harga_per_kg)
            FROM detail_transaksi
        """).fetchone() == (40, 180, 468000)
        columns = {row[1] for row in conn.execute("PRAGMA table_info(detail_transaksi)")}
        assert "jumlah_unit" not in columns
        assert {"berat_kg", "harga_per_kg", "catatan"}.issubset(columns)
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 6
        assert conn.execute("""
            SELECT MIN(tanggal), MAX(tanggal), COUNT(DISTINCT kode_nasabah), COUNT(*)
            FROM transaksi WHERE sumber='contoh'
        """).fetchone() == ("2026-09-01", "2026-10-21", 15, 40)

        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("DELETE FROM transaksi WHERE id_transaksi='TR040'")
        conn.commit()

    initialize_database(db_file=path)
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{path.as_posix()}"})
    try:
        client = authenticated_client(app)
        profiles = client.get("/api/v1/customers").get_json()["data"]
        assert len(profiles) == 15
        assert profiles[0] == {
            "kode": "NS001",
            "nama": "Siti Aminah",
            "alamat": "RT 01 / RW 03",
            "telepon": "",
            "status": "Aktif",
            "perlu_dilengkapi": False,
            "total_setor_kg": 18.0,
            "saldo": 54000,
        }
        page = client.get("/api/v1/transactions").get_json()["data"]
        assert page["pagination"]["total"] == 39
    finally:
        with app.app_context():
            db.engine.dispose()
