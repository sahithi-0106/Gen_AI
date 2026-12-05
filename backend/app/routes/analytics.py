"""
Analytics API Router.

Exposes category-wise and academic-year-wise analytics endpoints
structured for Recharts visualizations on the React frontend.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.dashboard import AcademicYearStat, ProgrammeTypeStat
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get(
    "/categories",
    response_model=list[ProgrammeTypeStat],
    summary="Get category-wise FDP participation analytics",
)
def get_category_analysis(
    academic_year: str | None = Query(
        default=None, description="Optional academic year filter (e.g., 2025-2026)."
    ),
    department: str | None = Query(
        default=None, description="Optional department filter."
    ),
    db: Session = Depends(get_db),
) -> list[ProgrammeTypeStat]:
    """
    Return programme type breakdown with record counts, total hours,
    and percentage contribution.
    """
    return analytics_service.get_category_analytics(
        db, academic_year=academic_year, department=department
    )


@router.get(
    "/academic-years",
    response_model=list[AcademicYearStat],
    summary="Get academic-year-wise FDP participation analytics",
)
def get_academic_year_analysis(
    department: str | None = Query(
        default=None, description="Optional department filter."
    ),
    db: Session = Depends(get_db),
) -> list[AcademicYearStat]:
    """
    Return academic year breakdown with record counts, total hours,
    and number of participating faculty members.
    """
    return analytics_service.get_academic_year_analytics(db, department=department)
