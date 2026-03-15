from datetime import datetime

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    question: str = Field(min_length=3)
    top_k: int = Field(default=6, ge=1, le=12)


class QuerySource(BaseModel):
    document_id: str
    title: str
    chunk_index: int
    text: str
    score: float


class QueryResponse(BaseModel):
    answer: str
    sources: list[QuerySource]


class QueryHistoryItem(BaseModel):
    id: str
    question: str
    answer: str
    top_k: int
    source_count: int
    latency_ms: int
    embedding_provider: str
    llm_provider: str
    created_at: datetime
    sources: list[QuerySource]


class QueryHistoryResponse(BaseModel):
    total: int
    items: list[QueryHistoryItem]


class StoredQuery(BaseModel):
    id: str
    question: str
    answer: str
    created_at: datetime