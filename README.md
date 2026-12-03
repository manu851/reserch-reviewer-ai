# ResearchMate AI

ResearchMate AI is an academic project for analyzing research papers, comparing studies, finding possible research gaps, and drafting evidence-linked literature reviews.

## Architecture

- `frontend/`: responsive React, Vite, Tailwind CSS, and Axios user interface.
- `backend/`: FastAPI service for authentication, PDF processing, AI orchestration, retrieval, and API endpoints.
- PostgreSQL with pgvector: relational application data and page-linked searchable text chunks.
- AI providers are called only by the backend. Generated claims must be checked against retrieved passages and their source pages.

```mermaid
flowchart LR
  U[React frontend] -->|JWT API requests| A[FastAPI backend]
  A --> P[PDF validation and text extraction]
  P --> C[Page-linked chunks and optional embeddings]
  C --> D[(PostgreSQL with pgvector)]
  A --> R[Evidence retrieval]
  R --> M[AI provider orchestration]
  M --> V[Schema and evidence validation]
  V --> D
  V --> U
```

## Stage 1: local setup

Prerequisites: Python 3.12+, Node.js 20+, npm, Git, and Docker Desktop. Docker Desktop must be running before starting the database.

Open PowerShell in the repository folder:

```powershell
cd "D:\project nlp\ecommerce_return_classifier\Ai literature"
docker compose up -d db
docker compose ps
```

Expected result: the `db` service reports `healthy` after its first startup. The local-only database uses port `5432`; its development password is in `compose.yaml`. Do not reuse it outside this machine.

### Backend setup

Open a second PowerShell window in the repository folder:

```powershell
cd "D:\project nlp\ecommerce_return_classifier\Ai literature\backend"
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn app.main:app --reload
```

Expected result: the API starts at `http://127.0.0.1:8000`; interactive API documentation will be at `http://127.0.0.1:8000/docs`.

### Stage 2: backend foundation and database

The backend reads settings from `backend/.env`. SQLAlchemy uses one short-lived session per request. The `/health` route checks that the API process is alive; `/health/ready` also checks PostgreSQL and returns HTTP 503 until the database is available. The initial SQLAlchemy models cover users, papers, page-linked text chunks, analyses, audit events, and model usage.

After Docker Desktop is running, use PowerShell in the repository folder:

```powershell
docker compose up -d db
docker compose ps
```

Then use PowerShell in the `backend` folder to apply the included initial migration:

```powershell
cd "D:\project nlp\ecommerce_return_classifier\Ai literature\backend"
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Expected result: Alembic applies the included initial schema and the API readiness route reports `{"status":"ready","database":"connected"}`.

### Stage 3: accounts and access control

The API provides `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, and protected `GET /api/v1/auth/me`. Passwords are stored as bcrypt-SHA256 hashes; access tokens are signed JWTs. Authentication routes have an in-process limit of 10 requests per minute per client IP and path. The local `.env` contains a generated JWT key and is ignored by Git. Before deployment, configure a separate strong random `JWT_SECRET_KEY` of at least 32 characters and use a shared rate limiter if running multiple backend instances.

### Stage 4: PDF library

`POST /api/v1/papers/upload` accepts up to 10 PDFs per request (25 MB and 600 pages per file by default). It checks the extension and PDF signature, rejects encrypted or unreadable files, extracts selectable text page by page, and stores page-linked chunks. PyMuPDF is the preferred reader; a pure-Python pypdf fallback is used if the local system blocks PyMuPDF's native library. Image-only scanned PDFs are reported as unsupported until OCR is added. `GET /api/v1/papers` lists only the signed-in user's papers; `GET /api/v1/papers/{paper_id}` and `DELETE /api/v1/papers/{paper_id}` enforce ownership. Uploaded files are stored under the private backend storage directory using generated IDs, never the submitted filename.

### Frontend setup

Open a third PowerShell window in the repository folder:

```powershell
cd "D:\project nlp\ecommerce_return_classifier\Ai literature\frontend"
npm install
npm run dev
```

Vite prints the local address (normally `http://localhost:5173`). Sign in or create an account to access the research workspace.

## Project status and handoff

Stages 1–10 are implemented. Container packaging and the Nimbus deployment guide are prepared; live deployment and verification still require Nimbus project access and a PostgreSQL endpoint. See [architecture](docs/ARCHITECTURE.md), [evaluation report](docs/EVALUATION.md), and [Nimbus guide](docs/BYTEXL_NIMBUS.md).

### AI provider setup

Add one or more keys to `backend/.env` (`OPENAI_API_KEY`, `GOOGLE_API_KEY`, `GROQ_API_KEY`) and restart the API. Keys remain on the backend. Verify model access and current pricing for your account before use.

### Optional semantic search

Question answering works with lexical retrieval by default. To enable semantic retrieval, activate the backend environment and install `requirements-rag.txt`. The first semantic query may download embedding weights; PostgreSQL must support pgvector.

### Container deployment

Build backend and frontend separately. Set frontend build argument `VITE_API_BASE_URL`, configure backend secrets and CORS, and provide PostgreSQL/pgvector and private durable upload storage. Follow `docs/BYTEXL_NIMBUS.md`.

## Security notes

- Keep `.env` files and real credentials out of Git.
- Never place AI provider keys in frontend files.
- The compose database credentials are for local development only.
- Do not upload papers you are not authorized to process.
- The ten evaluation scenarios are controlled local simulations; live model, database, and Nimbus checks have not run in this environment.
