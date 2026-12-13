"""Rentang kalender analitik bersama untuk Dashboard, API, dan laporan."""

from datetime import date, timedelta

from sqlalchemy import func, select

from ..extensions import db
from ..models import Transaction
from .analytics import period_start
from .errors import ValidationError
from .validators import validate_transaction_filters

PERIODS = {
    "all": (None, "Semua periode"),
    "month": (1, "Bulan ini"),
    "3m": (3, "3 bulan terakhir"),
    "6m": (6, "6 bulan terakhir"),
    "12m": (12, "12 bulan terakhir"),
}


def today():
    return date.today()


def monday(day):
    return day - timedelta(days=day.weekday())


def analysis_period(args):
    """Potong filter kalender dengan batas tanggal eksplisit, bila diberikan."""
    filters = validate_transaction_filters(args)
    start, end = filters["start_date"], filters["end_date"]
    period = args.get("period", "all")
    weeks = args.get("weeks", "all")
    if period not in PERIODS:
        raise ValidationError("Periode harus all, month, 3m, 6m, atau 12m.")
    if weeks not in {"all", "4", "8"} or (period != "all" and weeks != "all"):
        raise ValidationError("Filter minggu lama menerima all, 4, atau 8 dan digunakan tanpa filter bulan.")

    months, label = PERIODS[period]
    if months:
        current = today()
        index = current.year * 12 + current.month - months
        year, month = divmod(index, 12)
        first = date(year, month + 1, 1).isoformat()
        start = max(start or first, first)
        end = min(end or current.isoformat(), current.isoformat())
    elif weeks != "all":
        week = period_start(Transaction.tanggal, "week")
        query = select(week.label("week")).distinct().order_by(week.desc()).limit(int(weeks))
        if start:
            query = query.where(Transaction.tanggal >= start)
        if end:
            query = query.where(Transaction.tanggal <= end)
        first = db.session.scalar(select(func.min(query.subquery().c.week)))
        if first:
            start = max(start or first, first)
        label = f"{weeks} minggu tercatat terakhir"
    return {"start_date": start, "end_date": end, "period": period, "period_label": label, "weeks": weeks}


def date_bounds(period):
    return {key: period[key] for key in ("start_date", "end_date")}
