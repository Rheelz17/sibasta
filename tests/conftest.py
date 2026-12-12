
import sqlite3
from pathlib import Path
from flask.testing import FlaskClient
from werkzeug.datastructures import Headers
from werkzeug.security import generate_password_hash
from app.models import Customer, UserAccount

import pytest

from app import create_app
from app.extensions import db
from app.routes.auth import issue_user_session


# Lokasi root repository.
ROOT_DIR = Path(__file__).resolve().parents[1]

# Skema database resmi SIBASTA.
SCHEMA_FILE = ROOT_DIR / "database" / "schema.sql"
TEST_ADMIN_HASH = generate_password_hash("test-admin-password")


class AuthorizedClient(FlaskClient):
    csrf = None

    def open(self, *args, **kwargs):
        if self.csrf and kwargs.get("method", "GET") not in {"GET", "HEAD", "OPTIONS"}:
            headers = Headers(kwargs.get("headers"))
            headers.setdefault("X-CSRF-Token", self.csrf)
            kwargs["headers"] = headers
        return super().open(*args, **kwargs)


def authenticated_client(app):
    with app.app_context():
        account = db.session.query(UserAccount).filter_by(username="test-admin").first()
        if account is None:
            account = UserAccount(username="test-admin", password_hash=TEST_ADMIN_HASH, role="admin")
            db.session.add(account)
            db.session.commit()
        token = issue_user_session(account.id)
        db.session.commit()
    app.test_client_class = AuthorizedClient
    client = app.test_client()
    client.csrf = "test-csrf-token"
    with client.session_transaction() as session:
        session["session_token"] = token
        session["csrf_token"] = client.csrf
    return client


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

    with app.app_context():
        db.session.add_all([
            Customer(
                kode="NS001",
                nama="Nasabah Pengujian",
                status="Aktif",
                perlu_dilengkapi=0
            ),
            Customer(
                kode="NSCSV01",
                nama="Nasabah CSV Pengujian",
                status="Aktif",
                perlu_dilengkapi=0
            ),
            Customer(
                kode="NS01",
                nama="Nasabah Analisis 1",
                status="Aktif",
                perlu_dilengkapi=0
            ),
            Customer(
                kode="NS02",
                nama="Nasabah Analisis 2",
                status="Aktif",
                perlu_dilengkapi=0
            )
        ])

        db.session.commit()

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

    return authenticated_client(app)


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
