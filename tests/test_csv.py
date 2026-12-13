"""Pengujian API impor/ekspor Excel SIBASTA."""

import io
from datetime import date

import pytest
from openpyxl import Workbook, load_workbook
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import Category, Customer, Transaction, TransactionDetail


TRANSACTIONS_URL = "/api/v1/transactions"
IMPORT_URL = "/api/v1/import/excel"
EXPORT_URL = "/api/v1/export/excel"
TEMPLATE_URL = "/api/v1/template/excel"

EXCEL_HEADERS = [
    "Tanggal",
    "ID Transaksi",
    "Kode Nasabah",
    "Nama Nasabah",
    "Jenis Sampah",
    "Berat (kg)",
    "Harga per kg (Rp)",
    "Catatan",
]


def make_excel(rows, headers=None):
    """Membuat workbook .xlsx uji dengan satu sheet Setoran."""
    headers = headers or EXCEL_HEADERS
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "Setoran"
    worksheet.append(headers)

    for row in rows:
        if isinstance(row, dict):
            worksheet.append([row.get(header) for header in headers])
        else:
            worksheet.append(row)

    output = io.BytesIO()
    workbook.save(output)
    output.seek(0)
    return output.getvalue()


def excel_row(
    code,
    category,
    weight,
    note="",
    customer="NSCSV01",
    customer_name="",
    price=None,
    transaction_date=None,
):
    return {
        "Tanggal": transaction_date or date.today(),
        "ID Transaksi": code,
        "Kode Nasabah": customer,
        "Nama Nasabah": customer_name,
        "Jenis Sampah": category,
        "Berat (kg)": weight,
        "Harga per kg (Rp)": price,
        "Catatan": note,
    }


def upload_excel(client, content, mode="append", confirm_replace=False):
    data = {
        "file": (
            io.BytesIO(content),
            "pengujian.xlsx",
        ),
        "mode": mode,
    }

    if confirm_replace:
        data["confirm_replace"] = "true"

    return client.post(
        IMPORT_URL,
        data=data,
        content_type="multipart/form-data",
    )


def manual_payload(code, category_id, note="Data manual"):
    return {
        "id_transaksi": code,
        "tanggal": date.today().isoformat(),
        "kode_nasabah": "NSCSV01",
        "items": [
            {
                "kategori_id": category_id,
                "berat_kg": 1.5,
                "harga_per_kg": 3000,
                "catatan": note,
            }
        ],
    }


def count_transactions(app):
    with app.app_context():
        return db.session.scalar(
            select(func.count(Transaction.id))
        )


def test_a1_12_import_valid_excel_append_groups_details_and_resolves_default_price(
    client, app
):
    """Append menggabungkan detail dan memakai harga default jika kosong."""
    content = make_excel([
        excel_row("XLAPP001", "Plastik", 2.5, "Botol plastik"),
        excel_row("XLAPP001", "Kertas", 1.5, "Kertas bekas"),
    ])

    response = upload_excel(client, content, mode="append")

    assert response.status_code == 200
    body = response.get_json()
    assert body["success"] is True
    assert body["data"]["transactions_created"] == 1
    assert body["data"]["details_created"] == 2
    assert body["data"]["rows_rejected"] == 0

    with app.app_context():
        transaction = db.session.execute(
            select(Transaction).where(
                Transaction.id_transaksi == "XLAPP001"
            )
        ).scalar_one()

        assert transaction.sumber == "excel"
        assert len(transaction.details) == 2
        assert {
            detail.catatan for detail in transaction.details
        } == {"Botol plastik", "Kertas bekas"}

        price_rows = db.session.execute(
            select(Category.nama, TransactionDetail.harga_per_kg)
            .join(
                TransactionDetail,
                TransactionDetail.kategori_id == Category.id,
            )
            .where(TransactionDetail.transaksi_id == transaction.id)
        ).all()
        prices = {name: price for name, price in price_rows}
        assert prices["Plastik"] == 3000
        assert prices["Kertas"] == 1500


def test_a1_13_invalid_row_rejects_entire_excel_file(client, app):
    """Satu baris invalid menolak seluruh file tanpa menyimpan sebagian."""
    content = make_excel([
        excel_row("XLGOOD01", "Plastik", 2.0, "Baris valid"),
        excel_row("XLBAD001", "Kertas", 0, "Berat tidak valid"),
    ])

    response = upload_excel(client, content, mode="append")

    assert response.status_code == 400
    assert response.get_json()["success"] is False
    assert count_transactions(app) == 0


def test_import_creates_new_customer_and_new_category(client, app):
    """Kode nasabah dan jenis sampah baru dibuat dari file Excel."""
    content = make_excel([
        excel_row(
            "XLNEW001",
            "Kardus",
            2.0,
            "Kardus bekas",
            customer="NS900",
            customer_name="Rina Wati",
            price=2500,
        )
    ])

    response = upload_excel(client, content, mode="append")

    assert response.status_code == 200
    result = response.get_json()["data"]
    assert result["customers_created"] == 1
    assert result["categories_created"] == 1

    with app.app_context():
        customer = db.session.get(Customer, "NS900")
        assert customer is not None
        assert customer.nama == "Rina Wati"
        assert customer.perlu_dilengkapi == 0

        category = db.session.execute(
            select(Category).where(Category.nama == "Kardus")
        ).scalar_one()
        assert category.harga_default_per_kg == 2500
        assert category.aktif == 1

        transaction = db.session.execute(
            select(Transaction).where(
                Transaction.id_transaksi == "XLNEW001"
            )
        ).scalar_one()
        assert transaction.details[0].harga_per_kg == 2500


