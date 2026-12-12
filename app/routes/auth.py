import re
import secrets
from collections import OrderedDict
from hashlib import sha256
from threading import Lock
from time import monotonic, time

import click
from flask import Blueprint, abort, current_app, g, jsonify, redirect, render_template, request, session, url_for
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import begin_write, db
from ..models import UserAccount, UserSession
from .pages import render_main

bp = Blueprint("auth", __name__)

PUBLIC_ENDPOINTS = {"static", "auth.login", "health.health_check"}
PENGURUS_ENDPOINTS = {
    "pages.index", "auth.logout",
    "analytics.dashboard", "analytics.composition", "analytics.trends", "analytics.descriptive",
    "analytics.get_weekly_targets", "analytics.get_actual_achievement",
    "analytics.probability", "analytics.probability_target",
    "analytics.probability_conditional", "analytics.probability_binomial",
    "reports.get_report_summary",
    "transactions.show_modal", "transactions.list_transactions", "transactions.next_transaction_code",
    "transactions.show_transaction", "transactions.store_transaction",
    "customers.list_customers", "customers.next_customer_code", "customers.show_customer",
    "customers.customer_history", "customers.store_customer", "customers.edit_customer",
    "categories.list_categories", "categories.show_category",
}
ADMIN_ENDPOINTS = {
    "auth.accounts", "auth.edit_account", "auth.activate_account", "auth.deactivate_account", "auth.delete_account",
    "analytics.save_weekly_targets", "transactions.save_modal", "transactions.edit_transaction",
    "transactions.remove_transaction", "transactions.change_dataset",
    "customers.remove_customer", "categories.store_category", "categories.edit_category",
    "categories.remove_category", "csv_io.import_excel", "csv_io.download_excel_template",
    "csv_io.export_excel",
}
PASSWORD_HASH_METHOD = "scrypt:32768:8:3"
DUMMY_PASSWORD_HASH = generate_password_hash(secrets.token_urlsafe(32), method=PASSWORD_HASH_METHOD)


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def api_error(status, code, message):
    return jsonify(success=False, error={"code": code, "message": message, "details": []}), status


def session_digest(token):
    return sha256(token.encode("utf-8")).hexdigest()


def issue_user_session(account_id):
    token = secrets.token_urlsafe(32)
    now = int(time())
    db.session.execute(delete(UserSession).where(UserSession.expires_at <= now))
    db.session.add(UserSession(
        token_hash=session_digest(token),
        akun_id=account_id,
        expires_at=now + int(current_app.permanent_session_lifetime.total_seconds()),
    ))
    return token


def check_access():
    endpoint = request.endpoint
    if endpoint is None or endpoint in {"static", "health.health_check"}:
        return None

    token = session.get("session_token")
    g.account = None
    if isinstance(token, str):
        g.session_digest = session_digest(token)
        g.account = db.session.scalar(
            select(UserAccount).join(UserSession, UserSession.akun_id == UserAccount.id).where(
                UserSession.token_hash == g.session_digest,
                UserSession.expires_at > int(time()),
                UserAccount.aktif == 1,
            )
        )
    if g.account is None and (token is not None or "user_id" in session):
        session.clear()

    api = request.path.startswith("/api/v1/")
    if endpoint not in PUBLIC_ENDPOINTS:
        if g.account is None:
            if api:
                return api_error(401, "LOGIN_REQUIRED", "Silakan masuk kembali.")
            return redirect(url_for("auth.login"))
        allowed = endpoint in PENGURUS_ENDPOINTS or (
            g.account.role == "admin" and endpoint in ADMIN_ENDPOINTS
        )
        if not allowed:
            if api:
                return api_error(403, "FORBIDDEN", "Akun ini tidak memiliki izin untuk tindakan tersebut.")
            abort(403)

    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        supplied = request.headers.get("X-CSRF-Token") if api else request.form.get("csrf_token")
        expected = session.get("csrf_token")
        if not supplied or not expected or not secrets.compare_digest(supplied.encode(), expected.encode()):
            if api:
                return api_error(400, "INVALID_CSRF", "Sesi formulir tidak valid. Muat ulang halaman.")
            abort(400, description="Sesi formulir tidak valid. Muat ulang halaman.")
    return None


