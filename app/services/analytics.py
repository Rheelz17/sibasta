from sqlalchemy import case, distinct, func, select

from ..extensions import db
from ..models import Category, Customer, Transaction as Tx, TransactionDetail as Detail


def period_start(column, granularity):
    if granularity == "month":
        return func.date(column, "start of month")
    return func.date(column, "-6 days", "weekday 1")


def filtered_details(start_date, end_date, weeks):
    conditions = []
    if start_date:
        conditions.append(Tx.tanggal >= start_date)
    if end_date:
        conditions.append(Tx.tanggal <= end_date)
    if weeks:
        week = period_start(Tx.tanggal, "week")
        latest = select(week).where(*conditions).distinct().order_by(week.desc()).limit(weeks)
        conditions.append(week.in_(latest))
    return (select(Tx.id.label("tx"), Tx.tanggal, Tx.kode_nasabah, Detail.kategori_id,
                   Detail.berat_kg, Detail.jumlah_unit, Detail.harga_per_kg)
            .join_from(Detail, Tx).where(*conditions).cte("setoran"))


def records(query):
    return [dict(row) for row in db.session.execute(query).mappings()]


def composition(data, metric):
    d = data.c
    categories = records(select(
        Category.id.label("kategori_id"), Category.nama, Category.warna,
        func.sum(d.berat_kg).label("total_berat_kg"), func.count().label("jumlah_detail"),
        func.count(distinct(d.tx)).label("jumlah_transaksi"),
        func.coalesce(func.sum(d.jumlah_unit), 0).label("jumlah_unit"),
        func.sum(d.berat_kg * d.harga_per_kg).label("estimasi_nilai_kotor"),
    ).join_from(data, Category, Category.id == d.kategori_id).group_by(Category.id).order_by(Category.nama))
    field = {"weight": "total_berat_kg", "count": "jumlah_detail", "units": "jumlah_unit"}[metric]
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
    by_period = {}
    for point in points:
        year, month, day = point["period_start"].split("-")
        label = f"{months[int(month) - 1]} {year}"
        point["label"] = label if granularity == "month" else f"{int(day)} {label}"
        if breakdown:
            point["berat_kategori"] = {}
            by_period[point["period_start"]] = point["berat_kategori"]
    if breakdown:
        totals = select(period, d.kategori_id, func.sum(d.berat_kg)).group_by(period, d.kategori_id)
        for start, category_id, weight in db.session.execute(totals):
            by_period[start][category_id] = weight
    return points


def dashboard(data):
    # sqlite3's legacy transaction mode does not start a read transaction on SELECT.
    # All cards and series must see the same snapshot during a concurrent import.
    connection = db.session.connection()
    if not connection.connection.driver_connection.in_transaction:
        connection.exec_driver_sql("BEGIN")
    d = data.c
    summary = records(select(
        func.coalesce(func.sum(d.berat_kg), 0).label("total_berat_kg"),
        func.count(distinct(d.tx)).label("jumlah_transaksi"),
        func.count(distinct(d.kode_nasabah)).label("nasabah_aktif"),
        func.sum(d.berat_kg * d.harga_per_kg).label("estimasi_nilai_kotor"),
        func.coalesce(func.sum(case((d.harga_per_kg.is_not(None), d.berat_kg), else_=0)), 0)
        .label("berat_dengan_harga"),
    ))[0]
    categories = composition(data, "weight")
    weight = func.sum(d.berat_kg)
    top = select(Customer.kode, Customer.nama, weight.label("berat_kg")).join_from(
        data, Customer, Customer.kode == d.kode_nasabah
    ).group_by(Customer.kode).order_by(weight.desc(), Customer.kode).limit(5)
    balance = select(func.sum(Detail.berat_kg * Detail.harga_per_kg)).join_from(
        Detail, Tx).where(Tx.kode_nasabah.is_not(None))
    return {
        **summary, "kategori_dominan": categories[0]["nama"] if categories else None,
        "kategori": categories, "mingguan": trends(data, "week", breakdown=True),
        "bulanan": trends(data, "month", breakdown=True), "penyetor_terbanyak": records(top),
        "nasabah_terdaftar_aktif": db.session.scalar(select(func.count()).select_from(Customer)
                                                     .where(Customer.status == "Aktif")),
        "saldo_nasabah": db.session.scalar(balance) or 0,
    }
