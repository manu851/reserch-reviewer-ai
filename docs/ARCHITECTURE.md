# ResearchMate AI architecture and project guide

## Request flow

```mermaid
sequenceDiagram
  participant U as Researcher
  participant W as React web app
  participant A as FastAPI API
  participant D as PostgreSQL with pgvector
  participant L as AI provider
  U->>W: Upload paper and choose workflow
  W->>A: JWT-authenticated API request
  A->>A: Check file, ownership, and limits
  A->>D: Read page chunks and save usage
  A->>L: Send bounded passages and JSON schema
  L-->>A: Structured result
  A->>A: Validate schema and source quotations
  A->>D: Save artifact and audit event
  A-->>W: Return result and evidence status
```

## Data model

```mermaid
erDiagram
  USERS ||--o{ PAPERS : owns
  USERS ||--o{ GENERATED_ARTIFACTS : creates
  USERS ||--o{ MODEL_USAGE_LOGS : incurs
  USERS ||--o{ AUDIT_LOGS : triggers
  PAPERS ||--o{ PAPER_CHUNKS : contains
  PAPERS ||--o{ PAPER_ANALYSES : receives
  USERS { uuid id PK string email }
  PAPERS { uuid id PK uuid owner_id FK string sha256 }
  PAPER_CHUNKS { uuid id PK uuid paper_id FK int page_number vector embedding }
  PAPER_ANALYSES { uuid id PK uuid paper_id FK string analysis_type json result }
  GENERATED_ARTIFACTS { uuid id PK uuid owner_id FK string artifact_type json result }
  MODEL_USAGE_LOGS { uuid id PK uuid user_id FK string provider float estimated_cost_usd }
  AUDIT_LOGS { uuid id PK uuid actor_user_id FK string event_type }
```

## Data handling and security

- Provider keys stay on the backend. Submitted filenames are metadata; files use generated private storage keys.
- Chunks retain page numbers. Citation checks require a quote to appear on that exact page after whitespace normalization.
- Paper/artifact queries are scoped to the signed-in account. Missing and foreign paper IDs return the same not-found response.
- AI output is treated as untrusted, parsed against Pydantic schemas, and checked against source text. A second model review is not a guarantee.
- Daily AI request and estimated-cost caps are per account. Rates are estimates and may drift from provider pricing.
- Web and auth throttles are in-process; multiple backend replicas require a shared limiter such as Redis or a gateway.

## Retrieval

Question answering searches only chunks belonging to the signed-in user and selected papers. If `requirements-rag.txt` and the `all-MiniLM-L6-v2` model are available, it uses 384-dimensional embeddings with pgvector cosine similarity. Otherwise, it uses lexical retrieval. Both modes return page-linked passages, and answer quotes are checked against the cited page.

Optional semantic retrieval install (model weights download on first semantic use):

```powershell
pip install -r requirements-rag.txt
```

## API map

| Area | Endpoints |
|---|---|
| Health | `GET /health`, `GET /health/ready` |
| Accounts | `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me` |
| Library | `POST /api/v1/papers/upload`, `GET /api/v1/papers`, `GET/DELETE /api/v1/papers/{id}` |
| Analysis | `POST /api/v1/papers/{id}/analyze`, `POST /api/v1/papers/{id}/summarize` |
| Research | `POST /api/v1/papers/compare`, `POST /api/v1/research/gaps`, `POST /api/v1/research/literature-review`, `POST /api/v1/research/ask` |
| Workspace | Dashboard, history, provider settings, and evaluation under `/api/v1` |

FastAPI's `/docs` page shows full request and response schemas while running.

## Evaluation status

Ten local evaluation scenarios passed using controlled test doubles. These do not verify migrations against PostgreSQL, live AI provider calls, or cloud deployment.
