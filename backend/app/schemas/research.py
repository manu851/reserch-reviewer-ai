from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EvidenceCitation(BaseModel):
    paper_id: UUID
    page_number: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=1_000)
    claim: str = Field(min_length=1, max_length=1_000)
    verified: bool = False


class ResearchAnalysis(BaseModel):
    title: str | None = None
    authors: list[str] = Field(default_factory=list)
    publication_year: int | None = Field(default=None, ge=1400, le=2200)
    research_objectives: list[str] = Field(default_factory=list)
    problem_statement: str | None = None
    methodology: str | None = None
    algorithms_and_technologies: list[str] = Field(default_factory=list)
    dataset: str | None = None
    experimental_results: list[str] = Field(default_factory=list)
    key_findings: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    future_research_directions: list[str] = Field(default_factory=list)
    evidence: list[EvidenceCitation] = Field(default_factory=list)


class PaperSummary(BaseModel):
    short_summary: str
    detailed_summary: str
    main_research_problem: str | None = None
    methodology_explanation: str | None = None
    important_findings: list[str] = Field(default_factory=list)
    conclusion: str | None = None
    evidence: list[EvidenceCitation] = Field(default_factory=list)


class VerificationResult(BaseModel):
    unsupported_claims: list[str] = Field(default_factory=list)
    disagreements: list[str] = Field(default_factory=list)
    corrections: list[str] = Field(default_factory=list)


class ComparisonEntry(BaseModel):
    paper_id: UUID
    title: str
    research_objectives: str | None = None
    methodology: str | None = None
    dataset: str | None = None
    algorithms_and_technologies: list[str] = Field(default_factory=list)
    results: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    evidence: list[EvidenceCitation] = Field(default_factory=list)


class PaperComparison(BaseModel):
    papers: list[ComparisonEntry]
    cross_paper_observations: list[str] = Field(default_factory=list)


class ResearchGap(BaseModel):
    description: str
    supporting_paper_ids: list[UUID]
    evidence: list[EvidenceCitation]
    why_further_research_may_help: str
    possible_future_direction: str
    is_suggestion: Literal[True] = True


class ResearchGapResult(BaseModel):
    gaps: list[ResearchGap] = Field(default_factory=list)
    note: str = "These are AI-generated suggestions, not proven facts."


class LiteratureReference(BaseModel):
    paper_id: UUID
    title: str
    authors: list[str] = Field(default_factory=list)
    publication_year: int | None = None
    cited_pages: list[int] = Field(default_factory=list)


class LiteratureReview(BaseModel):
    introduction: str
    overview_of_existing_research: str
    methodology_comparison: str
    findings_from_previous_studies: str
    limitations: str
    potential_research_gaps: str
    conclusion: str
    references: list[LiteratureReference]
    evidence: list[EvidenceCitation] = Field(default_factory=list)


class ResearchQuestion(BaseModel):
    paper_ids: list[UUID] = Field(min_length=1, max_length=8)
    question: str = Field(min_length=5, max_length=2_000)


class PaperSelection(BaseModel):
    paper_ids: list[UUID] = Field(min_length=2, max_length=8)


class QuestionAnswer(BaseModel):
    answer: str
    citations: list[EvidenceCitation] = Field(default_factory=list)


class ArtifactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    artifact_type: str
    title: str
    input_paper_ids: list[str]
    result: dict[str, Any]
    created_at: datetime


class PaperAnalysisRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    paper_id: UUID
    analysis_type: str
    result: dict[str, Any]
    created_at: datetime
