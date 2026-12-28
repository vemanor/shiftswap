"""Setup shared by every test. pytest finds this file by its name.

Each test starts with empty tables, so tests never depend on each other or on their order.
"""
import os

import pytest

# Tests erase data, so they always use a separate database.
TEST_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://postgres:postgres@localhost:15432/shifts_test"
)
assert "shifts_test" in TEST_URL, "Refusing to run tests on a database not named shifts_test"
os.environ["DATABASE_URL"] = TEST_URL

from fastapi.testclient import TestClient

from app.db import connect, create_tables
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def tables():
    create_tables()


@pytest.fixture(autouse=True)
def people():
    """Start each test with empty tables and four people."""
    with connect() as conn:
        conn.execute("TRUNCATE users, shifts, swap_requests RESTART IDENTITY CASCADE")
        ids = {}
        for name in ("ana", "ben", "cy", "mia"):
            role = "manager" if name == "mia" else "worker"
            row = conn.execute(
                "INSERT INTO users (name, email, role) VALUES (%s, %s, %s) RETURNING id",
                (name, f"{name}@example.com", role),
            ).fetchone()
            ids[name] = row["id"]
    return ids


@pytest.fixture
def post(people):
    client = TestClient(app)
    return lambda who, path, **kw: client.post(path, headers={"X-User-Id": str(people[who])}, **kw)


@pytest.fixture
def get(people):
    client = TestClient(app)
    return lambda who, path: client.get(path, headers={"X-User-Id": str(people[who])})


@pytest.fixture
def make_shift(post, people):
    def make(who, start=9, end=12):
        body = {
            "assignee_id": people[who],
            "location": "Library desk",
            "starts_at": f"2027-02-01T{start:02}:00:00-05:00",
            "ends_at": f"2027-02-01T{end:02}:00:00-05:00",
        }
        return post("mia", "/shifts", json=body)
    return make


@pytest.fixture
def swap(make_shift, post):
    """Ana has a 9-12 shift and has asked for someone to take it."""
    shift = make_shift("ana").json()
    return post("ana", f"/shifts/{shift['id']}/swap-requests").json()
