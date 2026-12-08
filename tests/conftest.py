"""Tests are allowed to recreate tables only in the isolated test database."""
import os
from urllib.parse import urlsplit

import pytest
from fastapi.testclient import TestClient

url = os.environ.get("TASKFLOW_TEST_DATABASE_URL", "")
if os.environ.get("TASKFLOW_TEST_DB") != "1" or urlsplit(url).path != "/taskflow_test":
    raise RuntimeError("An explicitly enabled taskflow_test database is required")
os.environ["DATABASE_URL"] = url

# Import the application only after overriding its database configuration.
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture
def db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        yield session
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client(db):
    with TestClient(app) as test_client:
        yield test_client
