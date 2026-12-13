"""Pengujian ringkasan laporan pada skema database CRUD SIBASTA."""


def _set_target(client, category_ids, value):
    response = client.put("/api/v1/weekly-targets", json={"targets": [
        {"category_id": category_ids["Plastik"], "target_kg": value},
    ]})
    assert response.status_code == 200


def _create_report_transactions(client, category_ids):
    _set_target(client, category_ids, 10)
    rows = [
        ("RPT101", "2026-11-02", "NS01", category_ids["Plastik"], 3.0),
        ("RPT102", "2026-11-08", "NS02", category_ids["Kertas"], 3.0),
        ("RPT103", "2026-11-09", "NS01", category_ids["Logam"], 14.0),
    ]
    for code, transaction_date, customer_code, category_id, weight in rows:
        response = client.post("/api/v1/transactions", json={
            "id_transaksi": code,
            "tanggal": transaction_date,
            "kode_nasabah": customer_code,
            "items": [{"kategori_id": category_id, "berat_kg": weight}],
        })
        assert response.status_code == 201, response.get_json()


def test_report_summary_empty_dataset(client):
    response = client.get("/api/v1/reports/summary")
    assert response.status_code == 200

    data = response.get_json()["data"]
    assert data["dataset_summary"]["detail_count"] == 0
    assert data["dataset_summary"]["total_weight_kg"] == 0
    assert data["categories"] == []
    assert data["weekly_recap"] == []
    assert data["descriptive_weekly"]["n"] == 0
    assert data["target_achievement"]["weeks_observed"] == 0
    assert data["target_achievement"]["empirical_probability"] is None
    assert data["filters"]["period_label"] == "Semua periode"


def test_report_summary_combines_database_statistics_and_probability(client, category_ids):
    _create_report_transactions(client, category_ids)

    response = client.get(
        "/api/v1/reports/summary?n=4&k=3"
    )
    assert response.status_code == 200, response.get_json()
    data = response.get_json()["data"]

    summary = data["dataset_summary"]
    assert summary["detail_count"] == 3
    assert summary["transaction_count"] == 3
    assert summary["active_customers"] == 2
    assert summary["total_weight_kg"] == 20.0
    assert summary["priced_detail_count"] == 3
    assert summary["estimated_gross_value"] == 83500.0

    assert data["dominant_category"]["name"] == "Logam"
    assert data["dominant_category"]["total_weight_kg"] == 14.0
    assert len(data["categories"]) == 3

    assert data["descriptive_weekly"]["n"] == 2
    assert data["descriptive_weekly"]["mean"] == 10.0
    assert data["descriptive_weekly"]["median"] == 10.0

    target = data["target_achievement"]
    assert target["weeks_observed"] == 2
    assert target["weeks_met"] == 1
    assert target["empirical_probability"] == 0.5

    conditional = data["conditional_probability"]
    assert conditional["computable"] is True
    assert conditional["conditional_probability"] == 0.0
    assert conditional["pearson_r"] == -1.0

    binomial = data["binomial_probability"]
    assert binomial["n"] == 4
    assert binomial["k"] == 3
    assert binomial["p"] == 0.5
    assert binomial["probability_exact_k"] == 0.25
    assert binomial["probability_at_least_k"] == 0.3125

    first, second = data["weekly_recap"][:2]
    assert first["met_target"] is False
    assert first["target_kg"] == 10.0
    details = {row["name"]: row for row in first["categories"]}
    assert details["Plastik"]["weight_kg"] == 3
    assert details["Plastik"]["target_kg"] == 10
    assert details["Logam"]["weight_kg"] == 0
    assert details["Logam"]["target_kg"] is None
    assert second["met_target"] is True
    assert second["target_kg"] == 10.0
    assert next(row for row in second["categories"] if row["name"] == "Logam")["weight_kg"] == 14
    assert data["metadata"]["data_start_date"] == "2026-11-02"
    assert data["metadata"]["data_end_date"] == "2026-11-09"


def test_report_summary_respects_global_period_filter(client, category_ids):
    # Buat lima minggu observasi; filter 4 minggu harus mengabaikan minggu tertua.
    dates = ["2026-10-05", "2026-10-12", "2026-10-19", "2026-10-26", "2026-11-02"]
    for index, transaction_date in enumerate(dates, start=1):
        response = client.post("/api/v1/transactions", json={
            "id_transaksi": f"RPF{index:03d}",
            "tanggal": transaction_date,
            "kode_nasabah": "NS01",
            "items": [{"kategori_id": category_ids["Plastik"], "berat_kg": float(index)}],
        })
        assert response.status_code == 201, response.get_json()

    _set_target(client, category_ids, 3)
    response = client.get("/api/v1/reports/summary?weeks=4")
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["filters"]["weeks"] == "4"
    assert data["filters"]["period_label"] == "4 minggu tercatat terakhir"
    assert data["dataset_summary"]["detail_count"] == 4
    assert data["dataset_summary"]["total_weight_kg"] == 14.0
    assert data["metadata"]["data_start_date"] == "2026-10-12"


def test_report_summary_date_filter_and_validation(client, category_ids):
    _create_report_transactions(client, category_ids)

    filtered = client.get(
        "/api/v1/reports/summary?start_date=2026-11-02&end_date=2026-11-08"
    )
    assert filtered.status_code == 200
    data = filtered.get_json()["data"]
    assert data["dataset_summary"]["detail_count"] == 2
    assert data["dataset_summary"]["total_weight_kg"] == 6.0
    assert data["target_achievement"]["weeks_observed"] == 1
    assert data["target_achievement"]["weeks_met"] == 0

    invalid_responses = [
        client.get("/api/v1/reports/summary?weeks=12"),
        client.get("/api/v1/reports/summary?target_kg=-1"),
        client.get("/api/v1/reports/summary?n=0&k=0"),
        client.get("/api/v1/reports/summary?n=4&k=5"),
        client.get("/api/v1/reports/summary?start_date=2026-11-10&end_date=2026-11-01"),
    ]
    assert all(response.status_code == 400 for response in invalid_responses)
