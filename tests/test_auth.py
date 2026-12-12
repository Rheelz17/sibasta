import pytest

from app.extensions import db
from app.models import UserAccount, UserSession
from app.routes.auth import ADMIN_ENDPOINTS, PENGURUS_ENDPOINTS, PUBLIC_ENDPOINTS, session_digest


def form_token(client):
    with client.session_transaction() as session:
        return session["csrf_token"]


def sign_in(client, username, password):
    assert client.get("/login").status_code == 200
    return client.post("/login", data={
        "username": username, "password": password, "csrf_token": form_token(client),
    })


@pytest.fixture
def role_clients(app):
    result = app.test_cli_runner().invoke(
        args=["create-admin", "--username", "admin-test"],
        input="secure-test-admin\nsecure-test-admin\n",
    )
    assert result.exit_code == 0, result.output
    admin = app.test_client()
    assert sign_in(admin, "ADMIN-TEST", "secure-test-admin").status_code == 302
    response = admin.post("/akun", data={
        "username": "operator",
        "password": "secure-test-operator",
        "role": "admin",
        "csrf_token": form_token(admin),
    })
    assert response.status_code == 302
    operator = app.test_client()
    assert sign_in(operator, "operator", "secure-test-operator").status_code == 302
    return admin, operator


def test_all_routes_have_an_access_policy(app):
    endpoints = {rule.endpoint for rule in app.url_map.iter_rules()}
    assert endpoints == PUBLIC_ENDPOINTS | ADMIN_ENDPOINTS | PENGURUS_ENDPOINTS


def test_create_admin_with_desktop_dialog(app, monkeypatch):
    import sys
    from types import SimpleNamespace

    responses = iter(["dialog-admin", "secure-test-admin", "secure-test-admin"])
    masks = []
    window = SimpleNamespace(withdraw=lambda: None, attributes=lambda *args: None, destroy=lambda: None)

    def askstring(title, prompt, *, parent, show=None):
        assert parent is window
        masks.append(show)
        return next(responses)

    monkeypatch.setitem(sys.modules, "tkinter", SimpleNamespace(
        Tk=lambda: window, TclError=RuntimeError, simpledialog=SimpleNamespace(askstring=askstring),
    ))
    result = app.test_cli_runner().invoke(args=["create-admin", "--dialog"])
    assert result.exit_code == 0, result.output
    assert masks == [None, "*", "*"]
    assert sign_in(app.test_client(), "dialog-admin", "secure-test-admin").status_code == 302


def test_authentication_csrf_and_logout(app, role_clients):
    anonymous = app.test_client()
    assert anonymous.get("/").headers["Location"].endswith("/login")
    assert anonymous.get("/api/v1/dashboard").status_code == 401
    assert anonymous.post("/login", data={"username": "operator"}).status_code == 400
    assert sign_in(anonymous, "operator", "wrong-password").status_code == 401
    admin, operator = role_clients
    assert b'data-role="admin"' in admin.get("/").data
    assert b'data-role="pengurus"' in operator.get("/").data
    assert b"Kelola akun" not in operator.get("/").data
    assert admin.put("/api/v1/modal", json={"jumlah": 10000}).status_code == 400
    assert operator.post("/logout", data={"csrf_token": form_token(operator)}).status_code == 302
    assert operator.get("/api/v1/categories").status_code == 401


def test_logout_revokes_current_server_session_and_expired_sessions_are_rejected(app, role_clients):
    _, operator = role_clients
    second_device = app.test_client()
    assert sign_in(second_device, "operator", "secure-test-operator").status_code == 302
    with operator.session_transaction() as session:
        token = session["session_token"]
        original_token = session["csrf_token"]
    digest = session_digest(token)
    with app.app_context():
        assert db.session.get(UserSession, digest) is not None
        assert db.session.get(UserSession, token) is None

    assert operator.post("/logout", data={"csrf_token": original_token}).status_code == 302
    with app.app_context():
        assert db.session.get(UserSession, digest) is None
    with operator.session_transaction() as session:
        session["session_token"] = token
    assert operator.get("/api/v1/dashboard").status_code == 401
    assert second_device.get("/api/v1/dashboard").status_code == 200

    with second_device.session_transaction() as session:
        other_digest = session_digest(session["session_token"])
    with app.app_context():
        db.session.get(UserSession, other_digest).expires_at = 0
        db.session.commit()
    assert second_device.get("/api/v1/dashboard").status_code == 401


