"""
Dashboard, Analytics, and Faculty Profile Pydantic Schemas.

Defines structured JSON responses suitable for frontend dashboards,
individual faculty profiles, and Recharts visualizations.
"""

from pydantic import BaseModel

from app.schemas.ai_summary import AISummaryResponse
from app.schemas.faculty import FacultyResponse
from app.schemas.fdp import FDPResponse


class ProgrammeTypeStat(BaseModel):
    """Aggregated participation statistics for a single programme category."""

    programme_type: str
    record_count: int
    total_hours: float
    percentage: float = 0.0


class AcademicYearStat(BaseModel):
    """Aggregated participation statistics for an academic year."""

    academic_year: str
    record_count: int
    total_hours: float
    faculty_count: int = 0


class DepartmentStat(BaseModel):
    """Faculty count grouped by academic department."""

    department: str
    faculty_count: int


class DashboardStatsResponse(BaseModel):
    """Overall institutional dashboard statistics."""

    total_faculty: int
    total_fdp_records: int
    total_fdp_hours: float
    programme_type_distribution: list[ProgrammeTypeStat]
    academic_year_distribution: list[AcademicYearStat]
    department_distribution: list[DepartmentStat]
    recent_fdp_records: list[FDPResponse]


class FacultyProfileResponse(BaseModel):
    """Comprehensive individual faculty profile with verified metrics and history."""

    faculty: FacultyResponse
    total_fdp_records: int
    total_fdp_hours: float
    programme_type_distribution: list[ProgrammeTypeStat]
    academic_year_distribution: list[AcademicYearStat]
    fdp_history: list[FDPResponse]
    ai_summaries: list[AISummaryResponse]
