"""
Automated tests for Dashboard Statistics (`/api/dashboard/`) and
Individual Faculty Profile (`/api/faculty/{id}/profile`) endpoints.
"""


def _register_faculty(
    client, faculty_id: str, full_name: str, department: str, email: str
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


def _add_fdp(
    client,
    faculty_pk: int,
    title: str,
    programme_type: str,
    hours: float,
    academic_year: str,
    start_date: str,
    end_date: str,
) -> dict:
    resp = client.post(
        "/api/fdp/",
        json={
            "faculty_id": faculty_pk,
            "programme_title": title,
            "programme_type": programme_type,
            "organizing_institution": "IIT Madras",
            "start_date": start_date,
            "end_date": end_date,
            "duration_hours": hours,
            "academic_year": academic_year,
            "mode": "Online",
        },
    )
    assert resp.status_code == 201
    return resp.json()


def test_dashboard_empty_database_returns_zeros(client):
    """Verify an empty database returns valid zero values instead of errors."""
    resp = client.get("/api/dashboard/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_faculty"] == 0
    assert data["total_fdp_records"] == 0
    assert data["total_fdp_hours"] == 0.0
    assert data["programme_type_distribution"] == []
    assert data["academic_year_distribution"] == []
    assert data["department_distribution"] == []
    assert data["recent_fdp_records"] == []


def test_dashboard_statistics_calculations(client):
    """Verify dashboard totals and distributions match database records."""
    f1 = _register_faculty(
        client, "FAC-501", "Dr. A", "Computer Science", "a@example.edu"
    )
    f2 = _register_faculty(
        client, "FAC-502", "Dr. B", "Computer Science", "b@example.edu"
    )
    f3 = _register_faculty(
        client, "FAC-503", "Dr. C", "Electronics", "c@example.edu"
    )

    _add_fdp(
        client,
        f1["id"],
        "FDP 1",
        "Faculty Development Programme (FDP)",
        30.0,
        "2024-2025",
        "2024-08-01",
        "2024-08-05",
    )
    _add_fdp(
        client,
        f2["id"],
        "Workshop 1",
        "Workshop",
        12.5,
        "2025-2026",
        "2025-09-01",
        "2025-09-02",
    )
    _add_fdp(
        client,
        f3["id"],
        "Conference 1",
        "Conference",
        17.5,
        "2025-2026",
        "2025-10-10",
        "2025-10-12",
    )

    resp = client.get("/api/dashboard/?recent_limit=2")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_faculty"] == 3
    assert data["total_fdp_records"] == 3
    assert data["total_fdp_hours"] == 60.0
    assert len(data["recent_fdp_records"]) == 2
    assert data["recent_fdp_records"][0]["programme_title"] == "Conference 1"

    dept_map = {
        item["department"]: item["faculty_count"]
        for item in data["department_distribution"]
    }
    assert dept_map == {"Computer Science": 2, "Electronics": 1}


def test_faculty_profile_with_and_without_records(client):
    """Verify individual faculty profile totals, distributions, and empty state."""
    f_with = _register_faculty(
        client, "FAC-601", "Dr. Priya", "AI & DS", "priya@example.edu"
    )
    f_empty = _register_faculty(
        client, "FAC-602", "Prof. Rohan", "AI & DS", "rohan@example.edu"
    )

    _add_fdp(
        client,
        f_with["id"],
        "Deep Learning FDP",
        "Faculty Development Programme (FDP)",
        30.0,
        "2024-2025",
        "2024-07-01",
        "2024-07-05",
    )
    _add_fdp(
        client,
        f_with["id"],
        "LLM Workshop",
        "Workshop",
        10.0,
        "2025-2026",
        "2025-08-10",
        "2025-08-11",
    )

    # Profile with records
    prof_resp = client.get(f"/api/faculty/{f_with['id']}/profile")
    assert prof_resp.status_code == 200
    prof = prof_resp.json()
    assert prof["faculty"]["faculty_id"] == "FAC-601"
    assert prof["total_fdp_records"] == 2
    assert prof["total_fdp_hours"] == 40.0
    assert len(prof["fdp_history"]) == 2
    assert prof["ai_summaries"] == []

    # Profile without FDP records
    empty_resp = client.get(f"/api/faculty/{f_empty['id']}/profile")
    assert empty_resp.status_code == 200
    empty_prof = empty_resp.json()
    assert empty_prof["total_fdp_records"] == 0
    assert empty_prof["total_fdp_hours"] == 0.0
    assert empty_prof["programme_type_distribution"] == []
    assert empty_prof["academic_year_distribution"] == []
    assert empty_prof["fdp_history"] == []

    # Nonexistent faculty -> 404
    assert client.get("/api/faculty/9999/profile").status_code == 404
