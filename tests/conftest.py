
import sqlite3
from pathlib import Path

import pytest

from app import create_app
from app.extensions import db


# Lokasi root repository.
ROOT_DIR = Path(__file__).resolve().parents[1]

# Skema database resmi SIBASTA.
SCHEMA_FILE = ROOT_DIR / "database" / "schema.sql"


@pytest.fixture
def app(tmp_path):
    """
    Membuat Flask application untuk setiap pengujian.

    Database dibuat di folder sementara pytest,
    bukan instance/sibasta.db.
    """

    # Lokasi database sementara.
    db_file = tmp_path / "sibasta_test.db"

    # Buat database menggunakan schema.sql resmi.
    connection = sqlite3.connect(db_file)

    try:
        schema_sql = SCHEMA_FILE.read_text(
            encoding="utf-8"
        )

        connection.executescript(schema_sql)

    finally:
        connection.close()

    # Konfigurasi Flask khusus testing.
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": (
            f"sqlite:///{db_file.as_posix()}"
        ),
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "MAX_CONTENT_LENGTH": 5 * 1024 * 1024
    })

    yield app

    # Bersihkan koneksi setelah pengujian.
    with app.app_context():
        db.session.remove()
        db.engine.dispose()


@pytest.fixture
def client(app):
    """
    Menyediakan Flask test client.

    Tidak perlu menjalankan python run.py
    ketika melakukan pengujian API.
    """

    return app.test_client()


@pytest.fixture
def category_ids(app):
    """
    Mengambil ID kategori bawaan dari database testing.
    """

    from app.models import Category

    with app.app_context():

        categories = Category.query.order_by(
            Category.id.asc()
        ).all()

        return {
            category.nama: category.id
            for category in categories
        }
