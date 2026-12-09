from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from ..extensions import db
from ..services import analytics
from ..services.descriptive_service import compute_descriptive
from ..services.probability_service import (
    compute_binomial_probability,
    compute_conditional_probability,
    compute_target_probability,
)
from ..services.errors import ValidationError
from ..services.validators import validate_transaction_filters

bp = Blueprint("analytics", __name__, url_prefix="/api/v1")


def option(name, choices):
    value = request.args.get(name, choices[0])
    if value not in choices:
        raise ValidationError(f"Parameter {name} harus salah satu dari {', '.join(choices)}.")
    return value


def period_limit(name):
    value = option(name, ("all", "4", "8"))
    return None if value == "all" else int(value)


def dataset():
    filters = validate_transaction_filters(request.args)
    return analytics.filtered_details(filters["start_date"], filters["end_date"], period_limit("weeks"))


@bp.errorhandler(ValidationError)
def invalid_request(error):
    return jsonify(success=False, error=dict(code=error.error_code, message=error.message,
                                             details=error.details)), error.status_code


@bp.errorhandler(SQLAlchemyError)
def database_error(error):
    db.session.rollback()
    current_app.logger.exception("Gagal memuat analisis setoran")
    return jsonify(success=False, error=dict(code="DATABASE_ERROR",
                                             message="Data analisis gagal dimuat.", details=[])), 500


@bp.get("/dashboard")
def dashboard():
    return jsonify(success=True, data=analytics.dashboard(dataset()))


@bp.get("/composition")
def composition():
    return jsonify(success=True, data=analytics.composition(dataset(), option("metric", ("weight", "count"))))


@bp.get("/trends")
def trends():
    return jsonify(success=True, data=analytics.trends(dataset(), option("granularity", ("week", "month")),
                                                       period_limit("periods")))

@bp.get("/analytics/descriptive")
def descriptive():
    """Ringkasan statistik deskriptif dari data transaksi aktif."""
    data = compute_descriptive(
        unit=request.args.get("unit", "weekly"),
        start_date=request.args.get("start_date") or None,
        end_date=request.args.get("end_date") or None,
    )
    return jsonify(success=True, data=data)

@bp.get("/analytics/probability/target")
def probability_target():
    """Peluang empiris pencapaian target setoran mingguan."""
    data = compute_target_probability(
        target_kg=request.args.get("target_kg", 20),
        start_date=request.args.get("start_date") or None,
        end_date=request.args.get("end_date") or None,
    )
    return jsonify(success=True, data=data)


@bp.get("/analytics/probability/conditional")
def probability_conditional():
    """Peluang pencapaian target ketika nasabah aktif relatif tinggi."""
    data = compute_conditional_probability(
        target_kg=request.args.get("target_kg", 20),
        start_date=request.args.get("start_date") or None,
        end_date=request.args.get("end_date") or None,
    )
    return jsonify(success=True, data=data)


@bp.get("/analytics/probability/binomial")
def probability_binomial():
    """Distribusi binomial berdasarkan proporsi historis pencapaian target."""
    data = compute_binomial_probability(
        n=request.args.get("n", 8),
        k=request.args.get("k", 6),
        target_kg=request.args.get("target_kg", 20),
        start_date=request.args.get("start_date") or None,
        end_date=request.args.get("end_date") or None,
    )
    return jsonify(success=True, data=data)
