import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.ai import reserve_usage
from app.models import User, AIUsage
from app.database import settings
import pytest
from sqlalchemy import create_engine, inspect, text
from app.migrate import migrate, legacy_metadata


@pytest.fixture(
    params=["sqlite", "postgres"] if os.environ.get("TEST_POSTGRES_URL") else ["sqlite"]
)
def migration_engine(request, tmp_path):
    if request.param == "sqlite":
        engine = create_engine(f"sqlite:///{tmp_path / 'isolated.db'}")
        yield engine
        engine.dispose()
    else:
        # Explicit opt-in URL for a disposable database; never DATABASE_URL.
        url = os.environ["TEST_POSTGRES_URL"]
        schema = "test_" + uuid.uuid4().hex
        admin = create_engine(url)
        with admin.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
        yield engine
        engine.dispose()
        # Keep isolated schemas for inspection; dispose of the whole test container externally.
        admin.dispose()


def test_empty_database_and_idempotence(migration_engine):
    migrate(migration_engine)
    migrate(migration_engine)
    assert {"users", "posts", "comments", "ai_usage", "alembic_version"} == set(
        inspect(migration_engine).get_table_names()
    )
    with migration_engine.connect() as connection:
        assert (
            connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
            == "0002_phase2"
        )


def test_legacy_baseline_preserves_records(migration_engine):
    legacy_metadata().create_all(migration_engine)
    with migration_engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (id,name,email,password_hash,role) VALUES (1,'Legacy','legacy@example.com','unchanged-hash','member')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO posts (id,user_id,title,content,created_at) VALUES (1,1,'Legacy post','<b>literal old content</b>',CURRENT_TIMESTAMP)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO comments (id,post_id,user_id,content,created_at) VALUES (1,1,1,'Preserved reply',CURRENT_TIMESTAMP)"
            )
        )
    migrate(migration_engine)
    with migration_engine.connect() as connection:
        assert connection.execute(
            text("SELECT content,content_format FROM posts")
        ).one() == ("<b>literal old content</b>", "plain")
        assert (
            connection.execute(text("SELECT password_hash FROM users")).scalar_one()
            == "unchanged-hash"
        )
        assert (
            connection.execute(text("SELECT content FROM comments")).scalar_one()
            == "Preserved reply"
        )


@pytest.mark.parametrize("drift", ["missing-table", "extra-column", "missing-unique"])
def test_schema_drift_refuses_baseline(migration_engine, drift):
    metadata = legacy_metadata()
    if drift == "missing-table":
        metadata.remove(metadata.tables["comments"])
    if drift == "missing-unique":
        metadata.tables["users"].indexes.clear()
    metadata.create_all(migration_engine)
    if drift == "extra-column":
        with migration_engine.begin() as connection:
            connection.execute(text("ALTER TABLE users ADD COLUMN unexpected INTEGER"))
    with pytest.raises(RuntimeError):
        migrate(migration_engine)
    assert "ai_usage" not in inspect(migration_engine).get_table_names()


def test_concurrent_postgres_quota(migration_engine, monkeypatch):
    if migration_engine.dialect.name != "postgresql":
        pytest.skip("Row-lock concurrency requires PostgreSQL")
    migrate(migration_engine)
    with Session(migration_engine) as db:
        user = User(
            name="Quota Test", email="quota@example.com", password_hash="test-only"
        )
        db.add(user)
        db.commit()
        user_id = user.id
    monkeypatch.setattr(settings, "ai_requests_per_minute", 1)

    def reserve(_):
        with Session(migration_engine) as db:
            try:
                reserve_usage(db, user_id, 4)
                return 200
            except HTTPException as error:
                return error.status_code

    with ThreadPoolExecutor(max_workers=4) as executor:
        outcomes = list(executor.map(reserve, range(4)))
    assert sorted(outcomes) == [200, 429, 429, 429]
    with Session(migration_engine) as db:
        assert db.get(AIUsage, user_id).daily_requests == 1
