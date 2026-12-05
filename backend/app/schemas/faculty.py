"""
Faculty Pydantic Schemas.

Defines request validation and response serialization models for faculty
registration, updates, retrieval, and paginated listings.
"""

from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _strip_required_text(value: str, field_name: str) -> str:
    """Trim whitespace and reject empty or whitespace-only strings."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} cannot be empty or whitespace.")
    return cleaned


class FacultyBase(BaseModel):
    """Shared faculty fields and validation rules."""

    faculty_id: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Unique institutional identifier for the faculty member (e.g., FAC-101).",
    )
    full_name: str = Field(
        ...,
        min_length=2,
        max_length=150,
        description="Full name of the faculty member.",
    )
    department: str = Field(
        ...,
        min_length=2,
        max_length=120,
        description="Academic department name.",
    )
    designation: str | None = Field(
        default=None,
        max_length=120,
        description="Academic designation (e.g., Assistant Professor).",
    )
    email: EmailStr = Field(
        ...,
        description="Unique institutional or professional email address.",
    )

    @field_validator("faculty_id")
    @classmethod
    def validate_faculty_id(cls, value: str) -> str:
        return _strip_required_text(value, "faculty_id")

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        return _strip_required_text(value, "full_name")

    @field_validator("department")
    @classmethod
    def validate_department(cls, value: str) -> str:
        return _strip_required_text(value, "department")

    @field_validator("designation")
    @classmethod
    def validate_designation(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class FacultyCreate(FacultyBase):
    """Schema for registering a new faculty member."""


class FacultyUpdate(BaseModel):
    """Schema for updating an existing faculty member (partial or full)."""

    faculty_id: str | None = Field(default=None, min_length=1, max_length=50)
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    department: str | None = Field(default=None, min_length=2, max_length=120)
    designation: str | None = Field(default=None, max_length=120)
    email: EmailStr | None = None

    @field_validator("faculty_id")
    @classmethod
    def validate_faculty_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required_text(value, "faculty_id")

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required_text(value, "full_name")

    @field_validator("department")
    @classmethod
    def validate_department(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_required_text(value, "department")

    @field_validator("designation")
    @classmethod
    def validate_designation(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr | None) -> str | None:
        if value is None:
            return None
        return str(value).strip().lower()


class FacultyResponse(BaseModel):
    """Schema for returning a faculty record in API responses."""

    id: int
    faculty_id: str
    full_name: str
    department: str
    designation: str | None
    email: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FacultyListResponse(BaseModel):
    """Paginated list response for faculty records."""

    total: int
    skip: int
    limit: int
    items: list[FacultyResponse]
