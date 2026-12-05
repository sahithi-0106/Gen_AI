"""
Automated tests for Groq AI Summary endpoints (`/api/ai`).

All Groq SDK calls are mocked during automated test execution.
"""

from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from groq import APITimeoutError


def _seed_faculty_and_fdps(client):
    faculty = client.post(
        "/api/faculty/",
        json={
            "faculty_id": "FAC-801",
            "full_name": "Dr.Meenakshi Iyer",
            "department": "Computer Science",
            "designation": "Professor",
            "email": "meenakshi@example.edu",
        },
    ).json()

    r1 = client.post(
        "/api/fdp/",
        json={
            "faculty_id": faculty["id"],
            "programme_title": "Applied GenAI in Education",
            "programme_type": "Faculty Development Programme (FDP)",
            "organizing_institution": "IIT Madras",
            "start_date": "2025-07-01",
            "end_date": "2025-07-05",
            "duration_hours": 30.0,
            "academic_year": "2025-2026",
            "mode": "Online",
            "description": "Prompt engineering and evaluation workflows.",
        },
    )
    r2 = client.post(
        "/api/fdp/",
        json={
            "faculty_id": faculty["id"],
            "programme_title": "Curriculum Design Workshop",
            "programme_type": "Workshop",
            "organizing_institution": "NIT Trichy",
            "start_date": "2024-09-10",
            "end_date": "2024-09-11",
            "duration_hours": 12.0,
            "academic_year": "2024-2025",
            "mode": "Offline",
        },
    )
    assert r1.status_code == 201
    assert r2.status_code == 201
    return faculty


def _mock_groq_completion(content: str) -> MagicMock:
    mock_client = MagicMock()
    mock_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=content)
            )
        ]
    )
    mock_client.chat.completions.create.return_value = mock_response
    return mock_client


def test_generate_and_list_ai_summary_success(client):
    """Verify database-backed prompt, model name, persistence, and retrieval."""
    faculty = _seed_faculty_and_fdps(client)
    mock_client = _mock_groq_completion(
        "1. Faculty Participation Overview\nVerified participation in 2 programmes totaling 42.0 hours."
    )

    with patch("app.services.ai_service._create_groq_client", return_value=mock_client):
        resp = client.post(f"/api/ai/generate-summary/{faculty['id']}")

    assert resp.status_code == 201
    data = resp.json()
    assert data["faculty_id"] == faculty["id"]
    assert data["academic_year"] is None
    assert data["total_records"] == 2
    assert data["total_hours"] == 42.0
    assert "Verified participation" in data["summary_text"]

    # Confirm Groq SDK was called with exact required model and verified records
    call_kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert call_kwargs["model"] == "openai/gpt-oss-120b"
    user_msg = call_kwargs["messages"][1]["content"]
    assert "Applied GenAI in Education" in user_msg
    assert "Curriculum Design Workshop" in user_msg

    # Retrieve stored summaries
    hist = client.get(f"/api/ai/summaries/{faculty['id']}")
    assert hist.status_code == 200
    assert hist.json()["total"] == 1
    assert hist.json()["items"][0]["id"] == data["id"]


def test_generate_ai_summary_with_academic_year_scope(client):
    """Verify academic_year filter scopes records, totals, and stored metadata."""
    faculty = _seed_faculty_and_fdps(client)
    mock_client = _mock_groq_completion("Appraisal summary for 2025-2026.")

    with patch("app.services.ai_service._create_groq_client", return_value=mock_client):
        resp = client.post(
            f"/api/ai/generate-summary/{faculty['id']}",
            json={"academic_year": "2025-2026"},
        )

    assert resp.status_code == 201
    data = resp.json()
    assert data["academic_year"] == "2025-2026"
    assert data["total_records"] == 1
    assert data["total_hours"] == 30.0


def test_ai_summary_validation_and_empty_records(client):
    """Verify 404 on missing faculty and 400 when no FDP records exist."""
    assert client.post("/api/ai/generate-summary/9999").status_code == 404
    assert client.get("/api/ai/summaries/9999").status_code == 404

    empty_faculty = client.post(
        "/api/faculty/",
        json={
            "faculty_id": "FAC-802",
            "full_name": "Prof. Empty Records",
            "department": "Mathematics",
            "email": "empty@example.edu",
        },
    ).json()

    no_records = client.post(f"/api/ai/generate-summary/{empty_faculty['id']}")
    assert no_records.status_code == 400
    assert "No FDP participation records found" in no_records.json()["detail"]

    # Nothing saved in ai_summaries
    hist = client.get(f"/api/ai/summaries/{empty_faculty['id']}")
    assert hist.status_code == 200
    assert hist.json()["total"] == 0


def test_ai_service_failure_does_not_save_summary(client):
    """Verify Groq timeout/empty response returns 503 and saves nothing to DB."""
    faculty = _seed_faculty_and_fdps(client)

    # Simulate timeout
    timeout_client = MagicMock()
    timeout_client.chat.completions.create.side_effect = APITimeoutError(
        request=MagicMock()
    )
    with patch("app.services.ai_service._create_groq_client", return_value=timeout_client):
        resp_timeout = client.post(f"/api/ai/generate-summary/{faculty['id']}")
    assert resp_timeout.status_code == 503

    # Simulate blank response from model
    blank_client = _mock_groq_completion("   ")
    with patch("app.services.ai_service._create_groq_client", return_value=blank_client):
        resp_blank = client.post(f"/api/ai/generate-summary/{faculty['id']}")
    assert resp_blank.status_code == 503

    # Simulate unconfigured API key
    with patch("app.services.ai_service.settings.GROQ_API_KEY", "your_groq_api_key"):
        resp_key = client.post(f"/api/ai/generate-summary/{faculty['id']}")
    assert resp_key.status_code == 503

    # Confirm zero failed summaries were persisted
    hist = client.get(f"/api/ai/summaries/{faculty['id']}")
    assert hist.json()["total"] == 0
