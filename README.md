# OmniRAG

OmniRAG é um MVP didático em monorepo para ingestão de documentos e perguntas sobre conteúdo usando RAG (Retrieval-Augmented Generation). O foco aqui é clareza, facilidade de execução local e uma base simples para evoluções futuras.

## Stack

- Backend: FastAPI, Poetry, Pydantic, Uvicorn
- Frontend: React + Vite
- Banco principal: MongoDB
- Extração de conteúdo: `pypdf`, `python-docx`, `httpx`, `BeautifulSoup`
- Containerização: Docker + Docker Compose

## Estrutura do monorepo

```text
OmniRAG/
  backend/
    app/
      api/
      core/
      models/
      schemas/
      services/
      utils/
      main.py
    tests/
    Dockerfile
    pyproject.toml
  frontend/
    src/
      components/
      pages/
      services/
      App.jsx
      main.jsx
    Dockerfile
  docker-compose.yml
  README.md
```

## Como rodar com Docker Compose

1. Garanta que Docker e Docker Compose estejam instalados.
2. Na raiz do projeto, execute:

```bash
docker compose up --build
```

Esse comando já:
- sobe MongoDB, Ollama, backend e frontend;
- executa o serviço `ollama-init`, que faz pull automático dos modelos:
  - `nomic-embed-text` (embeddings)
  - `qwen2.5:3b-instruct` (LLM)

3. Acesse:
   - Frontend: `http://localhost:5173`
   - Backend: `http://localhost:8000`
   - Docs da API: `http://localhost:8000/docs`

4. Na primeira execução, o pull dos modelos pode demorar alguns minutos.

### Troubleshooting rápido

- Ver logs de inicialização dos modelos:

```bash
docker compose logs -f ollama-init
```

- Ver logs do backend:

```bash
docker compose logs -f backend
```

- Se quiser limpar tudo e baixar novamente os modelos:

```bash
docker compose down -v
docker compose up --build
```

## Variáveis de ambiente

### Backend
Arquivo base: `backend/.env.example`

Principais variáveis:

- `MONGO_URI`: conexão com o MongoDB
- `MONGO_DB`: nome do banco
- `UPLOAD_DIR`: diretório de arquivos enviados
- `CHUNK_SIZE`: tamanho dos chunks
- `CHUNK_OVERLAP`: overlap entre chunks
- `EMBEDDING_PROVIDER`: `mock` ou `openai-compatible`
- `EMBEDDING_API_URL`: endpoint de embeddings
- `EMBEDDING_MODEL`: modelo de embeddings
- `EMBEDDING_API_KEY`: chave do provider
- `LLM_PROVIDER`: `mock` ou `openai-compatible`
- `LLM_API_URL`: endpoint do modelo
- `LLM_MODEL`: modelo de chat
- `LLM_API_KEY`: chave do provider

### Frontend
Arquivo base: `frontend/.env.example`

- `VITE_API_BASE_URL`: URL base do backend

## Endpoints principais do backend

### Health
- `GET /health`

### Documents
- `POST /documents/upload`
- `POST /documents/from-url`
- `GET /documents`
- `GET /documents/{document_id}`

### Query
- `POST /query`
- `GET /queries?limit=20&skip=0`

Exemplo de payload para `POST /query`:

```json
{
  "question": "Qual é o prazo para cancelamento?",
  "top_k": 3
}
```

Exemplo de resposta:

```json
{
  "answer": "Segundo os documentos indexados, o prazo é de 7 dias.",
  "sources": [
    {
      "document_id": "123",
      "title": "faq_planos.pdf",
      "chunk_index": 2,
      "text": "O cancelamento pode ser solicitado em até 7 dias...",
      "score": 0.91
    }
  ]
}
```

Exemplo de resposta para `GET /queries`:

```json
{
  "total": 2,
  "items": [
    {
      "id": "67cf...",
      "question": "Qual é o prazo para cancelamento?",
      "answer": "Segundo os documentos...",
      "top_k": 3,
      "source_count": 3,
      "latency_ms": 120,
      "embedding_provider": "mock",
      "llm_provider": "mock",
      "created_at": "2026-03-13T14:22:05.123Z",
      "sources": [
        {
          "document_id": "123",
          "title": "faq_planos.pdf",
          "chunk_index": 2,
          "text": "O cancelamento pode ser solicitado...",
          "score": 0.91
        }
      ]
    }
  ]
}
```

## Fluxo do MVP

### Ingestão
- Faz upload de arquivo ou recebe uma URL
- Extrai texto de `.pdf`, `.docx`, `.md`, `.txt` ou página web
- Limpa texto minimamente
- Divide em chunks com overlap
- Gera embeddings via provider configurável
- Salva documentos, chunks, metadados e embeddings no MongoDB

### Consulta
- Recebe a pergunta do usuário
- Gera embedding da pergunta
- Compara com embeddings salvos usando similaridade cosseno na aplicação
- Seleciona os chunks mais relevantes
- Monta a resposta via serviço LLM configurável
- Retorna resposta e fontes usadas
- Persiste histórico detalhado em `queries` com pergunta, resposta, fontes, latência e providers

## Limitações do MVP

- Sem autenticação
- Sem multiusuário
- Sem filas assíncronas
- Sem OCR
- Sem busca vetorial otimizada
- Sem exclusão e reprocessamento de documentos
- Modo `mock` de embeddings/LLM prioriza desenvolvimento local

## Próximos passos sugeridos

- Trocar providers mock por APIs reais de embeddings e LLM
- Adicionar exclusão e reprocessamento de documentos
- Incluir suporte a novos formatos
- Persistir histórico de consultas com mais detalhes
- Evoluir para busca vetorial robusta com índice dedicado
- Adicionar autenticação e controle de usuários

## Desenvolvimento local sem Docker

### Backend

```bash
cd backend
poetry install
poetry run uvicorn app.main:app --reload
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```
