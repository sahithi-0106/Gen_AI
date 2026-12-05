"""
FDP Record ORM Model.

Represents the `fdp_records` table storing Faculty Development Programme
participation records associated with faculty members.
"""

from datetime import date, datetime, timezone
from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utc_now() -> datetime:
    """Return current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class FDPRecord(Base):
    """SQLAlchemy model for the `fdp_records` table."""

    __tablename__ = "fdp_records"
    __table_args__ = (
        CheckConstraint("duration_hours > 0", name="ck_fdp_duration_positive"),
        CheckConstraint("end_date >= start_date", name="ck_fdp_valid_date_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    faculty_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("faculty.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    programme_title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    programme_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    organizing_institution: Mapped[str] = mapped_column(
        String(255), nullable=False, index=True
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    duration_hours: Mapped[float] = mapped_column(Float, nullable=False)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    mode: Mapped[str] = mapped_column(String(20), nullable=False)
    certificate_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utc_now, onupdate=_utc_now, nullable=False
    )

    # Relationship back to Faculty
    faculty: Mapped["Faculty"] = relationship(
        "Faculty",
        back_populates="fdp_records",
    )

    def __repr__(self) -> str:
        return (
            f"<FDPRecord(id={self.id}, faculty_id={self.faculty_id}, "
            f"programme_title='{self.programme_title}')>"
        )
