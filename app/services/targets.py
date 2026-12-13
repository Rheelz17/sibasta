"""Target operasional dan evaluasi berat per minggu kalender."""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from sqlalchemy import distinct, func, select

from ..extensions import begin_read, begin_write, db
from ..models import Category
from .analytics import filtered_details, period_start
from .errors import ValidationError
from . import periods

MAX_TARGET = 1_000_000_000
WEEK = timedelta(days=7)
REFERENCE_NOTE = "Evaluasi semua periode memakai target kategori aktif saat ini."
OBSERVATION_NOTE = (
    "Minggu pengamatan dihitung dari minggu setoran pertama sampai minggu setoran "
    "terakhir dalam riwayat, termasuk jeda tanpa setoran. Minggu berjalan dan minggu "
    "yang terpotong filter dikeluarkan dari peluang historis. Masa operasi di luar "
    "riwayat setoran belum diketahui."
)


def active_targets():
    return db.session.scalars(select(Category).where(Category.aktif == 1).order_by(Category.nama)).all()


def target_value(raw):
    if isinstance(raw, bool) or not isinstance(raw, (str, int, float)):
        raise ValidationError("Target harus berupa angka dalam kg.")
    try:
        value = Decimal(str(raw))
        if not value.is_finite() or not 0 <= value <= MAX_TARGET:
            raise ValidationError("Target harus antara 0 dan 1.000.000.000 kg.")
        if value != value.quantize(Decimal("0.001")):
            raise ValidationError("Target dapat memiliki maksimal tiga angka desimal.")
    except InvalidOperation as error:
        raise ValidationError("Target harus berupa angka dalam kg.") from error
    return float(value)


def settings(categories):
    rows = [{"category_id": c.id, "name": c.nama, "target_kg": c.target_mingguan_kg} for c in categories]
    values = [row["target_kg"] for row in rows if row["target_kg"] is not None]
    return {
        "categories": rows,
        "total_target_kg": round(sum(values), 3) if values else None,
        "configured_count": len(values),
        "category_count": len(rows),
        "reference_note": REFERENCE_NOTE,
    }


def update_targets(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("targets"), list) or not payload["targets"]:
        raise ValidationError("Kirim daftar target kategori yang akan disimpan.")
    # Kunci penulis sebelum membaca status aktif agar validasi dan penyimpanan atomik.
    begin_write()
    categories = active_targets()
    by_id = {c.id: c for c in categories}
    seen = set()
    for row in payload["targets"]:
        if not isinstance(row, dict) or type(row.get("category_id")) is not int or "target_kg" not in row:
            raise ValidationError("Setiap target memerlukan ID kategori dan nilai, atau null untuk mengosongkan.")
        category_id = row["category_id"]
        if category_id not in by_id or category_id in seen:
            raise ValidationError("Kategori target harus aktif, terdaftar, dan hanya dicantumkan sekali.")
        seen.add(category_id)
        raw = row["target_kg"]
        by_id[category_id].target_mingguan_kg = None if raw is None else target_value(raw)
    result = settings(categories)
    db.session.commit()
    return result


def achievement(weight, target, period_status):
    comparable = target is not None and weight is not None and period_status != "partial"
    met = weight >= target if comparable else None
    if weight is None:
        status = "unavailable"
    elif target is None:
        status = "unset"
    elif met:
        status = "met"
    elif period_status in {"ongoing", "partial"}:
        status = period_status
    elif not weight:
        status = "no_deposits"
    else:
        status = "not_met"
    return {
        "weight_kg": weight, "target_kg": target, "met_target": met, "status": status,
        "percent": round(100 * weight / target, 4) if comparable and target else None,
        "difference_kg": round(weight - target, 6) if met is not None else None,
    }


def frequency(values, evaluable=True):
    observed = len(values) if evaluable else 0
    met = sum(value is True for value in values) if evaluable else 0
    p = met / observed if observed else None
    return {"weeks_observed": observed, "weeks_met": met, "weeks_not_met": observed - met,
            "empirical_probability": p, "complement_probability": 1 - p if p is not None else None}


