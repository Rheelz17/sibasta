
from flask import Blueprint, jsonify, current_app
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from ..extensions import db
from ..models import Category


bp = Blueprint(
    "categories",
    __name__,
    url_prefix="/api/v1"
)


@bp.route("/categories", methods=["GET"])
def get_categories():
    """
    Mengambil seluruh kategori sampah yang aktif.
    """

    try:
        # Mengambil kategori aktif dan mengurutkannya
        # berdasarkan ID agar hasil konsisten.
        statement = (
            select(Category)
            .where(Category.aktif == 1)
            .order_by(Category.id.asc())
        )

        categories = db.session.execute(
            statement
        ).scalars().all()

        # Mengubah hasil query menjadi JSON.
        data = [
            {
                "id": category.id,
                "nama": category.nama,
                "harga_default_per_kg": (
                    category.harga_default_per_kg
                ),
                "warna": category.warna
            }
            for category in categories
        ]

        return jsonify({
            "success": True,
            "data": data
        }), 200

    except SQLAlchemyError:
        db.session.rollback()

        current_app.logger.exception(
            "Gagal mengambil data kategori."
        )

        return jsonify({
            "success": False,
            "error": {
                "code": "DATABASE_ERROR",
                "message": "Gagal mengambil data kategori.",
                "details": []
            }
        }), 500