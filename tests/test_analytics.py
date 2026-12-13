import pytest


@pytest.fixture
def deposits(client, category_ids):
    def item(category, weight, price=None):
        return {"kategori_id": category_ids[category], "berat_kg": weight,
                "harga_per_kg": price}

    rows = [
        ("2024-03-31", "NS01", [
            item("Plastik", 2, 3000),
            item("Kertas", 4)
        ]),
        ("2024-04-01", "NS01", [
            item("Plastik", 3, 0)
        ]),
        ("2024-04-01", "NS01", [
            item("Kertas", 3, 1000)
        ]),
    ]
    for i, (day, customer, items) in enumerate(rows):
        response = client.post("/api/v1/transactions", json={
            "id_transaksi": f"TEST{i}", "tanggal": day, "kode_nasabah": customer, "items": items,
        })
        assert response.status_code == 201


def test_dashboard_aggregates(client, deposits):
    data = client.get("/api/v1/dashboard?start_date=2024-03-31&end_date=2024-04-01").json["data"]
    assert (data["total_berat_kg"], data["jumlah_transaksi"], data["nasabah_aktif"]) == (12, 3, 1)
    assert data["kategori_dominan"] == "Kertas"
    assert data["estimasi_nilai_kotor"] == 15000
    assert data["berat_dengan_harga"] == 12
    assert data["penyetor_terbanyak"][0]["berat_kg"] == 12
    assert data["modal_tersedia"] == 485000
    assert data["status_modal"] == "aman"
    filtered = client.get("/api/v1/dashboard?start_date=2024-04-01").json["data"]
    assert filtered["total_berat_kg"] == 6
    assert filtered["modal_tersedia"] == data["modal_tersedia"]


@pytest.mark.parametrize("metric,counts", [("weight", (5, 7)), ("count", (2, 2))])
def test_composition_metrics(client, deposits, metric, counts):
    rows = client.get(f"/api/v1/composition?metric={metric}").json["data"]
    by_name = {row["nama"]: row for row in rows}
    assert (by_name["Plastik"]["value"], by_name["Kertas"]["value"]) == counts
    assert sum(row["share_percent"] for row in rows) == pytest.approx(100)
    invalid_units = client.get("/api/v1/composition?metric=units")
    assert invalid_units.status_code == 400


@pytest.mark.parametrize("granularity,starts", [
    ("week", ["2024-03-25", "2024-04-01"]), ("month", ["2024-03-01", "2024-04-01"]),
])
def test_calendar_periods(client, deposits, granularity, starts):
    rows = client.get(f"/api/v1/trends?granularity={granularity}").json["data"]
    assert [r["period_start"] for r in rows] == starts
    assert [(r["total_berat_kg"], r["jumlah_transaksi"], r["nasabah_aktif"]) for r in rows] == [(6, 1, 1), (6, 2, 1)]


def test_last_recorded_weeks_across_gaps(client, category_ids):
    for i, month in enumerate(["01", "02", "03", "05", "06"]):
        assert client.post("/api/v1/transactions", json={
            "id_transaksi": f"T{i}", "tanggal": f"2024-{month}-01", "kode_nasabah": "NS01",
            "items": [{"kategori_id": category_ids["Plastik"], "berat_kg": i+1}],
        }).status_code == 201
    recent = client.get("/api/v1/dashboard?weeks=4").json["data"]
    assert recent["total_berat_kg"] == 14
    assert recent["modal_tersedia"] == 455000
    assert client.get("/api/v1/dashboard?weeks=all").json["data"]["modal_tersedia"] == 455000
    assert client.get("/api/v1/composition?weeks=4").json["data"][0]["value"] == 14
    periods = client.get("/api/v1/trends?granularity=month&periods=4").json["data"]
    assert [p["total_berat_kg"] for p in periods] == [2, 3, 4, 5]


def test_empty_dashboard_and_invalid_filters(client):
    data = client.get("/api/v1/dashboard").json["data"]
    assert data["total_berat_kg"] == 0
    assert data["modal_tersedia"] == 500000
    assert data["status_modal"] == "aman"
    assert data["kategori_dominan"] is None
    assert data["mingguan"] == []
    for url in ["dashboard?start_date=2025-02-30", "trends?start_date=2025-01-01&end_date=2024-01-01",
                "composition?metric=invalid", "trends?granularity=day", "dashboard?weeks=-1"]:
        assert client.get("/api/v1/" + url).status_code == 400


def test_separate_dashboard_summary_and_chart_scopes(client, deposits, category_ids):
    summary = client.get("/api/v1/dashboard", query_string={
        "start_date": "2024-04-01", "include_targets": "0", "include_monthly": "0",
    }).json["data"]
    chart = client.get("/api/v1/trends?granularity=week&breakdown=1").json["data"]
    assert summary["total_berat_kg"] == 6
    assert summary["mingguan"][0]["period_start"] == "2024-04-01"
    assert summary["modal_tersedia"] == 485000
    assert "target_achievement" not in summary and "bulanan" not in summary
    assert sum(point["total_berat_kg"] for point in chart) == 12
    assert chart[0]["kategori_dominan"] == "Kertas"
    assert chart[0]["berat_kategori"][str(category_ids["Kertas"])] == 4
    assert chart[1]["kategori_dominan"] == "Kertas"