def normalize_username(username):
    username = username.strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]{2,31}", username):
        raise ValueError("Nama pengguna harus 3–32 karakter dan hanya boleh berisi huruf, angka, titik, garis bawah, atau tanda hubung.")
    return username


def hash_password(password):
    if not 12 <= len(password) <= 128:
        raise ValueError("Kata sandi harus berisi 12–128 karakter.")
    return generate_password_hash(password, method=PASSWORD_HASH_METHOD)


def account_from_credentials(username, password, role):
    return UserAccount(
        username=normalize_username(username), password_hash=hash_password(password), role=role
    )


def prompt_admin_in_dialog(username):
    try:
        from tkinter import Tk, TclError, simpledialog
    except ImportError as exc:
        raise click.ClickException("Dialog memerlukan Tkinter pada instalasi Python ini.") from exc
    try:
        window = Tk()
    except TclError as exc:
        raise click.ClickException("Dialog gagal dibuka. Jalankan perintah dari desktop Windows.") from exc
    window.withdraw()
    window.attributes("-topmost", True)
    try:
        title = "SIBASTA · Buat akun Admin"
        if username is None:
            username = simpledialog.askstring(title, "Nama pengguna Admin", parent=window)
        if username is None:
            raise click.Abort()
        password = simpledialog.askstring(title, "Kata sandi Admin (minimal 12 karakter)", show="*", parent=window)
        if password is None:
            raise click.Abort()
        confirmation = simpledialog.askstring(title, "Ketik ulang kata sandi", show="*", parent=window)
        if confirmation is None:
            raise click.Abort()
        if password != confirmation:
            raise click.ClickException("Kata sandi tidak cocok. Jalankan perintah lagi.")
        return username, password
    finally:
        window.destroy()


def can_attempt_login(address):
    attempts, lock = current_app.extensions["login_attempts"]
    now = monotonic()
    with lock:
        recent = [timestamp for timestamp in attempts.get(address, []) if now - timestamp < 60]
        if len(recent) >= 8:
            return False
        attempts[address] = [*recent, now]
        attempts.move_to_end(address)
        if len(attempts) > 1024:
            attempts.popitem(last=False)
    return True


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.account is not None:
        return redirect(url_for("pages.index"))
    if request.method == "GET":
        return render_template("auth/login.html")
    address = request.remote_addr
    if not can_attempt_login(address):
        return render_template("auth/login.html", error="Terlalu banyak percobaan. Coba lagi dalam satu menit."), 429
    username = request.form.get("username", "").strip().lower()
    password = request.form.get("password", "")
    account = db.session.scalar(select(UserAccount).where(UserAccount.username == username))
    hash_value = account.password_hash if account else DUMMY_PASSWORD_HASH
    valid = len(password) <= 128 and check_password_hash(hash_value, password)
    if not valid or not account or not account.aktif:
        return render_template("auth/login.html", error="Nama pengguna atau kata sandi tidak cocok.", username=username), 401

    begin_write()
    # Pastikan akun dan kredensial masih berlaku setelah mengambil kunci penulisan.
    account = db.session.scalar(
        select(UserAccount).where(UserAccount.id == account.id).execution_options(populate_existing=True)
    )
    if account is None or not account.aktif or account.username.lower() != username or account.password_hash != hash_value:
        db.session.rollback()
        return render_template("auth/login.html", error="Nama pengguna atau kata sandi tidak cocok.", username=username), 401
    token = issue_user_session(account.id)
    db.session.commit()

    attempts, lock = current_app.extensions["login_attempts"]
    with lock:
        attempts.pop(address, None)
    session.clear()
    session["session_token"] = token
    session.permanent = True
    csrf_token()
    return redirect(url_for("pages.index"))


@bp.post("/logout")
def logout():
    db.session.execute(delete(UserSession).where(UserSession.token_hash == g.session_digest))
    db.session.commit()
    session.clear()
    return redirect(url_for("auth.login"))


@bp.route("/akun", methods=["GET", "POST"])
def accounts():
    error = None
    status = 200
    if request.method == "POST":
        try:
            account = account_from_credentials(
                request.form.get("username", ""), request.form.get("password", ""), "pengurus"
            )
            db.session.add(account)
            db.session.commit()
            return redirect(url_for("auth.accounts", result="created"))
        except ValueError as exc:
            error, status = str(exc), 400
        except IntegrityError:
            db.session.rollback()
            error, status = "Nama pengguna sudah dipakai.", 409
    return render_main("accounts", account_error=error), status


