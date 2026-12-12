from flask import Blueprint, g, render_template
from sqlalchemy import select

from ..extensions import db
from ..models import UserAccount
from ..services.periods import PERIODS

bp = Blueprint("pages", __name__)


@bp.route("/")
def index():
    return render_main()


def render_main(initial_page="dashboard", *, account_error=None, account_edit=None,
                account_delete=None, account_username=None):
    users = []
    if g.account.role == "admin":
        users = db.session.scalars(
            select(UserAccount).where(UserAccount.role == "pengurus").order_by(UserAccount.username)
        ).all()
    return render_template(
        "index.html", analysis_periods=PERIODS, initial_page=initial_page,
        account_error=account_error, account_edit=account_edit, account_delete=account_delete,
        account_username=account_username, users=users,
    )
