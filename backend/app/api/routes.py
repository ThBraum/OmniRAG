from bson.errors import InvalidId
from fastapi import APIRouter, File, HTTPException, UploadFile

from app.core.database import database
from app.schemas.document import (
    DocumentCreateFromUrl,
    DocumentDetail,
    DocumentSummary,
    HealthResponse,
)
from app.schemas.query import QueryHistoryResponse, QueryRequest, QueryResponse
from app.services.document_loader import UnsupportedSourceError
from app.services.ingestion_service import IngestionService
from app.services.retrieval_service import RetrievalService

router = APIRouter()
ingestion_service = IngestionService()
retrieval_service = RetrievalService()


@router.get("/health", response_model=HealthResponse)
async def healthcheck() -> HealthResponse:
    db = database.get_database()
    await db.command("ping")
    return HealthResponse(status="ok")


@router.post("/documents/upload", response_model=DocumentDetail)
async def upload_document(file: UploadFile = File(...)) -> DocumentDetail:
    try:
        document = await ingestion_service.ingest_upload(file)
    except UnsupportedSourceError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=f"Falha de dependência durante ingestão: {exc}") from exc
    return DocumentDetail.model_validate(document)


@router.post("/documents/from-url", response_model=DocumentDetail)
async def create_document_from_url(payload: DocumentCreateFromUrl) -> DocumentDetail:
    try:
        document = await ingestion_service.ingest_url(str(payload.url))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Falha ao processar URL: {exc}") from exc
    return DocumentDetail.model_validate(document)


@router.get("/documents", response_model=list[DocumentSummary])
async def list_documents() -> list[DocumentSummary]:
    documents = await ingestion_service.list_documents()
    return [DocumentSummary.model_validate(item) for item in documents]


@router.get("/documents/{document_id}", response_model=DocumentDetail)
async def get_document(document_id: str) -> DocumentDetail:
    try:
        document = await ingestion_service.get_document(document_id)
    except InvalidId as exc:
        raise HTTPException(status_code=400, detail="ID de documento inválido.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return DocumentDetail.model_validate(document)


@router.post("/query", response_model=QueryResponse)
async def query_documents(payload: QueryRequest) -> QueryResponse:
    try:
        result = await retrieval_service.answer_question(
            question=payload.question,
            top_k=payload.top_k,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=f"Falha de dependência durante consulta: {exc}") from exc

    return QueryResponse.model_validate(result)


@router.get("/queries", response_model=QueryHistoryResponse)
async def list_query_history(limit: int = 20, skip: int = 0) -> QueryHistoryResponse:
    result = await retrieval_service.list_queries(limit=limit, skip=skip)
    return QueryHistoryResponse.model_validate(result)
