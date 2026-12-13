def create_transaction(client, transaction_id, date, customer_code, items):
    response = client.post("/api/v1/transactions", json={
        "id_transaksi": transaction_id,
        "tanggal": date,
        "kode_nasabah": customer_code,
        "items": items,
    })
    assert response.status_code == 201, response.get_json()
    return response


def test_descriptive_empty_dataset(client):
    response = client.get("/api/v1/analytics/descriptive?unit=weekly")
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["n"] == 0
    assert data["mean"] is None
    assert data["sample_variance"] is None
    assert data["histogram"] == []


def test_descriptive_units_and_modes(client, category_ids):
    plastik = category_ids["Plastik"]
    kertas = category_ids["Kertas"]
    logam = category_ids["Logam"]

    # Dua transaksi dalam minggu 2–8 November 2026: total 6 kg.
    create_transaction(client, "TR001", "2026-11-02", "NS001", [
        {"kategori_id": plastik, "berat_kg": 2.0},
        {"kategori_id": kertas, "berat_kg": 1.0},
    ])
    create_transaction(client, "TR002", "2026-11-08", "NS02", [
        {"kategori_id": plastik, "berat_kg": 3.0},
    ])
    # Transaksi di minggu berikutnya.
    create_transaction(client, "TR003", "2026-11-09", "NS001", [
        {"kategori_id": logam, "berat_kg": 14.0},
    ])

    # Unit item = 4 observasi (2, 1, 3, 14).
    item_data = client.get(
        "/api/v1/analytics/descriptive?unit=item"
    ).get_json()["data"]
    assert item_data["n"] == 4
    assert item_data["mean"] == 5.0

    # Unit transaction = 3 observasi (3, 3, 14), modus tunggal 3 kg.
    transaction_data = client.get(
        "/api/v1/analytics/descriptive?unit=transaction"
    ).get_json()["data"]
    assert transaction_data["n"] == 3
    assert transaction_data["mode"] == [3.0]

    # Unit weekly = 2 observasi (6 kg dan 14 kg).
    weekly_data = client.get(
        "/api/v1/analytics/descriptive?unit=weekly"
    ).get_json()["data"]
    assert weekly_data["n"] == 2
    assert weekly_data["min"] == 6.0
    assert weekly_data["max"] == 14.0
    assert weekly_data["mean"] == 10.0


def test_descriptive_single_observation_variance_null(client, category_ids):
    create_transaction(client, "TR010", "2026-11-02", "NS001", [
        {"kategori_id": category_ids["Plastik"], "berat_kg": 5.0},
    ])
    data = client.get(
        "/api/v1/analytics/descriptive?unit=weekly"
    ).get_json()["data"]
    assert data["n"] == 1
    assert data["sample_variance"] is None
    assert data["sample_std_dev"] is None


def test_descriptive_date_filter_and_validation(client, category_ids):
    create_transaction(client, "TR020", "2026-11-02", "NS001", [
        {"kategori_id": category_ids["Plastik"], "berat_kg": 2.0},
    ])
    create_transaction(client, "TR021", "2026-11-09", "NS02", [
        {"kategori_id": category_ids["Plastik"], "berat_kg": 4.0},
    ])

    filtered = client.get(
        "/api/v1/analytics/descriptive?unit=weekly&start_date=2026-11-09&end_date=2026-11-09"
    )
    assert filtered.status_code == 200
    assert filtered.get_json()["data"]["n"] == 1
    assert filtered.get_json()["data"]["mean"] == 4.0

    assert client.get("/api/v1/analytics/descriptive?unit=invalid").status_code == 400
    assert client.get("/api/v1/analytics/descriptive?start_date=2026-02-30").status_code == 400
    assert client.get(
        "/api/v1/analytics/descriptive?start_date=2026-11-10&end_date=2026-11-01"
    ).status_code == 400


def test_histogram_and_sample_statistics_cover_all_values(client, category_ids):
    for index, weight in enumerate((0.1, 0.1, 0.2, 0.2, 0.3)):
        create_transaction(client, f"DIST{index}", "2026-11-02", "NS001", [
            {"kategori_id": category_ids["Plastik"], "berat_kg": weight},
        ])
    item = client.get("/api/v1/analytics/descriptive?unit=item").get_json()["data"]
    assert item["mode"] == [0.1, 0.2]
    assert item["sample_variance"] == 0.007
    assert item["sample_std_dev"] == 0.0837
    assert sum(bin["count"] for bin in item["histogram"]) == 5
    assert "per rincian setoran" in item["interpretation"]
    weekly = client.get("/api/v1/analytics/descriptive?unit=weekly").get_json()["data"]
    assert weekly["histogram"] == [{"label": "0.9 kg", "short": "0.9", "lower": 0.9, "upper": 0.9, "count": 1}]
