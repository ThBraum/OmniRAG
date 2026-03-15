import sys
from pathlib import Path

# Adiciona o backend ao path para que pytest encontre app/
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app.main import app
from app.core.database import database


class FakeDatabase:
    async def command(self, _: str) -> dict:
        return {"ok": 1}


def test_health_endpoint() -> None:
    async def fake_connect() -> None:
        database.db = FakeDatabase()

    async def fake_disconnect() -> None:
        database.db = None

    original_connect = database.connect
    original_disconnect = database.disconnect
    original_db = database.db
    database.connect = fake_connect
    database.disconnect = fake_disconnect

    with TestClient(app) as client:
        response = client.get("/health")

    database.connect = original_connect
    database.disconnect = original_disconnect
    database.db = original_db

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
