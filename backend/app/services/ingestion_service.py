from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from bson import ObjectId
from fastapi import UploadFile

from app.core.config import get_settings
from app.core.database import database
from app.services.document_loader import extract_text_from_upload, extract_text_from_url
from app.services.embedding_service import get_embedding_service
from app.services.text_chunker import TextChunker


class IngestionService:
    def __init__(self) -> None:
        settings = get_settings()
        self.settings = settings
        self.chunker = TextChunker(chunk_size=settings.chunk_size, chunk_overlap=settings.chunk_overlap)
        self.embedding_service = get_embedding_service()

    async def ingest_upload(self, file: UploadFile) -> dict:
        text, source_type, title, file_bytes = await extract_text_from_upload(file)
        source_name = file.filename or title
        await self._persist_upload(file_bytes, source_name)
        return await self._store_document(
            title=title,
            source_type=source_type,
            source_name=source_name,
            original_url=None,
            text=text,
        )

    async def ingest_url(self, url: str) -> dict:
        text, title = await extract_text_from_url(url)
        return await self._store_document(
            title=title,
            source_type="url",
            source_name=url,
            original_url=url,
            text=text,
        )

    async def _persist_upload(self, file_bytes: bytes, filename: str) -> None:
        if not filename or not file_bytes:
            return
        upload_path = Path(self.settings.upload_dir) / f"{uuid4()}-{Path(filename).name}"
        upload_path.write_bytes(file_bytes)

    async def _store_document(
        self,
        title: str,
        source_type: str,
        source_name: str,
        original_url: str | None,
        text: str,
    ) -> dict:
        db = database.get_database()
        created_at = datetime.now(timezone.utc)
        chunks = self.chunker.split_text(text)
        embeddings = await self.embedding_service.embed_texts([chunk.text for chunk in chunks]) if chunks else []

        document = {
            "title": title,
            "source_type": source_type,
            "source_name": source_name,
            "original_url": original_url,
            "status": "processed",
            "created_at": created_at,
        }
        inserted = await db["documents"].insert_one(document)
        document_id = inserted.inserted_id

        if chunks:
            chunk_documents = []
            for chunk, embedding in zip(chunks, embeddings, strict=False):
                chunk_documents.append(
                    {
                        "document_id": document_id,
                        "chunk_index": chunk.index,
                        "text": chunk.text,
                        "embedding": embedding,
                        "metadata": {
                            "source_type": source_type,
                            "source_name": source_name,
                        },
                        "created_at": created_at,
                    }
                )
            await db["chunks"].insert_many(chunk_documents)

        return await self.get_document(str(document_id))

    async def list_documents(self) -> list[dict]:
        db = database.get_database()
        cursor = db["documents"].find().sort("created_at", -1)
        items = await cursor.to_list(length=200)
        results = []
        for item in items:
            chunk_count = await db["chunks"].count_documents({"document_id": item["_id"]})
            results.append(self._serialize_document(item, chunk_count=chunk_count))
        return results

    async def get_document(self, document_id: str) -> dict:
        db = database.get_database()
        document = await db["documents"].find_one({"_id": ObjectId(document_id)})
        if document is None:
            raise ValueError("Documento não encontrado.")
        chunks = await db["chunks"].find({"document_id": document["_id"]}).sort("chunk_index", 1).to_list(length=20)
        serialized = self._serialize_document(document, chunk_count=len(chunks))
        serialized["chunks"] = [
            {"chunk_index": item["chunk_index"], "text": item["text"]} for item in chunks
        ]
        return serialized

    def _serialize_document(self, document: dict, chunk_count: int) -> dict:
        return {
            "id": str(document["_id"]),
            "title": document["title"],
            "source_type": document["source_type"],
            "source_name": document["source_name"],
            "original_url": document.get("original_url"),
            "status": document["status"],
            "created_at": document["created_at"],
            "chunk_count": chunk_count,
        }
