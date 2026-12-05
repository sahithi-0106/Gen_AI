"""
Automated tests for Category-wise and Academic-Year-wise Analytics endpoints.
"""


def _seed_analytics_data(client):
    f1 = client.post(
        "/api/faculty/",
        json={
            "faculty_id": "FAC-701",
            "full_name": "Dr. Kavita",
            "department": "Computer Science",
            "designation": "Professor",
            "email": "kavita@example.edu",
        },
    ).json()
    f2 = client.post(
        "/api/faculty/",
        json={
            "faculty_id": "FAC-702",
            "full_name": "Prof. Suresh",
            "department": "Mechanical",
            "designation": "Associate Professor",
            "email": "suresh@example.edu",
        },
    ).json()

    records = [
        (f1["id"], "FDP A", "Faculty Development Programme (FDP)", 30.0, "2024-2025", "2024-07-01", "2024-07-05"),
        (f1["id"], "Workshop A", "Workshop", 12.0, "2025-2026", "2025-07-10", "2025-07-11"),
        (f2["id"], "Workshop B", "Workshop", 8.0, "2025-2026", "2025-08-12", "2025-08-13"),
        (f2["id"], "Seminar A", "Seminar", 6.0, "2025-2026", "2025-09-15", "2025-09-15"),
    ]
    for fid, title, ptype, hrs, year, sdate, edate in records:
        resp = client.post(
            "/api/fdp/",
            json={
                "faculty_id": fid,
                "programme_title": title,
                "programme_type": ptype,
                "organizing_institution": "NIT Warangal",
                "start_date": sdate,
                "end_date": edate,
                "duration_hours": hrs,
                "academic_year": year,
                "mode": "Offline",
            },
        )
        assert resp.status_code == 201


def test_category_analytics(client):
    """Verify category counts, hours, percentages, and optional filtering."""
    assert client.get("/api/analytics/categories").json() == []

    _seed_analytics_data(client)

    resp = client.get("/api/analytics/categories")
    assert resp.status_code == 200
    items = resp.json()
    by_type = {item["programme_type"]: item for item in items}

    assert by_type["Workshop"]["record_count"] == 2
    assert by_type["Workshop"]["total_hours"] == 20.0
    assert by_type["Workshop"]["percentage"] == 50.0

    assert by_type["Faculty Development Programme (FDP)"]["record_count"] == 1
    assert by_type["Faculty Development Programme (FDP)"]["percentage"] == 25.0

    assert by_type["Seminar"]["record_count"] == 1
    assert by_type["Seminar"]["percentage"] == 25.0

    # Filter by academic_year
    yr_resp = client.get("/api/analytics/categories?academic_year=2025-2026")
    assert yr_resp.status_code == 200
    yr_map = {item["programme_type"]: item for item in yr_resp.json()}
    assert len(yr_map) == 2
    assert round(yr_map["Workshop"]["percentage"] + yr_map["Seminar"]["percentage"], 2) == 100.0

    # Invalid academic_year -> 400
    bad_yr = client.get("/api/analytics/categories?academic_year=invalid")
    assert bad_yr.status_code == 400


def test_academic_year_analytics(client):
    """Verify chronological year-wise counts, hours, and distinct faculty counts."""
    assert client.get("/api/analytics/academic-years").json() == []

    _seed_analytics_data(client)

    resp = client.get("/api/analytics/academic-years")
    assert resp.status_code == 200
    items = resp.json()
    assert [item["academic_year"] for item in items] == ["2024-2025", "2025-2026"]

    assert items[0]["record_count"] == 1
    assert items[0]["total_hours"] == 30.0
    assert items[0]["faculty_count"] == 1

    assert items[1]["record_count"] == 3
    assert items[1]["total_hours"] == 26.0
    assert items[1]["faculty_count"] == 2
