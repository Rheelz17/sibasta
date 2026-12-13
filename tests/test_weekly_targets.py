from datetime import date, timedelta

import pytest

from app import create_app
from app.services import periods

TARGETS = {"Plastik": 80, "Logam": 65, "Kertas": 40, "Kaca": 25}


def get(client, path, **query):
    result = client.get("/api/v1/" + path, query_string=query)
    assert result.status_code == 200, result.get_json()
    return result.get_json()["data"]


def save(client, category_ids, targets):
    response = client.put("/api/v1/weekly-targets", json={"targets": [
        {"category_id": category_ids[name], "target_kg": value} for name, value in targets.items()
    ]})
    assert response.status_code == 200, response.get_json()
    return response.get_json()["data"]


def deposit(client, ids, day, weights, code):
    response = client.post("/api/v1/transactions", json={
        "id_transaksi": code, "tanggal": day, "kode_nasabah": "NS01",
        "items": [{"kategori_id": ids[name], "berat_kg": weight, "harga_per_kg": 1}
                  for name, weight in weights.items()],
    })
    assert response.status_code == 201, response.get_json()
    return response.get_json()["data"]["id"]


def week(data, day):
    return next(row for row in data["weekly_recap"] if row["week_start"] == day)


def test_progress_sync_report_and_restart(app, client, category_ids, monkeypatch):
    monkeypatch.setattr(periods, "today", lambda: date(2026, 2, 11))
    settings = save(client, category_ids, TARGETS)
    assert settings["total_target_kg"] == 210
    assert settings["configured_count"] == 4
    record = deposit(client, category_ids, "2026-02-02",
                     {"Plastik": 60, "Logam": 70, "Kertas": 20, "Kaca": 25}, "TARGET1")
    dashboard = get(client, "dashboard")["target_achievement"]
    actual = week(dashboard, "2026-02-02")
    assert actual["weight_kg"] == 175
    assert actual["percent"] == pytest.approx(83.3333)
    rows = {item["name"]: item for item in actual["categories"]}
    assert [rows[name]["percent"] for name in TARGETS] == pytest.approx([75, 107.6923, 50, 100])
    assert rows["Plastik"]["difference_kg"] == -20
    assert rows["Logam"]["difference_kg"] == 5
    assert rows["Lainnya"]["status"] == "unset"
    assert dashboard["joint"]["empirical_probability"] is None
    assert save(client, category_ids, {"Lainnya": 0})["total_target_kg"] == 210

    edit = client.put(f"/api/v1/transactions/{record}", json={
        "id_transaksi": "TARGET1", "tanggal": "2026-02-02", "kode_nasabah": "NS01",
        "items": [{"kategori_id": category_ids[name], "berat_kg": weight} for name, weight in
                  {"Plastik": 90, "Logam": 80, "Kertas": 20, "Kaca": 25}.items()],
    })
    assert edit.status_code == 200
    before = get(client, "analytics/probability")
    assert before["target_achievement"]["empirical_probability"] == 1
    assert before["target_achievement"]["joint"]["empirical_probability"] == 0
    save(client, category_ids, {"Plastik": 100})
    assert get(client, "weekly-targets")["total_target_kg"] == 230
    new_app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": app.config["SQLALCHEMY_DATABASE_URI"]})
    restarted = new_app.test_client()
    assert get(restarted, "weekly-targets")["total_target_kg"] == 230

    dashboard = get(restarted, "dashboard")["target_achievement"]
    probability = get(restarted, "analytics/probability")["target_achievement"]
    report = get(restarted, "reports/summary")
    assert dashboard == probability == report["target_achievement"]
    assert probability["empirical_probability"] == 0
    actual = week(report, "2026-02-02")
    assert actual["met_target"] is False and actual["all_categories_met"] is False
    rows = {item["name"]: item for item in actual["categories"]}
    assert rows["Plastik"]["target_kg"] == 100
    assert rows["Lainnya"]["target_kg"] == 0
    assert rows["Lainnya"]["percent"] is None
    assert get(client, "analytics/probability/target", target_kg=200)["empirical_probability"] == 1
    assert get(client, "weekly-targets")["total_target_kg"] == 230

    assert client.delete(f"/api/v1/transactions/{record}").status_code == 200
    assert get(client, "dashboard")["total_berat_kg"] == 0
    assert get(client, "analytics/probability/target")["empirical_probability"] is None
    assert get(client, "analytics/probability/binomial")["distribution"] == []