def test_append_with_existing_transaction_id_returns_conflict(
    client, app, category_ids
):
    """Append tidak boleh mengganti ID transaksi yang sudah ada."""
    existing = client.post(
        TRANSACTIONS_URL,
        json=manual_payload("XLCON001", category_ids["Plastik"]),
    )
    assert existing.status_code == 201

    content = make_excel([
        excel_row("XLCON001", "Kertas", 5.0, "Data duplikat")
    ])
    response = upload_excel(client, content, mode="append")

    assert response.status_code == 409
    assert response.get_json()["success"] is False
    assert count_transactions(app) == 1


def test_replace_replaces_existing_transactions(client, app, category_ids):
    """Replace mengganti data lama setelah konfirmasi eksplisit."""
    old_one = client.post(
        TRANSACTIONS_URL,
        json=manual_payload("XLOLD001", category_ids["Plastik"]),
    )
    old_two = client.post(
        TRANSACTIONS_URL,
        json=manual_payload("XLOLD002", category_ids["Kertas"]),
    )
    assert old_one.status_code == 201
    assert old_two.status_code == 201

    content = make_excel([
        excel_row("XLNEW101", "Plastik", 2.0, "Data baru 1"),
        excel_row("XLNEW101", "Logam", 3.0, "Data baru 2"),
        excel_row("XLNEW102", "Kertas", 1.0, "Data baru 3"),
    ])

    response = upload_excel(
        client,
        content,
        mode="replace",
        confirm_replace=True,
    )

    assert response.status_code == 200
    result = response.get_json()["data"]
    assert result["transactions_created"] == 2
    assert result["details_created"] == 3

    with app.app_context():
        codes = set(
            db.session.execute(
                select(Transaction.id_transaksi)
            ).scalars().all()
        )
        assert codes == {"XLNEW101", "XLNEW102"}

        sources = set(
            db.session.execute(
                select(Transaction.sumber)
            ).scalars().all()
        )
        assert sources == {"excel"}


def test_replace_requires_confirmation(client, app, category_ids):
    """Replace tanpa konfirmasi tidak boleh menghapus data lama."""
    created = client.post(
        TRANSACTIONS_URL,
        json=manual_payload("XLKEEP01", category_ids["Plastik"]),
    )
    assert created.status_code == 201

    content = make_excel([
        excel_row("XLREPL01", "Kertas", 1.0)
    ])
    response = upload_excel(
        client,
        content,
        mode="replace",
        confirm_replace=False,
    )

    assert response.status_code == 400
    assert count_transactions(app) == 1


def test_replace_failure_rolls_back_previous_transactions(
    client, app, category_ids, monkeypatch
):
    """Kegagalan commit pada replace harus memulihkan transaksi lama."""
    old_response = client.post(
        TRANSACTIONS_URL,
        json=manual_payload(
            "XLROLL01",
            category_ids["Plastik"],
            note="Data lama",
        ),
    )
    assert old_response.status_code == 201

    content = make_excel([
        excel_row("XLROLL02", "Kertas", 2.0, "Data pengganti")
    ])

    original_commit = Session.commit
    fail_once = {"value": True}

    def failing_commit(session):
        if fail_once["value"]:
            fail_once["value"] = False
            raise RuntimeError("Simulated commit failure for Excel replace")
        return original_commit(session)

    monkeypatch.setattr(Session, "commit", failing_commit)
    response = upload_excel(
        client,
        content,
        mode="replace",
        confirm_replace=True,
    )
    monkeypatch.setattr(Session, "commit", original_commit)

    assert response.status_code == 500

    with app.app_context():
        codes = set(
            db.session.execute(
                select(Transaction.id_transaksi)
            ).scalars().all()
        )
        assert codes == {"XLROLL01"}

        old_transaction = db.session.execute(
            select(Transaction).where(
                Transaction.id_transaksi == "XLROLL01"
            )
        ).scalar_one()
        assert old_transaction.details[0].catatan == "Data lama"


