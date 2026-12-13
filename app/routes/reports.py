from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from ..extensions import db
from ..services.errors import ValidationError
from ..services.periods import analysis_period
from ..services.report_service import compute_report_summary

bp = Blueprint("reports", __name__, url_prefix="/api/v1/reports")


@bp.errorhandler(ValidationError)
def invalid_report_request(error):
    return jsonify({
        "success": False,
        "error": {
            "code": error.error_code,
            "message": error.message,
            "details": error.details,
        },
    }), error.status_code


@bp.errorhandler(SQLAlchemyError)
def report_database_error(error):
    db.session.rollback()
    current_app.logger.exception("Gagal menyusun laporan SIBASTA")
    return jsonify({
        "success": False,
        "error": {
            "code": "DATABASE_ERROR",
            "message": "Laporan gagal disusun dari database.",
            "details": [],
        },
    }), 500


@bp.get("/summary")
def get_report_summary():
    if "target_kg" in request.args:
        raise ValidationError("Laporan memakai target kategori yang tersimpan. Gunakan halaman peluang untuk simulasi.")
    data = compute_report_summary(
        period=analysis_period(request.args),
        binomial_n=request.args.get("n", 8),
        binomial_k=request.args.get("k", 6),
    )
    return jsonify({"success": True, "data": data}), 200