def test_login_form_renders_sibasta_brand_and_controls(app):
    response = app.test_client().get("/login")
    assert response.status_code == 200
    assert b'class="login-card"' in response.data
    assert b"img/sibasta.svg" in response.data
    assert b'autocomplete="username"' in response.data
    assert b'autocomplete="current-password"' in response.data
    assert b'id="loginPasswordToggle"' in response.data
    assert b'name="csrf_token"' in response.data


def test_accounts_uses_app_layout_and_logout_is_in_sidebar(role_clients):
    admin, operator = role_clients
    dashboard = admin.get("/").data
    assert b'data-page="accounts"' in dashboard
    assert b'id="page-accounts"' in dashboard
    accounts = admin.get("/akun").data
    assert b'data-initial-page="accounts"' in accounts
    assert b'class="page active" id="page-accounts"' in accounts
    assert b'data-page="accounts" class="active" aria-current="page"' in accounts
    assert b'<div class="page-heading" id="headerTitle">Kelola akun</div>' in accounts
    assert b'id="page-dashboard"' in accounts

    for client, username, role in [(admin, b"admin-test", b"Admin"), (operator, b"operator", b"Pengurus")]:
        html = client.get("/").data
        sidebar = html.split(b'<aside class="sidebar"', 1)[1].split(b"</aside>", 1)[0]
        topbar = html.split(b'<header class="topbar"', 1)[1].split(b"</header>", 1)[0]
        assert b'<details id="accountMenu"' in sidebar
        assert username in sidebar and b'class="account-role">' + role + b"</span>" in sidebar
        assert b'method="post" action="/logout"' in sidebar
        assert b'action="/logout"' not in topbar
    assert b'id="page-accounts"' not in operator.get("/").data


def test_manage_pengurus_account_lifecycle(app, role_clients):
    admin, operator = role_clients
    with app.app_context():
        account_id = db.session.query(UserAccount).filter_by(username="operator").one().id
        admin_id = db.session.query(UserAccount).filter_by(username="admin-test").one().id
    base = f"/akun/{account_id}"
    admin_form = {"csrf_token": form_token(admin)}

    for action in ("edit", "hapus"):
        assert operator.get(f"{base}/{action}").status_code == 403
        assert admin.get(f"/akun/{admin_id}/{action}").status_code == 404
    assert operator.post(f"{base}/aktifkan", data={"csrf_token": form_token(operator)}).status_code == 403
    assert admin.post(f"/akun/{admin_id}/aktifkan", data=admin_form).status_code == 404
    assert admin.post(f"{base}/aktifkan").status_code == 400

    assert admin.post(f"{base}/nonaktifkan", data=admin_form).status_code == 302
    assert f"{base}/aktifkan".encode() in admin.get("/akun").data
    assert operator.get("/api/v1/dashboard").status_code == 401
    assert admin.post(f"{base}/aktifkan", data=admin_form).status_code == 302
    assert sign_in(operator, "operator", "secure-test-operator").status_code == 302

    assert b"Edit akun Pengurus" in admin.get(f"{base}/edit").data
    assert admin.post(f"{base}/edit", data={**admin_form, "username": "admin-test"}).status_code == 409
    assert admin.post(f"{base}/edit", data={**admin_form, "username": "operator-baru"}).status_code == 302
    assert sign_in(app.test_client(), "operator-baru", "secure-test-operator").status_code == 302
    assert admin.post(f"{base}/edit", data={
        **admin_form, "username": "operator-baru", "password": "secure-new-password",
    }).status_code == 302
    assert operator.get("/api/v1/dashboard").status_code == 401
    assert sign_in(operator, "operator-baru", "secure-test-operator").status_code == 401
    assert sign_in(operator, "operator-baru", "secure-new-password").status_code == 302

    assert b"Hapus akun" in admin.get(f"{base}/hapus").data
    assert admin.post(f"{base}/hapus", data=admin_form).status_code == 400
    assert operator.get("/api/v1/dashboard").status_code == 200
    assert admin.post(f"{base}/hapus", data={**admin_form, "confirm_delete": "yes"}).status_code == 302
    with app.app_context():
        assert db.session.get(UserAccount, account_id) is None
        assert db.session.query(UserSession).filter_by(akun_id=account_id).count() == 0
    assert operator.get("/api/v1/dashboard").status_code == 401
    assert admin.get("/api/v1/dashboard").status_code == 200


