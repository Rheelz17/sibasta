from .extensions import db


class UserAccount(db.Model):
    __tablename__ = "akun_pengguna"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.Text(collation="NOCASE"), nullable=False, unique=True)
    password_hash = db.Column(db.Text, nullable=False)
    role = db.Column(db.Text, nullable=False)
    aktif = db.Column(db.Integer, nullable=False, default=1, server_default=db.text("1"))

    __table_args__ = (
        db.CheckConstraint("role IN ('admin', 'pengurus')"),
        db.CheckConstraint("aktif IN (0, 1)"),
        {"sqlite_autoincrement": True},
    )


class UserSession(db.Model):
    __tablename__ = "sesi_pengguna"

    token_hash = db.Column(db.Text, primary_key=True, nullable=False)
    akun_id = db.Column(db.Integer, db.ForeignKey("akun_pengguna.id", ondelete="CASCADE"), nullable=False)
    expires_at = db.Column(db.Integer, nullable=False)

    __table_args__ = (
        db.Index("idx_sesi_pengguna_akun", "akun_id"),
        db.Index("idx_sesi_pengguna_kedaluwarsa", "expires_at"),
    )


class SchemaMeta(db.Model):
    """Metadata versi skema database SIBASTA."""

    __tablename__ = "schema_meta"

    key = db.Column(
        db.Text,
        primary_key=True
    )

    value = db.Column(
        db.Text,
        nullable=False
    )


class Category(db.Model):
    """Master kategori sampah."""

    __tablename__ = "kategori_sampah"

    id = db.Column(
        db.Integer,
        primary_key=True,
        autoincrement=True
    )

    nama = db.Column(
        db.Text(collation="NOCASE"),
        nullable=False,
        unique=True
    )

    harga_default_per_kg = db.Column(
        db.Integer,
        nullable=True
    )

    target_mingguan_kg = db.Column(db.Numeric(asdecimal=False), nullable=True)

    warna = db.Column(
        db.Text,
        nullable=False,
        server_default=db.text("'#89968e'")
    )

    aktif = db.Column(
        db.Integer,
        nullable=False,
        default=1,
        server_default=db.text("1")
    )

    created_at = db.Column(
        db.Text,
        nullable=False,
        server_default=db.text("CURRENT_TIMESTAMP")
    )

    # Relasi satu kategori ke banyak detail transaksi.
    # Foreign key RESTRICT akan mencegah kategori yang
    # telah digunakan dihapus.
    details = db.relationship(
        "TransactionDetail",
        back_populates="category",
        passive_deletes="all"
    )

    __table_args__ = (
        db.CheckConstraint("target_mingguan_kg BETWEEN 0 AND 1000000000"),
        db.CheckConstraint(
            "harga_default_per_kg IS NULL OR "
            "harga_default_per_kg BETWEEN 0 AND 10000000"
        ),
        db.CheckConstraint(
            "aktif IN (0, 1)"
        ),
    )


class Customer(db.Model):
    """Master nasabah dan status kelengkapan profil."""

    __tablename__ = "nasabah"

    kode = db.Column(db.Text, primary_key=True)
    nama = db.Column(db.Text, nullable=False)
    alamat = db.Column(db.Text, nullable=False, server_default=db.text("''"))
    telepon = db.Column(db.Text, nullable=False, server_default=db.text("''"))
    status = db.Column(db.Text, nullable=False, server_default=db.text("'Aktif'"))
    perlu_dilengkapi = db.Column(db.Integer, nullable=False, server_default=db.text("0"))

    __table_args__ = (
        db.CheckConstraint("length(kode) BETWEEN 2 AND 20 AND kode NOT GLOB '*[^A-Z0-9_-]*'"),
        db.CheckConstraint("length(trim(nama)) > 0"),
        db.CheckConstraint("status IN ('Aktif', 'Nonaktif')"),
        db.CheckConstraint("perlu_dilengkapi IN (0, 1)"),
    )


