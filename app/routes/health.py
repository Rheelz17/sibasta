
from flask import Blueprint, jsonify, current_app
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from ..extensions import db


bp = Blueprint(
    "health",
    __name__,
    url_prefix="/api/v1"
)


@bp.route("/health", methods=["GET"])
def health_check():
    """
    Memeriksa apakah Flask berjalan
    dan database SQLite dapat diakses.
    """

    try:
        # Menjalankan query sederhana untuk
        # memastikan koneksi database tersedia.
        db.session.execute(text("SELECT 1"))

        return jsonify({
            "success": True,
            "data": {
                "status": "ok",
                "database": "connected"
            }
        }), 200

    except SQLAlchemyError:
        db.session.rollback()

        current_app.logger.exception(
            "Health check gagal: database tidak dapat diakses."
        )

        return jsonify({
            "success": False,
            "error": {
                "code": "DATABASE_UNAVAILABLE",
                "message": "Database tidak dapat diakses.",
                "details": []
            }
        }), 500