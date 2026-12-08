def _seed_weekly_data(client):
    # Minggu 1 (Senin 2026-11-02 s.d. Minggu 2026-11-08): 6 kg, 2 nasabah unik
    client.post("/api/v1/transactions", json={
        "id_transaksi": "TR101",
        "tanggal": "2026-11-02",
        "kode_nasabah": "NS001",
        "items": [{"kategori_id": 1, "berat_kg": 3.0}],
    })
    client.post("/api/v1/transactions", json={
        "id_transaksi": "TR102",
        "tanggal": "2026-11-08",
        "kode_nasabah": "NS002",
        "items": [{"kategori_id": 2, "berat_kg": 3.0}],
    })
    # Minggu 2 (Senin 2026-11-09): 14 kg, 1 nasabah unik
    client.post("/api/v1/transactions", json={
        "id_transaksi": "TR103",
        "tanggal": "2026-11-09",
        "kode_nasabah": "NS001",
        "items": [{"kategori_id": 3, "berat_kg": 14.0}],
    })


def test_probability_empty_and_no_customer(client):
    # Dataset kosong
    empty = client.get("/api/v1/analytics/probability/target?target_kg=10").get_json()["data"]
    assert empty["weeks_observed"] == 0
    assert empty["empirical_probability"] is None

    # Transaksi tanpa kode_nasabah -> conditional tidak dapat dihitung
    client.post("/api/v1/transactions", json={
        "id_transaksi": "TR201",
        "tanggal": "2026-11-02",
        "items": [{"kategori_id": 1, "berat_kg": 12.0}],
    })
    cond = client.get("/api/v1/analytics/probability/conditional?target_kg=10").get_json()["data"]
    assert cond["computable"] is False


def test_probability_target_conditional_and_binomial(client):
    _seed_weekly_data(client)

    # Target = 10 kg -> Minggu 1 (6 kg) gagal, Minggu 2 (14 kg) tercapai -> p = 0.5
    target_res = client.get("/api/v1/analytics/probability/target?target_kg=10").get_json()["data"]
    assert target_res["weeks_observed"] == 2
    assert target_res["weeks_met"] == 1
    assert target_res["empirical_probability"] == 0.5
    assert target_res["complement_probability"] == 0.5

    # Target tepat sama dengan berat minggu (6 kg) -> kedua minggu tercapai -> p = 1.0
    exact_res = client.get("/api/v1/analytics/probability/target?target_kg=6").get_json()["data"]
    assert exact_res["empirical_probability"] == 1.0

    # Conditional: nasabah aktif [2, 1], median = 1.5 -> minggu memenuhi syarat hanya Minggu 1 (6 kg < 10 kg) -> 0.0
    cond_res = client.get("/api/v1/analytics/probability/conditional?target_kg=10").get_json()["data"]
    assert cond_res["computable"] is True
    assert cond_res["median_active_customers"] == 1.5
    assert cond_res["conditional_probability"] == 0.0

    # Binomial: n=4, k=3, p=0.5 -> P(X=3) = 0.25, P(X>=3) = 0.3125
    binom_res = client.get("/api/v1/analytics/probability/binomial?n=4&k=3&target_kg=10").get_json()["data"]
    assert binom_res["probability_exact_k"] == 0.25
    assert binom_res["probability_at_least_k"] == 0.3125


def test_binomial_validation_bounds(client):
    assert client.get("/api/v1/analytics/probability/binomial?n=0&k=0").status_code == 400
    assert client.get("/api/v1/analytics/probability/binomial?n=31&k=5").status_code == 400
    assert client.get("/api/v1/analytics/probability/binomial?n=5&k=6").status_code == 400


def test_report_summary_and_date_filter(client):
    _seed_weekly_data(client)

    rep = client.get("/api/v1/reports/summary?target_kg=10").get_json()["data"]
    assert rep["dataset_summary"]["total_berat_kg"] == 20.0
    assert rep["dataset_summary"]["jumlah_transaksi"] == 3
    assert rep["dataset_summary"]["nasabah_aktif"] == 2
    assert rep["target_achievement"]["weeks_met"] == 1

    # Filter hanya Minggu 1
    filtered = client.get(
        "/api/v1/reports/summary?target_kg=10&start_date=2026-11-02&end_date=2026-11-08"
    ).get_json()["data"]
    assert filtered["dataset_summary"]["total_berat_kg"] == 6.0
    assert filtered["target_achievement"]["weeks_observed"] == 1