def test_week_observation_gap_current_partial_and_joint(client, category_ids, monkeypatch):
    monkeypatch.setattr(periods, "today", lambda: date(2026, 3, 18))
    save(client, category_ids, {**TARGETS, "Lainnya": 0})
    first = date(2026, 1, 5)
    # 6 successes, 3 zero weeks, 1 failure, and the incomplete week.
    for i in (*range(6), 9, 10):
        day = first + timedelta(weeks=i)
        weights = {"Plastik": 85 if i < 6 else 10, "Logam": 70, "Kertas": 40, "Kaca": 25}
        deposit(client, category_ids, day.isoformat(), weights, f"PROB{i}")
    data = get(client, "analytics/probability/target")
    plastic = next(row for row in data["categories"] if row["name"] == "Plastik")
    assert [plastic[key] for key in ("weeks_observed", "weeks_met", "weeks_not_met", "empirical_probability")] == [10, 6, 4, 0.6]
    assert data["joint"]["empirical_probability"] == 0.6
    gap = week(data, "2026-02-16")
    assert gap["weight_kg"] == 0 and gap["status"] == "no_deposits"
    ongoing = week(data, "2026-03-16")
    assert ongoing["period_status"] == "ongoing" and ongoing["status"] == "ongoing"
    assert data["observation_start"] == "2026-01-05" and data["observation_end"] == "2026-03-15"
    partial = get(client, "analytics/probability/target", start_date="2026-01-06", end_date="2026-01-18")
    assert week(partial, "2026-01-05")["status"] == "partial"
    assert partial["weeks_observed"] == 1


@pytest.mark.parametrize("raw", ["", -1, "bukan angka", True, "NaN", "Infinity", 0.0001, 1_000_000_001])
def test_invalid_changes_are_atomic(client, category_ids, raw):
    save(client, category_ids, TARGETS)
    invalid = client.put("/api/v1/weekly-targets", json={"targets": [
        {"category_id": category_ids["Plastik"], "target_kg": 100},
        {"category_id": category_ids["Logam"], "target_kg": raw},
    ]})
    assert invalid.status_code == 400
    assert get(client, "weekly-targets")["total_target_kg"] == 210


def test_category_lifecycle_and_datasets_preserve_target(client, category_ids):
    cid = category_ids["Plastik"]
    save(client, category_ids, {"Plastik": 80})
    duplicate = [{"category_id": cid, "target_kg": value} for value in (20, 50)]
    assert client.put("/api/v1/weekly-targets", json={"targets": duplicate}).status_code == 400
    payload = {"nama": "Plastik baru", "harga_default_per_kg": 3000, "warna": "#2f7fbf", "status": "Nonaktif"}
    assert client.put(f"/api/v1/categories/{cid}", json=payload).status_code == 200
    assert get(client, "weekly-targets")["total_target_kg"] is None
    assert client.put("/api/v1/weekly-targets", json={"targets": duplicate[:1]}).status_code == 400
    payload["status"] = "Aktif"
    assert client.put(f"/api/v1/categories/{cid}", json=payload).status_code == 200
    assert {row["name"]: row["target_kg"] for row in get(client, "weekly-targets")["categories"]}["Plastik baru"] == 80
    for action in ("sample", "clear"):
        assert client.post("/api/v1/transactions/dataset", json={"action": action, "confirm": True}).status_code == 200
        assert get(client, "weekly-targets")["total_target_kg"] == 80
    new = client.post("/api/v1/categories", json={"nama": "Tekstil", "harga_default_per_kg": 1, "warna": "#2f7fbf"})
    assert new.status_code == 201, new.get_json()
    rows = get(client, "weekly-targets")["categories"]
    assert next(row for row in rows if row["name"] == "Tekstil")["target_kg"] is None
    assert save(client, category_ids, {"Plastik": None})["total_target_kg"] is None


def test_calendar_periods_shared_with_independent_granularity(client, category_ids, monkeypatch):
    monkeypatch.setattr(periods, "today", lambda: date(2026, 3, 18))
    dates = ["2025-03-31", "2025-04-01", "2025-09-30", "2025-10-01",
             "2025-12-31", "2026-01-01", "2026-02-28", "2026-03-01", "2026-03-18"]
    for i, day in enumerate(dates):
        deposit(client, category_ids, day, {"Plastik": 1}, f"CAL{i}")
    expected = {"all": 9, "month": 2, "3m": 4, "6m": 6, "12m": 8}
    for period, count in expected.items():
        assert get(client, "dashboard", period=period)["total_berat_kg"] == count
        assert get(client, "reports/summary", period=period)["dataset_summary"]["total_weight_kg"] == count
        assert get(client, "analytics/descriptive", period=period, unit="item")["n"] == count
        assert sum(row["total_berat_kg"] for row in get(client, "composition", period=period)) == count
        for granularity in ("week", "month"):
            series = get(client, "trends", period=period, granularity=granularity)
            assert sum(row["total_berat_kg"] for row in series) == count
    assert get(client, "analytics/descriptive", period="month", end_date="2026-02-28")["n"] == 0
    assert get(client, "reports/summary", period="month", end_date="2026-02-28")["weekly_recap"] == []
