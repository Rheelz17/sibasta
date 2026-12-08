"""Pengujian fitur peluang capai target pada skema database CRUD terbaru."""

import pytest


def _seed_weekly_data(client, category_ids):
    """Membuat dua minggu observasi dengan dua jumlah nasabah aktif berbeda."""
    rows = [
        ("TR101", "2026-11-02", "NS01", category_ids["Plastik"], 3.0),
        ("TR102", "2026-11-08", "NS02", category_ids["Kertas"], 3.0),
        ("TR103", "2026-11-09", "NS01", category_ids["Logam"], 14.0),
    ]
    for code, date, customer, category, weight in rows:
        response = client.post("/api/v1/transactions", json={
            "id_transaksi": code,
            "tanggal": date,
            "kode_nasabah": customer,
            "items": [{"kategori_id": category, "berat_kg": weight}],
        })
        assert response.status_code == 201, response.get_json()


def test_probability_empty_dataset(client):
    target = client.get("/api/v1/analytics/probability/target?target_kg=10")
    assert target.status_code == 200
    target_data = target.get_json()["data"]
    assert target_data["weeks_observed"] == 0
    assert target_data["empirical_probability"] is None
    assert target_data["weekly_series"] == []

    conditional = client.get(
        "/api/v1/analytics/probability/conditional?target_kg=10"
    )
    assert conditional.status_code == 200
    conditional_data = conditional.get_json()["data"]
    assert conditional_data["computable"] is False
    assert conditional_data["conditional_probability"] is None


def test_target_conditional_and_binomial_probabilities(client, category_ids):
    _seed_weekly_data(client, category_ids)

    # Minggu 1 = 6 kg dan minggu 2 = 14 kg; target 10 kg tercapai sekali dari dua minggu.
    target = client.get(
        "/api/v1/analytics/probability/target?target_kg=10"
    ).get_json()["data"]
    assert target["weeks_observed"] == 2
    assert target["weeks_met"] == 1
    assert target["weeks_not_met"] == 1
    assert target["empirical_probability"] == 0.5
    assert target["complement_probability"] == 0.5
    assert [week["weight_kg"] for week in target["weekly_series"]] == [6.0, 14.0]
    assert [week["active_customers"] for week in target["weekly_series"]] == [2, 1]

    # Ketentuan pencapaian menggunakan berat >= target.
    exact = client.get(
        "/api/v1/analytics/probability/target?target_kg=6"
    ).get_json()["data"]
    assert exact["empirical_probability"] == 1.0

    # Median nasabah aktif = 1.5; hanya minggu pertama memenuhi kondisi.
    conditional = client.get(
        "/api/v1/analytics/probability/conditional?target_kg=10"
    ).get_json()["data"]
    assert conditional["computable"] is True
    assert conditional["median_active_customers"] == 1.5
    assert conditional["qualifying_weeks"] == 1
    assert conditional["qualifying_weeks_met"] == 0
    assert conditional["conditional_probability"] == 0.0
    assert conditional["pearson_r"] == -1.0

    # Binomial n=4, k=3, p=0.5:
    # P(X=3)=0.25 dan P(X>=3)=0.3125.
    binomial = client.get(
        "/api/v1/analytics/probability/binomial?n=4&k=3&target_kg=10"
    ).get_json()["data"]
    assert binomial["p"] == 0.5
    assert binomial["probability_exact_k"] == 0.25
    assert binomial["probability_at_least_k"] == 0.3125
    assert len(binomial["distribution"]) == 5
    assert sum(item["probability"] for item in binomial["distribution"]) == pytest.approx(1.0)


def test_probability_date_filter(client, category_ids):
    _seed_weekly_data(client, category_ids)

    filtered = client.get(
        "/api/v1/analytics/probability/target"
        "?target_kg=10&start_date=2026-11-02&end_date=2026-11-08"
    )
    assert filtered.status_code == 200
    data = filtered.get_json()["data"]
    assert data["weeks_observed"] == 1
    assert data["weeks_met"] == 0
    assert data["empirical_probability"] == 0.0


def test_probability_validation(client):
    invalid_urls = [
        "/api/v1/analytics/probability/target?target_kg=-1",
        "/api/v1/analytics/probability/target?target_kg=not-a-number",
        "/api/v1/analytics/probability/target?start_date=2026-02-30",
        "/api/v1/analytics/probability/target?start_date=2026-11-10&end_date=2026-11-01",
        "/api/v1/analytics/probability/binomial?n=0&k=0",
        "/api/v1/analytics/probability/binomial?n=31&k=5",
        "/api/v1/analytics/probability/binomial?n=5&k=6",
        "/api/v1/analytics/probability/binomial?n=4.5&k=2",
    ]
    for url in invalid_urls:
        response = client.get(url)
        assert response.status_code == 400, (url, response.get_json())
        assert response.get_json()["success"] is False
