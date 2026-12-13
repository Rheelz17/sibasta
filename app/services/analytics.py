from sqlalchemy import case, distinct, func, select

from ..extensions import begin_read, db
from ..models import Category, Customer, Transaction as Tx, TransactionDetail as Detail
from .capital_service import get_status


def period_start(column, granularity):
    if granularity == "month":
        return func.date(column, "start of month")
    return func.date(column, "-6 days", "weekday 1")


def filtered_details(start_date=None, end_date=None):
    conditions = []
    if start_date:
        conditions.append(Tx.tanggal >= start_date)
    if end_date:
        conditions.append(Tx.tanggal <= end_date)
    return (select(Tx.id.label("tx"), Tx.id_transaksi, Tx.tanggal, Tx.kode_nasabah,
                   Detail.id.label("detail_id"), Detail.kategori_id,
                   Detail.berat_kg, Detail.harga_per_kg)
            .join_from(Detail, Tx).where(*conditions).cte("setoran"))


def records(query):
    return [dict(row) for row in db.session.execute(query).mappings()]


def composition(data, metric):
    d = data.c
    categories = records(select(
        Category.id.label("kategori_id"), Category.nama, Category.warna,
        func.sum(d.berat_kg).label("total_berat_kg"), func.count().label("jumlah_detail"),
        func.count(distinct(d.tx)).label("jumlah_transaksi"),
        func.sum(d.berat_kg * d.harga_per_kg).label("estimasi_nilai_kotor"),
    ).join_from(data, Category, Category.id == d.kategori_id).group_by(Category.id).order_by(Category.nama))
    field = {"weight": "total_berat_kg", "count": "jumlah_detail"}[metric]
    total = sum(c[field] for c in categories)
    for category in categories:
        category["value"] = category[field]
        category["share_percent"] = 100 * category[field] / total if total else 0
    return sorted(categories, key=lambda c: -c["value"])


def trends(data, granularity, limit=None, breakdown=False):
    d = data.c
    period = period_start(d.tanggal, granularity)
    query = select(period.label("period_start"), func.sum(d.berat_kg).label("total_berat_kg"),
                   func.count(distinct(d.tx)).label("jumlah_transaksi"),
                   func.count(distinct(d.kode_nasabah)).label("nasabah_aktif")).group_by(period)
    points = records(query.order_by(period.desc()).limit(limit))[::-1]
    months = "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split()
    by_period = {point["period_start"]: point for point in points}
    for point in points:
        year, month, day = point["period_start"].split("-")
        label = f"{months[int(month) - 1]} {year}"
        point["label"] = label if granularity == "month" else f"{int(day)} {label}"
        if breakdown:
            point.update(berat_kategori={}, kategori_dominan=None)

    if breakdown and points:
        weight = func.sum(d.berat_kg)
        totals = (
            select(period, d.kategori_id, Category.nama, weight)
            .join_from(data, Category, Category.id == d.kategori_id)
            .where(period.in_(by_period))
            .group_by(period, d.kategori_id)
            .order_by(period, weight.desc(), Category.nama)
        )
        for start, category_id, name, total_weight in db.session.execute(totals):
            point = by_period[start]
            point["berat_kategori"][category_id] = total_weight
            if point["kategori_dominan"] is None:
                point["kategori_dominan"] = name

    return points


def dashboard(data, *, include_monthly=True):
    # sqlite3's legacy transaction mode does not start a read transaction on SELECT.
    # All cards and series must see the same snapshot during a concurrent import.
    begin_read()
    d = data.c
    summary = records(select(
        func.coalesce(func.sum(d.berat_kg), 0).label("total_berat_kg"),
        func.count(distinct(d.tx)).label("jumlah_transaksi"),
        func.count(d.detail_id).label("jumlah_rincian"),
        func.count(d.harga_per_kg).label("rincian_berharga"),
        func.count(distinct(d.kode_nasabah)).label("nasabah_aktif"),
        func.sum(d.berat_kg * d.harga_per_kg).label("estimasi_nilai_kotor"),
        func.coalesce(func.sum(case((d.harga_per_kg.is_not(None), d.berat_kg), else_=0)), 0)
        .label("berat_dengan_harga"),
    ))[0]
    categories = composition(data, "weight")
    capital = get_status()
    weight = func.sum(d.berat_kg)
    top = select(Customer.kode, Customer.nama, weight.label("berat_kg")).join_from(
        data, Customer, Customer.kode == d.kode_nasabah
    ).group_by(Customer.kode).order_by(weight.desc(), Customer.kode).limit(5)
    return {
        **summary, "kategori_dominan": categories[0]["nama"] if categories else None,
        "modal_tersedia": capital["sisa"],
        "status_modal": capital["level"],
        "kategori": categories, "mingguan": trends(data, "week", breakdown=True),
        "penyetor_terbanyak": records(top),
        **({"bulanan": trends(data, "month", breakdown=True)} if include_monthly else {}),
        "nasabah_terdaftar_aktif": db.session.scalar(select(func.count()).select_from(Customer)
                                                     .where(Customer.status == "Aktif")),
    }
