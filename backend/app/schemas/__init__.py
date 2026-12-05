"""Pydantic schemas package."""

from app.schemas.ai_summary import (
    AISummaryGenerateRequest,
    AISummaryListResponse,
    AISummaryResponse,
)
from app.schemas.dashboard import (
    AcademicYearStat,
    DashboardStatsResponse,
    DepartmentStat,
    FacultyProfileResponse,
    ProgrammeTypeStat,
)
from app.schemas.faculty import (
    FacultyCreate,
    FacultyListResponse,
    FacultyResponse,
    FacultyUpdate,
)
from app.schemas.fdp import (
    FDPCreate,
    FDPListResponse,
    FDPResponse,
    FDPUpdate,
    ProgrammeMode,
    ProgrammeType,
)

__all__ = [
    "FacultyCreate",
    "FacultyUpdate",
    "FacultyResponse",
    "FacultyListResponse",
    "ProgrammeType",
    "ProgrammeMode",
    "FDPCreate",
    "FDPUpdate",
    "FDPResponse",
    "FDPListResponse",
    "AISummaryGenerateRequest",
    "AISummaryResponse",
    "AISummaryListResponse",
    "ProgrammeTypeStat",
    "AcademicYearStat",
    "DepartmentStat",
    "DashboardStatsResponse",
    "FacultyProfileResponse",
]