def test_pengurus_operational_access_and_deactivation(app, role_clients, category_ids):
    admin, operator = role_clients
    assert operator.get("/akun").status_code == 403
    for path in ["/api/v1/dashboard", "/api/v1/weekly-targets", "/api/v1/analytics/probability",
                 "/api/v1/reports/summary", "/api/v1/categories", "/api/v1/customers"]:
        assert operator.get(path).status_code == 200, path
    assert set(operator.get("/api/v1/modal").json["data"]) == {"sisa", "level"}

    for method, path in [
        ("PUT", "/api/v1/modal"), ("PUT", "/api/v1/weekly-targets"),
        ("POST", "/api/v1/transactions/dataset"), ("PUT", "/api/v1/transactions/1"),
        ("DELETE", "/api/v1/transactions/1"), ("DELETE", "/api/v1/customers/NS01"),
        ("POST", "/api/v1/categories"), ("PUT", "/api/v1/categories/1"),
        ("DELETE", "/api/v1/categories/1"), ("POST", "/api/v1/import/excel"),
        ("POST", "/api/v1/preview/excel"), ("GET", "/api/v1/export/excel"),
        ("GET", "/api/v1/template/excel"),
    ]:
        assert operator.open(path, method=method).status_code == 403, path

    operator_headers = {"X-CSRF-Token": form_token(operator)}
    assert operator.post("/api/v1/customers", json={"kode": "NS55", "nama": "Nasabah Baru"},
                         headers=operator_headers).status_code == 201
    assert operator.put("/api/v1/customers/NS55", json={"nama": "Nama Baru"},
                        headers=operator_headers).status_code == 200
    deposit = {"id_transaksi": "RBAC01", "tanggal": "2026-12-01", "kode_nasabah": "NS01",
               "items": [{"kategori_id": category_ids["Plastik"], "berat_kg": 1}]}
    assert operator.post("/api/v1/transactions", json=deposit, headers=operator_headers).status_code == 201
    admin_headers = {"X-CSRF-Token": form_token(admin)}
    assert admin.put("/api/v1/modal", json={"jumlah": 3000}, headers=admin_headers).status_code == 200
    deposit["id_transaksi"] = "RBAC02"
    assert operator.post("/api/v1/transactions", json=deposit, headers=operator_headers).status_code == 400
    assert admin.post("/api/v1/transactions", json=deposit, headers=admin_headers).status_code == 400

    with app.app_context():
        account_id = db.session.query(UserAccount).filter_by(username="operator").one().id
    assert admin.post(f"/akun/{account_id}/nonaktifkan",
                      data={"csrf_token": form_token(admin)}).status_code == 302
    with app.app_context():
        assert db.session.query(UserSession).filter_by(akun_id=account_id).count() == 0
    assert operator.get("/api/v1/dashboard").status_code == 401
    assert sign_in(operator, "operator", "secure-test-operator").status_code == 401
