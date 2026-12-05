"""
Faculty API Router.

Exposes REST endpoints for registering, listing, searching,
retrieving, updating, and deleting faculty members.
"""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.dashboard import FacultyProfileResponse
from app.schemas.faculty import (
    FacultyCreate,
    FacultyListResponse,
    FacultyResponse,
    FacultyUpdate,
)
from app.services import analytics_service, faculty_service

router = APIRouter(prefix="/faculty", tags=["Faculty Management"])


@router.post(
    "/",
    response_model=FacultyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new faculty member",
)
def register_faculty(
    payload: FacultyCreate,
    db: Session = Depends(get_db),
) -> FacultyResponse:
    """Register a faculty member after validating uniqueness of faculty_id and email."""
    return faculty_service.create_faculty(db, payload)


@router.get(
    "/",
    response_model=FacultyListResponse,
    summary="List and search faculty members",
)
def get_all_faculty(
    search: str | None = Query(
        default=None,
        description="Search across faculty name, faculty ID, and department.",
    ),
    faculty_id: str | None = Query(
        default=None, description="Filter by institutional faculty ID."
    ),
    full_name: str | None = Query(
        default=None, description="Filter by faculty full name."
    ),
    department: str | None = Query(
        default=None, description="Filter by academic department."
    ),
    skip: int = Query(default=0, ge=0, description="Number of records to skip."),
    limit: int = Query(
        default=100, ge=1, le=500, description="Maximum records to return."
    ),
    db: Session = Depends(get_db),
) -> FacultyListResponse:
    """Retrieve paginated faculty members with optional search filters."""
    items, total = faculty_service.list_faculty(
        db,
        search=search,
        faculty_id=faculty_id,
        full_name=full_name,
        department=department,
        skip=skip,
        limit=limit,
    )
    return FacultyListResponse(total=total, skip=skip, limit=limit, items=items)


@router.get(
    "/{id}",
    response_model=FacultyResponse,
    summary="Get faculty member details",
)
def get_faculty_details(
    id: int,
    db: Session = Depends(get_db),
) -> FacultyResponse:
    """Retrieve a single faculty member by primary key ID."""
    return faculty_service.get_faculty_by_id(db, id)


@router.get(
    "/{id}/profile",
    response_model=FacultyProfileResponse,
    summary="Get individual faculty profile with analytics and history",
)
def get_faculty_profile(
    id: int,
    db: Session = Depends(get_db),
) -> FacultyProfileResponse:
    """
    Retrieve a faculty member's complete profile including verified FDP totals,
    category/year distributions, participation history, and AI summaries.
    """
    return analytics_service.get_faculty_profile(db, id)


@router.put(
    "/{id}",
    response_model=FacultyResponse,
    summary="Update a faculty member",
)
def update_faculty(
    id: int,
    payload: FacultyUpdate,
    db: Session = Depends(get_db),
) -> FacultyResponse:
    """Update an existing faculty member's details."""
    return faculty_service.update_faculty(db, id, payload)


@router.delete(
    "/{id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a faculty member",
)
def delete_faculty(
    id: int,
    db: Session = Depends(get_db),
) -> dict[str, int | str]:
    """
    Delete a faculty member if no linked FDP records or AI summaries exist.
    Returns HTTP 409 if associated records exist.
    """
    return faculty_service.delete_faculty(db, id)
