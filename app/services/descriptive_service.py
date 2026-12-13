from __future__ import annotations

import math
import statistics
from collections import Counter
from datetime import datetime

from sqlalchemy import select
from ..extensions import db
from ..models import Category
from .analytics import filtered_details
from .errors import ValidationError
from .periods import monday

VALID_UNITS = {"weekly", "transaction", "item"}


def get_week_monday(date_str: str) -> str:
    """Mengembalikan tanggal Senin (YYYY-MM-DD) dari minggu kalender Senin–Minggu."""
    dt = datetime.strptime(date_str, "%Y-%m-%d").date()
    return monday(dt).isoformat()


def _validate_date_range(start_date: str | None, end_date: str | None) -> None:
    for label, val in (("start_date", start_date), ("end_date", end_date)):
        if val:
            try:
                datetime.strptime(val, "%Y-%m-%d")
            except ValueError as exc:
                raise ValidationError(
                    f"Format {label} harus YYYY-MM-DD.",
                    details=[{"field": label, "message": "Format tanggal tidak valid."}],
                ) from exc
    if start_date and end_date and start_date > end_date:
        raise ValidationError(
            "start_date tidak boleh melewati end_date.",
            details=[{"field": "start_date", "message": "Tanggal mulai melebihi tanggal akhir."}],
        )


def _linear_percentile(sorted_vals: list[float], p: float) -> float:
    """Menghitung persentil (0–100) dengan interpolasi linear standar (R-7)."""
    n = len(sorted_vals)
    if n == 0:
        return 0.0
    if n == 1:
        return float(sorted_vals[0])
    pos = (n - 1) * (p / 100.0)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return float(sorted_vals[lo])
    return float(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo))


def fetch_observations(
    unit: str = "weekly",
    start_date: str | None = None,
    end_date: str | None = None,
    *, validated_dates=False,
) -> list[dict]:
    """
    Membentuk kumpulan observasi sesuai unit analisis:
    - weekly: total berat pada satu minggu kalender (Senin–Minggu) yang memiliki transaksi
    - transaction: total berat satu transaksi unik
    - item: berat pada satu baris detail transaksi
    """
    if unit not in VALID_UNITS:
        raise ValidationError(
            "Parameter unit harus bernilai 'weekly', 'transaction', atau 'item'.",
            details=[{"field": "unit", "message": "Unit observasi tidak valid."}],
        )
    if not validated_dates:
        _validate_date_range(start_date, end_date)

    data = filtered_details(start_date, end_date)
    d = data.c
    stmt = select(d.detail_id, d.berat_kg, d.tx.label("tx_pk"), d.id_transaksi,
                  d.tanggal, d.kode_nasabah, Category.nama.label("kategori")).join_from(
        data, Category, d.kategori_id == Category.id
    )
    rows = db.session.execute(stmt).all()
    if not rows:
        return []

    if unit == "item":
        return [
            {
                "key": str(r.detail_id),
                "label": f"{r.id_transaksi} ({r.kategori})",
                "weight_kg": float(r.berat_kg),
            }
            for r in rows
        ]

    if unit == "transaction":
        tx_map: dict[int, dict] = {}
        for r in rows:
            entry = tx_map.setdefault(
                r.tx_pk,
                {
                    "key": r.id_transaksi,
                    "label": f"{r.id_transaksi} ({r.tanggal})",
                    "weight_kg": 0.0,
                },
            )
            entry["weight_kg"] += float(r.berat_kg)
        return [{**entry, "weight_kg": round(entry["weight_kg"], 6)} for entry in tx_map.values()]

    # unit == "weekly" (Senin–Minggu, hanya minggu dengan transaksi tercatat)
    week_map: dict[str, dict] = {}
    for r in rows:
        wk = get_week_monday(r.tanggal)
        entry = week_map.setdefault(
            wk,
            {
                "key": wk,
                "label": f"Minggu {wk}",
                "weight_kg": 0.0,
                "customers": set(),
                "tx_ids": set(),
            },
        )
        entry["weight_kg"] += float(r.berat_kg)
        entry["tx_ids"].add(r.tx_pk)
        if r.kode_nasabah:
            entry["customers"].add(r.kode_nasabah)

    return [
        {
            "key": wk,
            "label": week_map[wk]["label"],
            "weight_kg": round(week_map[wk]["weight_kg"], 6),
            "active_customers": len(week_map[wk]["customers"]),
            "transaction_count": len(week_map[wk]["tx_ids"]),
        }
        for wk in sorted(week_map.keys())
    ]


