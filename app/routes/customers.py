
from flask import Blueprint, jsonify, request, current_app
from sqlalchemy.exc import SQLAlchemyError

from ..extensions import db
from ..services.errors import ApiError

from ..services.customer_service import (
    get_customer_list,
    get_customer_by_code,
    get_customer_history,
    get_next_customer_code,
    create_customer,
    update_customer,
    delete_customer
)


bp = Blueprint(
    "customers",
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
        "Terjadi kesalahan pada API Nasabah."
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
# GET /api/v1/customers
# =====================================================

@bp.get("/customers")
def list_customers():
    try:
        result = get_customer_list(
            status=request.args.get("status", "all"),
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
# GET /api/v1/customers/next-code
# =====================================================

@bp.get("/customers/next-code")
def next_customer_code():
    try:
        return jsonify({
            "success": True,
            "data": {
                "kode": get_next_customer_code()
            }
        }), 200

    except Exception:
        return _internal_error_response()


# =====================================================
# GET /api/v1/customers/<kode>
# =====================================================

@bp.get("/customers/<string:customer_code>")
def show_customer(customer_code):
    try:
        result = get_customer_by_code(customer_code)

        return jsonify({
            "success": True,
            "data": result
        }), 200

    except ApiError as error:
        return _error_response(error)

    except Exception:
        return _internal_error_response()


# =====================================================
# GET /api/v1/customers/<kode>/riwayat
# =====================================================

@bp.get("/customers/<string:customer_code>/riwayat")
def customer_history(customer_code):
    try:
        return jsonify({
            "success": True,
            "data": get_customer_history(customer_code)
        }), 200

    except ApiError as error:
        return _error_response(error)

    except Exception:
        return _internal_error_response()


# =====================================================
# POST /api/v1/customers
# =====================================================

@bp.post("/customers")
def store_customer():
    try:
        payload = request.get_json(silent=True)

        result = create_customer(payload)

        return jsonify({
            "success": True,
            "message": "Nasabah berhasil ditambahkan.",
            "data": result
        }), 201

    except ApiError as error:
        db.session.rollback()
        return _error_response(error)

    except Exception:
        return _internal_error_response()


# =====================================================
# PUT /api/v1/customers/<kode>
# =====================================================

@bp.put("/customers/<string:customer_code>")
def edit_customer(customer_code):
    try:
        payload = request.get_json(silent=True)

        result = update_customer(
            customer_code,
            payload
        )

        return jsonify({
            "success": True,
            "message": "Data Nasabah berhasil diperbarui.",
            "data": result
        }), 200

    except ApiError as error:
        db.session.rollback()
        return _error_response(error)

    except Exception:
        return _internal_error_response()


# =====================================================
# DELETE /api/v1/customers/<kode>
# =====================================================

@bp.delete("/customers/<string:customer_code>")
def remove_customer(customer_code):
    try:
        result = delete_customer(customer_code)

        return jsonify({
            "success": True,
            "message": "Nasabah berhasil dihapus.",
            "data": result
        }), 200

    except ApiError as error:
        db.session.rollback()
        return _error_response(error)

    except Exception:
        return _internal_error_response()
