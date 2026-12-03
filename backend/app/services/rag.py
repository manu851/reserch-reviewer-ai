import logging
import re
from collections import defaultdict
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import Paper, PaperChunk
from app.services.embeddings import embed_texts

logger = logging.getLogger(__name__)


def _terms(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-zA-Z0-9]{2,}", text.casefold())}


def _lexical_retrieve(chunks: list[PaperChunk], question: str, limit: int) -> list[PaperChunk]:
    query_terms = _terms(question)
    scored: list[tuple[float, PaperChunk]] = []
    for chunk in chunks:
        text_terms = _terms(chunk.content)
        overlap = len(query_terms & text_terms)
        phrase_bonus = 2.0 if question.casefold() in chunk.content.casefold() else 0.0
        scored.append((overlap + phrase_bonus, chunk))
    return [chunk for score, chunk in sorted(scored, key=lambda item: item[0], reverse=True)[:limit] if score > 0]


def retrieve_chunks(
    database: Session,
    *,
    owner_id: UUID,
    paper_ids: list[UUID],
    question: str,
    limit: int = 8,
) -> tuple[list[PaperChunk], dict[UUID, Paper], str]:
    selected_ids = list(dict.fromkeys(paper_ids))
    papers = list(
        database.scalars(
            select(Paper).where(Paper.owner_id == owner_id, Paper.id.in_(selected_ids))
        ).all()
    )
    if len(papers) != len(selected_ids):
        raise HTTPException(status_code=404, detail="One or more papers were not found.")

    chunks = list(
        database.scalars(
            select(PaperChunk)
            .where(PaperChunk.paper_id.in_(selected_ids))
            .order_by(PaperChunk.paper_id, PaperChunk.page_number, PaperChunk.chunk_index)
        ).all()
    )
    if not chunks:
        raise HTTPException(status_code=409, detail="The selected papers have no extracted text.")

    vectors = embed_texts([question])
    if vectors:
        try:
            missing = [chunk for chunk in chunks if chunk.embedding is None]
            if missing:
                chunk_vectors = embed_texts([chunk.content for chunk in missing])
                if chunk_vectors:
                    for chunk, vector in zip(missing, chunk_vectors, strict=True):
                        chunk.embedding = vector
                    database.commit()
            vector_query = (
                select(PaperChunk)
                .where(
                    PaperChunk.paper_id.in_(selected_ids),
                    PaperChunk.embedding.is_not(None),
                )
                .order_by(PaperChunk.embedding.cosine_distance(vectors[0]))
                .limit(limit)
            )
            semantic = list(database.scalars(vector_query).all())
            if semantic:
                return semantic, {paper.id: paper for paper in papers}, "sentence-transformers + pgvector"
        except SQLAlchemyError:
            database.rollback()
            logger.exception("Vector retrieval failed; using lexical retrieval")

    lexical = _lexical_retrieve(chunks, question, limit)
    if not lexical:
        lexical = chunks[: min(limit, len(chunks))]
    return lexical, {paper.id: paper for paper in papers}, "lexical fallback"


def retrieved_sources(chunks: list[PaperChunk], papers: dict[UUID, Paper]) -> list[dict[str, Any]]:
    grouped: dict[UUID, dict[int, list[str]]] = defaultdict(lambda: defaultdict(list))
    for chunk in chunks:
        grouped[chunk.paper_id][chunk.page_number].append(chunk.content)
    return [
        {
            "paper_id": paper_id,
            "title": papers[paper_id].title,
            "filename": papers[paper_id].original_filename,
            "pages": [
                {"page_number": page_number, "text": "\n".join(texts)}
                for page_number, texts in sorted(page_map.items())
            ],
        }
        for paper_id, page_map in grouped.items()
    ]
