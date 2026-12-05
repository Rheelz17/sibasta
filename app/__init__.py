from pathlib import Path
from flask import Flask
from .extensions import db, migrate

def create_app():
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

    # Hubungkan ekstensi ke aplikasi
    db.init_app(app)
    migrate.init_app(app, db)

    # Import model agar terdeteksi SQLAlchemy
    from . import models

    # Daftarkan halaman utama
    from .routes.pages import bp as pages_bp
    app.register_blueprint(pages_bp)

    return app
