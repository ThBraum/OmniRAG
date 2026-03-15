import httpx
import pytest

from app.services.llm_service import OllamaLLMService, _build_rag_prompts


def test_build_rag_prompts_does_not_request_gpa_when_not_asked() -> None:
    _, user_prompt = _build_rag_prompts(
        question="Qual o tipo da pós-graduação?",
        contexts=[{"title": "Histórico", "chunk_index": 0, "score": 0.95, "text": "Curso de especialização"}],
    )

    assert "Não inclua GPA/IRA/CRA/média na resposta." in user_prompt


def test_build_rag_prompts_requests_gpa_when_asked() -> None:
    _, user_prompt = _build_rag_prompts(
        question="Qual o GPA?",
        contexts=[{"title": "Histórico", "chunk_index": 0, "score": 0.95, "text": "Notas"}],
    )

    assert "Inclua GPA/IRA/CRA/média somente porque foi solicitado." in user_prompt


def test_build_rag_prompts_does_not_detect_ira_inside_other_word() -> None:
    _, user_prompt = _build_rag_prompts(
        question="Responda de maneira curta com nome e universidade",
        contexts=[{"title": "Diploma", "chunk_index": 0, "score": 0.95, "text": "Universidade Estadual"}],
    )

    assert "Não inclua GPA/IRA/CRA/média na resposta." in user_prompt


@pytest.mark.asyncio
async def test_ollama_llm_service_fallbacks_to_api_generate_on_404(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_post(self, url, *args, **kwargs):
        request = httpx.Request("POST", url)
        if url.endswith("/api/chat"):
            return httpx.Response(404, request=request)
        return httpx.Response(200, json={"response": "Resposta teste"}, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    service = OllamaLLMService(
        api_url="http://ollama:11434/api/chat",
        model="qwen2.5:7b-instruct",
    )

    result = await service.answer_question(
        question="Pergunta teste",
        contexts=[{"title": "Doc", "chunk_index": 0, "score": 0.9, "text": "Contexto"}],
    )

    assert result == "Resposta teste"


@pytest.mark.asyncio
async def test_ollama_llm_service_maps_connect_error_to_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_post(self, *args, **kwargs):
        request = httpx.Request("POST", "http://ollama:11434/api/chat")
        raise httpx.ConnectError("Name or service not known", request=request)

    monkeypatch.setattr(httpx.AsyncClient, "post", fake_post)

    service = OllamaLLMService(
        api_url="http://ollama:11434/api/chat",
        model="qwen2.5:7b-instruct",
    )

    with pytest.raises(RuntimeError, match="Falha ao conectar no provider de LLM"):
        await service.answer_question(
            question="Pergunta teste",
            contexts=[{"title": "Doc", "chunk_index": 0, "score": 0.9, "text": "Contexto"}],
        )


def test_ollama_build_payload_includes_generation_limits() -> None:
    service = OllamaLLMService(
        api_url="http://ollama:11434/api/generate",
        model="qwen2.5:7b-instruct",
        num_ctx=1024,
        num_predict=180,
    )

    payload = service._build_payload(
        endpoint_url="http://ollama:11434/api/generate",
        system_prompt="Sistema",
        user_prompt="Usuário",
    )

    assert payload["options"]["num_ctx"] == 1024
    assert payload["options"]["num_predict"] == 180
