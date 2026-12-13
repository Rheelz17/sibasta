"""Probabilitas dari observasi lengkap evaluasi target mingguan."""

import math
import statistics

from .errors import ValidationError


def conditional_probability(target_data):
    weeks = target_data["weekly_series"]
    target = target_data["target_kg"]
    customer_counts = [row["active_customers"] for row in weeks]
    if target is None or not any(customer_counts):
        return {
            "target_kg": target, "computable": False, "median_active_customers": None,
            "qualifying_weeks": 0, "qualifying_weeks_met": 0,
            "conditional_probability": None, "pearson_r": None,
            "reason": ("Atur target mingguan terlebih dahulu." if target is None else
                       "Data nasabah pada minggu pengamatan belum cukup untuk analisis bersyarat."),
        }

    median = statistics.median(customer_counts)
    qualifying = [row for row in weeks if row["active_customers"] >= median]
    met = sum(row["met_target"] for row in qualifying)
    weights = [row["weight_kg"] for row in weeks]
    correlation = None
    if len(set(customer_counts)) > 1 and len(set(weights)) > 1:
        correlation = round(statistics.correlation(customer_counts, weights), 4)
    return {
        "target_kg": target, "computable": True, "median_active_customers": median,
        "qualifying_weeks": len(qualifying), "qualifying_weeks_met": met,
        "conditional_probability": met / len(qualifying), "pearson_r": correlation,
    }


def _integer(raw, field):
    try:
        return int(raw)
    except (ValueError, TypeError) as error:
        raise ValidationError(f"Parameter {field} harus berupa bilangan bulat.") from error


def binomial_probability(target_data, n=8, k=6):
    n, k = _integer(n, "n"), _integer(k, "k")
    if not 1 <= n <= 30 or not 0 <= k <= n:
        raise ValidationError("Gunakan 1–30 percobaan (n) dan jumlah sukses (k) dari 0 hingga n.")

    p = target_data["empirical_probability"]
    probabilities = [] if p is None else [
        math.comb(n, x) * p ** x * (1 - p) ** (n - x) for x in range(n + 1)
    ]
    return {
        "n": n, "k": k, "target_kg": target_data["target_kg"], "p": p, "p_effective": p,
        "probability_exact_k": round(probabilities[k], 6) if probabilities else None,
        "probability_at_least_k": round(math.fsum(probabilities[k:]), 6) if probabilities else None,
        "distribution": [{"x": x, "probability": round(value, 6)} for x, value in enumerate(probabilities)],
    }


def probability_summary(target_data, n=8, k=6):
    return {
        "target_achievement": target_data,
        "conditional_probability": conditional_probability(target_data),
        "binomial_probability": binomial_probability(target_data, n, k),
    }