@bp.post("/akun/<int:account_id>/nonaktifkan")
def deactivate_account(account_id):
    set_pengurus_status(account_id, active=False)
    return redirect(url_for("auth.accounts", result="disabled"))


@bp.post("/akun/<int:account_id>/aktifkan")
def activate_account(account_id):
    set_pengurus_status(account_id, active=True)
    return redirect(url_for("auth.accounts", result="enabled"))


def get_pengurus(account_id):
    account = db.session.get(UserAccount, account_id)
    if account is None or account.role != "pengurus":
        abort(404)
    return account


def revoke_account_sessions(account_id):
    db.session.execute(delete(UserSession).where(UserSession.akun_id == account_id))


def set_pengurus_status(account_id, *, active):
    begin_write()
    account = get_pengurus(account_id)
    account.aktif = int(active)
    if not active:
        revoke_account_sessions(account.id)
    db.session.commit()


@bp.route("/akun/<int:account_id>/edit", methods=["GET", "POST"])
def edit_account(account_id):
    if request.method == "GET":
        return render_main("accounts", account_edit=get_pengurus(account_id))

    username = request.form.get("username", "")
    password = request.form.get("password", "")
    try:
        username = normalize_username(username)
        new_password_hash = hash_password(password) if password else None
    except ValueError as exc:
        return render_main("accounts", account_edit=get_pengurus(account_id),
                           account_error=str(exc), account_username=username), 400

    begin_write()
    account = get_pengurus(account_id)
    account.username = username
    if new_password_hash is not None:
        account.password_hash = new_password_hash
    try:
        # Uji constraint nama pengguna sebelum mencabut sesi.
        db.session.flush()
        if new_password_hash is not None:
            revoke_account_sessions(account.id)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return render_main("accounts", account_edit=get_pengurus(account_id),
                           account_error="Nama pengguna sudah dipakai.",
                           account_username=username), 409
    return redirect(url_for("auth.accounts", result="updated"))


@bp.route("/akun/<int:account_id>/hapus", methods=["GET", "POST"])
def delete_account(account_id):
    if request.method == "GET":
        return render_main("accounts", account_delete=get_pengurus(account_id))

    if request.form.get("confirm_delete") != "yes":
        return render_main("accounts", account_delete=get_pengurus(account_id),
                           account_error="Konfirmasi penghapusan akun diperlukan."), 400
    begin_write()
    db.session.delete(get_pengurus(account_id))
    db.session.commit()
    return redirect(url_for("auth.accounts", result="deleted"))


def init_auth(app):
    app.register_blueprint(bp)
    app.before_request(check_access)
    app.jinja_env.globals["csrf_token"] = csrf_token
    app.extensions["login_attempts"] = (OrderedDict(), Lock())

    @app.after_request
    def prevent_session_page_caching(response):
        if request.endpoint not in {None, "static", "health.health_check"}:
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.cli.command("create-admin")
    @click.option("--username")
    @click.option("--dialog", is_flag=True, help="Isi nama pengguna dan kata sandi lewat dialog desktop.")
    def create_admin(username, dialog):
        """Buat akun Admin pertama setelah database dimigrasikan."""
        if dialog:
            username, password = prompt_admin_in_dialog(username)
        else:
            if username is None:
                username = click.prompt("Nama pengguna Admin")
            click.echo("Ketikan kata sandi tidak terlihat. Ketik minimal 12 karakter lalu tekan Enter.")
            password = click.prompt("Kata sandi Admin", hide_input=True, confirmation_prompt=True)
        try:
            account = account_from_credentials(username, password, "admin")
            begin_write()
            if db.session.scalar(select(UserAccount.id).where(UserAccount.role == "admin").limit(1)):
                raise click.ClickException("Akun Admin sudah tersedia.")
            db.session.add(account)
            db.session.commit()
        except ValueError as exc:
            raise click.ClickException(str(exc)) from exc
        except IntegrityError as exc:
            db.session.rollback()
            raise click.ClickException("Nama pengguna sudah dipakai.") from exc
        click.echo(f"Akun Admin {account.username} berhasil dibuat.")
