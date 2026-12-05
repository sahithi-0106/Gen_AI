"""
Automated tests for FDP Record Management API endpoints (`/api/fdp`).
"""


def _create_faculty(
    client,
    faculty_id: str = "FAC-301",
    full_name: str = "Dr. Neha Kulkarni",
    department: str = "Computer Science",
    email: str = "neha@example.edu",
) -> dict:
    resp = client.post(
        "/api/faculty/",
        json={
            "faculty_id": faculty_id,
            "full_name": full_name,
            "department": department,
            "designation": "Assistant Professor",
            "email": email,
        },
    )
    assert resp.status_code == 201
    return resp.json()


def _sample_fdp_payload(faculty_pk: int, **overrides) -> dict:
    payload = {
        "faculty_id": faculty_pk,
        "programme_title": "Deep Learning Foundations",
        "programme_type": "Faculty Development Programme (FDP)",
        "organizing_institution": "IIT Delhi",
        "start_date": "2025-07-10",
        "end_date": "2025-07-15",
        "duration_hours": 36.0,
        "academic_year": "2025-2026",
        "mode": "Hybrid",
        "certificate_reference": "CERT-2025-001",
        "description": "Hands-on neural networks and transformers.",
    }
    payload.update(overrides)
    return payload


def test_create_multiple_fdp_records_for_faculty(client):
    """Test creating multiple valid FDP records for the same faculty member."""
    faculty = _create_faculty(client)

    r1 = client.post("/api/fdp/", json=_sample_fdp_payload(faculty["id"]))
    r2 = client.post(
        "/api/fdp/",
        json=_sample_fdp_payload(
            faculty["id"],
            programme_title="Research Methodology Seminar",
            programme_type="Seminar",
            start_date="2025-10-05",
            end_date="2025-10-06",
            duration_hours=10.0,
            mode="Offline",
        ),
    )
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()["id"] != r2.json()["id"]


def test_fdp_validation_errors(client):
    """Test invalid faculty ID, date range, duration, programme type, and academic year."""
    faculty = _create_faculty(client)

    # Nonexistent faculty ID -> 404
    missing_faculty = client.post("/api/fdp/", json=_sample_fdp_payload(9999))
    assert missing_faculty.status_code == 404

    # Invalid date range -> 422
    bad_dates = client.post(
        "/api/fdp/",
        json=_sample_fdp_payload(
            faculty["id"], start_date="2025-07-20", end_date="2025-07-10"
        ),
    )
    assert bad_dates.status_code == 422

    # Invalid programme type -> 422
    bad_type = client.post(
        "/api/fdp/",
        json=_sample_fdp_payload(faculty["id"], programme_type="Bootcamp"),
    )
    assert bad_type.status_code == 422

    # Zero duration -> 422
    bad_duration = client.post(
        "/api/fdp/",
        json=_sample_fdp_payload(faculty["id"], duration_hours=0),
    )
    assert bad_duration.status_code == 422

    # Invalid academic year -> 422
    bad_year = client.post(
        "/api/fdp/",
        json=_sample_fdp_payload(faculty["id"], academic_year="2025/26"),
    )
    assert bad_year.status_code == 422


def test_fdp_filtering_search_and_pagination(client):
    """Test filtering by faculty, type, year, date range, duration, and department."""
    cs_faculty = _create_faculty(
        client,
        faculty_id="FAC-401",
        full_name="Dr. Neha Kulkarni",
        department="Computer Science",
        email="neha@example.edu",
    )
    ece_faculty = _create_faculty(
        client,
        faculty_id="FAC-402",
        full_name="Prof. Arjun Das",
        department="Electronics",
        email="arjun@example.edu",
    )

    client.post(
        "/api/fdp/",
        json=_sample_fdp_payload(
            cs_faculty["id"],
            programme_title="Cloud Computing FDP",
            programme_type="Faculty Development Programme (FDP)",
            organizing_institution="IIT Madras",
            start_date="2024-08-01",
            end_date="2024-08-05",
            duration_hours=30.0,
            academic_year="2024-2025",
            mode="Online",
        ),
    )
    client.post(
        "/api/fdp/",
        json=_sample_fdp_payload(
            cs_faculty["id"],
            programme_title="GenAI Workshop",
            programme_type="Workshop",
            organizing_institution="NIT Surathkal",
            start_date="2025-09-10",
            end_date="2025-09-12",
            duration_hours=15.0,
            academic_year="2025-2026",
            mode="Hybrid",
        ),
    )
    client.post(
        "/api/fdp/",
        json=_sample_fdp_payload(
            ece_faculty["id"],
            programme_title="VLSI Design Conference",
            programme_type="Conference",
            organizing_institution="IISc Bangalore",
            start_date="2025-11-01",
            end_date="2025-11-03",
            duration_hours=20.0,
            academic_year="2025-2026",
            mode="Offline",
        ),
    )

    # Filter by department
    dept = client.get("/api/fdp/?department=Electronics")
    assert dept.status_code == 200
    assert dept.json()["total"] == 1
    assert dept.json()["items"][0]["programme_title"] == "VLSI Design Conference"

    # Filter by programme type + academic year
    workshop = client.get(
        "/api/fdp/?programme_type=Workshop&academic_year=2025-2026"
    )
    assert workshop.status_code == 200
    assert workshop.json()["total"] == 1

    # Filter by duration range
    dur = client.get("/api/fdp/?min_duration=18&max_duration=35")
    assert dur.status_code == 200
    assert dur.json()["total"] == 2

    # Filter by date range
    dates = client.get("/api/fdp/?start_date=2025-09-01&end_date=2025-12-31")
    assert dates.status_code == 200
    assert dates.json()["total"] == 2

    # Search & pagination
    paginated = client.get("/api/fdp/?skip=1&limit=1")
    assert paginated.status_code == 200
    assert paginated.json()["total"] == 3
    assert len(paginated.json()["items"]) == 1


def test_fdp_update_and_delete_isolation(client):
    """
    Test updating and deleting one FDP record does not affect unrelated records,
    and partial date updates validate against the existing record's dates.
    """
    faculty = _create_faculty(client)

    r1 = client.post(
        "/api/fdp/",
        json=_sample_fdp_payload(faculty["id"], programme_title="Record One"),
    ).json()
    r2 = client.post(
        "/api/fdp/",
        json=_sample_fdp_payload(faculty["id"], programme_title="Record Two"),
    ).json()

    # Partial update with end_date earlier than stored start_date -> 400
    invalid_partial = client.put(
        f"/api/fdp/{r1['id']}",
        json={"end_date": "2025-07-01"},
    )
    assert invalid_partial.status_code == 400

    # Valid update of r1
    updated = client.put(
        f"/api/fdp/{r1['id']}",
        json={"programme_title": "Record One Updated", "duration_hours": 40.0},
    )
    assert updated.status_code == 200
    assert updated.json()["programme_title"] == "Record One Updated"
    assert updated.json()["duration_hours"] == 40.0

    # Ensure r2 is untouched
    r2_check = client.get(f"/api/fdp/{r2['id']}").json()
    assert r2_check["programme_title"] == "Record Two"
    assert r2_check["duration_hours"] == 36.0

    # Delete r1 and confirm r2 remains intact
    deleted = client.delete(f"/api/fdp/{r1['id']}")
    assert deleted.status_code == 200
    assert client.get(f"/api/fdp/{r1['id']}").status_code == 404
    assert client.get(f"/api/fdp/{r2['id']}").status_code == 200
