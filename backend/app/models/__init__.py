"""SQLAlchemy ORM models package."""

from app.models.ai_summary import AISummary
from app.models.faculty import Faculty
from app.models.fdp import FDPRecord

__all__ = ["Faculty", "FDPRecord", "AISummary"]
