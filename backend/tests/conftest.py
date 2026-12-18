import os

os.environ.setdefault("SMARTPAC_DATABASE_URL", "postgresql+psycopg://smartpac:smartpac@localhost:5432/smartpac_test")

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import engine


@pytest.fixture(scope="session", autouse=True)
def database():
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    command.upgrade(Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini")), "head")
    from app import seed
    seed.main()
    yield


@pytest.fixture
def client():
    from app.main import app
    return TestClient(app)


def login(client, username):
    r = client.post("/api/auth/login", data={"username": username, "password": "demo-password"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def anesth(client):
    return login(client, "anesth")


@pytest.fixture
def nurse(client):
    return login(client, "nurse")


@pytest.fixture
def resident(client):
    return login(client, "resident")
