"""Pengujian integrasi alur SIBASTA lintas modul."""

from app.extensions import db
from app.models import Customer

from tests.test_transactions import TRANSACTIONS_URL, make_payload


def test_homepage_renders_application_shell(client):
    response = client.get("/")

    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "SIBASTA" in page
    assert 'id="page-customers"' in page
    assert 'id="histModal"' in page
    assert 'id="subtab-excel"' in page
    script = client.get("/static/js/modules/analytics.js").get_data(as_text=True)
    assert "Modal tersedia" in script
    assert "Saldo nasabah" not in script
    assert "Database SQLite" not in page
    assert 'class="sidebar-bottom"' in page
    assert 'id="accountMenu"' in page


def test_transaction_update_delete_and_customer_history(client, category_ids):
    created = client.post(
        TRANSACTIONS_URL,
        json=make_payload("INT001", category_ids, transaction_date="2026-09-02"),
    )
    assert created.status_code == 201
    transaction_id = created.get_json()["data"]["id"]

    shown = client.get(f"{TRANSACTIONS_URL}/{transaction_id}")
    assert shown.status_code == 200
    assert shown.get_json()["data"]["id_transaksi"] == "INT001"

    updated = client.put(
        f"{TRANSACTIONS_URL}/{transaction_id}",
        json=make_payload(
            "INT001",
            category_ids,
            items=[{
                "kategori_id": category_ids["Kertas"],
                "berat_kg": 4,
                "harga_per_kg": 1500,
                "catatan": "Diperbarui",
            }],
            transaction_date="2026-09-03",
        ),
    )
    assert updated.status_code == 200
    body = updated.get_json()["data"]
    assert body["total_berat_kg"] == 4
    assert body["details"][0]["kategori_sampah"] == "Kertas"
    assert body["total_nilai"] == 6000

    history = client.get("/api/v1/customers/NS001/riwayat").get_json()["data"]
    assert history["saldo"] == 6000
    assert history["riwayat"][0]["id_transaksi"] == "INT001"
    assert history["riwayat"][0]["items"][0]["kategori"] == "Kertas"

    deleted = client.delete(f"{TRANSACTIONS_URL}/{transaction_id}")
    assert deleted.status_code == 200
    assert client.get(f"{TRANSACTIONS_URL}/{transaction_id}").status_code == 404

    history = client.get("/api/v1/customers/NS001/riwayat").get_json()["data"]
    assert history["riwayat"] == []
    assert history["saldo"] == 0


def test_unknown_and_inactive_customer_are_rejected(client, app, category_ids):
    missing = client.post(
        TRANSACTIONS_URL,
        json={**make_payload("INTMISS", category_ids), "kode_nasabah": "NS999"},
    )
    assert missing.status_code == 400

    with app.app_context():
        customer = db.session.get(Customer, "NS01")
        customer.status = "Nonaktif"
        db.session.commit()

    inactive = client.post(
        TRANSACTIONS_URL,
        json={**make_payload("INTOFF", category_ids), "kode_nasabah": "NS01"},
    )
    assert inactive.status_code == 400
    assert "tidak aktif" in inactive.get_json()["error"]["message"]


def test_customer_without_deposits_has_empty_history(client):
    response = client.get("/api/v1/customers/NS01/riwayat")

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["kode"] == "NS01"
    assert data["riwayat"] == []
    assert data["saldo"] == 0


def test_transaction_list_filters_by_customer_and_rejects_bad_query(client, category_ids):
    assert client.post(
        TRANSACTIONS_URL,
        json=make_payload("INTF001", category_ids),
    ).status_code == 201
    assert client.post(
        TRANSACTIONS_URL,
        json={**make_payload("INTF002", category_ids), "kode_nasabah": "NS01"},
    ).status_code == 201

    filtered = client.get(f"{TRANSACTIONS_URL}?kode_nasabah=NS01")
    assert filtered.status_code == 200
    items = filtered.get_json()["data"]["items"]
    assert len(items) == 1
    assert items[0]["kode_nasabah"] == "NS01"

    injected = client.get(TRANSACTIONS_URL + "?q=%27%20OR%201%3D1%20--")
    assert injected.status_code == 200

    too_wide = client.get(f"{TRANSACTIONS_URL}?per_page=10000")
    assert too_wide.status_code == 400


def test_next_transaction_code_follows_saved_count(client, category_ids):
    before = client.get(f"{TRANSACTIONS_URL}/next-code")
    assert before.status_code == 200
    assert before.get_json()["data"]["id_transaksi"] == "TR001"

    assert client.post(
        TRANSACTIONS_URL,
        json=make_payload("INTN001", category_ids),
    ).status_code == 201

    after = client.get(f"{TRANSACTIONS_URL}/next-code")
    assert after.get_json()["data"]["id_transaksi"] == "TR002"


def test_invalid_json_does_not_crash_transaction_api(client):
    response = client.post(
        TRANSACTIONS_URL,
        data="bukan-json",
        content_type="application/json",
    )

    assert response.status_code == 400
    assert response.get_json()["success"] is False


def test_clear_and_sample_dataset_round_trip(client, category_ids):
    assert client.post(
        TRANSACTIONS_URL,
        json=make_payload("INTCLR", category_ids),
    ).status_code == 201

    cleared = client.post(
        f"{TRANSACTIONS_URL}/dataset",
        json={"action": "clear", "confirm": True},
    )
    assert cleared.status_code == 200
    assert client.get(TRANSACTIONS_URL).get_json()["data"]["pagination"]["total"] == 0
    assert any(
        customer["kode"] == "NS001"
        for customer in client.get("/api/v1/customers").get_json()["data"]
    )

    rejected = client.post(
        f"{TRANSACTIONS_URL}/dataset",
        json={"action": "clear", "confirm": False},
    )
    assert rejected.status_code == 400

    restored = client.post(
        f"{TRANSACTIONS_URL}/dataset",
        json={"action": "sample", "confirm": True},
    )
    assert restored.status_code == 200

    transactions = client.get(f"{TRANSACTIONS_URL}?per_page=100").get_json()["data"]
    assert transactions["pagination"]["total"] == 40
    assert transactions["pagination"]["detail_total"] == 40

    customers = client.get("/api/v1/customers").get_json()["data"]
    assert len(customers) == 18
    assert {"NS001", "NSCSV01", "NS01", "NS02"} <= {customer["kode"] for customer in customers}
    assert sum(customer["total_setor_kg"] for customer in customers) == 180

    dashboard = client.get("/api/v1/dashboard?weeks=all").get_json()["data"]
    assert dashboard["total_berat_kg"] == 180
    assert dashboard["jumlah_transaksi"] == 40
    assert dashboard["modal_tersedia"] == 32000
    assert dashboard["status_modal"] == "menipis"


def test_dashboard_updates_after_a_new_deposit(client, category_ids):
    before = client.get("/api/v1/dashboard?weeks=all").get_json()["data"]
    assert before["jumlah_transaksi"] == 0

    assert client.post(
        TRANSACTIONS_URL,
        json=make_payload("INTD001", category_ids, transaction_date="2026-10-05"),
    ).status_code == 201

    after = client.get("/api/v1/dashboard?weeks=all").get_json()["data"]
    assert after["jumlah_transaksi"] == 1
    assert after["total_berat_kg"] == 2.5
    assert after["kategori_dominan"] == "Plastik"
    assert after["penyetor_terbanyak"][0]["kode"] == "NS001"
    assert after["modal_tersedia"] == 492500
    assert before["modal_tersedia"] == 500000