def test_export_excel_contains_rows_and_reference_sheets(
    client, app, category_ids
):
    """Ekspor menghasilkan workbook berisi data dan sheet referensi."""
    payload = {
        "id_transaksi": "XLEXP001",
        "tanggal": date.today().isoformat(),
        "kode_nasabah": "NSCSV01",
        "items": [
            {
                "kategori_id": category_ids["Plastik"],
                "berat_kg": 2.5,
                "harga_per_kg": 3000,
                "catatan": "Catatan plastik ekspor",
            },
            {
                "kategori_id": category_ids["Kertas"],
                "berat_kg": 1.5,
                "harga_per_kg": 1500,
                "catatan": "Catatan kertas ekspor",
            },
        ],
    }
    created = client.post(TRANSACTIONS_URL, json=payload)
    assert created.status_code == 201

    response = client.get(EXPORT_URL)

    assert response.status_code == 200
    assert "spreadsheetml.sheet" in response.content_type

    workbook = load_workbook(io.BytesIO(response.data), data_only=True)
    assert workbook.sheetnames == [
        "Setoran",
        "Petunjuk",
        "Daftar Nasabah",
        "Daftar Jenis Sampah",
    ]

    worksheet = workbook["Setoran"]
    headers = [cell.value for cell in worksheet[1]]
    assert headers == EXCEL_HEADERS
    assert worksheet.max_row == 3

    exported_rows = list(
        worksheet.iter_rows(min_row=2, values_only=True)
    )
    assert {row[1] for row in exported_rows} == {"XLEXP001"}
    assert {row[7] for row in exported_rows} == {
        "Catatan plastik ekspor",
        "Catatan kertas ekspor",
    }
    assert "Sumber" not in headers
    assert "Jumlah Unit" not in headers
    assert all(
        cell.comment is None
        for row in worksheet.iter_rows()
        for cell in row
    )

    workbook.close()


def test_download_excel_template_contains_validations_and_reference_sheets(client):
    """Template Excel menyediakan empat sheet dan dropdown referensi."""
    response = client.get(TEMPLATE_URL)

    assert response.status_code == 200
    assert "spreadsheetml.sheet" in response.content_type

    workbook = load_workbook(io.BytesIO(response.data), data_only=False)
    assert workbook.sheetnames == [
        "Setoran",
        "Petunjuk",
        "Daftar Nasabah",
        "Daftar Jenis Sampah",
    ]

    worksheet = workbook["Setoran"]
    headers = [cell.value for cell in worksheet[1]]
    assert headers == EXCEL_HEADERS
    assert len(worksheet.data_validations.dataValidation) >= 4
    assert all(
        cell.comment is None
        for row in worksheet.iter_rows()
        for cell in row
    )

    workbook.close()


def test_import_rejects_non_xlsx_extension(client):
    """Endpoint Excel menolak file yang bukan .xlsx."""
    response = client.post(
        IMPORT_URL,
        data={
            "file": (
                io.BytesIO(b"bukan file excel"),
                "data.csv",
            ),
            "mode": "append",
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 400
    assert response.get_json()["success"] is False


@pytest.mark.parametrize("mode", ["append", "replace"])
def test_import_rejects_insufficient_capital_without_changing_targets(client, category_ids, mode):
    assert client.post(TRANSACTIONS_URL, json=manual_payload("XLSAFE", category_ids["Plastik"])).status_code == 201
    assert client.put("/api/v1/weekly-targets", json={"targets": [
        {"category_id": category_ids["Plastik"], "target_kg": 80},
    ]}).status_code == 200
    assert client.put("/api/v1/modal", json={"jumlah": 100}).status_code == 200
    balance = client.get("/api/v1/modal").get_json()["data"]
    content = make_excel([excel_row("XLTOOBIG", "Kategori baru", 50, "Uji modal", price=1000)])
    response = upload_excel(client, content, mode=mode, confirm_replace=(mode == "replace"))
    assert response.status_code == 400, response.get_json()
    assert "modal" in response.get_json()["error"]["message"].lower()
    assert client.get("/api/v1/modal").get_json()["data"] == balance
    assert [row["id_transaksi"] for row in client.get(TRANSACTIONS_URL).get_json()["data"]["items"]] == ["XLSAFE"]
    assert client.get("/api/v1/weekly-targets").get_json()["data"]["total_target_kg"] == 80
    assert all(row["nama"] != "Kategori baru" for row in client.get("/api/v1/categories").get_json()["data"])


def test_import_distinguishes_unknown_price_from_recorded_zero_and_default(client, app):
    content = make_excel([
        excel_row("UNKNOWN", "Bahan Arsip", 4, transaction_date=date(2024, 1, 10)),
        excel_row("FREE", "Tanpa Pembayaran", 5, price=0, transaction_date=date(2024, 2, 10)),
        excel_row("DEFAULT", "Plastik", 2, transaction_date=date(2024, 3, 10)),
    ])
    response = upload_excel(client, content)
    assert response.status_code == 200, response.get_json()

    def dashboard(month):
        return client.get(
            "/api/v1/dashboard", query_string={"start_date": f"2024-{month}-01", "end_date": f"2024-{month}-28"}
        ).get_json()["data"]

    unknown, zero, default = (dashboard(month) for month in ("01", "02", "03"))
    assert unknown["estimasi_nilai_kotor"] is None
    assert unknown["rincian_berharga"] == 0 and unknown["jumlah_rincian"] == 1
    assert zero["estimasi_nilai_kotor"] == 0 and zero["rincian_berharga"] == 1
    assert default["estimasi_nilai_kotor"] == 6000
    assert {row["modal_tersedia"] for row in (unknown, zero, default)} == {494000}
    with app.app_context():
        row = db.session.scalar(select(Category).where(Category.nama == "Bahan Arsip"))
        assert row.harga_default_per_kg is None
