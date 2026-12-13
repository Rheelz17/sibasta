from flask import Blueprint, render_template

from ..services.periods import PERIODS

bp = Blueprint("pages", __name__)


@bp.route("/")
def index():
    return render_template("index.html", analysis_periods=PERIODS)
