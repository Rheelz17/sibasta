
from flask import Blueprint, jsonify, request, current_app

from ..extensions import db
from ..services.errors import ApiError

from ..services.category_service import (
    get_category_list,
    get_category_by_id,
    create_category,
    update_category,
    delete_category
)


bp = Blueprint(
    "categories",
    __name__,
    url_prefix="/api/v1"
)


def _error_response(error):
    return jsonify({
        "success": False,
        "error": {
            "code": error.error_code,
            "message": error.message,
            "details": error.details
        }
    }), error.status_code


def _internal_error_response():
    db.session.rollback()

    current_app.logger.exception(
        "Terjadi kesalahan pada API Jenis Sampah."
    )

    return jsonify({
        "success": False,
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "Terjadi kesalahan internal pada server.",
            "details": []
        }
    }), 500


# =====================================================
# GET /api/v1/categories
# Default: hanya kategori aktif
# =====================================================

@bp.get("/categories")
def list_categories():
    try:
        result = get_category_list(
            status=request.args.get("status", "Aktif"),
            keyword=request.args.get("q", "")
        )

        return jsonify({
            "success": True,
            "data": result
        }), 200

    except ApiError as error:
        return _error_response(error)

    except Exception:
        return _internal_error_response()


# =====================================================
# GET /api/v1/categories/<id>
# =====================================================

@bp.get("/categories/<int:category_id>")
def show_category(category_id):
    try:
        result = get_category_by_id(category_id)

        return jsonify({
            "success": True,
            "data": result
        }), 200

    except ApiError as error:
        return _error_response(error)

    except Exception:
        return _internal_error_response()


# =====================================================
# POST /api/v1/categories
# =====================================================

@bp.post("/categories")
def store_category():
    try:
        payload = request.get_json(silent=True)

        result = create_category(payload)

        return jsonify({
            "success": True,
            "message": "Jenis sampah berhasil ditambahkan.",
            "data": result
        }), 201

    except ApiError as error:
        db.session.rollback()
        return _error_response(error)

    except Exception:
        return _internal_error_response()


# =====================================================
# PUT /api/v1/categories/<id>
# =====================================================

@bp.put("/categories/<int:category_id>")
def edit_category(category_id):
    try:
        payload = request.get_json(silent=True)

        result = update_category(
            category_id,
            payload
        )

        return jsonify({
            "success": True,
            "message": "Jenis sampah berhasil diperbarui.",
            "data": result
        }), 200

    except ApiError as error:
        db.session.rollback()
        return _error_response(error)

    except Exception:
        return _internal_error_response()


# =====================================================
# DELETE /api/v1/categories/<id>
# =====================================================

@bp.delete("/categories/<int:category_id>")
def remove_category(category_id):
    try:
        result = delete_category(category_id)

        return jsonify({
            "success": True,
            "message": "Jenis sampah berhasil dihapus.",
            "data": result
        }), 200

    except ApiError as error:
        db.session.rollback()
        return _error_response(error)

    except Exception:
        return _internal_error_response()
