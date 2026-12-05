"""
FDP Record Service Layer.

Handles CRUD operations, cross-field validation, reusable SQLAlchemy filtering,
and pagination for Faculty Development Programme records.
"""

from datetime import date
from sqlalchemy import or_
from sqlalchemy.orm import Query, Session

from app.exceptions import BadRequestError, NotFoundError
from app.models import Faculty, FDPRecord
from app.schemas.fdp import (
    FDPCreate,
    FDPUpdate,
    ProgrammeMode,
    ProgrammeType,
    validate_academic_year_format,
)
from app.services.faculty_service import get_faculty_by_id


def get_fdp_by_id(db: Session, fdp_id: int) -> FDPRecord:
    """Retrieve a single FDP record by primary key or raise NotFoundError (404)."""
    record = db.query(FDPRecord).filter(FDPRecord.id == fdp_id).first()
    if not record:
        raise NotFoundError(f"FDP record with id {fdp_id} not found.")
    return record


def apply_fdp_filters(
    query: Query,
    *,
    faculty_id: int | None = None,
    faculty_code: str | None = None,
    faculty_name: str | None = None,
    department: str | None = None,
    programme_title: str | None = None,
    programme_type: ProgrammeType | None = None,
    academic_year: str | None = None,
    organizing_institution: str | None = None,
    mode: ProgrammeMode | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    min_duration: float | None = None,
    max_duration: float | None = None,
    search: str | None = None,
) -> Query:
    """
    Reusable SQLAlchemy filter builder for FDP participation queries.
    Applies all predicates directly in SQL without loading full tables into memory.
    """
    if start_date and end_date and end_date < start_date:
        raise BadRequestError("end_date cannot be earlier than start_date.")

    if min_duration is not None and max_duration is not None and max_duration < min_duration:
        raise BadRequestError("max_duration cannot be less than min_duration.")

    if academic_year is not None:
        try:
            academic_year = validate_academic_year_format(academic_year)
        except ValueError as exc:
            raise BadRequestError(str(exc)) from exc

    needs_faculty_join = any(
        [faculty_code, faculty_name, department, search]
    )
    if needs_faculty_join:
        query = query.join(Faculty, FDPRecord.faculty_id == Faculty.id)

    if faculty_id is not None:
        query = query.filter(FDPRecord.faculty_id == faculty_id)

    if faculty_code:
        query = query.filter(Faculty.faculty_id.ilike(f"%{faculty_code.strip()}%"))

    if faculty_name:
        query = query.filter(Faculty.full_name.ilike(f"%{faculty_name.strip()}%"))

    if department:
        query = query.filter(Faculty.department.ilike(f"%{department.strip()}%"))

    if programme_title:
        query = query.filter(
            FDPRecord.programme_title.ilike(f"%{programme_title.strip()}%")
        )

    if programme_type is not None:
        query = query.filter(FDPRecord.programme_type == programme_type.value)

    if academic_year is not None:
        query = query.filter(FDPRecord.academic_year == academic_year)

    if organizing_institution:
        query = query.filter(
            FDPRecord.organizing_institution.ilike(
                f"%{organizing_institution.strip()}%"
            )
        )

    if mode is not None:
        query = query.filter(FDPRecord.mode == mode.value)

    if start_date is not None:
        query = query.filter(FDPRecord.start_date >= start_date)

    if end_date is not None:
        query = query.filter(FDPRecord.end_date <= end_date)

    if min_duration is not None:
        query = query.filter(FDPRecord.duration_hours >= min_duration)

    if max_duration is not None:
        query = query.filter(FDPRecord.duration_hours <= max_duration)

    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                FDPRecord.programme_title.ilike(pattern),
                FDPRecord.organizing_institution.ilike(pattern),
                Faculty.full_name.ilike(pattern),
                Faculty.faculty_id.ilike(pattern),
                Faculty.department.ilike(pattern),
            )
        )

    return query


def create_fdp_record(db: Session, payload: FDPCreate) -> FDPRecord:
    """Create a new FDP participation record for an existing faculty member."""
    # Ensure referenced faculty exists before creating the record
    get_faculty_by_id(db, payload.faculty_id)

    record = FDPRecord(
        faculty_id=payload.faculty_id,
        programme_title=payload.programme_title,
        programme_type=payload.programme_type.value,
        organizing_institution=payload.organizing_institution,
        start_date=payload.start_date,
        end_date=payload.end_date,
        duration_hours=payload.duration_hours,
        academic_year=payload.academic_year,
        mode=payload.mode.value,
        certificate_reference=payload.certificate_reference,
        description=payload.description,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def list_fdp_records(
    db: Session,
    *,
    faculty_id: int | None = None,
    faculty_code: str | None = None,
    faculty_name: str | None = None,
    department: str | None = None,
    programme_title: str | None = None,
    programme_type: ProgrammeType | None = None,
    academic_year: str | None = None,
    organizing_institution: str | None = None,
    mode: ProgrammeMode | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    min_duration: float | None = None,
    max_duration: float | None = None,
    search: str | None = None,
    skip: int = 0,
    limit: int = 100,
) -> tuple[list[FDPRecord], int]:
    """Return filtered, paginated FDP records and total matching count."""
    query = apply_fdp_filters(
        db.query(FDPRecord),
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
    )

    total = query.count()
    items = (
        query.order_by(FDPRecord.start_date.desc(), FDPRecord.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return items, total


def update_fdp_record(
    db: Session, fdp_id: int, payload: FDPUpdate
) -> FDPRecord:
    """Update a single FDP record without affecting unrelated records."""
    record = get_fdp_by_id(db, fdp_id)
    update_data = payload.model_dump(exclude_unset=True)

    if not update_data:
        raise BadRequestError("At least one field must be provided for update.")

    if "faculty_id" in update_data:
        get_faculty_by_id(db, update_data["faculty_id"])

    # Cross-validate partial date updates against existing stored dates
    effective_start = update_data.get("start_date", record.start_date)
    effective_end = update_data.get("end_date", record.end_date)
    if effective_end < effective_start:
        raise BadRequestError("end_date cannot be earlier than start_date.")

    if "programme_type" in update_data and isinstance(
        update_data["programme_type"], ProgrammeType
    ):
        update_data["programme_type"] = update_data["programme_type"].value

    if "mode" in update_data and isinstance(update_data["mode"], ProgrammeMode):
        update_data["mode"] = update_data["mode"].value

    for field, value in update_data.items():
        setattr(record, field, value)

    db.commit()
    db.refresh(record)
    return record


def delete_fdp_record(db: Session, fdp_id: int) -> dict[str, int | str]:
    """Delete a single FDP record without affecting unrelated records."""
    record = get_fdp_by_id(db, fdp_id)
    db.delete(record)
    db.commit()
    return {
        "message": f"FDP record '{record.programme_title}' deleted successfully.",
        "id": fdp_id,
    }
