
from datetime import datetime

from flask import (
    Blueprint,
    jsonify,
    request,
    current_app,
    send_file
)

from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import RequestEntityTooLarge

from ..extensions import db

from ..services.errors import ApiError, ValidationError

from ..services.csv_service import (
    import_transactions_csv,
    export_transactions_csv,
    validate_export_filters
)


bp = Blueprint(
    "csv_io",
    __name__,
    url_prefix="/api/v1"
)


# =====================================================
# FORMAT ERROR RESPONSE
# =====================================================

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
        "Terjadi kesalahan pada layanan CSV."
    )

    return jsonify({
        "success": False,
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "Terjadi kesalahan internal pada server.",
            "details": []
        }
    }), 500


def _file_too_large_response():

    db.session.rollback()

    return jsonify({
        "success": False,
        "error": {
            "code": "FILE_TOO_LARGE",
            "message": "Ukuran file melebihi batas 5 MB.",
            "details": []
        }
    }), 413


# =====================================================
# POST /api/v1/import/csv
# =====================================================

@bp.route("/import/csv", methods=["POST"])
def import_csv():

    try:

        uploaded_file = request.files.get("file")

        mode = request.form.get("mode", "").strip().lower()

        confirm_replace = (
            request.form.get("confirm_replace", "")
            .strip()
            .lower()
            in ("true", "1", "yes", "on")
        )

        # Periksa file.
        if uploaded_file is None or not uploaded_file.filename:
            raise ValidationError(
                "File CSV wajib diunggah."
            )

        # Periksa ekstensi.
        if not uploaded_file.filename.lower().endswith(".csv"):
            raise ValidationError(
                "File yang diunggah harus memiliki ekstensi .csv."
            )

        # Jalankan proses import.
        result = import_transactions_csv(
            uploaded_file,
            mode,
            confirm_replace
        )

        return jsonify({
            "success": True,
            "message": "Impor CSV berhasil.",
            "data": result
        }), 200

    except RequestEntityTooLarge:
        return _file_too_large_response()

    except ApiError as error:
        db.session.rollback()
        return _error_response(error)

    except Exception:
        return _internal_error_response()


# =====================================================
# GET /api/v1/export/csv
# =====================================================

@bp.route("/export/csv", methods=["GET"])
def export_csv():

    try:

        # Validasi filter tanggal dan kategori.
        filters = validate_export_filters(
            request.args
        )

        # Buat CSV dari data database.
        csv_file = export_transactions_csv(
            filters
        )

        filename = (
            "sibasta_export_"
            + datetime.now().strftime("%Y%m%d_%H%M%S")
            + ".csv"
        )

        return send_file(
            csv_file,
            mimetype="text/csv",
            as_attachment=True,
            download_name=filename
        )

    except ApiError as error:
        db.session.rollback()
        return _error_response(error)

    except Exception:
        return _internal_error_response()


# =====================================================
# ERROR HANDLER 413
# =====================================================

@bp.app_errorhandler(RequestEntityTooLarge)
def handle_request_too_large(error):
    return _file_too_large_response()
