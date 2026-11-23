"""Fail-closed adoption of the original create_all schema, then upgrade."""

from pathlib import Path
from alembic import command
from alembic.config import Config
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import MetaData, inspect, text
from .database import Base, engine
from . import models  # noqa: F401


def legacy_metadata():
    metadata = MetaData()
    for name in ("users", "posts", "comments"):
        Base.metadata.tables[name].to_metadata(metadata)
    posts = metadata.tables["posts"]
    posts._columns.remove(posts.c.content_format)
    return metadata


def migrate(target_engine=engine):
    root = Path(__file__).resolve().parents[1]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "alembic"))
    with target_engine.begin() as connection:
        if connection.dialect.name == "postgresql":
            connection.execute(text("SELECT pg_advisory_xact_lock(73194021)"))
            connection.execute(text("SET LOCAL lock_timeout = '10s'"))
        config.attributes["connection"] = connection
        tables = set(inspect(connection).get_table_names())
        revision = MigrationContext.configure(connection).get_current_revision()
        if revision is None and tables - {"alembic_version"}:
            metadata = legacy_metadata()
            inspector = inspect(connection)
            if tables - {"alembic_version"} != set(metadata.tables):
                raise RuntimeError(
                    "Unversioned schema has missing or unexpected tables; manual review required"
                )
            differences = compare_metadata(
                MigrationContext.configure(connection, opts={"compare_type": True}),
                metadata,
            )
            primary_keys_match = all(
                inspector.get_pk_constraint(name)["constrained_columns"] == ["id"]
                for name in metadata.tables
            )
            if differences or not primary_keys_match:
                raise RuntimeError(
                    "Legacy schema differs from the expected baseline; no changes applied"
                )
            command.stamp(config, "0001_initial")
        command.upgrade(config, "head")


if __name__ == "__main__":
    try:
        migrate()
        print("Database schema ready at 0002_phase2")
    except Exception:
        # DB driver exception strings can contain connection details.
        print(
            "Migration refused or failed. Inspect schema and connectivity; no blind stamping is allowed."
        )
        raise SystemExit(1) from None
