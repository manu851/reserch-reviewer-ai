import json
import logging
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, TypeVar
from uuid import UUID

from fastapi import HTTPException, status
from pydantic import BaseModel, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AuditLog, GeneratedArtifact, ModelUsageLog, Paper, PaperAnalysis, PaperChunk
from app.prompts.research import CORE_INSTRUCTIONS, build_task_prompt, source_context
from app.schemas.research import EvidenceCitation, VerificationResult
from app.services.ai_providers import (
    AIProviderError,
    ProviderResponse,
    generate_json,
    provider_order,
)

logger = logging.getLogger(__name__)
ModelT = TypeVar("ModelT", bound=BaseModel)


@dataclass(frozen=True)
class WorkflowResult:
    result: BaseModel
    verification: dict[str, Any]
    primary_provider: str
    verifier_provider: str | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "data": self.result.model_dump(mode="json"),
            "verification": self.verification,
        }


def load_owned_sources(database: Session, owner_id: UUID, paper_ids: list[UUID]) -> list[dict[str, Any]]:
    unique_ids = list(dict.fromkeys(paper_ids))
    papers = list(
        database.scalars(
            select(Paper).where(Paper.owner_id == owner_id, Paper.id.in_(unique_ids))
        ).all()
    )
    if len(papers) != len(unique_ids):
        raise HTTPException(status_code=404, detail="One or more papers were not found.")

    chunks = list(
        database.scalars(
            select(PaperChunk)
            .where(PaperChunk.paper_id.in_(unique_ids))
            .order_by(PaperChunk.paper_id, PaperChunk.page_number, PaperChunk.chunk_index)
        ).all()
    )
    grouped: dict[UUID, dict[int, list[str]]] = {paper.id: {} for paper in papers}
    for chunk in chunks:
        grouped[chunk.paper_id].setdefault(chunk.page_number, []).append(chunk.content)

    return [
        {
            "paper_id": paper.id,
            "title": paper.title,
            "filename": paper.original_filename,
            "pages": [
                {"page_number": page_number, "text": "\n".join(texts)}
                for page_number, texts in sorted(grouped[paper.id].items())
            ],
        }
        for paper in papers
    ]


