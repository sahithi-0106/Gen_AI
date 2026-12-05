"""
Faculty ORM Model.

Represents the `faculty` table storing faculty member profiles and linking
them to their FDP participation records and AI-generated appraisal summaries.
"""

from datetime import datetime, timezone
from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utc_now() -> datetime:
    """Return current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Faculty(Base):
    """SQLAlchemy model for the `faculty` table."""

    __tablename__ = "faculty"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    faculty_id: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False, index=True
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    department: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    designation: Mapped[str | None] = mapped_column(String(120), nullable=True)
    email: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, nullable=False
    )

    # Relationships
    # Intentional deletion policy: `passive_deletes=True` paired with
    # `ondelete="RESTRICT"` on child foreign keys prevents accidental deletion
    # of a faculty member who still has FDP records or AI summaries.
    fdp_records: Mapped[list["FDPRecord"]] = relationship(
        "FDPRecord",
        back_populates="faculty",
        passive_deletes=True,
    )
    ai_summaries: Mapped[list["AISummary"]] = relationship(
        "AISummary",
        back_populates="faculty",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return (
            f"<Faculty(id={self.id}, faculty_id='{self.faculty_id}', "
            f"full_name='{self.full_name}')>"
        )
