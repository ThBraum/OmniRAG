import httpx
import pytest

from app.services.embedding_service import OllamaEmbeddingService


@pytest.mark.asyncio
async def test_ollama_embedding_service_maps_connect_error_to_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_post(self, *args, **kwargs):
        request = httpx.Request("POST", "http://ollama:11434/api/embeddings")
        raise httpx.ConnectError("Name or service not known", request=request)

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    service = OllamaEmbeddingService(
        api_url="http://ollama:11434/api/embeddings",
        model="nomic-embed-text",
    )

    with pytest.raises(RuntimeError, match="Falha ao conectar no provider de embeddings"):
        await service.embed_texts(["teste"])


@pytest.mark.asyncio
async def test_ollama_embedding_service_fallbacks_to_api_embed_on_404(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_post(self, url, *args, **kwargs):
        request = httpx.Request("POST", url)
        if url.endswith("/api/embeddings"):
            return httpx.Response(404, request=request)
        return httpx.Response(200, json={"embeddings": [[0.12, 0.34]]}, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    service = OllamaEmbeddingService(
        api_url="http://ollama:11434/api/embeddings",
        model="nomic-embed-text",
    )

    result = await service.embed_texts(["teste"])

    assert result == [[0.12, 0.34]]


@pytest.mark.asyncio
async def test_ollama_embedding_service_fallbacks_to_v1_embeddings_on_404(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_post(self, url, *args, **kwargs):
        request = httpx.Request("POST", url)
        if url.endswith("/api/embed") or url.endswith("/api/embeddings"):
            return httpx.Response(404, request=request)
        return httpx.Response(
            200,
            json={"data": [{"embedding": [0.56, 0.78]}]},
            request=request,
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    service = OllamaEmbeddingService(
        api_url="http://ollama:11434/api/embed",
        model="nomic-embed-text",
    )

    result = await service.embed_texts(["teste"])

    assert result == [[0.56, 0.78]]
