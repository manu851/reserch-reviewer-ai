import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AuditLog, Paper, PaperChunk

logger = logging.getLogger(__name__)
CHUNK_SIZE_CHARS = 1_200
CHUNK_OVERLAP_CHARS = 150


class PDFProcessingError(ValueError):
    """A safe, user-displayable PDF validation or extraction error."""


@dataclass(frozen=True)
class StoredPaper:
    paper: Paper
    page_count: int
    chunk_count: int


def _clean_filename(filename: str | None) -> str:
    if not filename:
        raise PDFProcessingError("The uploaded file has no filename.")
    name = filename.replace("\\", "/").rsplit("/", 1)[-1].strip()
    if not name or len(name) > 255:
        raise PDFProcessingError("The filename must be between 1 and 255 characters.")
    if Path(name).suffix.lower() != ".pdf":
        raise PDFProcessingError("Only PDF files are accepted.")
    return name


def _extract_pages(content: bytes) -> list[str]:
    if len(content) < 8 or b"%PDF-" not in content[:1024]:
        raise PDFProcessingError("This file does not appear to be a valid PDF.")

    try:
        try:
            import fitz
        except ImportError:
            fitz = None

        if fitz is not None:
            with fitz.open(stream=content, filetype="pdf") as document:
                if document.needs_pass:
                    raise PDFProcessingError("Password-protected PDFs are not supported.")
                if document.page_count == 0:
                    raise PDFProcessingError("This PDF has no pages.")
                if document.page_count > get_settings().max_pdf_pages:
                    raise PDFProcessingError(
                        f"This PDF exceeds the {get_settings().max_pdf_pages}-page limit."
                    )
                pages = [page.get_text("text").strip() for page in document]
        else:
            from io import BytesIO

            from pypdf import PdfReader

            document = PdfReader(BytesIO(content), strict=True)
            if document.is_encrypted:
                raise PDFProcessingError("Password-protected PDFs are not supported.")
            if len(document.pages) == 0:
                raise PDFProcessingError("This PDF has no pages.")
            if len(document.pages) > get_settings().max_pdf_pages:
                raise PDFProcessingError(
                    f"This PDF exceeds the {get_settings().max_pdf_pages}-page limit."
                )
            pages = [(page.extract_text() or "").strip() for page in document.pages]
    except PDFProcessingError:
        raise
    except ImportError as exc:
        raise PDFProcessingError("No supported PDF reader is installed.") from exc
    except Exception as exc:
        raise PDFProcessingError("The PDF is unreadable or damaged.") from exc

    if not any(pages):
        raise PDFProcessingError(
            "No selectable text was found. Scanned image-only PDFs are not supported yet."
        )
    return pages


def _split_text(text: str) -> list[str]:
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + CHUNK_SIZE_CHARS, len(text))
        if end < len(text):
            split_at = text.rfind(" ", start + CHUNK_SIZE_CHARS // 2, end)
            if split_at > start:
                end = split_at
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        next_start = max(start + 1, end - CHUNK_OVERLAP_CHARS)
        while next_start < len(text) and not text[next_start].isspace():
            next_start += 1
        start = next_start
    return chunks


def _stored_file_path(storage_key: str) -> Path:
    settings = get_settings()
    root = settings.upload_directory
    if not root.is_absolute():
        root = (Path(__file__).resolve().parents[2] / root).resolve()
    else:
        root = root.resolve()
    candidate = (root / storage_key).resolve()
    if candidate == root or root not in candidate.parents:
        raise ValueError("Stored file path is outside the configured upload directory.")
    return candidate


def save_uploaded_pdf(
    database: Session,
    *,
    owner_id: UUID,
    filename: str | None,
    content: bytes,
) -> StoredPaper:
    clean_name = _clean_filename(filename)
    if len(content) > get_settings().max_upload_size_mb * 1024 * 1024:
        raise PDFProcessingError(
            f"The file exceeds the {get_settings().max_upload_size_mb} MB size limit."
        )
    pages = _extract_pages(content)
    digest = hashlib.sha256(content).hexdigest()
    duplicate = database.scalar(
        select(Paper.id).where(Paper.owner_id == owner_id, Paper.sha256 == digest)
    )
    if duplicate is not None:
        raise PDFProcessingError("This PDF is already in your research library.")

    paper_id = uuid4()
    storage_key = f"{owner_id}/{paper_id}.pdf"
    file_path = _stored_file_path(storage_key)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with file_path.open("xb") as stored_file:
            stored_file.write(content)

        paper = Paper(
            id=paper_id,
            owner_id=owner_id,
            original_filename=clean_name,
            storage_key=storage_key,
            sha256=digest,
            file_size_bytes=len(content),
            processing_status="ready",
        )
        database.add(paper)
        chunk_index = 0
        for page_number, page_text in enumerate(pages, start=1):
            for chunk_text in _split_text(page_text):
                database.add(
                    PaperChunk(
                        paper_id=paper_id,
                        page_number=page_number,
                        chunk_index=chunk_index,
                        content=chunk_text,
                    )
                )
                chunk_index += 1
        database.add(
            AuditLog(
                actor_user_id=owner_id,
                event_type="paper.uploaded",
                resource_type="paper",
                resource_id=str(paper_id),
                details={"filename": clean_name, "page_count": len(pages)},
            )
        )
        database.commit()
    except SQLAlchemyError:
        database.rollback()
        file_path.unlink(missing_ok=True)
        logger.exception("Could not store uploaded paper metadata")
        raise
    except OSError:
        database.rollback()
        file_path.unlink(missing_ok=True)
        logger.exception("Could not store uploaded PDF file")
        raise

    database.refresh(paper)
    return StoredPaper(paper=paper, page_count=len(pages), chunk_count=chunk_index)


def delete_stored_pdf(storage_key: str) -> None:
    _stored_file_path(storage_key).unlink(missing_ok=True)
