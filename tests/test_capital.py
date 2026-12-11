"""Batas modal kas terhadap nilai setoran yang tercatat."""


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
