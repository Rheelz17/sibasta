
from flask import Blueprint, jsonify, request, current_app, g

from sqlalchemy import func, select
from ..models import Transaction
from sqlalchemy.exc import SQLAlchemyError

from ..extensions import db

from ..services.errors import ApiError
from ..services.capital_service import get_status, set_modal
from ..services.sample_service import replace_dataset

from ..services.validators import (
    validate_transaction_filters
)

from ..services.transaction_service import (
    get_transaction_list,
    get_transaction_by_id,
    create_transaction,
    update_transaction,
    delete_transaction,
    get_next_transaction_code
)


bp = Blueprint(
    "transactions",
    __name__,
    url_prefix="/api/v1"
)


def _error_response(error):
    """Membuat response error sesuai kontrak API."""

    return jsonify({
        "success": False,
        "error": {
            "code": error.error_code,
            "message": error.message,
            "details": error.details
        }
    }), error.status_code


def _internal_error_response():
    """Menangani kesalahan internal database/server."""

    db.session.rollback()

    current_app.logger.exception(
        "Terjadi kesalahan internal pada API transaksi."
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
# GET /api/v1/transactions
# =====================================================

@bp.post("/transactions/dataset")
def change_dataset():
    payload = request.get_json(silent=True)
    if (not isinstance(payload, dict) or payload.get("confirm") is not True
            or payload.get("action") not in ("clear", "sample")):
        return jsonify(success=False, error=dict(code="VALIDATION_ERROR",
                       message="Pilih tindakan dan konfirmasi penggantian data.", details=[])), 400
    try:
        replace_dataset(payload["action"] == "sample")
        return jsonify(success=True)
    except ApiError as error:
        db.session.rollback()
        return _error_response(error)
    except Exception:
        db.session.rollback()
        return _internal_error_response()


@bp.get("/modal")
def show_modal():
    try:
        status = get_status()
        db.session.commit()
        if g.account.role == "pengurus":
            status = {key: status[key] for key in ("sisa", "level")}
        return jsonify(success=True, data=status)
    except Exception:
        db.session.rollback()
        return _internal_error_response()


@bp.put("/modal")
def save_modal():
    payload = request.get_json(silent=True) or {}
    try:
        status = set_modal(payload.get("jumlah"))
        return jsonify(success=True, data=status, message="Modal diperbarui.")
    except ApiError as error:
        db.session.rollback()
        return _error_response(error)
    except Exception:
        db.session.rollback()
        return _internal_error_response()


@bp.route("/transactions", methods=["GET"])
def list_transactions():

    try:
        filters = validate_transaction_filters(
            request.args
        )

        result = get_transaction_list(filters)
        if request.args.get("include_periods") == "1":
            month = func.substr(Transaction.tanggal, 1, 7)
            result["months"] = db.session.scalars(select(month).distinct().order_by(month.desc())).all()

        return jsonify({
            "success": True,
            "data": result
        }), 200

    except ApiError as error:
        db.session.rollback()
        return _error_response(error)

    except Exception:
        return _internal_error_response()



# =====================================================
# GET /api/v1/transactions/next-code
# =====================================================

@bp.route("/transactions/next-code", methods=["GET"])
def next_transaction_code():
    try:
        return jsonify({
            "success": True,
            "data": {
                "id_transaksi": get_next_transaction_code()
            }
        }), 200

    except Exception:
        return _internal_error_response()


# =====================================================
# GET /api/v1/transactions/<id>
# =====================================================

@bp.route("/transactions/<int:transaction_id>", methods=["GET"])
def show_transaction(transaction_id):

    try:
        result = get_transaction_by_id(
            transaction_id
        )

        return jsonify({
            "success": True,
            "data": result
        }), 200

    except ApiError as error:
        db.session.rollback()
        return _error_response(error)

    except Exception:
        return _internal_error_response()


# =====================================================
# POST /api/v1/transactions
# =====================================================

@bp.route("/transactions", methods=["POST"])
def store_transaction():

    try:
        payload = request.get_json(silent=True)

        result = create_transaction(payload)

        return jsonify({
            "success": True,
            "message": "Transaksi berhasil dibuat.",
            "data": result
        }), 201

    except ApiError as error:
        db.session.rollback()
        return _error_response(error)

    except Exception:
        return _internal_error_response()


# =====================================================
# PUT /api/v1/transactions/<id>
# =====================================================

@bp.route("/transactions/<int:transaction_id>", methods=["PUT"])
def edit_transaction(transaction_id):

    try:
        payload = request.get_json(silent=True)

        result = update_transaction(
            transaction_id,
            payload
        )

        return jsonify({
            "success": True,
            "message": "Transaksi berhasil diperbarui.",
            "data": result
        }), 200

    except ApiError as error:
        db.session.rollback()
        return _error_response(error)

    except Exception:
        return _internal_error_response()


# =====================================================
# DELETE /api/v1/transactions/<id>
# =====================================================

@bp.route("/transactions/<int:transaction_id>", methods=["DELETE"])
def remove_transaction(transaction_id):

    try:
        result = delete_transaction(
            transaction_id
        )

        return jsonify({
            "success": True,
            "message": "Transaksi berhasil dihapus.",
            "data": result
        }), 200

    except ApiError as error:
        db.session.rollback()
        return _error_response(error)

    except Exception:
        return _internal_error_response()
