import pytest
from fastapi.testclient import TestClient

from agent import api, model
from backend import seed
from backend.main import app


@pytest.fixture(autouse=True)
def backend(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAIMS_DB", str(tmp_path / "claims.db"))
    seed.seed()
    monkeypatch.setattr(api, "backend", lambda: TestClient(app))
    monkeypatch.setattr(model, "RETRY_DELAY", 0.0)
    return TestClient(app)
