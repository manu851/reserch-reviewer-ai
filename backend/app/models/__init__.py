"""Import all models here so SQLAlchemy and Alembic can discover their tables."""

from app.db.base import Base
from app.models.artifact import GeneratedArtifact
from app.models.activity import AuditLog, ModelUsageLog
from app.models.analysis import PaperAnalysis
from app.models.paper import Paper, PaperChunk
from app.models.user import User

__all__ = [
    "AuditLog",
    "Base",
    "GeneratedArtifact",
    "ModelUsageLog",
    "Paper",
    "PaperAnalysis",
    "PaperChunk",
    "User",
]
