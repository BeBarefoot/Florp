"""Local migrations, called under the workspace lock before starting workers."""
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect, text
from sqlmodel import SQLModel

from . import models  # noqa: F401 - register SQLModel tables

BASE = "florp_001"
RENDER_INDEX = "florp_002"
HEAD = "florp_003"


def initialize(engine):
    if engine.dialect.name != "sqlite":
        SQLModel.metadata.create_all(engine)
        return
    with engine.begin() as conn:
        if not conn.connection.driver_connection.in_transaction:
            conn.exec_driver_sql("BEGIN IMMEDIATE")
        context = MigrationContext.configure(conn)
        version = context.get_current_revision()
        if version not in (None, BASE, RENDER_INDEX, HEAD):
            raise RuntimeError("Unknown Florp schema version; use a compatible app or restore a backup.")
        if version == HEAD:
            return
        inspector = inspect(conn)
        existing = set(inspector.get_table_names()) - {"alembic_version"}
        tables = SQLModel.metadata.tables
        # Dataset workspace owns this additional table via the raw SQLite handle.
        if "revisions" in existing:
            columns = {c["name"] for c in inspector.get_columns("revisions")}
            if columns != {"case_id", "revision", "payload"}:
                raise RuntimeError("Incompatible dataset revisions table; check the workspace backup.")
            existing.remove("revisions")
        if existing - tables.keys():
            raise RuntimeError("Unknown workspace tables; check the database path before upgrading.")
        for name in existing:
            if {c["name"] for c in inspector.get_columns(name)} != set(tables[name].columns.keys()):
                raise RuntimeError(f"Incompatible {name} columns; restore a compatible workspace backup.")
        # Older installations may predate the addition of entire feature tables.
        SQLModel.metadata.create_all(conn)
        if version is None:
            conn.execute(text("CREATE TABLE IF NOT EXISTS alembic_version "
                              "(version_num VARCHAR(32) PRIMARY KEY NOT NULL)"))
            conn.execute(text("INSERT INTO alembic_version VALUES (:v)"), {"v": BASE})
        if version != RENDER_INDEX:
            Operations(context).create_index("ix_render_recovery", "scenerenderjob", ["status", "id"])
        conn.execute(text("UPDATE alembic_version SET version_num=:v"), {"v": HEAD})
