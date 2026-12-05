"""
Phase 6 Integration, CORS, OpenAPI/Swagger, and End-to-End Tests.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.config import Settings


def test_cors_allows_vite_dev_and_exposes_content_disposition(client):
    """Verify CORS headers allow React + Vite origin and expose Content-Disposition."""
    preflight = client.options(
        "/api/dashboard/",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "http://localhost:5173"

    resp = client.get(
        "/api/health",
        headers={"Origin": "http://localhost:5173"},
    )
    assert resp.status_code == 200
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "Content-Disposition" in resp.headers.get(
        "access-control-expose-headers", ""
    )


def test_production_cors_disallows_wildcard_and_dev_origins():
    """Verify production CORS rejects wildcard '*' and excludes localhost defaults."""
    prod = Settings()
    prod.ENVIRONMENT = "production"
    prod.FRONTEND_URL = "*, https://faculty-app.vercel.app/"
    assert prod.allowed_origins == ["https://faculty-app.vercel.app"]


def test_swagger_ui_and_openapi_endpoints_registered(client):
    """Verify Swagger UI and all required REST paths are exposed in OpenAPI."""
    docs_resp = client.get("/docs")
    assert docs_resp.status_code == 200
    assert "Swagger UI" in docs_resp.text

    openapi_resp = client.get("/openapi.json")
    assert openapi_resp.status_code == 200
    paths = set(openapi_resp.json()["paths"].keys())

    expected_paths = {
        "/api/health",
        "/api/faculty/",
        "/api/faculty/{id}",
        "/api/faculty/{id}/profile",
        "/api/fdp/",
        "/api/fdp/{id}",
        "/api/dashboard/",
        "/api/analytics/categories",
        "/api/analytics/academic-years",
        "/api/ai/generate-summary/{faculty_id}",
        "/api/ai/summaries/{faculty_id}",
        "/api/reports/faculty/{faculty_id}/pdf",
    }
    assert expected_paths.issubset(paths)


def test_full_end_to_end_workflow(client):
    """Verify complete workflow across all backend modules."""
    # 1. Register faculty
    fac_resp = client.post(
        "/api/faculty/",
        json={
            "faculty_id": "FAC-E2E-1",
            "full_name": "Dr. Sunita Deshmukh",
            "department": "Information Technology",
            "designation": "Professor",
            "email": "sunita.deshmukh@example.edu",
        },
    )
    assert fac_resp.status_code == 201
    faculty = fac_resp.json()

    # 2. Add FDP record
    fdp_resp = client.post(
        "/api/fdp/",
        json={
            "faculty_id": faculty["id"],
            "programme_title": "Full-Stack Cloud Native Systems",
            "programme_type": "Faculty Development Programme (FDP)",
            "organizing_institution": "IIT Kharagpur",
            "start_date": "2025-10-01",
            "end_date": "2025-10-05",
            "duration_hours": 32.0,
            "academic_year": "2025-2026",
            "mode": "Online",
        },
    )
    assert fdp_resp.status_code == 201

    # 3. Dashboard & Analytics
    dash = client.get("/api/dashboard/").json()
    assert dash["total_faculty"] == 1
    assert dash["total_fdp_records"] == 1
    assert dash["total_fdp_hours"] == 32.0

    cats = client.get("/api/analytics/categories").json()
    assert len(cats) == 1
    assert cats[0]["percentage"] == 100.0

    years = client.get("/api/analytics/academic-years").json()
    assert years[0]["academic_year"] == "2025-2026"
    assert years[0]["faculty_count"] == 1

    # 4. Generate AI summary (mocked Groq)
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content="1. Faculty Participation Overview\n32.0 verified hours."
                )
            )
        ]
    )
    with patch("app.services.ai_service._create_groq_client", return_value=mock_client):
        ai_resp = client.post(f"/api/ai/generate-summary/{faculty['id']}")
    assert ai_resp.status_code == 201

    # 5. Profile includes FDP + AI summary
    profile = client.get(f"/api/faculty/{faculty['id']}/profile").json()
    assert profile["total_fdp_records"] == 1
    assert len(profile["ai_summaries"]) == 1

    # 6. Download PDF report
    pdf_resp = client.get(f"/api/reports/faculty/{faculty['id']}/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")
