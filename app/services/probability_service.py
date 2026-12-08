from __future__ import annotations

import math
import statistics
from datetime import datetime
from sqlalchemy import func, select

from ..extensions import db
from ..models import Transaction, TransactionDetail
from .descriptive_service import (
    _validate_date_range,
    compute_descriptive,
    fetch_observations,
)
from .errors import ValidationError

BULAN_ID = [
    "", "Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
    "Jul", "Agu", "Sep", "Okt", "Nov", "Des",
]


def _format_short_week(date_str: str) -> str:
    dt = datetime.strptime(date_str, "%Y-%m-%d").date()
    return f"{dt.day} {BULAN_ID[dt.month]}"


def _parse_target_kg(raw_target: str | float | int | None, default: float = 20.0) -> float:
    if raw_target is None or raw_target == "":
        return float(default)
    try:
        val = float(raw_target)
    except (TypeError, ValueError) as exc:
        raise ValidationError(
            "Parameter target_kg harus berupa angka.",
            details=[{"field": "target_kg", "message": "Target berat harus numerik."}],
        ) from exc
    if math.isnan(val) or math.isinf(val) or val < 0:
        raise ValidationError(
            "Parameter target_kg tidak boleh negatif.",
            details=[{"field": "target_kg", "message": "Target berat minimal 0 kg."}],
        )
    return val


def _parse_int_param(raw_val: str | int | None, field: str, default: int) -> int:
    if raw_val is None or raw_val == "":
        return default
    try:
        return int(raw_val)
    except (TypeError, ValueError) as exc:
        raise ValidationError(
            f"Parameter {field} harus berupa bilangan bulat.",
            details=[{"field": field, "message": f"{field} harus bilangan bulat."}],
        ) from exc


