from collections import defaultdict, deque
from threading import Lock
from time import monotonic

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.db.session import engine
from app.api.routes.auth import router as auth_router
from app.api.routes.papers import router as papers_router
from app.api.routes.research import router as research_router
from app.api.routes.account import router as account_router
from app.api.routes.evaluations import router as evaluations_router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description="Backend API for evidence-supported research paper analysis.",
    version="0.2.0",
)

# Lightweight per-process guard for the student/demo deployment. Use a shared
# Redis/API-gateway limiter when running more than one backend instance.
_request_windows: dict[str, deque[float]] = defaultdict(deque)
_request_windows_lock = Lock()


@app.middleware("http")
async def api_rate_limit(request: Request, call_next):
    if request.url.path not in {"/health", "/health/ready"} and request.method != "OPTIONS":
        client_ip = request.client.host if request.client else "unknown"
        key = f"{client_ip}:{request.url.path.split('/')[1:3]}"
        now = monotonic()
        with _request_windows_lock:
            hits = _request_windows[key]
            while hits and now - hits[0] >= 60:
                hits.popleft()
            if len(hits) >= 120:
                return JSONResponse(status_code=429, content={"detail": "Request rate limit reached. Try again shortly."})
            hits.append(now)
    return await call_next(request)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(auth_router)
app.include_router(papers_router)
app.include_router(research_router)
app.include_router(account_router)
app.include_router(evaluations_router)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    """Process liveness; this endpoint does not require the database."""
    return {"status": "ok", "service": settings.app_name}


@app.get("/health/ready", tags=["health"])
def readiness_check() -> dict[str, str]:
    """Readiness check for the API and its PostgreSQL connection."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail="Database is not available. Start PostgreSQL and check DATABASE_URL.",
        ) from exc
    return {"status": "ready", "database": "connected"}