def compute_descriptive(
    unit: str = "weekly",
    start_date: str | None = None,
    end_date: str | None = None,
    *, validated_dates=False,
) -> dict:
    observations = fetch_observations(
        unit=unit, start_date=start_date, end_date=end_date, validated_dates=validated_dates,
    )
    unit_label = {"weekly": "minggu", "transaction": "transaksi", "item": "rincian setoran"}[unit]
    weights = sorted(obs["weight_kg"] for obs in observations)
    n = len(weights)

    if n == 0:
        return {
            "unit": unit,
            "unit_label": unit_label,
            "n": 0,
            "interpretation": "Belum ada pengamatan pada cakupan dan unit yang dipilih.",
            "mean": None,
            "median": None,
            "mode": None,
            "mode_info": "Belum ada data untuk dianalisis.",
            "min": None,
            "max": None,
            "range": None,
            "sample_variance": None,
            "sample_std_dev": None,
            "q1": None,
            "q3": None,
            "iqr": None,
            "histogram": [],
            "note": "Belum ada data untuk dianalisis pada periode dan unit yang dipilih.",
        }

    mean_val = statistics.mean(weights)
    median_val = statistics.median(weights)

    # Modus: tangani tanpa modus, modus tunggal, dan multimodus secara eksplisit
    counts = Counter(weights)
    max_freq = max(counts.values())
    if max_freq <= 1:
        mode_val = None
        mode_info = "Tidak ada modus unik (seluruh nilai muncul satu kali)."
    else:
        modes = sorted([k for k, v in counts.items() if v == max_freq])
        mode_val = modes
        if len(modes) == 1:
            mode_info = f"Modus tunggal: {modes[0]} kg (muncul {max_freq} kali)."
        else:
            mode_info = f"Multimodus ({len(modes)} nilai muncul {max_freq} kali): {', '.join(str(m) for m in modes)} kg."

    min_val = weights[0]
    max_val = weights[-1]
    range_val = max_val - min_val

    if n < 2:
        sample_var = None
        sample_std = None
    else:
        variance = statistics.variance(weights)
        sample_var = round(variance, 4)
        sample_std = round(math.sqrt(variance), 4)

    q1 = _linear_percentile(weights, 25)
    q3 = _linear_percentile(weights, 75)
    iqr = q3 - q1

    # Bin histogram dibentuk dari unit observasi terpilih
    num_bins = min(7, max(3, math.ceil(math.sqrt(n)))) if range_val else 1
    edges = [min_val + range_val * i / num_bins for i in range(num_bins)] + [max_val]
    histogram = []
    for i, (low, high) in enumerate(zip(edges, edges[1:])):
        count = sum(low <= w <= high if i == num_bins - 1 else low <= w < high for w in weights)
        lower, upper = f"{low:.6g}", f"{high:.6g}"
        label = f"{lower}–{upper}" if range_val else lower
        histogram.append({"label": f"{label} kg", "short": label,
                          "lower": low, "upper": high, "count": count})

    def display(weight):
        return f"{weight:.4f}".rstrip("0").rstrip(".").replace(".", ",")

    interpretation = (
        f"Rata-rata berat per {unit_label} adalah {display(mean_val)} kg, "
        f"dengan nilai tengah {display(median_val)} kg."
    )
    if n == 1:
        interpretation += " Satu pengamatan belum cukup untuk mengukur penyebaran sampel."
    elif not range_val:
        interpretation += " Seluruh pengamatan memiliki berat yang sama."
    else:
        interpretation += (
            f" Berat berkisar antara {display(min_val)} dan {display(max_val)} kg. "
            f"Simpangan baku {display(sample_std)} kg menggambarkan penyebaran berat di sekitar rata-rata."
        )

    return {
        "unit": unit,
        "n": n,
        "unit_label": unit_label,
        "interpretation": interpretation,
        "mean": round(mean_val, 4),
        "median": round(median_val, 4),
        "mode": mode_val,
        "mode_info": mode_info,
        "min": round(min_val, 4),
        "max": round(max_val, 4),
        "range": round(range_val, 4),
        "sample_variance": sample_var,
        "sample_std_dev": sample_std,
        "q1": round(q1, 4),
        "q3": round(q3, 4),
        "iqr": round(iqr, 4),
        "histogram": histogram,
        "note": "Varians dan standar deviasi dihitung sebagai ukuran sampel (pembagi n − 1). Kuartil menggunakan interpolasi linear.",
    }