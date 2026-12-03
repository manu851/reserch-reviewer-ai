from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_paper
from app.core.config import get_settings
from app.db.session import get_db
from app.models import Paper, User
from app.prompts.research import build_task_prompt
from app.schemas.research import (
    ArtifactRead,
    LiteratureReference,
    LiteratureReview,
    PaperAnalysisRead,
    PaperComparison,
    PaperSelection,
    PaperSummary,
    QuestionAnswer,
    ResearchAnalysis,
    ResearchGapResult,
    ResearchQuestion,
)
from app.services.research_workflows import (
    WorkflowResult,
    load_owned_sources,
    run_research_workflow,
    save_artifact,
    save_paper_analysis,
    validate_evidence,
)
from app.services.rag import retrieve_chunks, retrieved_sources

router = APIRouter(tags=["research workflows"])
ProviderChoice = Literal["auto", "openai", "gemini", "groq"]


def _require_text(sources: list[dict]) -> None:
    if not sources or not any(source["pages"] for source in sources):
        raise HTTPException(status_code=409, detail="The selected paper has no extracted text to analyze.")


def _run(
    *, database: Session, user: User, operation: str, task: str, sources: list[dict], schema: type,
    provider: ProviderChoice,
) -> WorkflowResult:
    settings = get_settings()
    if provider != "auto":
        preferred = provider
    elif operation in {"paper_summary", "paper_comparison", "research_gap_analysis", "literature_review", "rag_question"}:
        preferred = settings.summary_provider
    else:
        preferred = settings.analysis_provider
    return run_research_workflow(
        database=database,
        user_id=user.id,
        operation=operation,
        task=task,
        sources=sources,
        schema_type=schema,
        preferred_provider=preferred,
    )


