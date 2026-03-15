import math
import re
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone
from time import perf_counter

from bson import ObjectId

from app.core.config import get_settings
from app.core.database import database
from app.services.embedding_service import get_embedding_service
from app.services.llm_service import get_llm_service


FULL_DOCUMENT_HINTS = {
    "gpa",
    "ira",
    "cra",
    "historico",
    "histórico",
    "transcript",
    "nota",
    "notas",
    "média",
    "media",
    "coeficiente",
    "rendimento",
}


class RetrievalService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._embedding_service = None
        self._llm_service = None

    @property
    def embedding_service(self):
        if self._embedding_service is None:
            self._embedding_service = get_embedding_service()
        return self._embedding_service

    @property
    def llm_service(self):
        if self._llm_service is None:
            self._llm_service = get_llm_service()
        return self._llm_service

    async def answer_question(self, question: str, top_k: int = 6) -> dict:
        started = perf_counter()
        db = database.get_database()

        safe_top_k = max(1, min(top_k, 12))
        candidate_pool_size = max(12, safe_top_k * 3)

        question_embedding = await self.embedding_service.embed_text(question)

        chunks = (
            await db["chunks"]
            .find(
                {},
                {
                    "_id": 0,
                    "document_id": 1,
                    "chunk_index": 1,
                    "text": 1,
                    "embedding": 1,
                },
            )
            .to_list(length=10000)
        )

        if not chunks:
            return {"answer": "Não há chunks indexados para consulta.", "sources": []}

        scored_chunks = [
            self._score_chunk(question, question_embedding, chunk) for chunk in chunks
        ]
        scored_chunks.sort(
            key=lambda item: (item["score"], item["dense_score"], item["lexical_score"]),
            reverse=True,
        )

        candidate_chunks = scored_chunks[:candidate_pool_size]

        expanded_neighbors = await self._fetch_neighbor_chunks(candidate_chunks, window=1)
        expanded_scored = [
            self._score_chunk(question, question_embedding, chunk) for chunk in expanded_neighbors
        ]

        merged_chunks = self._deduplicate_chunks(candidate_chunks + expanded_scored)
        merged_chunks.sort(
            key=lambda item: (item["score"], item["dense_score"], item["lexical_score"]),
            reverse=True,
        )

        top_chunks = merged_chunks[:safe_top_k]
        document_map = await self._fetch_documents([item["document_id"] for item in top_chunks])

        sources = self._build_sources(top_chunks, document_map)

        if self._should_expand_to_full_document(question, top_chunks):
            dominant_doc_id = self._get_dominant_document_id(top_chunks)
            if dominant_doc_id is not None:
                full_doc_source = await self._build_full_document_source(
                    document_id=dominant_doc_id,
                    document=document_map.get(str(dominant_doc_id)),
                    fallback_score=top_chunks[0]["score"] if top_chunks else 0.0,
                )
                if full_doc_source is not None:
                    sources = [full_doc_source, *sources]

        answer = await self.llm_service.answer_question(question=question, contexts=sources)

        latency_ms = int((perf_counter() - started) * 1000)

        await db["queries"].insert_one(
            {
                "question": question,
                "answer": answer,
                "top_k": safe_top_k,
                "source_count": len(sources),
                "latency_ms": latency_ms,
                "embedding_provider": self.settings.embedding_provider,
                "llm_provider": self.settings.llm_provider,
                "question_embedding": question_embedding,
                "sources": sources,
                "retrieved_chunks": [
                    {
                        "document_id": source["document_id"],
                        "chunk_index": source["chunk_index"],
                        "score": source["score"],
                    }
                    for source in sources
                ],
                "created_at": datetime.now(timezone.utc),
            }
        )

        return {"answer": answer, "sources": sources}

    async def list_queries(self, limit: int = 20, skip: int = 0) -> dict:
        db = database.get_database()
        safe_limit = max(1, min(limit, 100))
        safe_skip = max(0, skip)

        total = await db["queries"].count_documents({})
        records = (
            await db["queries"]
            .find()
            .sort("created_at", -1)
            .skip(safe_skip)
            .limit(safe_limit)
            .to_list(length=safe_limit)
        )

        items = []
        for record in records:
            items.append(
                {
                    "id": str(record["_id"]),
                    "question": record.get("question", ""),
                    "answer": record.get("answer", ""),
                    "top_k": record.get("top_k", 0),
                    "source_count": record.get("source_count", 0),
                    "latency_ms": record.get("latency_ms", 0),
                    "embedding_provider": record.get("embedding_provider", ""),
                    "llm_provider": record.get("llm_provider", ""),
                    "created_at": record["created_at"],
                    "sources": record.get("sources", []),
                }
            )

        return {"total": total, "items": items}

    def _score_chunk(self, question: str, question_embedding: list[float], chunk: dict) -> dict:
        text = chunk.get("text", "") or ""
        dense_score = cosine_similarity(question_embedding, chunk.get("embedding", []))
        lexical_score = lexical_overlap_score(question, text)
        score = (dense_score * 0.80) + (lexical_score * 0.20)

        return {
            **chunk,
            "dense_score": round(dense_score, 6),
            "lexical_score": round(lexical_score, 6),
            "score": round(score, 6),
        }

    async def _fetch_neighbor_chunks(
        self, candidate_chunks: list[dict], window: int = 1
    ) -> list[dict]:
        db = database.get_database()
        targets: dict[ObjectId, set[int]] = defaultdict(set)

        for chunk in candidate_chunks[:12]:
            chunk_index = int(chunk["chunk_index"])
            for idx in range(max(0, chunk_index - window), chunk_index + window + 1):
                targets[chunk["document_id"]].add(idx)

        neighbors: list[dict] = []
        for document_id, indexes in targets.items():
            found = (
                await db["chunks"]
                .find(
                    {
                        "document_id": document_id,
                        "chunk_index": {"$in": sorted(indexes)},
                    },
                    {
                        "_id": 0,
                        "document_id": 1,
                        "chunk_index": 1,
                        "text": 1,
                        "embedding": 1,
                    },
                )
                .to_list(length=len(indexes))
            )
            neighbors.extend(found)

        return neighbors

    def _deduplicate_chunks(self, chunks: list[dict]) -> list[dict]:
        unique: dict[tuple[str, int], dict] = {}

        for chunk in chunks:
            key = (str(chunk["document_id"]), int(chunk["chunk_index"]))
            current = unique.get(key)
            if current is None or chunk["score"] > current["score"]:
                unique[key] = chunk

        return list(unique.values())

    def _build_sources(self, chunks: list[dict], document_map: dict[str, dict]) -> list[dict]:
        sources: list[dict] = []

        for chunk in chunks:
            document = document_map.get(str(chunk["document_id"]))
            if document is None:
                continue

            text = (chunk.get("text") or "").strip()
            if not text:
                continue

            sources.append(
                {
                    "document_id": str(chunk["document_id"]),
                    "title": document.get("title", "Documento sem título"),
                    "chunk_index": int(chunk["chunk_index"]),
                    "text": text,
                    "score": round(float(chunk["score"]), 4),
                }
            )

        return sources

    def _should_expand_to_full_document(self, question: str, top_chunks: list[dict]) -> bool:
        question_tokens = set(tokenize(question))
        normalized_hints = {normalize_text(term) for term in FULL_DOCUMENT_HINTS}
        has_hint = bool(question_tokens.intersection(normalized_hints))
        has_good_match = bool(top_chunks and top_chunks[0]["score"] >= 0.25)
        return has_hint and has_good_match

    def _get_dominant_document_id(self, top_chunks: list[dict]) -> ObjectId | None:
        if not top_chunks:
            return None

        score_by_doc: dict[ObjectId, float] = defaultdict(float)
        for chunk in top_chunks:
            score_by_doc[chunk["document_id"]] += float(chunk["score"])

        return max(score_by_doc, key=score_by_doc.get)

    async def _build_full_document_source(
        self,
        document_id: ObjectId,
        document: dict | None,
        fallback_score: float,
    ) -> dict | None:
        db = database.get_database()
        all_chunks = (
            await db["chunks"]
            .find(
                {"document_id": document_id},
                {"_id": 0, "chunk_index": 1, "text": 1},
            )
            .sort("chunk_index", 1)
            .to_list(length=5000)
        )

        if not all_chunks:
            return None

        full_text = "\n".join(
            (item.get("text") or "").strip() for item in all_chunks if item.get("text")
        )
        full_text = compact_text(full_text, max_chars=22000)

        if not full_text:
            return None

        title = "Documento consolidado"
        if document is not None:
            title = document.get("title", title)

        return {
            "document_id": str(document_id),
            "title": f"{title} (contexto consolidado)",
            "chunk_index": -1,
            "text": full_text,
            "score": round(float(fallback_score), 4),
        }

    async def _fetch_documents(self, document_ids: list[ObjectId]) -> dict[str, dict]:
        unique_ids = list({document_id for document_id in document_ids})
        if not unique_ids:
            return {}

        documents = (
            await database.get_database()["documents"]
            .find({"_id": {"$in": unique_ids}})
            .to_list(length=len(unique_ids))
        )

        return {str(document["_id"]): document for document in documents}


def normalize_text(value: str) -> str:
    value = value.lower().strip()
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return value


def tokenize(value: str) -> list[str]:
    normalized = normalize_text(value)
    return re.findall(r"[a-z0-9]+", normalized)


def lexical_overlap_score(question: str, text: str) -> float:
    q_tokens = set(tokenize(question))
    t_tokens = set(tokenize(text))

    if not q_tokens or not t_tokens:
        return 0.0

    overlap = q_tokens.intersection(t_tokens)
    return len(overlap) / len(q_tokens)


def compact_text(value: str, max_chars: int = 22000) -> str:
    value = re.sub(r"\n{3,}", "\n\n", value).strip()
    if len(value) <= max_chars:
        return value
    return value[:max_chars].rsplit(" ", 1)[0].strip()


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0

    numerator = sum(a * b for a, b in zip(left, right, strict=False))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))

    if left_norm == 0 or right_norm == 0:
        return 0.0

    return numerator / (left_norm * right_norm)
