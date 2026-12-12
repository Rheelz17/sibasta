import os
import secrets
import sys
from datetime import timedelta
from pathlib import Path
from flask import Flask
from .extensions import db, migrate

def create_app(test_config=None):
    # Saat dibungkus menjadi exe, database menempel di folder instance
    # di samping berkas exe, bukan di dalam paket yang hanya bisa dibaca.
    instance_path = None
    if getattr(sys, "frozen", False):
        instance_path = Path(sys.executable).resolve().parent / "instance"
        instance_path.mkdir(parents=True, exist_ok=True)

    app = Flask(
        __name__,
        instance_relative_config=True,
        instance_path=str(instance_path) if instance_path else None,
    )

    # Pastikan folder instance tersedia
    Path(app.instance_path).mkdir(
        parents=True,
        exist_ok=True
    )

    # Konfigurasi aplikasi dan database lokal
    app.config.from_mapping(
        SQLALCHEMY_DATABASE_URI="sqlite:///sibasta.db",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,
        SECRET_KEY=os.environ.get("SIBASTA_SECRET_KEY") or secrets.token_hex(32),
        SESSION_COOKIE_NAME="sibasta_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("SIBASTA_HTTPS") == "1",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
        SESSION_REFRESH_EACH_REQUEST=False,
    )

    # Konfigurasi tambahan untuk testing atau kebutuhan khusus.
    if test_config:
        app.config.update(test_config)

    # Hubungkan ekstensi ke aplikasi
    db.init_app(app)
    migrate.init_app(app, db)

    # Import model agar terdeteksi SQLAlchemy
    from . import models

    # Daftarkan halaman utama
    from .routes.pages import bp as pages_bp
    app.register_blueprint(pages_bp)

    # Daftarkan API Health Check
    from .routes.health import bp as health_bp
    app.register_blueprint(health_bp)

    # Daftarkan API Categories
    from .routes.categories import bp as categories_bp
    app.register_blueprint(categories_bp)

    from .routes.customers import bp as customers_bp
    app.register_blueprint(customers_bp)

    from .routes.analytics import bp as analytics_bp
    app.register_blueprint(analytics_bp)

    # Daftarkan API Transactions
    from .routes.transactions import bp as transactions_bp
    app.register_blueprint(transactions_bp)

    # Daftarkan API Laporan
    from .routes.reports import bp as reports_bp
    app.register_blueprint(reports_bp)

    # Daftarkan API CSV
    from .routes.csv_io import bp as csv_io_bp
    app.register_blueprint(csv_io_bp)

    from .routes.auth import init_auth
    init_auth(app)

    return app
