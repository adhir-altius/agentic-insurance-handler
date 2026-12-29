import pytest
from fastapi.testclient import TestClient

from agent import main
from backend import seed
from backend.main import app


@pytest.fixture(autouse=True)
def backend(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAIMS_DB", str(tmp_path / "claims.db"))
    seed.seed()
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    return TestClient(app)
