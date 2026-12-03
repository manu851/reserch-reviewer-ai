# ByteXL Nimbus deployment guide

The project has separate frontend and backend containers. Use managed PostgreSQL with the `vector` extension and private durable storage for uploaded PDFs. Do not expose the database publicly.

## Before deployment

- Confirm the Nimbus project supports two web/container services and persistent private files, or configure private object storage.
- Provision PostgreSQL with pgvector and apply the Alembic migration after the database is reachable.
- Set backend secrets: `APP_ENV=production`, `DATABASE_URL`, a random `JWT_SECRET_KEY` of at least 32 characters, and one or more provider keys.
- Set `CORS_ORIGINS` to the exact frontend origin. Do not combine wildcard origins with credentials.
- Build the frontend with `VITE_API_BASE_URL` set to the public backend URL.
- Persist uploads outside ephemeral container storage.

## Container settings

- Backend context: `backend/`; Dockerfile: `backend/Dockerfile`; port `8000`; health path `/health/ready`.
- Frontend context: `frontend/`; Dockerfile: `frontend/Dockerfile`; port `80`; build argument `VITE_API_BASE_URL`.
- Backend uses the platform `PORT` value when provided.
- Run `python -m alembic upgrade head` once as a backend release step.

## Smoke checks

1. Open the frontend and register a test account.
2. Confirm backend `/health` and `/health/ready` are healthy.
3. Upload a selectable-text PDF and generate a summary.
4. Check a cited quote/page against the uploaded paper.
5. Restart the backend and confirm the PDF remains available; confirm another account cannot access it.
6. Check that provider keys are absent from frontend files and logs do not reveal secrets or paper text.

Nimbus dashboard fields, database products, persistent storage, and secret injection depend on the specific account and project. The repository is prepared for deployment, but no Nimbus deployment has been run because no project/database access was provided.
