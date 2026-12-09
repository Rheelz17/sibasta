from datetime import date

def test_customer_next_code(client):
    response = client.get("/api/v1/customers/next-code")

    assert response.status_code == 200

    data = response.get_json()["data"]

    assert data["kode"].startswith("NS")
    assert data["kode"][2:].isdigit()


def test_customer_create_update_and_filter(client):
    # Ambil saran kode otomatis.
    next_code = client.get(
        "/api/v1/customers/next-code"
    ).get_json()["data"]["kode"]

    # Create.
    response = client.post("/api/v1/customers", json={
        "kode": next_code,
        "nama": "  Siti   Aminah  ",
        "alamat": "Bandung",
        "telepon": "0812 3456 7890",
        "status": "Aktif"
    })

    assert response.status_code == 201

    created = response.get_json()["data"]

    assert created["kode"] == next_code
    assert created["nama"] == "Siti Aminah"
    assert created["status"] == "Aktif"
    assert created["perlu_dilengkapi"] is False

    # Update.
    response = client.put(
        f"/api/v1/customers/{next_code}",
        json={
            "nama": "Siti Aminah Putri",
            "alamat": "Cimahi",
            "telepon": "0812 3456 7890",
            "status": "Nonaktif"
        }
    )

    assert response.status_code == 200
    assert response.get_json()["data"]["nama"] == "Siti Aminah Putri"

    # Filter status.
    inactive = client.get(
        "/api/v1/customers?status=Nonaktif"
    ).get_json()["data"]

    assert any(
        item["kode"] == next_code
        for item in inactive
    )

    active = client.get(
        "/api/v1/customers?status=Aktif"
    ).get_json()["data"]

    assert all(
        item["status"] == "Aktif"
        for item in active
    )


def test_customer_rejects_invalid_data(client):
    response = client.post("/api/v1/customers", json={
        "kode": "NS900",
        "nama": "   ",
        "alamat": "Bandung",
        "telepon": "nomor-salah",
        "status": "Aktif"
    })

    assert response.status_code == 400

    errors = response.get_json()["error"]["details"]

    assert any(item["field"] == "nama" for item in errors)
    assert any(item["field"] == "telepon" for item in errors)


def test_customer_code_cannot_be_changed(client):
    response = client.put(
        "/api/v1/customers/NS001",
        json={
            "kode": "NS999",
            "nama": "Nasabah Pengujian",
            "alamat": "",
            "telepon": "",
            "status": "Aktif"
        }
    )

    assert response.status_code == 400


def test_customer_history_groups_deposit_lines(client, category_ids):
    created = client.post("/api/v1/transactions", json={
        "id_transaksi": "TRH001",
        "tanggal": "2026-09-01",
        "kode_nasabah": "NS001",
        "items": [
            {
                "kategori_id": category_ids["Plastik"],
                "berat_kg": 2,
                "harga_per_kg": 3000,
            },
            {
                "kategori_id": category_ids["Kertas"],
                "berat_kg": 1,
                "harga_per_kg": 1500,
            },
        ],
    })

    assert created.status_code == 201

    response = client.get("/api/v1/customers/NS001/riwayat")

    assert response.status_code == 200

    data = response.get_json()["data"]

    assert data["kode"] == "NS001"
    assert data["nama"] == "Nasabah Pengujian"
    assert data["saldo"] == 7500
    assert len(data["riwayat"]) == 1
    assert data["riwayat"][0]["id_transaksi"] == "TRH001"
    assert data["riwayat"][0]["tanggal"] == "2026-09-01"
    assert data["riwayat"][0]["nilai"] == 7500
    assert {item["kategori"] for item in data["riwayat"][0]["items"]} == {
        "Plastik",
        "Kertas",
    }

    missing = client.get("/api/v1/customers/NS999/riwayat")

    assert missing.status_code == 404


def test_customer_delete_unused(client):
    response = client.post("/api/v1/customers", json={
        "kode": "NSDEL01",
        "nama": "Nasabah yang Dihapus",
        "alamat": "",
        "telepon": "",
        "status": "Aktif"
    })

    assert response.status_code == 201

    response = client.delete(
        "/api/v1/customers/NSDEL01"
    )

    assert response.status_code == 200

    result = client.get(
        "/api/v1/customers/NSDEL01"
    )

    assert result.status_code == 404


