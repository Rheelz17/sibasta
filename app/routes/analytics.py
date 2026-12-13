from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from ..extensions import begin_read, db
from ..services import analytics
from ..services.descriptive_service import compute_descriptive
from ..services.probability_service import (
    binomial_probability, conditional_probability, probability_summary,
)
from ..services.errors import ValidationError
from ..services.periods import analysis_period, date_bounds
from ..services.targets import (
    active_targets, actual_achievement, settings, target_value, update_targets, weekly_evaluation,
)

bp = Blueprint("analytics", __name__, url_prefix="/api/v1")


def option(name, choices):
    value = request.args.get(name, choices[0])
    if value not in choices:
        raise ValidationError(f"Parameter {name} harus salah satu dari {', '.join(choices)}.")
    return value


def period_limit(name):
    value = option(name, ("all", "4", "8"))
    return None if value == "all" else int(value)


def dataset(period):
    return analytics.filtered_details(**date_bounds(period))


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
    period = analysis_period(request.args)
    data = analytics.dashboard(dataset(period), include_monthly=option("include_monthly", ("1", "0")) == "1")
    if option("include_targets", ("1", "0")) == "1":
        data["target_achievement"] = weekly_evaluation(**date_bounds(period))
    data["filters"] = period
    return jsonify(success=True, data=data)


@bp.get("/composition")
def composition():
    return jsonify(success=True, data=analytics.composition(dataset(analysis_period(request.args)), option("metric", ("weight", "count"))))


@bp.get("/trends")
def trends():
    breakdown = option("breakdown", ("0", "1")) == "1"
    if breakdown:
        begin_read()
    points = analytics.trends(
        dataset(analysis_period(request.args)), option("granularity", ("week", "month")),
        period_limit("periods"), breakdown=breakdown,
    )
    return jsonify(success=True, data=points)


def evaluation(period=None):
    raw = request.args.get("target_kg")
    simulation = None if raw is None else target_value(raw)
    return weekly_evaluation(**date_bounds(period or analysis_period(request.args)), simulation_target=simulation)


@bp.get("/weekly-targets")
def get_weekly_targets():
    return jsonify(success=True, data=settings(active_targets()))


@bp.get("/weekly-targets/achievement")
def get_actual_achievement():
    return jsonify(success=True, data=actual_achievement(request.args.get("week_start")))


@bp.put("/weekly-targets")
def save_weekly_targets():
    try:
        return jsonify(success=True, data=update_targets(request.get_json(silent=True)))
    except ValidationError:
        db.session.rollback()
        raise


@bp.get("/analytics/descriptive")
def descriptive():
    data = compute_descriptive(
        unit=request.args.get("unit", "weekly"),
        **date_bounds(analysis_period(request.args)),
        validated_dates=True,
    )
    return jsonify(success=True, data=data)


@bp.get("/analytics/probability/target")
def probability_target():
    return jsonify(success=True, data=evaluation())


@bp.get("/analytics/probability/conditional")
def probability_conditional():
    return jsonify(success=True, data=conditional_probability(evaluation()))


@bp.get("/analytics/probability/binomial")
def probability_binomial():
    return jsonify(success=True, data=binomial_probability(
        evaluation(), request.args.get("n", 8), request.args.get("k", 6),
    ))


@bp.get("/analytics/probability")
def probability():
    period = analysis_period(request.args)
    target = evaluation(period)
    result = probability_summary(target, request.args.get("n", 8), request.args.get("k", 6))
    result["composition"] = analytics.composition(dataset(period), "weight")
    return jsonify(success=True, data=result)
