"""
Automated tests for Faculty Management API endpoints (`/api/faculty`).
"""


def _sample_faculty_payload(
    faculty_id: str = "FAC-101",
    full_name: str = "Dr. Ananya Sharma",
    department: str = "Computer Science",
    designation: str = "Associate Professor",
    email: str = "ananya.sharma@example.edu",
) -> dict:
    return {
        "faculty_id": faculty_id,
        "full_name": full_name,
        "department": department,
        "designation": designation,
        "email": email,
    }


def test_register_faculty_success(client):
    """Test successful faculty registration and email normalization."""
    response = client.post(
        "/api/faculty/",
        json=_sample_faculty_payload(email="ANANYA.SHARMA@EXAMPLE.EDU"),
    )
    assert response.status_code == 201
    data = response.json()
    assert data["id"] == 1
    assert data["faculty_id"] == "FAC-101"
    assert data["email"] == "ananya.sharma@example.edu"
    assert "created_at" in data


def test_duplicate_faculty_registration_rejected(client):
    """Test duplicate faculty_id and duplicate email both return HTTP 409."""
    first = client.post("/api/faculty/", json=_sample_faculty_payload())
    assert first.status_code == 201

    # Duplicate faculty_id (case-insensitive)
    dup_id = client.post(
        "/api/faculty/",
        json=_sample_faculty_payload(
            faculty_id="fac-101",
            email="other@example.edu",
        ),
    )
    assert dup_id.status_code == 409

    # Duplicate email
    dup_email = client.post(
        "/api/faculty/",
        json=_sample_faculty_payload(
            faculty_id="FAC-102",
            email="ananya.sharma@example.edu",
        ),
    )
    assert dup_email.status_code == 409


def test_get_and_search_faculty_with_pagination(client):
    """Test listing, searching by name/id/department, and pagination."""
    client.post(
        "/api/faculty/",
        json=_sample_faculty_payload(
            faculty_id="FAC-101",
            full_name="Dr. Ananya Sharma",
            department="Computer Science",
            email="ananya@example.edu",
        ),
    )
    client.post(
        "/api/faculty/",
        json=_sample_faculty_payload(
            faculty_id="FAC-102",
            full_name="Prof. Vikram Mehta",
            department="Electronics",
            email="vikram@example.edu",
        ),
    )
    client.post(
        "/api/faculty/",
        json=_sample_faculty_payload(
            faculty_id="FAC-103",
            full_name="Dr. Meera Nair",
            department="Computer Science",
            email="meera@example.edu",
        ),
    )

    # List all with pagination
    page = client.get("/api/faculty/?skip=0&limit=2")
    assert page.status_code == 200
    assert page.json()["total"] == 3
    assert len(page.json()["items"]) == 2

    # Search by department
    dept_res = client.get("/api/faculty/?department=Computer")
    assert dept_res.status_code == 200
    assert dept_res.json()["total"] == 2

    # General search by faculty_id
    id_res = client.get("/api/faculty/?search=FAC-102")
    assert id_res.status_code == 200
    assert id_res.json()["total"] == 1
    assert id_res.json()["items"][0]["full_name"] == "Prof. Vikram Mehta"


def test_get_faculty_not_found(client):
    """Test requesting a nonexistent faculty ID returns HTTP 404."""
    response = client.get("/api/faculty/9999")
    assert response.status_code == 404


def test_update_faculty_success_and_conflict(client):
    """Test updating faculty details and preventing conflicting updates."""
    f1 = client.post(
        "/api/faculty/",
        json=_sample_faculty_payload(
            faculty_id="FAC-201", email="f1@example.edu"
        ),
    ).json()
    client.post(
        "/api/faculty/",
        json=_sample_faculty_payload(
            faculty_id="FAC-202",
            full_name="Prof. Raj Patel",
            email="f2@example.edu",
        ),
    )

    updated = client.put(
        f"/api/faculty/{f1['id']}",
        json={"designation": "Professor", "department": "AI & Data Science"},
    )
    assert updated.status_code == 200
    assert updated.json()["designation"] == "Professor"
    assert updated.json()["department"] == "AI & Data Science"

    # Conflicting email update -> 409
    conflict = client.put(
        f"/api/faculty/{f1['id']}",
        json={"email": "f2@example.edu"},
    )
    assert conflict.status_code == 409


def test_delete_faculty_safeguard_and_success(client):
    """
    Test that deleting a faculty with FDP records is blocked (409),
    while deleting a faculty without linked records succeeds (200).
    """
    faculty = client.post("/api/faculty/", json=_sample_faculty_payload()).json()

    # Add an FDP record linked to this faculty
    fdp_resp = client.post(
        "/api/fdp/",
        json={
            "faculty_id": faculty["id"],
            "programme_title": "AI Pedagogy Workshop",
            "programme_type": "Workshop",
            "organizing_institution": "IIT Bombay",
            "start_date": "2025-09-01",
            "end_date": "2025-09-03",
            "duration_hours": 18.0,
            "academic_year": "2025-2026",
            "mode": "Online",
        },
    )
    assert fdp_resp.status_code == 201

    # Deleting faculty should now be blocked with 409
    blocked = client.delete(f"/api/faculty/{faculty['id']}")
    assert blocked.status_code == 409

    # Delete FDP record first, then deleting faculty succeeds
    del_fdp = client.delete(f"/api/fdp/{fdp_resp.json()['id']}")
    assert del_fdp.status_code == 200

    deleted = client.delete(f"/api/faculty/{faculty['id']}")
    assert deleted.status_code == 200
    assert client.get(f"/api/faculty/{faculty['id']}").status_code == 404