def test_customer_with_transaction_cannot_be_deleted(
    client,
    category_ids
):
    response = client.post("/api/v1/transactions", json={
        "id_transaksi": "TXCUSTOMER01",
        "tanggal": date.today().isoformat(),
        "kode_nasabah": "NS001",
        "items": [{
            "kategori_id": category_ids["Plastik"],
            "berat_kg": 2,
            "harga_per_kg": 3000,
            "catatan": ""
        }]
    })

    assert response.status_code == 201

    response = client.delete(
        "/api/v1/customers/NS001"
    )

    assert response.status_code == 409


def test_category_list_contains_usage_metrics(client):
    response = client.get("/api/v1/categories")

    assert response.status_code == 200

    categories = response.get_json()["data"]

    plastik = next(
        item for item in categories
        if item["nama"] == "Plastik"
    )

    assert "total_berat_kg" in plastik
    assert "jumlah_rincian" in plastik
    assert "harga_default_per_kg" in plastik
    assert "warna" in plastik
    assert plastik["status"] == "Aktif"


def test_category_create_and_update(client):
    response = client.post("/api/v1/categories", json={
        "nama": "Kardus",
        "harga_default_per_kg": 1200,
        "warna": "#c0603a"
    })

    assert response.status_code == 201

    category = response.get_json()["data"]
    category_id = category["id"]

    assert category["nama"] == "Kardus"
    assert category["harga_default_per_kg"] == 1200
    assert category["status"] == "Aktif"

    # Update nama, harga, warna dan status.
    response = client.put(
        f"/api/v1/categories/{category_id}",
        json={
            "nama": "Kardus Tebal",
            "harga_default_per_kg": 1500,
            "warna": "#b5782c",
            "status": "Nonaktif"
        }
    )

    assert response.status_code == 200

    updated = response.get_json()["data"]

    assert updated["nama"] == "Kardus Tebal"
    assert updated["harga_default_per_kg"] == 1500
    assert updated["status"] == "Nonaktif"

    # Kategori nonaktif tidak muncul pada GET default.
    active = client.get(
        "/api/v1/categories"
    ).get_json()["data"]

    assert not any(
        item["id"] == category_id
        for item in active
    )

    # Tetapi tetap bisa dilihat ketika status=all.
    all_categories = client.get(
        "/api/v1/categories?status=all"
    ).get_json()["data"]

    assert any(
        item["id"] == category_id
        for item in all_categories
    )

    # Aktifkan kembali.
    response = client.put(
        f"/api/v1/categories/{category_id}",
        json={
            "nama": "Kardus Tebal",
            "harga_default_per_kg": 1500,
            "warna": "#b5782c",
            "status": "Aktif"
        }
    )

    assert response.status_code == 200
    assert response.get_json()["data"]["status"] == "Aktif"


def test_category_name_is_unique_case_insensitive(client):
    response = client.post("/api/v1/categories", json={
        "nama": "plastik",
        "harga_default_per_kg": 3000,
        "warna": "#2f7fbf"
    })

    assert response.status_code == 409


def test_category_price_is_required(client):
    response = client.post("/api/v1/categories", json={
        "nama": "Kategori Tanpa Harga",
        "warna": "#2f7fbf"
    })

    assert response.status_code == 400


def test_category_delete_unused(client):
    response = client.post("/api/v1/categories", json={
        "nama": "Kategori Sementara",
        "harga_default_per_kg": 1000,
        "warna": "#8a877d"
    })

    assert response.status_code == 201

    category_id = response.get_json()["data"]["id"]

    response = client.delete(
        f"/api/v1/categories/{category_id}"
    )

    assert response.status_code == 200

    response = client.get(
        f"/api/v1/categories/{category_id}"
    )

    assert response.status_code == 404


def test_category_with_transaction_cannot_be_deleted(
    client,
    category_ids
):
    category_id = category_ids["Plastik"]

    response = client.post("/api/v1/transactions", json={
        "id_transaksi": "TXCATEGORY01",
        "tanggal": date.today().isoformat(),
        "kode_nasabah": "NS001",
        "items": [{
            "kategori_id": category_id,
            "berat_kg": 2,
            "harga_per_kg": 3000,
            "catatan": ""
        }]
    })

    assert response.status_code == 201

    response = client.delete(
        f"/api/v1/categories/{category_id}"
    )

    assert response.status_code == 409
