import os
import tempfile

# Set before the app is imported. DATABASE_URL may point at a scratch Postgres to test against it.
os.environ.update(APP_ENV="test", SECRET_KEY="t" * 40, DATA_DIR=tempfile.mkdtemp(prefix="jurispath-test-"), OPENROUTER_API_KEY="", SARVAM_API_KEY="", SENDGRID_API_KEY="",
                  APP_URL="http://testserver", ADMIN_EMAIL="admin@example.com", ADMIN_PASSWORD="admin-password-1")
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "")

import pytest
from fastapi.testclient import TestClient

from app import deps
from app.db import Base, engine
from app.main import app
from app.routers.admin import ensure_admin

STORY = ("My landlord Rajesh Kumar has not returned my security deposit of Rs. 50,000 for my flat in Pune. "
         "I moved out on 5 June 2026 and sent him photos on WhatsApp. He says the walls were damaged, which is not true.")


@pytest.fixture(autouse=True)
def fresh():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    ensure_admin()
    deps._hits.clear()


@pytest.fixture
def make_client():
    return lambda: TestClient(app)


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def case(client):
    case_id = client.post("/api/cases", json={"story": STORY}).json()["id"]
    return client.get(f"/api/cases/{case_id}").json()


def register(client, email="asha@example.com", password="long-password-1", name="Asha Rao"):
    r = client.post("/api/auth/register", json={"email": email, "password": password, "name": name})
    assert r.status_code == 201, r.text
    return r.json()
