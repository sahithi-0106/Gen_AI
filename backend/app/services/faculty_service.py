"""
Faculty Service Layer.

Handles business logic, duplicate checking, search/pagination,
and intentional deletion safeguards for faculty members.
"""

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.exceptions import BadRequestError, ConflictError, NotFoundError
from app.models import AISummary, Faculty, FDPRecord
from app.schemas.faculty import FacultyCreate, FacultyUpdate


def get_faculty_by_id(db: Session, faculty_pk: int) -> Faculty:
    """Retrieve a faculty member by primary key or raise NotFoundError (404)."""
    faculty = db.query(Faculty).filter(Faculty.id == faculty_pk).first()
    if not faculty:
        raise NotFoundError(f"Faculty member with id {faculty_pk} not found.")
    return faculty


def _ensure_unique_faculty_fields(
    db: Session,
    *,
    faculty_id: str | None = None,
    email: str | None = None,
    exclude_pk: int | None = None,
) -> None:
    """Verify that `faculty_id` and `email` do not belong to another faculty record."""
    if faculty_id is not None:
        query = db.query(Faculty).filter(
            func.lower(Faculty.faculty_id) == faculty_id.lower()
        )
        if exclude_pk is not None:
            query = query.filter(Faculty.id != exclude_pk)
        if query.first() is not None:
            raise ConflictError(
                f"A faculty member with faculty_id '{faculty_id}' already exists."
            )

    if email is not None:
        query = db.query(Faculty).filter(func.lower(Faculty.email) == email.lower())
        if exclude_pk is not None:
            query = query.filter(Faculty.id != exclude_pk)
        if query.first() is not None:
            raise ConflictError(
                f"A faculty member with email '{email}' already exists."
            )


def create_faculty(db: Session, payload: FacultyCreate) -> Faculty:
    """Register a new faculty member after verifying uniqueness constraints."""
    _ensure_unique_faculty_fields(
        db, faculty_id=payload.faculty_id, email=payload.email
    )

    faculty = Faculty(
        faculty_id=payload.faculty_id,
        full_name=payload.full_name,
        department=payload.department,
        designation=payload.designation,
        email=payload.email,
    )
    db.add(faculty)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "A faculty member with the same faculty_id or email already exists."
        ) from exc
    db.refresh(faculty)
    return faculty


def list_faculty(
    db: Session,
    *,
    search: str | None = None,
    faculty_id: str | None = None,
    full_name: str | None = None,
    department: str | None = None,
    skip: int = 0,
    limit: int = 100,
) -> tuple[list[Faculty], int]:
    """
    Retrieve paginated faculty records with optional search by name,
    institutional faculty ID, and department using SQLAlchemy filters.
    """
    query = db.query(Faculty)

    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Faculty.full_name.ilike(pattern),
                Faculty.faculty_id.ilike(pattern),
                Faculty.department.ilike(pattern),
            )
        )

    if faculty_id:
        query = query.filter(Faculty.faculty_id.ilike(f"%{faculty_id.strip()}%"))

    if full_name:
        query = query.filter(Faculty.full_name.ilike(f"%{full_name.strip()}%"))

    if department:
        query = query.filter(Faculty.department.ilike(f"%{department.strip()}%"))

    total = query.count()
    items = (
        query.order_by(Faculty.full_name.asc(), Faculty.id.asc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return items, total


def update_faculty(
    db: Session, faculty_pk: int, payload: FacultyUpdate
) -> Faculty:
    """Update an existing faculty member's details safely."""
    faculty = get_faculty_by_id(db, faculty_pk)
    update_data = payload.model_dump(exclude_unset=True)

    if not update_data:
        raise BadRequestError("At least one field must be provided for update.")

    _ensure_unique_faculty_fields(
        db,
        faculty_id=update_data.get("faculty_id"),
        email=update_data.get("email"),
        exclude_pk=faculty_pk,
    )

    for field, value in update_data.items():
        setattr(faculty, field, value)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "Updated faculty_id or email conflicts with an existing faculty member."
        ) from exc
    db.refresh(faculty)
    return faculty


def delete_faculty(db: Session, faculty_pk: int) -> dict[str, int | str]:
    """
    Delete a faculty member only if they have no associated FDP records
    or AI summaries, preventing accidental loss of participation history.
    """
    faculty = get_faculty_by_id(db, faculty_pk)

    fdp_count = (
        db.query(FDPRecord.id).filter(FDPRecord.faculty_id == faculty_pk).count()
    )
    summary_count = (
        db.query(AISummary.id).filter(AISummary.faculty_id == faculty_pk).count()
    )

    if fdp_count > 0 or summary_count > 0:
        raise ConflictError(
            "Cannot delete faculty member with existing FDP records or AI summaries. "
            "Remove associated records intentionally before deleting the faculty profile."
        )

    db.delete(faculty)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "Cannot delete faculty member because related records exist."
        ) from exc

    return {
        "message": f"Faculty member '{faculty.full_name}' deleted successfully.",
        "id": faculty_pk,
    }
