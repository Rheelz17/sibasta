from pathlib import Path
from flask import Flask
from .extensions import db, migrate


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)

    # Pastikan folder instance tersedia
    Path(app.instance_path).mkdir(
        parents=True,
        exist_ok=True
    )

    # Konfigurasi aplikasi dan database lokal
    app.config.from_mapping(
        SQLALCHEMY_DATABASE_URI="sqlite:///sibasta.db",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MAX_CONTENT_LENGTH=5 * 1024 * 1024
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

    # Daftarkan API CSV
    from .routes.csv_io import bp as csv_io_bp
    app.register_blueprint(csv_io_bp)
    
    # Daftarkan API Analytics
    from .routes.analytics import bp as analytics_bp
    app.register_blueprint(analytics_bp)
    
     # Daftarkan API Probabilitas
    from .routes.reports import bp as reports_bp
    app.register_blueprint(reports_bp)
    
    return app
