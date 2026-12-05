"""
AI Summary Pydantic Schemas.

Defines request and response validation models for Groq-powered
faculty appraisal summaries.
"""

from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.fdp import validate_academic_year_format


class AISummaryGenerateRequest(BaseModel):
    """Optional request body/parameters for generating an AI appraisal summary."""

    academic_year: str | None = Field(
        default=None,
        description="Optional academic year filter (e.g., '2025-2026').",
    )

    @field_validator("academic_year")
    @classmethod
    def validate_academic_year(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        return validate_academic_year_format(cleaned)


class AISummaryResponse(BaseModel):
    """Schema representing a stored AI appraisal summary."""

    id: int
    faculty_id: int
    academic_year: str | None
    summary_text: str
    total_records: int
    total_hours: float
    generated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AISummaryListResponse(BaseModel):
    """Response schema for listing AI summaries of a faculty member."""

    faculty_id: int
    total: int
    items: list[AISummaryResponse]
