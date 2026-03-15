from datetime import datetime
from typing import Literal

from pydantic import BaseModel, HttpUrl

SourceType = Literal["pdf", "docx", "md", "txt", "url"]
DocumentStatus = Literal["processed", "failed"]


class DocumentCreateFromUrl(BaseModel):
    url: HttpUrl


class DocumentSummary(BaseModel):
    id: str
    title: str
    source_type: SourceType
    source_name: str
    original_url: str | None = None
    status: DocumentStatus
    created_at: datetime
    chunk_count: int = 0


class ChunkPreview(BaseModel):
    chunk_index: int
    text: str


class DocumentDetail(DocumentSummary):
    chunks: list[ChunkPreview]


class HealthResponse(BaseModel):
    status: str
