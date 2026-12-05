"""
AI Summary ORM Model.

Represents the `ai_summaries` table storing Groq-generated appraisal summaries
backed by verified FDP record counts and participation hours.
"""

from datetime import datetime, timezone
from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utc_now() -> datetime:
    """Return current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class AISummary(Base):
    """SQLAlchemy model for the `ai_summaries` table."""

    __tablename__ = "ai_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    faculty_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("faculty.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    academic_year: Mapped[str | None] = mapped_column(
        String(20), nullable=True, index=True
    )
    summary_text: Mapped[str] = mapped_column(Text, nullable=False)
    total_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_hours: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, nullable=False
    )

    # Relationship back to Faculty
    faculty: Mapped["Faculty"] = relationship(
        "Faculty",
        back_populates="ai_summaries",
    )

    def __repr__(self) -> str:
        return (
            f"<AISummary(id={self.id}, faculty_id={self.faculty_id}, "
            f"academic_year='{self.academic_year}')>"
        )
