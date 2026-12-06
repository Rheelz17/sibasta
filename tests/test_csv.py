"""Pengujian API import/export CSV SIBASTA (A1-12 s.d. A1-17)."""

import csv
import io
from datetime import date

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.extensions import db
from app.models import Transaction, TransactionDetail


TRANSACTIONS_URL = "/api/v1/transactions"
IMPORT_URL = "/api/v1/import/csv"
EXPORT_URL = "/api/v1/export/csv"

CSV_HEADERS = [
    "tanggal",
    "id_transaksi",
    "kode_nasabah",
    "kategori_sampah",
    "berat_kg",
    "jumlah_unit",
    "harga_per_kg",
    "catatan",
    "sumber",
]


def make_csv(rows):
    """Membuat isi CSV UTF-8 untuk request test."""
    output = io.StringIO(newline="")
    writer = csv.DictWriter(
        output,
        fieldnames=CSV_HEADERS,
        lineterminator="\r\n",
    )
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def upload_csv(client, content, mode="append", confirm_replace=False):
    """Mengirim file CSV melalui multipart/form-data."""
    data = {
        "file": (
            io.BytesIO(content.encode("utf-8-sig")),
            "pengujian.csv",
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
                "jumlah_unit": None,
                "harga_per_kg": 3000,
                "catatan": note,
            }
        ],
    }


def csv_row(code, category, weight, note, customer="NSCSV01"):
    return {
        "tanggal": date.today().isoformat(),
        "id_transaksi": code,
        "kode_nasabah": customer,
        "kategori_sampah": category,
        "berat_kg": str(weight),
        "jumlah_unit": "",
        "harga_per_kg": "",
        "catatan": note,
        # Backend wajib mengabaikan nilai sumber dari file.
        "sumber": "manual",
    }


def count_transactions(app):
    with app.app_context():
        return db.session.scalar(
            select(func.count(Transaction.id))
        )


def test_a1_12_import_valid_csv_append(client, app):
    """A1-12: append menyimpan transaksi dan detail yang valid."""
    content = make_csv([
        csv_row("CSVAPP01", "Plastik", 2.5, "Botol plastik"),
        csv_row("CSVAPP01", "Kertas", 1.5, "Kertas bekas"),
    ])

    response = upload_csv(client, content, mode="append")

    assert response.status_code == 200
    body = response.get_json()
    assert body["success"] is True
    assert body["data"]["transactions_created"] == 1
    assert body["data"]["details_created"] == 2
    assert body["data"]["rows_rejected"] == 0

    with app.app_context():
        transaction = db.session.execute(
            select(Transaction).where(
                Transaction.id_transaksi == "CSVAPP01"
            )
        ).scalar_one()

        assert transaction.sumber == "csv"
        assert len(transaction.details) == 2
        assert {detail.catatan for detail in transaction.details} == {
            "Botol plastik", "Kertas bekas"
        }


def test_a1_13_one_invalid_csv_row_rejects_entire_file(client, app):
    """A1-13: satu baris invalid membuat seluruh file ditolak."""
    content = make_csv([
        csv_row("CSVINV01", "Plastik", 2.0, "Baris valid"),
        csv_row("CSVINV01", "KategoriTidakAda", 1.0, "Baris invalid"),
    ])

    response = upload_csv(client, content, mode="append")

    assert response.status_code == 400
    assert response.get_json()["success"] is False
    assert count_transactions(app) == 0


def test_a1_14_append_with_existing_id_returns_conflict(
    client, app, category_ids
):
    """A1-14: append tidak boleh menimpa ID transaksi yang sudah ada."""
    existing_response = client.post(
        TRANSACTIONS_URL,
        json=manual_payload(
            "CSVCON01",
            category_ids["Plastik"],
            note="Data lama harus tetap ada",
        ),
    )
    assert existing_response.status_code == 201