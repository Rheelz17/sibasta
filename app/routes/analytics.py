from flask import Blueprint, jsonify, request
from ..services.descriptive_service import compute_descriptive
from ..services.errors import ValidationError

bp = Blueprint("analytics", __name__, url_prefix="/api/v1/analytics")


@bp.route("/descriptive", methods=["GET"])
def get_descriptive_analytics():
    unit = request.args.get("unit", "weekly")
    start_date = request.args.get("start_date") or None
    end_date = request.args.get("end_date") or None

    try:
        data = compute_descriptive(
            unit=unit,
            start_date=start_date,
            end_date=end_date,
        )
    except ValidationError as exc:
        return jsonify({
            "success": False,
            "error": {
                "code": getattr(exc, "code", "VALIDATION_ERROR"),
                "message": str(exc),
                "details": getattr(exc, "details", []),
            },
        }), getattr(exc, "status_code", 400)

    return jsonify({
        "success": True,
        "data": data,
    }), 200