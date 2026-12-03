from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models import AuditLog, GeneratedArtifact, ModelUsageLog, Paper, PaperAnalysis, User
from app.services.ai_providers import available_providers

router = APIRouter(prefix="/api/v1", tags=["dashboard and history"])


@router.get("/dashboard")
def read_dashboard(
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> dict[str, Any]:
    paper_count = database.scalar(
        select(func.count(Paper.id)).where(Paper.owner_id == current_user.id)
    ) or 0
    analysis_count = database.scalar(
        select(func.count(PaperAnalysis.id))
        .join(Paper, Paper.id == PaperAnalysis.paper_id)
        .where(Paper.owner_id == current_user.id, PaperAnalysis.analysis_type == "analysis")
    ) or 0
    summary_count = database.scalar(
        select(func.count(PaperAnalysis.id))
        .join(Paper, Paper.id == PaperAnalysis.paper_id)
        .where(Paper.owner_id == current_user.id, PaperAnalysis.analysis_type == "summary")
    ) or 0

    artifact_counts = dict(
        database.execute(
            select(GeneratedArtifact.artifact_type, func.count(GeneratedArtifact.id))
            .where(GeneratedArtifact.owner_id == current_user.id)
            .group_by(GeneratedArtifact.artifact_type)
        ).all()
    )
    usage_rows = list(
        database.execute(
            select(
                ModelUsageLog.provider,
                ModelUsageLog.model_name,
                func.count(ModelUsageLog.id),
                func.coalesce(func.sum(ModelUsageLog.prompt_tokens), 0),
                func.coalesce(func.sum(ModelUsageLog.completion_tokens), 0),
                func.coalesce(func.sum(ModelUsageLog.estimated_cost_usd), 0),
            )
            .where(ModelUsageLog.user_id == current_user.id)
            .group_by(ModelUsageLog.provider, ModelUsageLog.model_name)
        ).all()
    )
    recent = list(
        database.scalars(
            select(AuditLog)
            .where(AuditLog.actor_user_id == current_user.id)
            .order_by(AuditLog.created_at.desc())
            .limit(8)
        ).all()
    )
    return {
        "total_papers": paper_count,
        "completed_analyses": analysis_count,
        "generated_summaries": summary_count,
        "comparisons": artifact_counts.get("comparison", 0),
        "research_gaps": artifact_counts.get("research_gaps", 0),
        "literature_reviews": artifact_counts.get("literature_review", 0),
        "question_answers": artifact_counts.get("question_answer", 0),
        "model_usage": [
            {
                "provider": row[0],
                "model": row[1],
                "requests": row[2],
                "input_tokens": row[3],
                "output_tokens": row[4],
                "estimated_cost_usd": float(row[5]),
            }
            for row in usage_rows
        ],
        "recent_activities": [
            {
                "event_type": item.event_type,
                "resource_type": item.resource_type,
                "resource_id": item.resource_id,
                "created_at": item.created_at,
            }
            for item in recent
        ],
    }


@router.get("/history")
def read_history(
    offset: int = 0,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    if offset < 0 or limit < 1 or limit > 100:
        from fastapi import HTTPException

        raise HTTPException(status_code=400, detail="Use offset >= 0 and limit between 1 and 100.")

    analyses = list(
        database.scalars(
            select(PaperAnalysis)
            .join(Paper, Paper.id == PaperAnalysis.paper_id)
            .where(Paper.owner_id == current_user.id)
            .order_by(PaperAnalysis.created_at.desc())
            .limit(limit)
        ).all()
    )
    artifacts = list(
        database.scalars(
            select(GeneratedArtifact)
            .where(GeneratedArtifact.owner_id == current_user.id)
            .order_by(GeneratedArtifact.created_at.desc())
            .limit(limit)
        ).all()
    )
    entries = [
        {
            "id": str(item.id),
            "kind": item.analysis_type,
            "title": item.analysis_type.replace("_", " ").title(),
            "paper_id": str(item.paper_id),
            "created_at": item.created_at,
            "result": item.result,
        }
        for item in analyses
    ] + [
        {
            "id": str(item.id),
            "kind": item.artifact_type,
            "title": item.title,
            "paper_ids": item.input_paper_ids,
            "created_at": item.created_at,
            "result": item.result,
        }
        for item in artifacts
    ]
    entries.sort(key=lambda entry: entry["created_at"], reverse=True)
    return entries[offset : offset + limit]


@router.get("/settings")
def read_settings(current_user: User = Depends(get_current_user)) -> dict[str, Any]:
    settings = get_settings()
    configured = set(available_providers(settings))
    models = {
        "openai": settings.openai_model,
        "gemini": settings.gemini_model,
        "groq": settings.groq_model,
    }
    return {
        "providers": [
            {"name": name, "model": model, "configured": name in configured}
            for name, model in models.items()
        ],
        "daily_ai_request_limit": settings.max_daily_ai_requests_per_user,
        "daily_ai_cost_limit_usd": settings.max_daily_ai_cost_usd_per_user,
        "access_token_expire_minutes": settings.access_token_expire_minutes,
        "api_keys_live_in_backend_env": True,
        "user_id": str(current_user.id),
    }
