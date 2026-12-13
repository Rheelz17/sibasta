"""Rentang kalender analitik bersama untuk Dashboard, API, dan laporan."""

from datetime import date, timedelta

from sqlalchemy import func, select

from ..extensions import db
from ..models import Transaction
from .analytics import period_start
from .errors import ValidationError
from .jakarta_time import today
from .validators import validate_transaction_filters

PERIODS = {
    "week": ("week", 1, 0, "Minggu ini"),
    "last-week": ("week", 1, 1, "Minggu lalu"),
    "4w": ("week", 4, 0, "4 minggu terakhir"),
    "8w": ("week", 8, 0, "8 minggu terakhir"),
    "12w": ("week", 12, 0, "12 minggu terakhir"),
    "26w": ("week", 26, 0, "26 minggu terakhir"),
    "52w": ("week", 52, 0, "52 minggu terakhir"),
    "month": ("month", 1, 0, "Bulan ini"),
    "last-month": ("month", 1, 1, "Bulan lalu"),
    "3m": ("month", 3, 0, "3 bulan terakhir"),
    "6m": ("month", 6, 0, "6 bulan terakhir"),
    "12m": ("month", 12, 0, "12 bulan terakhir"),
    "24m": ("month", 24, 0, "24 bulan terakhir"),
    "36m": ("month", 36, 0, "36 bulan terakhir"),
    "all": ("all", 0, 0, "Semua periode"),
}


def monday(day):
    return day - timedelta(days=day.weekday())


def month_start(day, offset=0):
    year, month = divmod(day.year * 12 + day.month - 1 + offset, 12)
    return date(year, month + 1, 1)


def calendar_bounds(period, current):
    granularity, count, offset, _ = PERIODS[period]
    if granularity == "week":
        anchor = monday(current)
        first = anchor - timedelta(weeks=count - 1 + offset)
        last = anchor - timedelta(days=1) if offset else current
    elif granularity == "month":
        first = month_start(current, -(count - 1 + offset))
        last = month_start(current) - timedelta(days=1) if offset else current
    else:
        return None, current.isoformat()
    return first.isoformat(), last.isoformat()


def analysis_period(args):
    """Potong filter kalender dengan batas tanggal eksplisit, bila diberikan."""
    filters = validate_transaction_filters(args)
    start, end = filters["start_date"], filters["end_date"]
    period = args.get("period", "all")
    weeks = args.get("weeks", "all")
    if period not in PERIODS:
        raise ValidationError("Pilihan periode analisis tidak valid.")
    if weeks not in {"all", "4", "8"} or (period != "all" and weeks != "all"):
        raise ValidationError("Filter minggu lama menerima all, 4, atau 8 dan digunakan tanpa periode kalender.")

    first, last = calendar_bounds(period, today())
    start = max(start, first) if start and first else start or first
    end = min(end, last) if end else last
    label = PERIODS[period][-1]
    if weeks != "all":
        week = period_start(Transaction.tanggal, "week")
        query = (select(week.label("week")).where(Transaction.tanggal <= end)
                 .distinct().order_by(week.desc()).limit(int(weeks)))
        if start:
            query = query.where(Transaction.tanggal >= start)
        first = db.session.scalar(select(func.min(query.subquery().c.week)))
        if first:
            start = max(start, first) if start else first
        label = f"{weeks} minggu tercatat terakhir"
    return {"start_date": start, "end_date": end, "period": period, "period_label": label, "weeks": weeks}


def date_bounds(period):
    return {key: period[key] for key in ("start_date", "end_date")}
