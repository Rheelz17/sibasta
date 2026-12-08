from flask import Blueprint, jsonify
from sqlalchemy import select

from ..extensions import db
from ..models import Customer


bp = Blueprint("customers", __name__, url_prefix="/api/v1")


@bp.get("/customers")
def get_customers():
    customers = db.session.scalars(select(Customer).order_by(Customer.kode))
    return jsonify(success=True, data=[{
        "kode": customer.kode,
        "nama": customer.nama,
        "alamat": customer.alamat,
        "telepon": customer.telepon,
        "status": customer.status,
        "perlu_dilengkapi": bool(customer.perlu_dilengkapi),
    } for customer in customers])
