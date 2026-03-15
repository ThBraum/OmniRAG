import io

import pytest
from fastapi.testclient import TestClient
from starlette.datastructures import UploadFile

from app.api.routes import ingestion_service
from app.core.database import database
from app.main import app
from app.services.document_loader import extract_text_from_upload


class FakeDatabase:
    async def command(self, _: str) -> dict:
        return {"ok": 1}


def test_upload_returns_503_when_dependency_fails() -> None:
    async def fake_connect() -> None:
        database.db = FakeDatabase()

    async def fake_disconnect() -> None:
        database.db = None

    async def fake_ingest_upload(_: UploadFile) -> dict:
        raise RuntimeError("embedding provider indisponível")

    original_connect = database.connect
    original_disconnect = database.disconnect
    original_db = database.db
    original_ingest_upload = ingestion_service.ingest_upload

    database.connect = fake_connect
    database.disconnect = fake_disconnect
    ingestion_service.ingest_upload = fake_ingest_upload

    with TestClient(app) as client:
        response = client.post(
            "/documents/upload",
            files={"file": ("arquivo.txt", b"conteudo", "text/plain")},
        )

    database.connect = original_connect
    database.disconnect = original_disconnect
    database.db = original_db
    ingestion_service.ingest_upload = original_ingest_upload

    assert response.status_code == 503
    assert "Falha de dependência durante ingestão" in response.json()["detail"]


@pytest.mark.asyncio
async def test_extract_text_from_upload_invalid_docx_returns_value_error() -> None:
    upload = UploadFile(filename="invalido.docx", file=io.BytesIO(b"nao-e-um-docx"))

    with pytest.raises(ValueError, match="DOCX inválido ou corrompido"):
        await extract_text_from_upload(upload)