@router.post(
    "/api/v1/papers/{paper_id}/analyze",
    response_model=PaperAnalysisRead,
    status_code=status.HTTP_201_CREATED,
)
def analyze_paper(
    paper: Paper = Depends(get_owned_paper),
    provider: ProviderChoice = Query(default="auto"),
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> PaperAnalysisRead:
    sources = load_owned_sources(database, current_user.id, [paper.id])
    _require_text(sources)
    workflow = _run(
        database=database,
        user=current_user,
        operation="paper_analysis",
        task="Extract the paper title, authors, year, objectives, problem, methods, algorithms, dataset, results, findings, limitations, and future work. For each important claim, provide a short exact quote and page number.",
        sources=sources,
        schema=ResearchAnalysis,
        provider=provider,
    )
    saved = save_paper_analysis(
        database, paper_id=paper.id, analysis_type="analysis", workflow=workflow
    )
    return PaperAnalysisRead.model_validate(saved)


@router.post(
    "/api/v1/papers/{paper_id}/summarize",
    response_model=PaperAnalysisRead,
    status_code=status.HTTP_201_CREATED,
)
def summarize_paper(
    paper: Paper = Depends(get_owned_paper),
    provider: ProviderChoice = Query(default="auto"),
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> PaperAnalysisRead:
    sources = load_owned_sources(database, current_user.id, [paper.id])
    _require_text(sources)
    workflow = _run(
        database=database,
        user=current_user,
        operation="paper_summary",
        task="Write a short and detailed summary in student-friendly language. Explain the main problem, methodology, important findings, and conclusion. Cite exact evidence with page numbers.",
        sources=sources,
        schema=PaperSummary,
        provider=provider,
    )
    saved = save_paper_analysis(database, paper_id=paper.id, analysis_type="summary", workflow=workflow)
    return PaperAnalysisRead.model_validate(saved)


@router.post(
    "/api/v1/papers/compare",
    response_model=ArtifactRead,
    status_code=status.HTTP_201_CREATED,
)
def compare_papers(
    selection: PaperSelection,
    provider: ProviderChoice = Query(default="auto"),
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> ArtifactRead:
    sources = load_owned_sources(database, current_user.id, selection.paper_ids)
    _require_text(sources)
    workflow = _run(
        database=database,
        user=current_user,
        operation="paper_comparison",
        task="Compare each selected study's objective, method, dataset, algorithms, results, strengths, and limitations. Separate direct observations from cross-paper interpretation and cite evidence for each paper.",
        sources=sources,
        schema=PaperComparison,
        provider=provider,
    )
    comparison = workflow.result
    expected_ids = {source["paper_id"] for source in sources}
    actual_ids = [item.paper_id for item in comparison.papers]
    if len(actual_ids) != len(expected_ids) or set(actual_ids) != expected_ids:
        raise HTTPException(status_code=422, detail="The comparison did not contain exactly the selected papers.")
    for item in comparison.papers:
        source = next((row for row in sources if row["paper_id"] == item.paper_id), None)
        if source is None:
            raise HTTPException(status_code=422, detail="The model referenced a paper outside the selection.")
        item.title = source.get("title") or source["filename"]
    title = "Comparison: " + ", ".join(source.get("title") or source["filename"] for source in sources[:3])
    return ArtifactRead.model_validate(
        save_artifact(database, owner_id=current_user.id, artifact_type="comparison", title=title, sources=sources, workflow=workflow)
    )


@router.post(
    "/api/v1/research/gaps",
    response_model=ArtifactRead,
    status_code=status.HTTP_201_CREATED,
)
def identify_research_gaps(
    selection: PaperSelection,
    provider: ProviderChoice = Query(default="auto"),
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> ArtifactRead:
    sources = load_owned_sources(database, current_user.id, selection.paper_ids)
    _require_text(sources)
    workflow = _run(
        database=database,
        user=current_user,
        operation="research_gap_analysis",
        task="Suggest potential research gaps across these studies. For each, explain what is missing, list supporting uploaded paper IDs, provide exact page evidence, say why more research may help, and suggest a direction. Treat every gap as a tentative suggestion, never a proven fact.",
        sources=sources,
        schema=ResearchGapResult,
        provider=provider,
    )
    allowed_ids = {source["paper_id"] for source in sources}
    for gap in workflow.result.gaps:
        gap.supporting_paper_ids = [paper_id for paper_id in gap.supporting_paper_ids if paper_id in allowed_ids]
        gap.evidence = [cite for cite in gap.evidence if cite.verified and cite.paper_id in allowed_ids]
    workflow.result.gaps = [gap for gap in workflow.result.gaps if gap.supporting_paper_ids and gap.evidence]
    return ArtifactRead.model_validate(
        save_artifact(
            database,
            owner_id=current_user.id,
            artifact_type="research_gaps",
            title="Potential research gaps",
            sources=sources,
            workflow=workflow,
        )
    )


@router.post(
    "/api/v1/research/literature-review",
    response_model=ArtifactRead,
    status_code=status.HTTP_201_CREATED,
)
def generate_literature_review(
    selection: PaperSelection,
    provider: ProviderChoice = Query(default="auto"),
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> ArtifactRead:
    sources = load_owned_sources(database, current_user.id, selection.paper_ids)
    _require_text(sources)
    workflow = _run(
        database=database,
        user=current_user,
        operation="literature_review",
        task="Draft a structured literature review with an introduction, existing-research overview, methodology comparison, previous findings, limitations, tentative research gaps, conclusion, evidence, and references. Base every section on the uploaded sources. Do not invent references, author names, publication years, or page numbers.",
        sources=sources,
        schema=LiteratureReview,
        provider=provider,
    )
    review_result, evidence_report = validate_evidence(workflow.result, sources)
    source_map = {source["paper_id"]: source for source in sources}
    supported_pages: dict[UUID, set[int]] = {}
    for citation in review_result.evidence:
        if citation.verified:
            supported_pages.setdefault(citation.paper_id, set()).add(citation.page_number)
    review_result.references = [
        LiteratureReference(
            paper_id=paper_id,
            title=source.get("title") or source["filename"],
            authors=[],
            publication_year=None,
            cited_pages=sorted(supported_pages.get(paper_id, set())),
        )
        for paper_id, source in source_map.items()
    ]
    verification = {**workflow.verification, "evidence": evidence_report}
    workflow = WorkflowResult(
        result=review_result,
        verification=verification,
        primary_provider=workflow.primary_provider,
        verifier_provider=workflow.verifier_provider,
    )
    title = "Literature review: " + ", ".join(source.get("title") or source["filename"] for source in sources[:2])
    return ArtifactRead.model_validate(
        save_artifact(
            database,
            owner_id=current_user.id,
            artifact_type="literature_review",
            title=title,
            sources=sources,
            workflow=workflow,
        )
    )


@router.post("/api/v1/research/ask", response_model=ArtifactRead, status_code=status.HTTP_201_CREATED)
def ask_research_question(
    request: ResearchQuestion,
    provider: ProviderChoice = Query(default="auto"),
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> ArtifactRead:
    chunks, papers, retrieval_method = retrieve_chunks(
        database,
        owner_id=current_user.id,
        paper_ids=request.paper_ids,
        question=request.question,
    )
    sources = retrieved_sources(chunks, papers)
    workflow = _run(
        database=database,
        user=current_user,
        operation="rag_question",
        task=(
            "Answer the research question using only the retrieved passages. If the passages do not answer it, say so. "
            "Attach an exact quotation and page citation to each supported answer. Question: " + request.question
        ),
        sources=sources,
        schema=QuestionAnswer,
        provider=provider,
    )
    workflow.verification["retrieval_method"] = retrieval_method
    title = "Question: " + request.question[:440]
    return ArtifactRead.model_validate(
        save_artifact(
            database,
            owner_id=current_user.id,
            artifact_type="question_answer",
            title=title,
            sources=sources,
            workflow=workflow,
        )
    )
