def test_descriptive_empty_dataset(client):
    res = client.get("/api/v1/analytics/descriptive?unit=weekly")
    assert res.status_code == 200
    data = res.get_json()["data"]
    assert data["n"] == 0
    assert data["mean"] is None
    assert data["sample_variance"] is None


def test_descriptive_units_and_modes(client):
    # Transaksi 1 (Senin 2026-11-02): 2 detail (2 kg + 1 kg = 3 kg)
    client.post("/api/v1/transactions", json={
        "id_transaksi": "TR001",
        "tanggal": "2026-11-02",
        "kode_nasabah": "NS001",
        "items": [
            {"kategori_id": 1, "berat_kg": 2.0},
            {"kategori_id": 2, "berat_kg": 1.0},
        ],
    })
    # Transaksi 2 (Minggu 2026-11-08 - minggu yang sama): 1 detail (3 kg)
    client.post("/api/v1/transactions", json={
        "id_transaksi": "TR002",
        "tanggal": "2026-11-08",
        "kode_nasabah": "NS002",
        "items": [{"kategori_id": 1, "berat_kg": 3.0}],
    })
    # Transaksi 3 (Senin 2026-11-09 - minggu berikutnya): 1 detail (14 kg)
    client.post("/api/v1/transactions", json={
        "id_transaksi": "TR003",
        "tanggal": "2026-11-09",
        "kode_nasabah": "NS001",
        "items": [{"kategori_id": 3, "berat_kg": 14.0}],
    })

    # Unit item = 4 observasi (2, 1, 3, 14)
    item_res = client.get("/api/v1/analytics/descriptive?unit=item").get_json()["data"]
    assert item_res["n"] == 4
    assert item_res["mean"] == 5.0

    # Unit transaction = 3 observasi (3, 3, 14) -> modus tunggal [3.0]
    tx_res = client.get("/api/v1/analytics/descriptive?unit=transaction").get_json()["data"]
    assert tx_res["n"] == 3
    assert tx_res["mode"] == [3.0]

    # Unit weekly = 2 observasi (6 kg dan 14 kg)
    wk_res = client.get("/api/v1/analytics/descriptive?unit=weekly").get_json()["data"]
    assert wk_res["n"] == 2
    assert wk_res["min"] == 6.0
    assert wk_res["max"] == 14.0
    assert wk_res["mean"] == 10.0


def test_descriptive_single_observation_variance_null(client):
    client.post("/api/v1/transactions", json={
        "id_transaksi": "TR010",
        "tanggal": "2026-11-02",
        "items": [{"kategori_id": 1, "berat_kg": 5.0}],
    })
    res = client.get("/api/v1/analytics/descriptive?unit=weekly").get_json()["data"]
    assert res["n"] == 1
    assert res["sample_variance"] is None
    assert res["sample_std_dev"] is None