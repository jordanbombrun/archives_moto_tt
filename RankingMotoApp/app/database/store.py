"""SQLAlchemy Core, one transaction per operation, no idle connections."""
from pathlib import Path
from functools import lru_cache

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event, URL
from sqlalchemy.pool import NullPool

from .database_connection import DatabaseConnection


@lru_cache(maxsize=4)
def engine(path):
    db = create_engine(URL.create("sqlite", database=str(path)), poolclass=NullPool,
                       hide_parameters=True)

    @event.listens_for(db, "connect")
    def configure(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")

    return db


def transaction():
    return engine(DatabaseConnection._db_path).begin()


def rows(sql, *args):
    with transaction() as conn:
        return [dict(row) for row in conn.exec_driver_sql(sql, args).mappings()]


def migrate():
    cfg = Config()
    cfg.set_main_option("script_location", str(Path(__file__).parent / "migrations"))
    with transaction() as conn:
        cfg.attributes["connection"] = conn
        command.upgrade(cfg, "head")
