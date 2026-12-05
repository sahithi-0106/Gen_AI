"""
AI Summary API Router.

Exposes endpoints for generating database-backed Groq appraisal summaries
and retrieving previously generated summary history.
"""

from fastapi import APIRouter, Body, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.ai_summary import (
    AISummaryGenerateRequest,
    AISummaryListResponse,
    AISummaryResponse,
)
from app.services import ai_service

router = APIRouter(prefix="/ai", tags=["AI Appraisal Summaries"])


@router.post(
    "/generate-summary/{faculty_id}",
    response_model=AISummaryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generate an AI appraisal summary for a faculty member",
)
def generate_ai_summary(
    faculty_id: int,
    academic_year: str | None = Query(
        default=None,
        description="Optional academic year filter (e.g., 2025-2026).",
    ),
    payload: AISummaryGenerateRequest | None = Body(default=None),
    db: Session = Depends(get_db),
) -> AISummaryResponse:
    """
    Generate a formal appraisal summary using Groq (`openai/gpt-oss-120b`)
    strictly from verified SQLite FDP records and save it to `ai_summaries`.
    """
    target_year = academic_year if academic_year is not None else (
        payload.academic_year if payload is not None else None
    )
    return ai_service.generate_faculty_summary(
        db, faculty_pk=faculty_id, academic_year=target_year
    )


@router.get(
    "/summaries/{faculty_id}",
    response_model=AISummaryListResponse,
    summary="Get stored AI appraisal summaries for a faculty member",
)
def get_faculty_ai_summaries(
    faculty_id: int,
    academic_year: str | None = Query(
        default=None,
        description="Optional academic year filter (e.g., 2025-2026).",
    ),
    db: Session = Depends(get_db),
) -> AISummaryListResponse:
    """Return previously generated AI appraisal summaries ordered newest first."""
    items = ai_service.get_faculty_summaries(
        db, faculty_pk=faculty_id, academic_year=academic_year
    )
    return AISummaryListResponse(
        faculty_id=faculty_id,
        total=len(items),
        items=items,
    )