def weekly_evaluation(start_date=None, end_date=None, simulation_target=None, *, actual_week=None, current=None):
    """Hitung pencapaian dan peluang dari bobot mingguan yang sama."""
    begin_read()
    config = settings(active_targets())
    target = config["total_target_kg"] if simulation_target is None else simulation_target
    current = current or periods.today()
    current_week = periods.monday(current)
    previous_week = current_week - WEEK
    start = date.fromisoformat(start_date) if start_date else date.min
    end = min(date.fromisoformat(end_date), current) if end_date else current

    all_details = filtered_details(end_date=current.isoformat())
    first, last = db.session.execute(select(func.min(all_details.c.tanggal), func.max(all_details.c.tanggal))).one()
    first_week = periods.monday(date.fromisoformat(first)) if first else None
    last_week = periods.monday(date.fromisoformat(last)) if last else None

    # Dua minggu terbaru juga tersedia di Dashboard bila masuk cakupan filter.
    keys = {day for day in (previous_week, current_week)
            if start <= end and day <= end and day + timedelta(days=6) >= start}
    history = set()
    if first_week and start <= end:
        day = max(first_week, periods.monday(start))
        stop = min(last_week, periods.monday(end))
        while day <= stop:
            history.add(day)
            day += WEEK
    keys.update(history)
    if actual_week is not None:
        keys.add(actual_week)

    weights = defaultdict(dict)
    counts = {}
    if keys and first_week:
        d = filtered_details(start_date, end.isoformat()).c
        week = period_start(d.tanggal, "week")
        for key, category_id, weight in db.session.execute(
            select(week, d.kategori_id, func.sum(d.berat_kg)).group_by(week, d.kategori_id)
        ):
            weights[key][category_id] = round(weight, 6)
        counts = {key: (txs, customers) for key, txs, customers in db.session.execute(
            select(week, func.count(distinct(d.tx)), func.count(distinct(d.kode_nasabah))).group_by(week)
        )}

    evaluated = []
    rows = []
    all_configured = config["configured_count"] == config["category_count"] > 0
    for day in sorted(keys):
        key = day.isoformat()
        sunday = day + timedelta(days=6)
        weight_by_id = weights[key]
        known = day in history or (day == current_week and first_week is not None)
        period_status = (
            "partial" if day < start or end < min(sunday, current) else
            "ongoing" if day == current_week else "complete" if known else "unavailable"
        )
        category_rows = [
            {**c, **achievement(weight_by_id.get(c["category_id"], 0.0) if known else None,
                               c["target_kg"], period_status)}
            for c in config["categories"]
        ]
        total = achievement(round(sum(weight_by_id.values()), 6) if known else None, target, period_status)
        tx_count, customer_count = counts.get(key, (0, 0))
        row = {
            **total, "key": key, "week_start": key, "week_end": sunday.isoformat(),
            "label": f"{key} – {sunday.isoformat()}", "short_label": day.strftime("%d/%m"),
            "period_status": period_status, "categories": category_rows,
            "all_categories_met": all(c["met_target"] for c in category_rows) if all_configured and known and period_status != "partial" else None,
            "total_weight_kg": total["weight_kg"], "active_customers": customer_count,
            "transaction_count": tx_count,
        }
        rows.append(row)
        if period_status == "complete":
            evaluated.append(row)

    return {
        "settings": config, "target_kg": target, "is_simulation": simulation_target is not None,
        **frequency([row["met_target"] for row in evaluated], target is not None),
        "categories": [
            {**c, **frequency([row["categories"][index]["met_target"] for row in evaluated],
                              c["target_kg"] is not None)}
            for index, c in enumerate(config["categories"])
        ],
        "joint": frequency([row["all_categories_met"] for row in evaluated], all_configured),
        "weekly_series": [{key: row[key] for key in ("key", "week_end", "label", "short_label", "weight_kg",
                          "target_kg", "met_target", "active_customers")} for row in evaluated],
        "weekly_recap": rows,
        "observation_start": evaluated[0]["week_start"] if evaluated else None,
        "observation_end": evaluated[-1]["week_end"] if evaluated else None,
        "observation_note": OBSERVATION_NOTE,
        "current_week": current_week.isoformat(), "previous_week": previous_week.isoformat(),
        "earliest_week": min(first_week or previous_week, previous_week).isoformat(),
    }



def actual_achievement(raw_week):
    """Evaluasi satu minggu utuh tanpa menerapkan filter historis."""
    current = periods.today()
    this_week = periods.monday(current)
    try:
        day = this_week if raw_week is None else date.fromisoformat(raw_week)
        if raw_week is not None and day.isoformat() != raw_week:
            raise ValueError
    except ValueError as error:
        raise ValidationError("Tanggal mulai minggu harus berformat YYYY-MM-DD.") from error
    if day.year < 1999 or day.weekday() != 0 or day > this_week:
        raise ValidationError("Pilih tanggal Senin pada minggu ini atau sebelumnya.")

    result = weekly_evaluation(
        start_date=day.isoformat(), end_date=(day + timedelta(days=6)).isoformat(),
        actual_week=day, current=current,
    )
    return {
        "week": result["weekly_recap"][0], "settings": result["settings"],
        "current_week": result["current_week"], "earliest_week": result["earliest_week"],
    }
