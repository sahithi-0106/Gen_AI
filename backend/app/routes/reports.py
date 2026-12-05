"""
PDF Reports API Router.

Exposes the downloadable ReportLab PDF endpoint for individual faculty
development reports with optional academic-year filtering.
"""

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["PDF Reports"])


@router.get(
    "/faculty/{faculty_id}/pdf",
    summary="Download faculty development PDF report",
    responses={
        200: {
            "content": {"application/pdf": {}},
            "description": "Downloadable institutional PDF report.",
        }
    },
)
def download_faculty_pdf_report(
    faculty_id: int,
    academic_year: str | None = Query(
        default=None,
        description="Optional academic year filter (e.g., 2025-2026).",
    ),
    db: Session = Depends(get_db),
) -> Response:
    """
    Generate and return a downloadable ReportLab PDF report containing
    verified faculty details, statistics, participation table, and AI summary.
    """
    pdf_bytes, filename = report_service.generate_faculty_pdf_report(
        db, faculty_pk=faculty_id, academic_year=academic_year
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )
