"""Menyusun ringkasan laporan dari database SIBASTA yang sedang aktif."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import case, distinct, func, select

from ..extensions import db
from ..models import Category
from .analytics import filtered_details
from .descriptive_service import (
    _validate_date_range,
    compute_descriptive,
    fetch_observations,
    get_week_monday,
)
from .errors import ValidationError
from .probability_service import (
    compute_binomial_probability,
    compute_conditional_probability,
    compute_target_probability,
)

BULAN_ID = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]


def _as_float(value, default=0.0):
    return default if value is None else float(value)


def _format_week_range(monday_string: str) -> str:
    """Format satu observasi minggu kalender Senin–Minggu."""
    monday = date.fromisoformat(monday_string)
    sunday = monday + timedelta(days=6)
    start_month = BULAN_ID[monday.month - 1]
    end_month = BULAN_ID[sunday.month - 1]

    if monday.year == sunday.year and monday.month == sunday.month:
        return f"{monday.day}–{sunday.day} {start_month} {monday.year}"
    if monday.year == sunday.year:
        return (
            f"{monday.day} {start_month}–{sunday.day} "
            f"{end_month} {monday.year}"
        )
    return (
        f"{monday.day} {start_month} {monday.year}–"
        f"{sunday.day} {end_month} {sunday.year}"
    )


def _empty_report_summary(
    target_data: dict,
    conditional_data: dict,
    binomial_data: dict,
    descriptive_data: dict,
) -> dict:
    return {
        "dataset_summary": {
            "total_weight_kg": 0.0,
            "transaction_count": 0,
            "active_customers": 0,
            "detail_count": 0,
            "estimated_gross_value": None,
            "priced_detail_count": 0,
        },
        "categories": [],
        "dominant_category": None,
        "descriptive_weekly": descriptive_data,
        "target_achievement": target_data,
        "conditional_probability": conditional_data,
        "binomial_probability": binomial_data,
        "weekly_recap": [],
        "category_columns": [],
        "metadata": {
            "data_start_date": None,
            "data_end_date": None,
            "detail_count": 0,
        },
    }


def compute_report_summary(
    *,
    weeks: str = "all",
    target_kg: str | float | int = 20,
    start_date: str | None = None,
    end_date: str | None = None,
    binomial_n: str | int = 8,
    binomial_k: str | int = 6,
) -> dict:
    """Menghitung seluruh bagian laporan dalam cakupan data yang sama.

    ``weeks`` mengikuti filter global dashboard: ``all``, ``4``, atau ``8``.
    Observasi statistik dan probabilitas menggunakan minggu kalender Senin–Minggu.
    """
    _validate_date_range(start_date, end_date)
    if weeks not in {"all", "4", "8"}:
        raise ValidationError(
            "Parameter weeks harus bernilai all, 4, atau 8.",
            details=[{"field": "weeks", "message": "Pilih all, 4, atau 8."}],
        )

    weeks_limit = None if weeks == "all" else int(weeks)
    # Semua query laporan menggunakan snapshot database yang sama, termasuk
    # service statistik dan probabilitas yang dipanggil setelah query ringkasan.
    connection = db.session.connection()
    if not connection.connection.driver_connection.in_transaction:
        connection.exec_driver_sql("BEGIN")

    data = filtered_details(start_date, end_date, weeks_limit)
    d = data.c
    summary = db.session.execute(
        select(
            func.count().label("detail_count"),
            func.coalesce(func.sum(d.berat_kg), 0).label("total_weight_kg"),
            func.count(distinct(d.tx)).label("transaction_count"),
            func.count(distinct(d.kode_nasabah)).label("active_customers"),
            func.min(d.tanggal).label("data_start_date"),
            func.max(d.tanggal).label("data_end_date"),
        ).select_from(data)
    ).mappings().one()

    detail_count = int(summary["detail_count"] or 0)
    effective_start = summary["data_start_date"] or start_date
    effective_end = summary["data_end_date"] or end_date

    # Harga per rincian menjadi prioritas; harga default kategori digunakan
    # sebagai cadangan untuk data lama yang belum memiliki harga pada detail.
    effective_price = func.coalesce(d.harga_per_kg, Category.harga_default_per_kg)
    priced_case = case((effective_price.is_not(None), 1), else_=0)
    category_rows = db.session.execute(
        select(
            Category.id.label("category_id"),
            Category.nama.label("name"),
            func.sum(d.berat_kg).label("total_weight_kg"),
            func.count().label("detail_count"),
            func.sum(priced_case).label("priced_detail_count"),
            func.sum(d.berat_kg * effective_price).label("estimated_gross_value"),
        )
        .select_from(data)
        .join(Category, Category.id == d.kategori_id)
        .group_by(Category.id, Category.nama)
        .order_by(func.sum(d.berat_kg).desc(), Category.nama.asc())
    ).mappings().all()

    total_weight = _as_float(summary["total_weight_kg"])
    categories = []
    for row in category_rows:
        category_weight = _as_float(row["total_weight_kg"])
        priced_detail_count = int(row["priced_detail_count"] or 0)
        categories.append({
            "category_id": int(row["category_id"]),
            "name": row["name"],
            "total_weight_kg": round(category_weight, 4),
            "detail_count": int(row["detail_count"] or 0),
            "share_percent": round(
                category_weight * 100 / total_weight, 2
            ) if total_weight else 0.0,
            "priced_detail_count": priced_detail_count,
            "estimated_gross_value": (
                round(_as_float(row["estimated_gross_value"]), 2)
                if priced_detail_count else None
            ),
        })

    priced_detail_count = sum(item["priced_detail_count"] for item in categories)
    estimated_gross_value = (
        round(sum(item["estimated_gross_value"] or 0 for item in categories), 2)
        if priced_detail_count else None
    )

    target_data = compute_target_probability(
        target_kg=target_kg,
        start_date=effective_start,
        end_date=effective_end,
    )
    conditional_data = compute_conditional_probability(
        target_kg=target_data["target_kg"],
        start_date=effective_start,
        end_date=effective_end,
    )
    binomial_data = compute_binomial_probability(
        n=binomial_n,
        k=binomial_k,
        target_kg=target_data["target_kg"],
        start_date=effective_start,
        end_date=effective_end,
    )
    descriptive_data = compute_descriptive(
        unit="weekly",
        start_date=effective_start,
        end_date=effective_end,
    )

    if detail_count == 0:
        result = _empty_report_summary(
            target_data,
            conditional_data,
            binomial_data,
            descriptive_data,
        )
    else:
        weekly_observations = fetch_observations(
            unit="weekly",
            start_date=effective_start,
            end_date=effective_end,
        )
        category_names = [item["name"] for item in categories]
        week_category = {}
        detail_rows = db.session.execute(
            select(d.tanggal, Category.nama, d.berat_kg)
            .select_from(data)
            .join(Category, Category.id == d.kategori_id)
        ).all()
        for tanggal, nama, berat in detail_rows:
            week = get_week_monday(str(tanggal)[:10])
            bucket = week_category.setdefault(week, {})
            bucket[nama] = bucket.get(nama, 0.0) + float(berat)
        weekly_recap = []
        target = float(target_data["target_kg"])
        for item in weekly_observations:
            weight = float(item["weight_kg"])
            weights = week_category.get(item["key"], {})
            weekly_recap.append({
                "week_start": item["key"],
                "label": _format_week_range(item["key"]),
                "total_weight_kg": round(weight, 4),
                "transaction_count": int(item["transaction_count"]),
                "active_customers": int(item["active_customers"]),
                "target_kg": target,
                "category_weights": {
                    name: round(weights.get(name, 0.0), 4) for name in category_names
                },
                "met_target": weight >= target,
            })

        result = {
            "dataset_summary": {
                "total_weight_kg": round(total_weight, 4),
                "transaction_count": int(summary["transaction_count"] or 0),
                "active_customers": int(summary["active_customers"] or 0),
                "detail_count": detail_count,
                "estimated_gross_value": estimated_gross_value,
                "priced_detail_count": priced_detail_count,
            },
            "categories": categories,
            "dominant_category": categories[0] if categories else None,
            "descriptive_weekly": descriptive_data,
            "target_achievement": target_data,
            "conditional_probability": conditional_data,
            "binomial_probability": binomial_data,
            "weekly_recap": weekly_recap,
            "category_columns": category_names,
            "metadata": {
                "data_start_date": summary["data_start_date"],
                "data_end_date": summary["data_end_date"],
                "detail_count": detail_count,
            },
        }

    result["filters"] = {
        "weeks": weeks,
        "period_label": "Semua periode" if weeks == "all" else f"{weeks} minggu terakhir",
        "start_date": start_date,
        "end_date": end_date,
        "target_kg": float(target_data["target_kg"]),
        "binomial_n": int(binomial_data["n"]),
        "binomial_k": int(binomial_data["k"]),
    }
    return result
