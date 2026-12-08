from flask import Blueprint, jsonify, request
from ..services.descriptive_service import compute_descriptive
from ..services.errors import ValidationError
from ..services.probability_service import (
    compute_binomial_probability,
    compute_conditional_probability,
    compute_target_probability,
)

bp = Blueprint("analytics", __name__, url_prefix="/api/v1/analytics")


def _error_response(exc: ValidationError):
    return jsonify({
        "success": False,
        "error": {
            "code": exc.error_code,
            "message": exc.message,
            "details": exc.details,
        },
    }), exc.status_code


@bp.route("/descriptive", methods=["GET"])
def get_descriptive_analytics():
    unit = request.args.get("unit", "weekly")
    start_date = request.args.get("start_date") or None
    end_date = request.args.get("end_date") or None

    try:
        data = compute_descriptive(unit=unit, start_date=start_date, end_date=end_date)
    except ValidationError as exc:
        return _error_response(exc)

    return jsonify({"success": True, "data": data}), 200


@bp.route("/probability/target", methods=["GET"])
def get_probability_target():
    target_kg = request.args.get("target_kg", 20)
    start_date = request.args.get("start_date") or None
    end_date = request.args.get("end_date") or None

    try:
        data = compute_target_probability(
            target_kg=target_kg,
            start_date=start_date,
            end_date=end_date,
        )
    except ValidationError as exc:
        return _error_response(exc)

    return jsonify({"success": True, "data": data}), 200


@bp.route("/probability/conditional", methods=["GET"])
def get_probability_conditional():
    target_kg = request.args.get("target_kg", 20)
    start_date = request.args.get("start_date") or None
    end_date = request.args.get("end_date") or None

    try:
        data = compute_conditional_probability(
            target_kg=target_kg,
            start_date=start_date,
            end_date=end_date,
        )
    except ValidationError as exc:
        return _error_response(exc)

    return jsonify({"success": True, "data": data}), 200


@bp.route("/probability/binomial", methods=["GET"])
def get_probability_binomial():
    n = request.args.get("n", 8)
    k = request.args.get("k", 6)
    target_kg = request.args.get("target_kg", 20)
    start_date = request.args.get("start_date") or None
    end_date = request.args.get("end_date") or None

    try:
        data = compute_binomial_probability(
            n=n,
            k=k,
            target_kg=target_kg,
            start_date=start_date,
            end_date=end_date,
        )
    except ValidationError as exc:
        return _error_response(exc)

    return jsonify({"success": True, "data": data}), 200