def compute_target_probability(
    target_kg: float = 20.0,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    target = _parse_target_kg(target_kg)
    weeks = fetch_observations(unit="weekly", start_date=start_date, end_date=end_date)
    weeks_observed = len(weeks)

    if weeks_observed == 0:
        return {
            "target_kg": target,
            "weeks_observed": 0,
            "weeks_met": 0,
            "weeks_not_met": 0,
            "empirical_probability": None,
            "complement_probability": None,
            "weekly_series": [],
        }

    weeks_met = sum(1 for w in weeks if w["weight_kg"] >= target)
    weeks_not_met = weeks_observed - weeks_met
    p_emp = round(weeks_met / weeks_observed, 4)
    p_comp = round(1.0 - p_emp, 4)

    weekly_series = [
        {
            "key": w["key"],
            "label": w["label"],
            "short_label": _format_short_week(w["key"]),
            "weight_kg": round(w["weight_kg"], 2),
            "target_kg": target,
            "met_target": w["weight_kg"] >= target,
            "active_customers": w["active_customers"],
        }
        for w in weeks
    ]

    return {
        "target_kg": target,
        "weeks_observed": weeks_observed,
        "weeks_met": weeks_met,
        "weeks_not_met": weeks_not_met,
        "empirical_probability": p_emp,
        "complement_probability": p_comp,
        "weekly_series": weekly_series,
    }


def compute_conditional_probability(
    target_kg: float = 20.0,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    target = _parse_target_kg(target_kg)
    weeks = fetch_observations(unit="weekly", start_date=start_date, end_date=end_date)

    if not weeks or sum(w["active_customers"] for w in weeks) == 0:
        return {
            "target_kg": target,
            "computable": False,
            "median_active_customers": None,
            "qualifying_weeks": 0,
            "qualifying_weeks_met": 0,
            "conditional_probability": None,
            "pearson_r": None,
            "reason": "Data kode nasabah tidak tersedia pada periode ini untuk menghitung probabilitas bersyarat.",
        }

    cust_counts = [w["active_customers"] for w in weeks]
    median_cust = float(statistics.median(cust_counts))
    qualifying = [w for w in weeks if w["active_customers"] >= median_cust]
    qualifying_count = len(qualifying)
    qualifying_met = sum(1 for w in qualifying if w["weight_kg"] >= target)
    cond_prob = round(qualifying_met / qualifying_count, 4) if qualifying_count > 0 else None

    pearson_r = None
    if len(weeks) >= 2:
        xs = [float(w["active_customers"]) for w in weeks]
        ys = [float(w["weight_kg"]) for w in weeks]
        mean_x = statistics.mean(xs)
        mean_y = statistics.mean(ys)
        num = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
        den_x = sum((x - mean_x) ** 2 for x in xs)
        den_y = sum((y - mean_y) ** 2 for y in ys)
        if den_x > 0 and den_y > 0:
            pearson_r = round(num / math.sqrt(den_x * den_y), 4)

    return {
        "target_kg": target,
        "computable": True,
        "median_active_customers": round(median_cust, 4),
        "qualifying_weeks": qualifying_count,
        "qualifying_weeks_met": qualifying_met,
        "conditional_probability": cond_prob,
        "pearson_r": pearson_r,
    }


def compute_binomial_probability(
    n: int = 8,
    k: int = 6,
    target_kg: float = 20.0,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    n_val = _parse_int_param(n, "n", 8)
    k_val = _parse_int_param(k, "k", 6)

    if n_val < 1 or n_val > 30:
        raise ValidationError(
            "Parameter n harus berada di antara 1 hingga 30.",
            details=[{"field": "n", "message": "Jumlah percobaan (n) harus 1–30."}],
        )
    if k_val < 0 or k_val > n_val:
        raise ValidationError(
            "Parameter k harus berada di antara 0 hingga n.",
            details=[{"field": "k", "message": "Jumlah sukses (k) harus 0 <= k <= n."}],
        )

    target_data = compute_target_probability(
        target_kg=target_kg,
        start_date=start_date,
        end_date=end_date,
    )
    p = target_data["empirical_probability"]
    p_eff = float(p) if p is not None else 0.0

    distribution = []
    exact_prob = 0.0
    at_least_prob = 0.0

    for x in range(n_val + 1):
        prob_x = math.comb(n_val, x) * (p_eff ** x) * ((1.0 - p_eff) ** (n_val - x))
        distribution.append({
            "x": x,
            "probability": round(prob_x, 6),
        })
        if x == k_val:
            exact_prob = prob_x
        if x >= k_val:
            at_least_prob += prob_x

    return {
        "n": n_val,
        "k": k_val,
        "target_kg": target_data["target_kg"],
        "p": p,
        "p_effective": round(p_eff, 4),
        "probability_exact_k": round(exact_prob, 6),
        "probability_at_least_k": round(at_least_prob, 6),
        "distribution": distribution,
    }


def compute_report_summary(
    target_kg: float = 20.0,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    _validate_date_range(start_date, end_date)
    target = _parse_target_kg(target_kg)

    cust_stmt = select(
        func.count(func.distinct(Transaction.kode_nasabah))
    ).where(Transaction.kode_nasabah.is_not(None), Transaction.kode_nasabah != "")

    weight_stmt = (
        select(func.coalesce(func.sum(TransactionDetail.berat_kg), 0.0))
        .join(Transaction, TransactionDetail.transaksi_id == Transaction.id)
    )
    tx_total_stmt = select(func.count(Transaction.id))

    if start_date:
        cust_stmt = cust_stmt.where(Transaction.tanggal >= start_date)
        weight_stmt = weight_stmt.where(Transaction.tanggal >= start_date)
        tx_total_stmt = tx_total_stmt.where(Transaction.tanggal >= start_date)
    if end_date:
        cust_stmt = cust_stmt.where(Transaction.tanggal <= end_date)
        weight_stmt = weight_stmt.where(Transaction.tanggal <= end_date)
        tx_total_stmt = tx_total_stmt.where(Transaction.tanggal <= end_date)

    jumlah_transaksi = int(db.session.execute(tx_total_stmt).scalar() or 0)
    nasabah_aktif = int(db.session.execute(cust_stmt).scalar() or 0)
    total_berat_kg = round(float(db.session.execute(weight_stmt).scalar() or 0.0), 4)

    return {
        "filters": {
            "start_date": start_date,
            "end_date": end_date,
            "target_kg": target,
        },
        "dataset_summary": {
            "total_berat_kg": total_berat_kg,
            "jumlah_transaksi": jumlah_transaksi,
            "nasabah_aktif": nasabah_aktif,
        },
        "target_achievement": compute_target_probability(
            target_kg=target,
            start_date=start_date,
            end_date=end_date,
        ),
        "descriptive_weekly": compute_descriptive(
            unit="weekly",
            start_date=start_date,
            end_date=end_date,
        ),
    }