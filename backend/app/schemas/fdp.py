"""
FDP Record Pydantic Schemas.

Defines supported programme types, delivery modes, strict date/duration/academic-year
validators, and request/response schemas for FDP participation records.
"""

import re
from datetime import date, datetime
from enum import Enum
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ACADEMIC_YEAR_PATTERN = re.compile(r"^(\d{4})-(\d{4})$")


class ProgrammeType(str, Enum):
    """Supported Faculty Development Programme categories."""

    FDP = "Faculty Development Programme (FDP)"
    WORKSHOP = "Workshop"
    SEMINAR = "Seminar"
    CONFERENCE = "Conference"
    TRAINING_PROGRAMME = "Training Programme"
    OTHER = "Other"


class ProgrammeMode(str, Enum):
    """Supported delivery modes for FDP programmes."""

    ONLINE = "Online"
    OFFLINE = "Offline"
    HYBRID = "Hybrid"


def validate_academic_year_format(value: str) -> str:
    """
    Validate that academic_year follows `YYYY-YYYY` where the second year
    is exactly one greater than the first year (e.g., `2025-2026`).
    """
    cleaned = value.strip()
    match = ACADEMIC_YEAR_PATTERN.match(cleaned)
    if not match:
        raise ValueError(
            "academic_year must follow the format 'YYYY-YYYY', e.g., '2025-2026'."
        )
    start_year = int(match.group(1))
    end_year = int(match.group(2))
    if end_year != start_year + 1:
        raise ValueError(
            "academic_year end year must be consecutive (start year + 1), e.g., '2025-2026'."
        )
    return cleaned


def _strip_required_text(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be empty or whitespace.")
    return cleaned


class FDPBase(BaseModel):
    """Shared FDP record fields and validation rules."""

    faculty_id: int = Field(
        ...,
        gt=0,
        description="Primary key ID of the existing faculty member.",
    )
    programme_title: str = Field(
        ...,
        min_length=2,
        max_length=255,
        description="Title of the attended programme.",
    )
    programme_type: ProgrammeType = Field(
        ...,
        description="Category of the programme.",
    )
    organizing_institution: str = Field(
        ...,
        min_length=2,
        max_length=255,
        description="Name of the organizing institution or body.",
    )
    start_date: date = Field(..., description="Programme start date (YYYY-MM-DD).")
    end_date: date = Field(..., description="Programme end date (YYYY-MM-DD).")
    duration_hours: float = Field(
        ...,
        gt=0,
        description="Total participation duration in hours (must be > 0).",
    )
    academic_year: str = Field(
        ...,
        description="Academic year in YYYY-YYYY format (e.g., 2025-2026).",
    )
    mode: ProgrammeMode = Field(
        ...,
        description="Delivery mode: Online, Offline, or Hybrid.",
    )
    certificate_reference: str | None = Field(
        default=None,
        max_length=255,
        description="Optional certificate number or reference URL/ID.",
    )
    description: str | None = Field(
        default=None,
        description="Optional description or topics covered.",
    )

    @field_validator("programme_title")
    @classmethod
    def validate_programme_title(cls, value: str) -> str:
        return _strip_required_text(value, "programme_title")

    @field_validator("organizing_institution")
    @classmethod
    def validate_organizing_institution(cls, value: str) -> str:
        return _strip_required_text(value, "organizing_institution")

    @field_validator("academic_year")
    @classmethod
    def validate_academic_year(cls, value: str) -> str:
        return validate_academic_year_format(value)

    @field_validator("certificate_reference", "description")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @model_validator(mode="after")
    def validate_date_range(self) -> "FDPBase":
        if self.end_date < self.start_date:
            raise ValueError("end_date cannot be earlier than start_date.")
        return self


class FDPCreate(FDPBase):
    """Schema for creating a new FDP participation record."""


class FDPUpdate(BaseModel):
    """Schema for updating an existing FDP participation record."""

    faculty_id: int | None = Field(default=None, gt=0)
    programme_title: str | None = Field(default=None, min_length=2, max_length=255)
    programme_type: ProgrammeType | None = None
    organizing_institution: str | None = Field(default=None, min_length=2, max_length=255)
    start_date: date | None = None
    end_date: date | None = None
    duration_hours: float | None = Field(default=None, gt=0)
    academic_year: str | None = None
    mode: ProgrammeMode | None = None
    certificate_reference: str | None = Field(default=None, max_length=255)
    description: str | None = None

    @field_validator("programme_title")
    @classmethod
    def validate_programme_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required_text(value, "programme_title")

    @field_validator("organizing_institution")
    @classmethod
    def validate_organizing_institution(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required_text(value, "organizing_institution")

    @field_validator("academic_year")
    @classmethod
    def validate_academic_year(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_academic_year_format(value)

    @field_validator("certificate_reference", "description")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @model_validator(mode="after")
    def validate_date_range(self) -> "FDPUpdate":
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError("end_date cannot be earlier than start_date.")
        return self


class FDPResponse(BaseModel):
    """Schema for returning an FDP participation record in API responses."""

    id: int
    faculty_id: int
    programme_title: str
    programme_type: str
    organizing_institution: str
    start_date: date
    end_date: date
    duration_hours: float
    academic_year: str
    mode: str
    certificate_reference: str | None
    description: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FDPListResponse(BaseModel):
    """Paginated list response for FDP records."""

    total: int
    skip: int
    limit: int
    items: list[FDPResponse]
