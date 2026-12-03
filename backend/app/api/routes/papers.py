import logging
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_paper
from app.core.config import get_settings
from app.db.session import get_db
from app.models import Paper, User
from app.schemas.paper import PaperRead, PaperUploadItem
from app.services.pdf_library import (
    PDFProcessingError,
    delete_stored_pdf,
    save_uploaded_pdf,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/papers", tags=["research papers"])


@router.post(
    "/upload",
    response_model=list[PaperUploadItem],
    status_code=status.HTTP_201_CREATED,
)
def upload_papers(
    files: list[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> list[PaperUploadItem]:
    settings = get_settings()
    if not files:
        raise HTTPException(status_code=400, detail="Select at least one PDF file.")
    if len(files) > settings.max_upload_files_per_request:
        raise HTTPException(
            status_code=413,
            detail=f"Upload at most {settings.max_upload_files_per_request} files per request.",
        )

    results: list[PaperUploadItem] = []
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    for uploaded_file in files:
        filename = uploaded_file.filename or ""
        try:
            content = uploaded_file.file.read(max_bytes + 1)
            if len(content) > max_bytes:
                raise PDFProcessingError(
                    f"The file exceeds the {settings.max_upload_size_mb} MB size limit."
                )
            stored = save_uploaded_pdf(
                database,
                owner_id=current_user.id,
                filename=filename,
                content=content,
            )
            results.append(
                PaperUploadItem(
                    filename=filename,
                    status="uploaded",
                    paper=PaperRead.model_validate(stored.paper),
                    page_count=stored.page_count,
                    chunk_count=stored.chunk_count,
                )
            )
        except PDFProcessingError as exc:
            results.append(
                PaperUploadItem(filename=filename, status="failed", error=str(exc))
            )
        except Exception:
            database.rollback()
            logger.exception("Paper upload failed for user %s", current_user.id)
            results.append(
                PaperUploadItem(
                    filename=filename,
                    status="failed",
                    error="The server could not save this paper. Please retry.",
                )
            )
        finally:
            uploaded_file.file.close()
    return results


@router.get("", response_model=list[PaperRead])
def list_papers(
    offset: int = 0,
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    database: Session = Depends(get_db),
) -> list[Paper]:
    if offset < 0 or limit < 1 or limit > 100:
        raise HTTPException(status_code=400, detail="Use offset >= 0 and limit between 1 and 100.")
    statement = (
        select(Paper)
        .where(Paper.owner_id == current_user.id)
        .order_by(Paper.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(database.scalars(statement).all())


@router.get("/{paper_id}", response_model=PaperRead)
def read_paper(paper: Paper = Depends(get_owned_paper)) -> Paper:
    return paper


@router.delete("/{paper_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_paper(
    paper: Paper = Depends(get_owned_paper),
    database: Session = Depends(get_db),
) -> None:
    storage_key = paper.storage_key
    database.delete(paper)
    database.commit()
    try:
        delete_stored_pdf(storage_key)
    except OSError:
        logger.exception("Could not remove stored PDF for paper %s", paper.id)
