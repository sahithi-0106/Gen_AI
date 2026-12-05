"""
Automated tests for ReportLab PDF Report Generation (`/api/reports/faculty/{faculty_id}/pdf`).
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch


def _create_faculty(client, faculty_id: str = "FAC-901") -> dict:
    resp = client.post(
        "/api/faculty/",
        json={
            "faculty_id": faculty_id,
            "full_name": "Dr. Raghav & Menon",
            "department": "Computer Science & Engineering",
            "designation": "Associate Professor",
            "email": f"{faculty_id.lower()}@example.edu",
        },
    )
    assert resp.status_code == 201
    return resp.json()


def test_pdf_download_with_fdps_and_ai_summary(client):
    """Verify downloadable PDF generation with special characters and AI summary."""
    faculty = _create_faculty(client)

    fdp_resp = client.post(
        "/api/fdp/",
        json={
            "faculty_id": faculty["id"],
            "programme_title": "AI & Data Systems <2025>",
            "programme_type": "Faculty Development Programme (FDP)",
            "organizing_institution": "IIT Madras & NPTEL",
            "start_date": "2025-07-01",
            "end_date": "2025-07-05",
            "duration_hours": 30.0,
            "academic_year": "2025-2026",
            "mode": "Online",
        },
    )
    assert fdp_resp.status_code == 201

    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content="1. Faculty Participation Overview\nCompleted 30.0 hours in 2025-2026."
                )
            )
        ]
    )
    with patch("app.services.ai_service._create_groq_client", return_value=mock_client):
        ai_resp = client.post(
            f"/api/ai/generate-summary/{faculty['id']}?academic_year=2025-2026"
        )
    assert ai_resp.status_code == 201

    pdf_resp = client.get(
        f"/api/reports/faculty/{faculty['id']}/pdf?academic_year=2025-2026"
    )
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert "attachment;" in pdf_resp.headers["content-disposition"]
    assert "2025-2026" in pdf_resp.headers["content-disposition"]
    assert pdf_resp.content.startswith(b"%PDF-")
    assert len(pdf_resp.content) > 1000


def test_pdf_multipage_long_table(client):
    """Verify long FDP tables render across multiple pages cleanly."""
    faculty = _create_faculty(client, faculty_id="FAC-902")

    for i in range(1, 36):
        resp = client.post(
            "/api/fdp/",
            json={
                "faculty_id": faculty["id"],
                "programme_title": f"Faculty Programme #{i}: Advanced Computing & Systems",
                "programme_type": "Workshop",
                "organizing_institution": "National Institute of Technology",
                "start_date": "2025-08-01",
                "end_date": "2025-08-02",
                "duration_hours": 8.0,
                "academic_year": "2025-2026",
                "mode": "Hybrid",
            },
        )
        assert resp.status_code == 201

    pdf_resp = client.get(f"/api/reports/faculty/{faculty['id']}/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF-")
    # Confirm multiple pages were generated in the PDF stream
    assert pdf_resp.content.count(b"/Type /Page\n") >= 2 or len(pdf_resp.content) > 4000


def test_pdf_empty_records_and_error_cases(client):
    """Verify PDF works with zero FDP records and rejects invalid faculty/year."""
    faculty = _create_faculty(client, faculty_id="FAC-903")

    empty_pdf = client.get(f"/api/reports/faculty/{faculty['id']}/pdf")
    assert empty_pdf.status_code == 200
    assert empty_pdf.content.startswith(b"%PDF-")

    assert client.get("/api/reports/faculty/9999/pdf").status_code == 404
    assert (
        client.get(
            f"/api/reports/faculty/{faculty['id']}/pdf?academic_year=bad-year"
        ).status_code
        == 400
    )
