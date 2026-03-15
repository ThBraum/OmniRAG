from abc import ABC, abstractmethod
import re
import unicodedata

import httpx

from app.core.config import get_settings


class LLMService(ABC):
    @abstractmethod
    async def answer_question(self, question: str, contexts: list[dict]) -> str:
        raise NotImplementedError


def _build_rag_prompts(question: str, contexts: list[dict]) -> tuple[str, str]:
    question_tokens = _tokenize(question)
    asks_gpa = bool(question_tokens.intersection({"gpa", "ira", "cra", "media", "média"}))

    context_text = "\n\n".join(
        f"[{item['title']} | chunk {item['chunk_index']} | score {item['score']}]\n{item['text']}"
        for item in contexts
    )

    system_prompt = """
Você é um assistente RAG de alta precisão, aplicável a qualquer domínio.

Regras obrigatórias:
1. Use exclusivamente o contexto fornecido.
2. Não invente, complete ou deduza fatos não explícitos no contexto.
3. Responda exatamente ao que foi perguntado, sem acrescentar informações paralelas.
4. Cubra todos os itens solicitados na pergunta; não omita nenhum campo pedido.
5. Se a resposta não estiver no contexto, diga claramente: "Não encontrei essa informação no contexto fornecido.".
6. Priorize literalidade para nomes próprios, instituições, datas, números e códigos.
7. Seja conciso e direto, em português do Brasil.
8. Só inclua GPA/IRA/CRA/média quando solicitado explicitamente.
9. Se GPA/IRA/CRA/média for solicitado e o valor não estiver explícito, calcule apenas com dados suficientes; se insuficiente, informe que não é possível calcular com segurança.
""".strip()

    gpa_instruction = (
        "- Não inclua GPA/IRA/CRA/média na resposta." if not asks_gpa else
        "- Inclua GPA/IRA/CRA/média somente porque foi solicitado."
    )

    user_prompt = f"""
Pergunta:
{question}

Contexto:
{context_text}

Formato desejado:
- Responda em um único texto curto e direto.
- Revise mentalmente a pergunta e garanta que todos os itens pedidos estejam presentes na resposta final.
{gpa_instruction}
- Não inclua suposições ou termos não presentes no contexto.
""".strip()

    return system_prompt, user_prompt


def _normalize_text(value: str) -> str:
    value = value.lower().strip()
    return unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")


def _tokenize(value: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", _normalize_text(value)))


class OpenAICompatibleLLMService(LLMService):
    def __init__(self, api_url: str, api_key: str, model: str, timeout_seconds: float = 30.0) -> None:
        self.api_url = api_url
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds

    async def answer_question(self, question: str, contexts: list[dict]) -> str:
        if not contexts:
            return "Não encontrei contexto suficiente para responder com segurança."

        system_prompt, user_prompt = _build_rag_prompts(question, contexts)

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0,
        }

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(self.api_url, json=payload, headers=headers)
            response.raise_for_status()

        data = response.json()
        return data["choices"][0]["message"]["content"].strip()


class OllamaLLMService(LLMService):
    def __init__(
        self,
        api_url: str,
        model: str,
        num_ctx: int = 1024,
        num_predict: int = 220,
        timeout_seconds: float = 30.0,
    ) -> None:
        self.api_url = api_url
        self.model = model
        self.num_ctx = num_ctx
        self.num_predict = num_predict
        self.timeout_seconds = timeout_seconds

    @staticmethod
    def _alternate_api_url(api_url: str) -> str | None:
        if api_url.endswith("/api/chat"):
            return api_url[: -len("/api/chat")] + "/api/generate"
        if api_url.endswith("/api/generate"):
            return api_url[: -len("/api/generate")] + "/api/chat"
        return None

    @staticmethod
    def _extract_content(data: dict) -> str | None:
        message = data.get("message", {})
        content = message.get("content", "").strip() if isinstance(message, dict) else ""
        if content:
            return content

        if "response" in data and isinstance(data["response"], str):
            fallback_content = data["response"].strip()
            if fallback_content:
                return fallback_content

        return None

    def _build_payload(self, endpoint_url: str, system_prompt: str, user_prompt: str) -> dict:
        if endpoint_url.endswith("/api/generate"):
            prompt = f"Sistema:\n{system_prompt}\n\nUsuário:\n{user_prompt}"
            return {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0,
                    "num_ctx": self.num_ctx,
                    "num_predict": self.num_predict,
                },
            }

        return {
            "model": self.model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "options": {
                "temperature": 0,
                "num_ctx": self.num_ctx,
                "num_predict": self.num_predict,
            },
        }

    async def _send_with_fallback(
        self,
        client: httpx.AsyncClient,
        headers: dict[str, str],
        system_prompt: str,
        user_prompt: str,
    ) -> dict:
        endpoints = [self.api_url]
        alternate_url = self._alternate_api_url(self.api_url)
        if alternate_url is not None and alternate_url != self.api_url:
            endpoints.append(alternate_url)

        for index, endpoint_url in enumerate(endpoints):
            payload = self._build_payload(endpoint_url, system_prompt=system_prompt, user_prompt=user_prompt)
            try:
                response = await client.post(endpoint_url, json=payload, headers=headers)
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code if exc.response is not None else None
                is_last_endpoint = index == len(endpoints) - 1
                if status_code == 404 and not is_last_endpoint:
                    continue
                raise

            return response.json()

        raise RuntimeError("Não foi possível obter resposta do Ollama.")

    async def answer_question(self, question: str, contexts: list[dict]) -> str:
        if not contexts:
            return "Não encontrei contexto suficiente para responder com segurança."

        system_prompt, user_prompt = _build_rag_prompts(question, contexts)

        headers = {"Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                data = await self._send_with_fallback(
                    client=client,
                    headers=headers,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                )
        except httpx.HTTPError as exc:
            raise RuntimeError(
                f"Falha ao conectar no provider de LLM '{self.model}' em '{self.api_url}': {exc}"
            ) from exc

        content = self._extract_content(data)
        if content is not None:
            return content

        raise RuntimeError("Resposta inválida do Ollama no endpoint de chat.")


def get_llm_service() -> LLMService:
    settings = get_settings()
    provider = settings.llm_provider.lower().strip()

    if provider == "ollama":
        if not settings.llm_api_url:
            raise RuntimeError("LLM_API_URL não configurada para provider 'ollama'.")
        if not settings.llm_model:
            raise RuntimeError("LLM_MODEL não configurado para provider 'ollama'.")
        return OllamaLLMService(
            api_url=settings.llm_api_url,
            model=settings.llm_model,
            num_ctx=settings.llm_num_ctx,
            num_predict=settings.llm_num_predict,
            timeout_seconds=settings.llm_timeout_seconds,
        )

    if provider == "openai-compatible":
        if not settings.llm_api_key:
            raise RuntimeError("LLM_API_KEY não configurada para provider 'openai-compatible'.")
        if not settings.llm_api_url:
            raise RuntimeError("LLM_API_URL não configurada para provider 'openai-compatible'.")
        if not settings.llm_model:
            raise RuntimeError("LLM_MODEL não configurado para provider 'openai-compatible'.")
        return OpenAICompatibleLLMService(
            api_url=settings.llm_api_url,
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )

    raise RuntimeError(
        f"LLM_PROVIDER inválido: '{settings.llm_provider}'. "
        "Use 'ollama' ou 'openai-compatible'."
    )