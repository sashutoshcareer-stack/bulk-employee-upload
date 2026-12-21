import os
from uuid import uuid4

import pytest

from backend.importer import connect


@pytest.fixture
def isolated_schema(monkeypatch):
    if not os.getenv("DATABASE_URL"):
        pytest.skip("Requires PostgreSQL")
    schema = "test_" + uuid4().hex
    with connect() as db:
        db.execute(f"CREATE SCHEMA {schema}")
    try:
        with monkeypatch.context() as env:
            env.setenv("PGOPTIONS", f"-c search_path={schema}")
            with connect() as db:
                assert (
                    db.execute("SELECT current_schema() AS name").fetchone()["name"]
                    == schema
                )
            yield
    finally:
        with connect() as db:
            db.execute(f"DROP SCHEMA {schema} CASCADE")
