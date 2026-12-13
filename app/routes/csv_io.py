from datetime import datetime

from flask import Blueprint, current_app, jsonify, request, send_file
from werkzeug.exceptions import RequestEntityTooLarge

from ..extensions import db
from ..services.jakarta_time import JAKARTA
from ..services.errors import ApiError, ValidationError
from ..services.csv_service import (
    create_transactions_template_excel,
    export_transactions_excel,
    import_transactions_excel,
    preview_transactions_excel,
    validate_export_filters,
)


bp = Blueprint(
    "csv_io",
    __name__,
    url_prefix="/api/v1",
)


EXCEL_MIME = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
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
            "details": error.details,
        },
    }), error.status_code


def _internal_error_response():
    db.session.rollback()

    current_app.logger.exception(
        "Terjadi kesalahan pada layanan impor/ekspor Excel."
    )

    return jsonify({
        "success": False,
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "Terjadi kesalahan internal pada server.",
            "details": [],
        },
    }), 500


def _file_too_large_response():
    db.session.rollback()

    return jsonify({
        "success": False,
        "error": {
            "code": "FILE_TOO_LARGE",
            "message": "Ukuran file melebihi batas 5 MB.",
            "details": [],
        },
    }), 413


# =====================================================
# POST /api/v1/import/excel
# =====================================================

@bp.post("/preview/excel")
@bp.route("/import/excel", methods=["POST"])
def import_excel():
    try:
        uploaded_file = request.files.get("file")
        mode = request.form.get("mode", "").strip().lower()

        confirm_replace = (
            request.form.get("confirm_replace", "")
            .strip()
            .lower()
            in ("true", "1", "yes", "on")
        )

        if uploaded_file is None or not uploaded_file.filename:
            raise ValidationError("File Excel wajib diunggah.")

        if not uploaded_file.filename.lower().endswith(".xlsx"):
            raise ValidationError(
                "File yang diunggah harus memiliki ekstensi .xlsx."
            )

        if request.path.endswith("/preview/excel"):
            return jsonify(success=True, data=preview_transactions_excel(uploaded_file))

        result = import_transactions_excel(
            uploaded_file,
            mode,
            confirm_replace,
        )

        return jsonify({
            "success": True,
            "message": "Impor Excel berhasil.",
            "data": result,
        }), 200

    except RequestEntityTooLarge:
        return _file_too_large_response()

    except ApiError as error:
        db.session.rollback()
        return _error_response(error)

    except Exception:
        return _internal_error_response()


# =====================================================
# GET /api/v1/template/excel
# =====================================================

@bp.route("/template/excel", methods=["GET"])
def download_excel_template():
    try:
        excel_file = create_transactions_template_excel()

        return send_file(
            excel_file,
            mimetype=EXCEL_MIME,
            as_attachment=True,
            download_name="template_setoran_sibasta.xlsx",
        )

    except ApiError as error:
        db.session.rollback()
        return _error_response(error)

    except Exception:
        return _internal_error_response()


# =====================================================
# GET /api/v1/export/excel
# =====================================================

@bp.route("/export/excel", methods=["GET"])
def export_excel():
    try:
        filters = validate_export_filters(request.args)
        excel_file = export_transactions_excel(filters)

        filename = (
            "sibasta_export_"
            + datetime.now(JAKARTA).strftime("%Y%m%d_%H%M%S")
            + ".xlsx"
        )

        return send_file(
            excel_file,
            mimetype=EXCEL_MIME,
            as_attachment=True,
            download_name=filename,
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
