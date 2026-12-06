"""Pengujian API transaksi SIBASTA (A1-01 s.d. A1-11, A1-18 + tambahan)."""

from datetime import date, timedelta

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Category, Transaction, TransactionDetail


TRANSACTIONS_URL = "/api/v1/transactions"


def make_payload(code, category_ids, items=None, transaction_date=None):
    """Membuat payload transaksi yang valid untuk pengujian."""
    return {
        "id_transaksi": code,
        "tanggal": transaction_date or date.today().isoformat(),
        "kode_nasabah": "NS001",
        "items": items if items is not None else [
            {
                "kategori_id": category_ids["Plastik"],
                "berat_kg": 2.5,
                "jumlah_unit": 10,
                "harga_per_kg": 3000,
                "catatan": "Botol plastik",
            }
        ],
    }


def create_transaction(client, payload):
    return client.post(TRANSACTIONS_URL, json=payload)


def test_a1_01_create_transaction_with_one_detail(client, category_ids):
    """A1-01: satu header dan satu detail valid berhasil dibuat."""
    response = create_transaction(
        client,
        make_payload("A1TEST01", category_ids),
    )

    assert response.status_code == 201
    body = response.get_json()
    assert body["success"] is True
    assert body["data"]["id_transaksi"] == "A1TEST01"
    assert body["data"]["sumber"] == "manual"
    assert len(body["data"]["details"]) == 1
    assert body["data"]["details"][0]["catatan"] == "Botol plastik"


def test_a1_02_create_transaction_with_multiple_details(client, category_ids):
    """A1-02: beberapa kategori tersimpan dalam satu header transaksi."""
    payload = make_payload(
        "A1TEST02",
        category_ids,
        items=[
            {
                "kategori_id": category_ids["Plastik"],
                "berat_kg": 2.5,
                "jumlah_unit": 10,
                "harga_per_kg": 3000,
                "catatan": "Botol plastik",
            },
            {
                "kategori_id": category_ids["Kertas"],
                "berat_kg": 1.5,
                "jumlah_unit": None,
                "harga_per_kg": 1500,
                "catatan": "Kertas bekas",
            },
        ],
    )

    response = create_transaction(client, payload)

    assert response.status_code == 201
    body = response.get_json()["data"]
    assert body["id_transaksi"] == "A1TEST02"
    assert len(body["details"]) == 2
    assert body["total_berat_kg"] == pytest.approx(4.0)
    assert {detail["kategori_sampah"] for detail in body["details"]} == {
        "Plastik", "Kertas"
    }


def test_a1_03_duplicate_transaction_code_returns_conflict(client, category_ids):
    """A1-03: id_transaksi duplikat ditolak dengan HTTP 409."""
    payload = make_payload("A1DUP001", category_ids)

    first = create_transaction(client, payload)
    second = create_transaction(client, payload)

    assert first.status_code == 201