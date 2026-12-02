import os, sys, tempfile, pytest
from pathlib import Path
from unittest.mock import patch

workspace = tempfile.TemporaryDirectory(prefix="paladar-tests-")
test_url = "sqlite:///" + (Path(workspace.name) / "tests.db").as_posix()
os.environ.update(DATABASE_URL=test_url, DEMO_MODE="1", APP_ENV="test", APP_SECRET="test-secret")
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
with patch("secrets.token_urlsafe", return_value="TestPass123"):
    import app.seed
from app.db import engine
from fastapi.testclient import TestClient
from app.main import app

def pytest_sessionfinish(session, exitstatus):
    engine.dispose()
    workspace.cleanup()

def client(role):
    c = TestClient(app); r = c.post("/api/v1/auth/login", json={"username": role, "password": "TestPass123"}); assert r.status_code == 200, r.text; return c
@pytest.fixture(scope="session")
def admin(): return client("admin")
@pytest.fixture(scope="session")
def gerente(): return client("gerente")
@pytest.fixture(scope="session")
def cajero(): return client("cajero")
@pytest.fixture(scope="session")
def cocina(): return client("cocina")
def stock(c): return {i["name"]: i["balance"] for i in c.get("/api/v1/inventory").json()}
def H(k): return {"Idempotency-Key": k}
