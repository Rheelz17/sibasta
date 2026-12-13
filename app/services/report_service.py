"""Menyusun ringkasan laporan dari database SIBASTA yang sedang aktif."""

from __future__ import annotations

from sqlalchemy import case, distinct, func, select

from ..extensions import begin_read, db
from ..models import Category
from .analytics import filtered_details
from .descriptive_service import compute_descriptive
from .periods import date_bounds
from .probability_service import probability_summary
from .targets import weekly_evaluation


def _as_float(value, default=0.0):
    return default if value is None else float(value)


def compute_report_summary(
    *,
    period: dict,
    binomial_n: str | int = 8,
    binomial_k: str | int = 6,
) -> dict:
    """Gunakan snapshot dan filter yang sama untuk seluruh bagian laporan."""
    dates = date_bounds(period)
    # Semua query laporan menggunakan snapshot database yang sama, termasuk
    # service statistik dan probabilitas yang dipanggil setelah query ringkasan.
    begin_read()

    data = filtered_details(**dates)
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

    effective_price = d.harga_per_kg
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

    target = weekly_evaluation(**dates)
    probabilities = probability_summary(target, binomial_n, binomial_k)
    descriptive = compute_descriptive(unit="weekly", **dates, validated_dates=True)
    binomial = probabilities["binomial_probability"]

    return {
        "dataset_summary": {
            "total_weight_kg": round(total_weight, 4),
            "transaction_count": int(summary["transaction_count"]),
            "active_customers": int(summary["active_customers"]),
            "detail_count": detail_count,
            "estimated_gross_value": estimated_gross_value,
            "priced_detail_count": priced_detail_count,
        },
        "categories": categories,
        "dominant_category": categories[0] if categories else None,
        "descriptive_weekly": descriptive,
        **probabilities,
        "weekly_recap": [row for row in target["weekly_recap"] if row["weight_kg"] is not None],
        "metadata": {
            "data_start_date": summary["data_start_date"],
            "data_end_date": summary["data_end_date"],
            "detail_count": detail_count,
        },
        "filters": {**period, "target_kg": target["target_kg"],
                    "binomial_n": binomial["n"], "binomial_k": binomial["k"]},
    }
