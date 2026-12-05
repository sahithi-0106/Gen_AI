"""
Analytics and Dashboard Service Layer.

Computes all institutional and individual faculty statistics directly from
SQLite via SQLAlchemy aggregations. Never fabricates or estimates numbers.
"""

from sqlalchemy import distinct, func
from sqlalchemy.orm import Session

from app.exceptions import BadRequestError
from app.models import AISummary, Faculty, FDPRecord
from app.schemas.dashboard import (
    AcademicYearStat,
    DashboardStatsResponse,
    DepartmentStat,
    FacultyProfileResponse,
    ProgrammeTypeStat,
)
from app.schemas.fdp import validate_academic_year_format
from app.services.faculty_service import get_faculty_by_id


def _apply_optional_scope_filters(
    query,
    *,
    faculty_pk: int | None = None,
    academic_year: str | None = None,
    department: str | None = None,
):
    """Apply optional faculty, academic year, and department filters to an FDP query."""
    if department:
        query = query.join(Faculty, FDPRecord.faculty_id == Faculty.id).filter(
            Faculty.department.ilike(f"%{department.strip()}%")
        )

    if faculty_pk is not None:
        query = query.filter(FDPRecord.faculty_id == faculty_pk)

    if academic_year is not None:
        try:
            validated_year = validate_academic_year_format(academic_year)
        except ValueError as exc:
            raise BadRequestError(str(exc)) from exc
        query = query.filter(FDPRecord.academic_year == validated_year)

    return query


def get_category_analytics(
    db: Session,
    *,
    faculty_pk: int | None = None,
    academic_year: str | None = None,
    department: str | None = None,
) -> list[ProgrammeTypeStat]:
    """
    Compute programme-type distribution: record count, total hours,
    and percentage contribution based on verified FDP records.
    """
    base_query = db.query(
        FDPRecord.programme_type.label("programme_type"),
        func.count(FDPRecord.id).label("record_count"),
        func.coalesce(func.sum(FDPRecord.duration_hours), 0.0).label("total_hours"),
    )
    scoped_query = _apply_optional_scope_filters(
        base_query,
        faculty_pk=faculty_pk,
        academic_year=academic_year,
        department=department,
    )

    rows = (
        scoped_query.group_by(FDPRecord.programme_type)
        .order_by(func.count(FDPRecord.id).desc(), FDPRecord.programme_type.asc())
        .all()
    )

    total_records = sum(int(row.record_count) for row in rows)
    if total_records == 0:
        return []

    return [
        ProgrammeTypeStat(
            programme_type=row.programme_type,
            record_count=int(row.record_count),
            total_hours=round(float(row.total_hours or 0.0), 2),
            percentage=round((int(row.record_count) / total_records) * 100.0, 2),
        )
        for row in rows
    ]


def get_academic_year_analytics(
    db: Session,
    *,
    faculty_pk: int | None = None,
    department: str | None = None,
) -> list[AcademicYearStat]:
    """
    Compute academic-year distribution: record count, total hours,
    and distinct participating faculty count ordered chronologically.
    """
    base_query = db.query(
        FDPRecord.academic_year.label("academic_year"),
        func.count(FDPRecord.id).label("record_count"),
        func.coalesce(func.sum(FDPRecord.duration_hours), 0.0).label("total_hours"),
        func.count(distinct(FDPRecord.faculty_id)).label("faculty_count"),
    )
    scoped_query = _apply_optional_scope_filters(
        base_query,
        faculty_pk=faculty_pk,
        department=department,
    )

    rows = (
        scoped_query.group_by(FDPRecord.academic_year)
        .order_by(FDPRecord.academic_year.asc())
        .all()
    )

    return [
        AcademicYearStat(
            academic_year=row.academic_year,
            record_count=int(row.record_count),
            total_hours=round(float(row.total_hours or 0.0), 2),
            faculty_count=int(row.faculty_count),
        )
        for row in rows
    ]


def get_department_distribution(db: Session) -> list[DepartmentStat]:
    """Return faculty counts grouped by department."""
    rows = (
        db.query(
            Faculty.department.label("department"),
            func.count(Faculty.id).label("faculty_count"),
        )
        .group_by(Faculty.department)
        .order_by(func.count(Faculty.id).desc(), Faculty.department.asc())
        .all()
    )

    return [
        DepartmentStat(
            department=row.department,
            faculty_count=int(row.faculty_count),
        )
        for row in rows
    ]


def get_dashboard_stats(
    db: Session, *, recent_limit: int = 5
) -> DashboardStatsResponse:
    """
    Compute overall institutional dashboard statistics.
    Returns valid zero values and empty lists when the database has no records.
    """
    total_faculty = int(db.query(func.count(Faculty.id)).scalar() or 0)

    fdp_totals = db.query(
        func.count(FDPRecord.id).label("total_records"),
        func.coalesce(func.sum(FDPRecord.duration_hours), 0.0).label("total_hours"),
    ).one()

    total_fdp_records = int(fdp_totals.total_records or 0)
    total_fdp_hours = round(float(fdp_totals.total_hours or 0.0), 2)

    recent_records = (
        db.query(FDPRecord)
        .order_by(FDPRecord.start_date.desc(), FDPRecord.id.desc())
        .limit(recent_limit)
        .all()
    )

    return DashboardStatsResponse(
        total_faculty=total_faculty,
        total_fdp_records=total_fdp_records,
        total_fdp_hours=total_fdp_hours,
        programme_type_distribution=get_category_analytics(db),
        academic_year_distribution=get_academic_year_analytics(db),
        department_distribution=get_department_distribution(db),
        recent_fdp_records=recent_records,
    )


def get_faculty_profile(db: Session, faculty_pk: int) -> FacultyProfileResponse:
    """
    Assemble an individual faculty member's complete profile including
    verified FDP metrics, distributions, participation history, and AI summaries.
    """
    faculty = get_faculty_by_id(db, faculty_pk)

    totals = (
        db.query(
            func.count(FDPRecord.id).label("total_records"),
            func.coalesce(func.sum(FDPRecord.duration_hours), 0.0).label("total_hours"),
        )
        .filter(FDPRecord.faculty_id == faculty_pk)
        .one()
    )

    fdp_history = (
        db.query(FDPRecord)
        .filter(FDPRecord.faculty_id == faculty_pk)
        .order_by(FDPRecord.start_date.desc(), FDPRecord.id.desc())
        .all()
    )

    ai_summaries = (
        db.query(AISummary)
        .filter(AISummary.faculty_id == faculty_pk)
        .order_by(AISummary.generated_at.desc(), AISummary.id.desc())
        .all()
    )

    return FacultyProfileResponse(
        faculty=faculty,
        total_fdp_records=int(totals.total_records or 0),
        total_fdp_hours=round(float(totals.total_hours or 0.0), 2),
        programme_type_distribution=get_category_analytics(db, faculty_pk=faculty_pk),
        academic_year_distribution=get_academic_year_analytics(
            db, faculty_pk=faculty_pk
        ),
        fdp_history=fdp_history,
        ai_summaries=ai_summaries,
    )
