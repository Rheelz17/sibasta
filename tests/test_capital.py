"""Batas modal kas terhadap nilai setoran yang tercatat."""

from conftest import authenticated_client


def _set_modal(client, jumlah):
    response = client.put("/api/v1/modal", json={"jumlah": jumlah})
    assert response.status_code == 200, response.get_json()
    return response.get_json()["data"]


def _deposit(client, category_id, weight, code="CAP001"):
    return client.post("/api/v1/transactions", json={
        "id_transaksi": code,
        "tanggal": "2026-11-02",
        "kode_nasabah": "NS01",
        "items": [{"kategori_id": category_id, "berat_kg": weight}],
    })


def test_modal_default_and_outflow_follow_deposit_value(client, category_ids):
    status = client.get("/api/v1/modal")
    assert status.status_code == 200
    data = status.get_json()["data"]
    assert data["modal"] == 500000
    assert data["dana_keluar"] == 0
    assert data["sisa"] == 500000
    assert data["level"] == "aman"

    created = _deposit(client, category_ids["Plastik"], 10)
    assert created.status_code == 201, created.get_json()

    after = client.get("/api/v1/modal").get_json()["data"]
    assert after["dana_keluar"] == 30000
    assert after["sisa"] == 470000
    assert after["level"] == "aman"


def test_low_and_empty_capital_block_new_deposits(client, category_ids):
    _set_modal(client, 100000)
    created = _deposit(client, category_ids["Plastik"], 28, "CAPLOW")
    assert created.status_code == 201, created.get_json()

    low = client.get("/api/v1/modal").get_json()["data"]
    assert low["dana_keluar"] == 84000
    assert low["sisa"] == 16000
    assert low["level"] == "menipis"

    blocked = _deposit(client, category_ids["Plastik"], 10, "CAPBIG")
    assert blocked.status_code == 400
    assert "tidak cukup" in blocked.get_json()["error"]["message"]

    _set_modal(client, 84000)
    empty = client.get("/api/v1/modal").get_json()["data"]
    assert empty["sisa"] == 0
    assert empty["level"] == "habis"

    refused = _deposit(client, category_ids["Kertas"], 1, "CAPGONE")
    assert refused.status_code == 400
    assert "habis" in refused.get_json()["error"]["message"]


def test_update_respects_remaining_capital_and_delete_frees_it(client, category_ids):
    _set_modal(client, 50000)
    created = _deposit(client, category_ids["Plastik"], 10, "CAPEDT")
    assert created.status_code == 201, created.get_json()
    transaction_id = created.get_json()["data"]["id"]

    increased = client.put(f"/api/v1/transactions/{transaction_id}", json={
        "id_transaksi": "CAPEDT",
        "tanggal": "2026-11-02",
        "kode_nasabah": "NS01",
        "items": [{"kategori_id": category_ids["Plastik"], "berat_kg": 20}],
    })
    assert increased.status_code == 400
    assert "tidak cukup" in increased.get_json()["error"]["message"]

    deleted = client.delete(f"/api/v1/transactions/{transaction_id}")
    assert deleted.status_code == 200
    freed = client.get("/api/v1/modal").get_json()["data"]
    assert freed["dana_keluar"] == 0
    assert freed["sisa"] == 50000

    again = _deposit(client, category_ids["Plastik"], 10, "CAPNEW")
    assert again.status_code == 201, again.get_json()


def test_modal_input_validation(client):
    invalid = client.put("/api/v1/modal", json={"jumlah": -1})
    assert invalid.status_code == 400
    missing = client.put("/api/v1/modal", json={})
    assert missing.status_code == 400


def test_sample_load_is_blocked_when_capital_is_below_sample_value(client, category_ids):
    created = _deposit(client, category_ids["Plastik"], 1, "CAPKEEP")
    assert created.status_code == 201
    _set_modal(client, 1000)

    sample = client.post(
        "/api/v1/transactions/dataset",
        json={"action": "sample", "confirm": True},
    )
    assert sample.status_code == 400
    assert "modal" in sample.get_json()["error"]["message"].lower()

    listing = client.get("/api/v1/transactions")
    assert listing.status_code == 200
    codes = [row["id_transaksi"] for row in listing.get_json()["data"]["items"]]
    assert "CAPKEEP" in codes


def test_stored_price_survives_category_price_edit(client, category_ids):
    cid = category_ids["Plastik"]
    created = _deposit(client, cid, 10)
    assert created.status_code == 201
    category = client.put(f"/api/v1/categories/{cid}", json={
        "nama": "Plastik", "harga_default_per_kg": 6000, "warna": "#2f7fbf", "aktif": 1,
    })
    assert category.status_code == 200
    assert client.get("/api/v1/dashboard").get_json()["data"]["estimasi_nilai_kotor"] == 30000
    tx_id = created.get_json()["data"]["id"]
    updated = client.put(f"/api/v1/transactions/{tx_id}", json={
        "id_transaksi": "CAP001", "tanggal": "2026-11-02", "kode_nasabah": "NS01",
        "items": [{"kategori_id": cid, "berat_kg": 11}],
    })
    assert updated.status_code == 200
    assert updated.get_json()["data"]["details"][0]["harga_per_kg"] == 3000
    assert client.get("/api/v1/modal").get_json()["data"]["dana_keluar"] == 33000


def test_rounding_applies_to_total_outflow_and_rejected_write_is_atomic(client, category_ids):
    category = client.put(f"/api/v1/categories/{category_ids['Plastik']}", json={
        "nama": "Plastik", "harga_default_per_kg": 1, "warna": "#2f7fbf", "aktif": 1,
    })
    assert category.status_code == 200
    _set_modal(client, 1)
    for code in ("ROUND1", "ROUND2"):
        assert _deposit(client, category_ids["Plastik"], 0.5, code).status_code == 201
    assert _deposit(client, category_ids["Plastik"], 0.5, "ROUND3").status_code == 400
    assert client.get("/api/v1/modal").get_json()["data"]["dana_keluar"] == 1
    assert len(client.get("/api/v1/transactions").get_json()["data"]["items"]) == 2


def test_concurrent_deposits_cannot_spend_same_capital(app, client, category_ids):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    _set_modal(client, 3000)
    start = Barrier(2)

    def submit(code):
        start.wait(timeout=5)
        return _deposit(authenticated_client(app), category_ids["Plastik"], 1, code).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = sorted(executor.map(submit, ["CAPRACE1", "CAPRACE2"]))

    assert outcomes == [201, 400]
    assert client.get("/api/v1/modal").get_json()["data"]["sisa"] == 0
