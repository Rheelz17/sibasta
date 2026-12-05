from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate

from sqlalchemy import event
from sqlalchemy.engine import Engine

# Database ORM
db = SQLAlchemy()

# Database migration
migrate = Migrate()

@event.listens_for(Engine, "connect")
def enable_sqlite_foreign_keys(
    dbapi_connection,
    connection_record
):
    if dbapi_connection.__class__.__module__.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()