from fastapi.testclient import TestClient

from app.api.routes import retrieval_service
from app.core.database import database
from app.main import app


class FakeDatabase:
    async def command(self, _: str) -> dict:
        return {"ok": 1}


def test_query_returns_503_when_dependency_fails() -> None:
    async def fake_connect() -> None:
        database.db = FakeDatabase()

    async def fake_disconnect() -> None:
        database.db = None

    async def fake_answer_question(*args, **kwargs) -> dict:
        raise RuntimeError("llm provider indisponível")

    original_connect = database.connect
    original_disconnect = database.disconnect
    original_db = database.db
    original_answer_question = retrieval_service.answer_question

    database.connect = fake_connect
    database.disconnect = fake_disconnect
    retrieval_service.answer_question = fake_answer_question

    with TestClient(app) as client:
        response = client.post(
            "/query",
            json={"question": "teste", "top_k": 3},
        )

    database.connect = original_connect
    database.disconnect = original_disconnect
    database.db = original_db
    retrieval_service.answer_question = original_answer_question

    assert response.status_code == 503
    assert "Falha de dependência durante consulta" in response.json()["detail"]
