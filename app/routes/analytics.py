from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from ..extensions import db
from ..services import analytics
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
    return jsonify(success=True, data=analytics.composition(dataset(), option("metric", ("weight", "count", "units"))))


@bp.get("/trends")
def trends():
    return jsonify(success=True, data=analytics.trends(dataset(), option("granularity", ("week", "month")),
                                                       period_limit("periods")))
