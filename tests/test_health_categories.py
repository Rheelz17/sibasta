
from app.extensions import db
from app.models import Category


def test_health_check_success(client):
    """
    Health Check harus menunjukkan Flask
    dan database berhasil diakses.
    """

    response = client.get("/api/v1/health")

    assert response.status_code == 200

    result = response.get_json()

    assert result["success"] is True
    assert result["data"]["status"] == "ok"
    assert result["data"]["database"] == "connected"


def test_get_active_categories(client):
    """
    Mengambil seluruh kategori aktif.
    """

    response = client.get("/api/v1/categories")

    assert response.status_code == 200

    result = response.get_json()

    assert result["success"] is True

    names = [
        category["nama"]
        for category in result["data"]
    ]

    assert "Plastik" in names
    assert "Kertas" in names
    assert "Logam" in names
    assert "Kaca" in names
    assert "Lainnya" in names

    # Setiap kategori mempunyai field yang dibutuhkan.
    for category in result["data"]:
        assert "id" in category
        assert "nama" in category
        assert "harga_default_per_kg" in category
        assert "warna" in category


def test_inactive_category_is_not_returned(app, client):
    """
    Kategori nonaktif tidak boleh muncul
    dalam daftar kategori API.
    """

    with app.app_context():

        category = Category.query.filter_by(
            nama="Kaca"
        ).first()

        category.aktif = 0

        db.session.commit()

    response = client.get("/api/v1/categories")

    result = response.get_json()

    names = [
        category["nama"]
        for category in result["data"]
    ]

    assert response.status_code == 200
    assert "Kaca" not in names
