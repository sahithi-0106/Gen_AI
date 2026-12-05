"""
FDP Record API Router.

Exposes REST endpoints for creating, listing, filtering, paginating,
retrieving, updating, and deleting FDP participation records.
"""

from datetime import date
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.fdp import (
    FDPCreate,
    FDPListResponse,
    FDPResponse,
    FDPUpdate,
    ProgrammeMode,
    ProgrammeType,
)
from app.services import fdp_service

router = APIRouter(prefix="/fdp", tags=["FDP Record Management"])


@router.post(
    "/",
    response_model=FDPResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a new FDP record",
)
def add_fdp_record(
    payload: FDPCreate,
    db: Session = Depends(get_db),
) -> FDPResponse:
    """Create an FDP participation record linked to an existing faculty member."""
    return fdp_service.create_fdp_record(db, payload)


@router.get(
    "/",
    response_model=FDPListResponse,
    summary="List, search, and filter FDP records",
)
def get_all_fdp_records(
    faculty_id: int | None = Query(
        default=None, gt=0, description="Filter by faculty primary key ID."
    ),
    faculty_code: str | None = Query(
        default=None, description="Filter by institutional faculty ID (e.g., FAC-101)."
    ),
    faculty_name: str | None = Query(
        default=None, description="Filter by faculty member name."
    ),
    department: str | None = Query(
        default=None, description="Filter by faculty department."
    ),
    programme_title: str | None = Query(
        default=None, description="Filter by programme title."
    ),
    programme_type: ProgrammeType | None = Query(
        default=None, description="Filter by supported programme category."
    ),
    academic_year: str | None = Query(
        default=None, description="Filter by academic year (e.g., 2025-2026)."
    ),
    organizing_institution: str | None = Query(
        default=None, description="Filter by organizing institution."
    ),
    mode: ProgrammeMode | None = Query(
        default=None, description="Filter by delivery mode (Online, Offline, Hybrid)."
    ),
    start_date: date | None = Query(
        default=None, description="Filter records starting on or after this date."
    ),
    end_date: date | None = Query(
        default=None, description="Filter records ending on or before this date."
    ),
    min_duration: float | None = Query(
        default=None, gt=0, description="Minimum duration in hours."
    ),
    max_duration: float | None = Query(
        default=None, gt=0, description="Maximum duration in hours."
    ),
    search: str | None = Query(
        default=None,
        description="Search across programme title, institution, faculty name, faculty ID, and department.",
    ),
    skip: int = Query(default=0, ge=0, description="Number of records to skip."),
    limit: int = Query(
        default=100, ge=1, le=500, description="Maximum records to return."
    ),
    db: Session = Depends(get_db),
) -> FDPListResponse:
    """Retrieve filtered and paginated FDP participation records."""
    items, total = fdp_service.list_fdp_records(
        db,
        faculty_id=faculty_id,
        faculty_code=faculty_code,
        faculty_name=faculty_name,
        department=department,
        programme_title=programme_title,
        programme_type=programme_type,
        academic_year=academic_year,
        organizing_institution=organizing_institution,
        mode=mode,
        start_date=start_date,
        end_date=end_date,
        min_duration=min_duration,
        max_duration=max_duration,
        search=search,
        skip=skip,
        limit=limit,
    )
    return FDPListResponse(total=total, skip=skip, limit=limit, items=items)


@router.get(
    "/{id}",
    response_model=FDPResponse,
    summary="Get an individual FDP record",
)
def get_fdp_record(
    id: int,
    db: Session = Depends(get_db),
) -> FDPResponse:
    """Retrieve a single FDP record by its primary key ID."""
    return fdp_service.get_fdp_by_id(db, id)


@router.put(
    "/{id}",
    response_model=FDPResponse,
    summary="Update an FDP record",
)
def update_fdp_record(
    id: int,
    payload: FDPUpdate,
    db: Session = Depends(get_db),
) -> FDPResponse:
    """Update a specific FDP record without affecting unrelated records."""
    return fdp_service.update_fdp_record(db, id, payload)


@router.delete(
    "/{id}",
    status_code=status.HTTP_200_OK,
    summary="Delete an FDP record",
)
def delete_fdp_record(
    id: int,
    db: Session = Depends(get_db),
) -> dict[str, int | str]:
    """Delete a specific FDP record without affecting unrelated records."""
    return fdp_service.delete_fdp_record(db, id)
