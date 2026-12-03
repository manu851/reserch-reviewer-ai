from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class PaperRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    original_filename: str
    title: str | None
    file_size_bytes: int
    processing_status: str
    created_at: datetime


class PaperUploadItem(BaseModel):
    filename: str
    status: Literal["uploaded", "failed"]
    paper: PaperRead | None = None
    page_count: int | None = None
    chunk_count: int | None = None
    error: str | None = None