def _json_payload(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*|\s*```$", "", stripped, flags=re.IGNORECASE)
    return stripped


def _call_validated(
    *,
    providers: list[str],
    schema_type: type[ModelT],
    system_prompt: str,
    prompt: str,
    database: Session,
    user_id: UUID,
    operation: str,
    preferred_provider: str,
) -> tuple[ModelT, ProviderResponse]:
    last_error: Exception | None = None
    last_failure = ""
    for provider in providers:
        retry_prompt = prompt
        for attempt in range(2):
            try:
                response = generate_json(
                    provider,
                    system_prompt=system_prompt,
                    user_prompt=retry_prompt,
                    schema=schema_type.model_json_schema(),
                )
                database.add(
                    ModelUsageLog(
                        user_id=user_id,
                        provider=response.provider,
                        model_name=response.model,
                        operation=operation,
                        prompt_tokens=response.input_tokens,
                        completion_tokens=response.output_tokens,
                        estimated_cost_usd=response.estimated_cost_usd(),
                        fallback_used=response.provider != preferred_provider or attempt > 0,
                    )
                )
                database.commit()
                parsed = schema_type.model_validate_json(_json_payload(response.text))
                return parsed, response
            except ValidationError as exc:
                last_error = exc
                last_failure = f"{provider} returned JSON that did not match the required response format."
                database.rollback()
                if attempt == 0:
                    retry_prompt = (
                        prompt
                        + "\nYour previous output did not match the required schema. Return one valid JSON object that matches it exactly."
                    )
                    continue
                break
            except AIProviderError as exc:
                last_error = exc
                last_failure = str(exc)
                database.rollback()
                logger.warning("AI provider %s failed during %s: %s", provider, operation, exc)
                break
            except Exception:
                database.rollback()
                logger.exception("Unexpected AI workflow error during %s", operation)
                raise HTTPException(
                    status_code=503,
                    detail="The AI workflow could not be completed. Check the backend logs.",
                )

    logger.warning("All configured providers failed during %s: %s", operation, last_failure or "no provider response")
    if last_failure and "HTTP 401" in last_failure or last_failure and "HTTP 403" in last_failure:
        detail = "The AI provider rejected its API key (HTTP 401/403). Replace the provider key in backend/.env and restart the backend."
    elif "HTTP 429" in last_failure:
        detail = "The AI provider quota or rate limit was reached (HTTP 429). Check that provider account's quota and billing."
    elif "HTTP 404" in last_failure:
        detail = "The configured AI model was not found (HTTP 404). Check the model name in backend/.env."
    elif "HTTP 400" in last_failure:
        detail = "The AI provider rejected the request format (HTTP 400). The backend log identifies the provider; check its model and request compatibility."
    elif "did not match the required response format" in last_failure:
        detail = "The AI provider replied, but its JSON did not match ResearchMate's response format after a retry. Try again or use another provider."
    elif last_failure:
        detail = f"AI provider request failed: {last_failure} Check the backend terminal for details."
    else:
        detail = "No configured AI provider could complete this request. Add a provider API key in backend/.env and restart the backend."
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=detail,
    )


def _normalise_quote(text: str) -> str:
    return " ".join(text.casefold().split())


def validate_evidence(result: BaseModel, sources: list[dict[str, Any]]) -> tuple[BaseModel, dict[str, int]]:
    pages: dict[tuple[UUID, int], str] = {}
    for source in sources:
        for page in source["pages"]:
            pages[(source["paper_id"], page["page_number"])] = _normalise_quote(page["text"])

    counts = {"checked": 0, "verified": 0, "unverified": 0}

    def verify_value(value: Any) -> Any:
        if isinstance(value, BaseModel) and all(
            hasattr(value, field) for field in ("paper_id", "page_number", "quote", "claim")
        ):
            source = pages.get((value.paper_id, value.page_number), "")
            quote = _normalise_quote(value.quote)
            is_verified = bool(quote and quote in source)
            counts["checked"] += 1
            counts["verified"] += int(is_verified)
            counts["unverified"] += int(not is_verified)
            return value.model_copy(update={"verified": is_verified})
        if isinstance(value, BaseModel):
            updates = {
                name: verify_value(field_value)
                for name, field_value in value
                if isinstance(field_value, (BaseModel, list))
            }
            return value.model_copy(update=updates) if updates else value
        if isinstance(value, list):
            return [verify_value(item) for item in value]
        return value

    return verify_value(result), counts


def _record_workflow_start(database: Session, user_id: UUID, operation: str) -> None:
    settings = get_settings()
    now = datetime.now(UTC)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    from sqlalchemy import text

    database.execute(
        text("SELECT pg_advisory_xact_lock(hashtext(:user_id))"),
        {"user_id": str(user_id)},
    )
    request_count = database.scalar(
        select(func.count(AuditLog.id)).where(
            AuditLog.actor_user_id == user_id,
            AuditLog.event_type == "ai.workflow.started",
            AuditLog.created_at >= midnight,
        )
    ) or 0
    spent = database.scalar(
        select(func.coalesce(func.sum(ModelUsageLog.estimated_cost_usd), 0)).where(
            ModelUsageLog.user_id == user_id,
            ModelUsageLog.created_at >= midnight,
        )
    ) or 0
    if not daily_budget_allows(request_count, float(spent), settings):
        if request_count >= settings.max_daily_ai_requests_per_user:
            raise HTTPException(status_code=429, detail="Daily AI request limit reached for this account.")
        raise HTTPException(status_code=429, detail="Daily AI spending limit reached for this account.")
    database.add(
        AuditLog(actor_user_id=user_id, event_type="ai.workflow.started", resource_type=operation)
    )
    database.commit()


def daily_budget_allows(request_count: int, spent_usd: float, settings=None) -> bool:
    configured = settings or get_settings()
    if request_count >= configured.max_daily_ai_requests_per_user:
        return False
    if spent_usd >= configured.max_daily_ai_cost_usd_per_user:
        return False
    return True


def run_research_workflow(
    *,
    database: Session,
    user_id: UUID,
    operation: str,
    task: str,
    sources: list[dict[str, Any]],
    schema_type: type[ModelT],
    preferred_provider: str,
) -> WorkflowResult:
    settings = get_settings()
    primary_candidates = provider_order(preferred_provider)
    if not primary_candidates:
        raise HTTPException(
            status_code=503,
            detail="No AI API key is configured. Add OPENAI_API_KEY, GOOGLE_API_KEY, or GROQ_API_KEY to backend/.env.",
        )

    _record_workflow_start(database, user_id, operation)
    prompt = build_task_prompt(task, sources, settings.max_ai_input_chars)
    result, primary_call = _call_validated(
        providers=primary_candidates,
        schema_type=schema_type,
        system_prompt=CORE_INSTRUCTIONS,
        prompt=prompt,
        database=database,
        user_id=user_id,
        operation=operation,
        preferred_provider=preferred_provider,
    )
    result, evidence_report = validate_evidence(result, sources)

    verifier_candidates = provider_order(settings.verifier_provider, exclude={primary_call.provider})
    verification: dict[str, Any] = {
        "status": "unavailable",
        "provider": None,
        "disagreements": [],
        "unsupported_claims": [],
        "corrections": [],
        "evidence": evidence_report,
        "note": "Independent model verification was not available; this does not guarantee accuracy.",
    }
    if verifier_candidates:
        verification_prompt = (
            "Independently check the draft against the supplied source passages. Identify only claims "
            "that are contradicted or unsupported. Compare the draft to the passages; do not trust it.\n"
            f"DRAFT JSON:\n{json.dumps(result.model_dump(mode='json'), ensure_ascii=False)}\n"
            f"SOURCE DATA:\n{source_context(sources, settings.max_ai_input_chars)}"
        )
        try:
            verifier_result, verifier_call = _call_validated(
                providers=verifier_candidates,
                schema_type=VerificationResult,
                system_prompt=CORE_INSTRUCTIONS,
                prompt=verification_prompt,
                database=database,
                user_id=user_id,
                operation=f"{operation}_verification",
                preferred_provider=settings.verifier_provider,
            )
            verification.update(
                {
                    "status": "checked",
                    "provider": verifier_call.provider,
                    "disagreements": verifier_result.disagreements,
                    "unsupported_claims": verifier_result.unsupported_claims,
                    "corrections": verifier_result.corrections,
                    "note": "A second model reviewed the draft; disagreement checks do not prove correctness.",
                }
            )
        except HTTPException:
            verification["status"] = "failed"
            verification["note"] = "The independent verification call failed; review source evidence carefully."

    database.add(
        AuditLog(actor_user_id=user_id, event_type="ai.workflow.completed", resource_type=operation)
    )
    database.commit()
    return WorkflowResult(
        result=result,
        verification=verification,
        primary_provider=primary_call.provider,
        verifier_provider=verification["provider"],
    )


def save_paper_analysis(
    database: Session,
    *,
    paper_id: UUID,
    analysis_type: str,
    workflow: WorkflowResult,
) -> PaperAnalysis:
    record = PaperAnalysis(
        paper_id=paper_id,
        analysis_type=analysis_type,
        result=workflow.as_dict(),
    )
    database.add(record)
    database.commit()
    database.refresh(record)
    return record


def save_artifact(
    database: Session,
    *,
    owner_id: UUID,
    artifact_type: str,
    title: str,
    sources: list[dict[str, Any]],
    workflow: WorkflowResult,
) -> GeneratedArtifact:
    artifact = GeneratedArtifact(
        owner_id=owner_id,
        artifact_type=artifact_type,
        title=title[:500],
        input_paper_ids=[str(source["paper_id"]) for source in sources],
        result=workflow.as_dict(),
    )
    database.add(artifact)
    database.commit()
    database.refresh(artifact)
    return artifact
