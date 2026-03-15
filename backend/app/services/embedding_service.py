from abc import ABC, abstractmethod

import httpx

from app.core.config import get_settings


class EmbeddingService(ABC):
    @abstractmethod
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError

    async def embed_text(self, text: str) -> list[float]:
        return (await self.embed_texts([text]))[0]


class OpenAICompatibleEmbeddingService(EmbeddingService):
    def __init__(self, api_url: str, api_key: str, model: str) -> None:
        self.api_url = api_url
        self.api_key = api_key
        self.model = model

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        payload = {
            "model": self.model,
            "input": texts,
        }

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                response = await client.post(self.api_url, json=payload, headers=headers)
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise RuntimeError(
                f"Falha ao conectar no provider de embeddings '{self.model}' em '{self.api_url}': {exc}"
            ) from exc

        data = response.json().get("data", [])
        if not data:
            raise RuntimeError("Resposta inválida do endpoint de embeddings.")

        return [item["embedding"] for item in data]


class OllamaEmbeddingService(EmbeddingService):
    @staticmethod
    def _is_model_not_found_error(response: httpx.Response | None) -> bool:
        if response is None or response.status_code != 404:
            return False

        try:
            payload = response.json()
        except ValueError:
            return False

        error_message = payload.get("error") if isinstance(payload, dict) else None
        if not isinstance(error_message, str):
            return False

        normalized = error_message.lower()
        return "model" in normalized and "not found" in normalized

    def __init__(self, api_url: str, model: str) -> None:
        self.api_url = api_url
        self.model = model

    @staticmethod
    def _candidate_api_urls(api_url: str) -> list[str]:
        candidates = [api_url]

        mappings = {
            "/api/embed": ["/api/embeddings", "/v1/embeddings"],
            "/api/embeddings": ["/api/embed", "/v1/embeddings"],
            "/v1/embeddings": ["/api/embed", "/api/embeddings"],
        }

        for suffix, alternatives in mappings.items():
            if api_url.endswith(suffix):
                prefix = api_url[: -len(suffix)]
                for alternative in alternatives:
                    candidates.append(prefix + alternative)
                break

        unique_candidates: list[str] = []
        seen: set[str] = set()
        for candidate in candidates:
            if candidate not in seen:
                seen.add(candidate)
                unique_candidates.append(candidate)

        return unique_candidates

    @staticmethod
    def _extract_embedding(data: dict) -> list[float] | None:
        if "data" in data and isinstance(data["data"], list) and data["data"]:
            first_item = data["data"][0]
            if isinstance(first_item, dict) and isinstance(first_item.get("embedding"), list):
                return [float(item) for item in first_item["embedding"]]

        if "embedding" in data and isinstance(data["embedding"], list):
            return data["embedding"]

        if "embeddings" in data and isinstance(data["embeddings"], list):
            embeddings = data["embeddings"]
            if len(embeddings) == 1 and isinstance(embeddings[0], list):
                return embeddings[0]
            if embeddings and all(isinstance(item, (float, int)) for item in embeddings):
                return [float(item) for item in embeddings]

        return None

    def _build_payload(self, endpoint_url: str, text: str) -> dict:
        if endpoint_url.endswith("/api/embed"):
            return {
                "model": self.model,
                "input": text,
            }
        if endpoint_url.endswith("/v1/embeddings"):
            return {
                "model": self.model,
                "input": [text],
            }
        return {
            "model": self.model,
            "prompt": text,
        }

    async def _embed_one_text(self, client: httpx.AsyncClient, headers: dict[str, str], text: str) -> list[float]:
        endpoints = self._candidate_api_urls(self.api_url)

        for index, endpoint_url in enumerate(endpoints):
            payload = self._build_payload(endpoint_url, text)
            try:
                response = await client.post(endpoint_url, json=payload, headers=headers)
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code if exc.response is not None else None
                is_last_endpoint = index == len(endpoints) - 1
                if (
                    status_code == 404
                    and not is_last_endpoint
                    and not self._is_model_not_found_error(exc.response)
                ):
                    continue
                raise

            embedding = self._extract_embedding(response.json())
            if embedding is not None:
                return embedding

            raise RuntimeError("Resposta inválida do Ollama no endpoint de embeddings.")

        raise RuntimeError("Não foi possível obter embeddings do Ollama.")

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        headers = {"Content-Type": "application/json"}

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                embeddings: list[list[float]] = []

                for text in texts:
                    embeddings.append(await self._embed_one_text(client=client, headers=headers, text=text))
        except httpx.HTTPError as exc:
            raise RuntimeError(
                f"Falha ao conectar no provider de embeddings '{self.model}' em '{self.api_url}': {exc}"
            ) from exc

        return embeddings


def get_embedding_service() -> EmbeddingService:
    settings = get_settings()
    provider = settings.embedding_provider.lower().strip()

    if provider == "ollama":
        if not settings.embedding_api_url:
            raise RuntimeError("EMBEDDING_API_URL não configurada para provider 'ollama'.")
        if not settings.embedding_model:
            raise RuntimeError("EMBEDDING_MODEL não configurado para provider 'ollama'.")
        return OllamaEmbeddingService(
            api_url=settings.embedding_api_url,
            model=settings.embedding_model,
        )

    if provider == "openai-compatible":
        if not settings.embedding_api_key:
            raise RuntimeError(
                "EMBEDDING_API_KEY não configurada para provider 'openai-compatible'."
            )
        if not settings.embedding_api_url:
            raise RuntimeError(
                "EMBEDDING_API_URL não configurada para provider 'openai-compatible'."
            )
        if not settings.embedding_model:
            raise RuntimeError(
                "EMBEDDING_MODEL não configurado para provider 'openai-compatible'."
            )
        return OpenAICompatibleEmbeddingService(
            api_url=settings.embedding_api_url,
            api_key=settings.embedding_api_key,
            model=settings.embedding_model,
        )

    raise RuntimeError(
        f"EMBEDDING_PROVIDER inválido: '{settings.embedding_provider}'. "
        "Use 'ollama' ou 'openai-compatible'."
    )