class Transaction(db.Model):
    """Header transaksi setoran sampah."""

    __tablename__ = "transaksi"

    id = db.Column(
        db.Integer,
        primary_key=True,
        autoincrement=True
    )

    id_transaksi = db.Column(
        db.Text,
        nullable=False,
        unique=True
    )

    tanggal = db.Column(
        db.Text,
        nullable=False
    )

    kode_nasabah = db.Column(
        db.Text,
        db.ForeignKey("nasabah.kode", ondelete="RESTRICT"),
        nullable=True
    )

    sumber = db.Column(
        db.Text,
        nullable=False,
        default="manual",
        server_default=db.text("'manual'")
    )

    created_at = db.Column(
        db.Text,
        nullable=False,
        server_default=db.text("CURRENT_TIMESTAMP")
    )

    updated_at = db.Column(
        db.Text,
        nullable=False,
        server_default=db.text("CURRENT_TIMESTAMP"),
        onupdate=db.func.current_timestamp()
    )

    customer = db.relationship("Customer")

    # Satu transaksi memiliki banyak detail.
    # Jika transaksi dihapus, seluruh detail ikut terhapus.
    details = db.relationship(
        "TransactionDetail",
        back_populates="transaction",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="TransactionDetail.id"
    )

    __table_args__ = (
        db.CheckConstraint(
            "length(id_transaksi) BETWEEN 2 AND 20"
        ),
        db.CheckConstraint(
            "id_transaksi NOT GLOB '*[^A-Z0-9_-]*'"
        ),
        db.CheckConstraint(
            "tanggal GLOB "
            "'[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'"
        ),
        db.CheckConstraint(
            "kode_nasabah IS NULL OR "
            "length(kode_nasabah) BETWEEN 2 AND 20"
        ),
        db.CheckConstraint(
            "kode_nasabah IS NULL OR "
            "kode_nasabah NOT GLOB '*[^A-Z0-9_-]*'"
        ),
        db.CheckConstraint(
            "sumber IN ('manual', 'csv', 'excel', 'contoh')"
        ),

        db.Index(
            "idx_transaksi_tanggal",
            "tanggal"
        ),

        db.Index(
            "idx_transaksi_kode_nasabah",
            "kode_nasabah"
        ),
    )


class TransactionDetail(db.Model):
    """Rincian kategori dalam satu transaksi."""

    __tablename__ = "detail_transaksi"

    id = db.Column(
        db.Integer,
        primary_key=True,
        autoincrement=True
    )

    transaksi_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "transaksi.id",
            ondelete="CASCADE"
        ),
        nullable=False
    )

    kategori_id = db.Column(
        db.Integer,
        db.ForeignKey(
            "kategori_sampah.id",
            ondelete="RESTRICT"
        ),
        nullable=False
    )

    berat_kg = db.Column(
        db.Numeric(asdecimal=False),
        nullable=False
    )

    harga_per_kg = db.Column(
        db.Integer,
        nullable=True
    )

    catatan = db.Column(
        db.Text,
        nullable=False,
        default="",
        server_default=db.text("''")
    )

    # Relasi kembali ke header transaksi.
    transaction = db.relationship(
        "Transaction",
        back_populates="details"
    )

    # Relasi kembali ke master kategori.
    category = db.relationship(
        "Category",
        back_populates="details"
    )

    __table_args__ = (
        db.UniqueConstraint(
            "transaksi_id",
            "kategori_id"
        ),

        db.CheckConstraint(
            "berat_kg > 0 AND berat_kg <= 10000"
        ),

        db.CheckConstraint(
            "harga_per_kg IS NULL OR "
            "harga_per_kg BETWEEN 0 AND 10000000"
        ),

        db.CheckConstraint(
            "length(catatan) <= 120"
        ),

        db.Index(
            "idx_detail_transaksi_transaksi_id",
            "transaksi_id"
        ),

        db.Index(
            "idx_detail_transaksi_kategori_id",
            "kategori_id"
        ),
    )
