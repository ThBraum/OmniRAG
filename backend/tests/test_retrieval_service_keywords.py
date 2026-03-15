from app.services.retrieval_service import RetrievalService


def test_should_expand_to_full_document_only_on_token_hint() -> None:
    service = object.__new__(RetrievalService)
    top_chunks = [{"score": 0.5, "document_id": "doc-1", "chunk_index": 0}]

    assert service._should_expand_to_full_document("responda de maneira curta", top_chunks) is False
    assert service._should_expand_to_full_document("qual é o IRA do aluno?", top_chunks) is True
