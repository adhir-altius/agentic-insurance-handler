import pytest
from fastapi.testclient import TestClient

from backend import seed
from backend.main import app


@pytest.fixture(autouse=True)
def database(tmp_path, monkeypatch):
    path = tmp_path / "claims.db"
    monkeypatch.setenv("CLAIMS_DB", str(path))
    seed.seed()
    return path


@pytest.fixture
def client():
    return TestClient(app)
