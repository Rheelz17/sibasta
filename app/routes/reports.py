from flask import Blueprint, jsonify, request
from ..services.errors import ValidationError
from ..services.probability_service import compute_report_summary

bp = Blueprint("reports", __name__, url_prefix="/api/v1/reports")


@bp.route("/summary", methods=["GET"])
def get_reports_summary():
    target_kg = request.args.get("target_kg", 20)
    start_date = request.args.get("start_date") or None
    end_date = request.args.get("end_date") or None

    try:
        data = compute_report_summary(
            target_kg=target_kg,
            start_date=start_date,
            end_date=end_date,
        )
    except ValidationError as exc:
        return jsonify({
            "success": False,
            "error": {
                "code": exc.error_code,
                "message": exc.message,
                "details": exc.details,
            },
        }), exc.status_code

    return jsonify({"success": True, "data": data}), 200