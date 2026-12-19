import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv("AI_KEYCAP_API_KEY", raising=False)
    monkeypatch.setenv("AI_MODEL_PROVIDER", "rules")
    return TestClient(app)
