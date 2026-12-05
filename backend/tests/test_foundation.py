"""
Phase 1 Foundation Tests.

Verifies FastAPI application startup, health endpoint, database initialization,
foreign-key enforcement, and Pydantic schema validation rules.
"""

from datetime import date
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine, event, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import AISummary, Faculty, FDPRecord
from app.schemas import FacultyCreate, FDPCreate, ProgrammeMode, ProgrammeType


@pytest.fixture()
def temp_db_session(tmp_path):
    """Create a fresh temporary SQLite database session for each test."""
    db_file = tmp_path / "test_foundation.db"
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(test_engine, "connect")
    def _enable_fk(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session, test_engine
    finally:
        session.close()
        test_engine.dispose()


def test_tables_created_accurately(temp_db_session):
    """Verify that exactly the three primary tables are created."""
    _, test_engine = temp_db_session
    inspector = inspect(test_engine)
    assert sorted(inspector.get_table_names()) == [
        "ai_summaries",
        "faculty",
        "fdp_records",
    ]


def test_health_and_root_endpoints(temp_db_session):
    """Verify root metadata and /api/health endpoint against a test DB."""
    session, _ = temp_db_session

    def override_get_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            root_resp = client.get("/")
            assert root_resp.status_code == 200
            assert root_resp.json()["application"] == "Individual Faculty Development Summary"

            health_resp = client.get("/api/health")
            assert health_resp.status_code == 200
            assert health_resp.json()["status"] == "healthy"
            assert health_resp.json()["database"] == "connected"
    finally:
        app.dependency_overrides.clear()


def test_foreign_key_restriction_prevents_accidental_delete(temp_db_session):
    """Verify deleting a faculty with linked FDP records raises IntegrityError."""
    session, _ = temp_db_session
    faculty = Faculty(
        faculty_id="FAC-001",
        full_name="Dr. Asha Verma",
        department="Computer Science",
        designation="Associate Professor",
        email="asha.verma@example.edu",
    )
    session.add(faculty)
    session.commit()
    session.refresh(faculty)

    fdp = FDPRecord(
        faculty_id=faculty.id,
        programme_title="Generative AI Systems",
        programme_type=ProgrammeType.FDP.value,
        organizing_institution="IIT Madras",
        start_date=date(2025, 7, 1),
        end_date=date(2025, 7, 5),
        duration_hours=30.0,
        academic_year="2025-2026",
        mode=ProgrammeMode.ONLINE.value,
    )
    session.add(fdp)
    session.commit()

    session.delete(faculty)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_pydantic_faculty_and_fdp_validation():
    """Verify Pydantic rejects invalid emails, dates, durations, types, and years."""
    valid_faculty = FacultyCreate(
        faculty_id=" FAC-101 ",
        full_name=" Dr. Kiran Rao ",
        department=" Data Science ",
        designation=" Professor ",
        email="KIRAN.RAO@EXAMPLE.EDU",
    )
    assert valid_faculty.faculty_id == "FAC-101"
    assert valid_faculty.email == "kiran.rao@example.edu"

    with pytest.raises(ValidationError):
        FacultyCreate(
            faculty_id="FAC-102",
            full_name="Test User",
            department="CSE",
            email="not-an-email",
        )

    # End date before start date
    with pytest.raises(ValidationError):
        FDPCreate(
            faculty_id=1,
            programme_title="Cloud Security",
            programme_type=ProgrammeType.WORKSHOP,
            organizing_institution="NIT Trichy",
            start_date=date(2025, 8, 10),
            end_date=date(2025, 8, 5),
            duration_hours=12.0,
            academic_year="2025-2026",
            mode=ProgrammeMode.OFFLINE,
        )

    # Non-positive duration
    with pytest.raises(ValidationError):
        FDPCreate(
            faculty_id=1,
            programme_title="Cloud Security",
            programme_type=ProgrammeType.WORKSHOP,
            organizing_institution="NIT Trichy",
            start_date=date(2025, 8, 10),
            end_date=date(2025, 8, 12),
            duration_hours=0,
            academic_year="2025-2026",
            mode=ProgrammeMode.OFFLINE,
        )

    # Unsupported programme type
    with pytest.raises(ValidationError):
        FDPCreate(
            faculty_id=1,
            programme_title="Cloud Security",
            programme_type="Hackathon",
            organizing_institution="NIT Trichy",
            start_date=date(2025, 8, 10),
            end_date=date(2025, 8, 12),
            duration_hours=8.0,
            academic_year="2025-2026",
            mode=ProgrammeMode.HYBRID,
        )

    # Invalid academic year format
    with pytest.raises(ValidationError):
        FDPCreate(
            faculty_id=1,
            programme_title="Cloud Security",
            programme_type=ProgrammeType.SEMINAR,
            organizing_institution="NIT Trichy",
            start_date=date(2025, 8, 10),
            end_date=date(2025, 8, 12),
            duration_hours=8.0,
            academic_year="2025-2028",
            mode=ProgrammeMode.ONLINE,
        )
