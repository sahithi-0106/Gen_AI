"""
Groq AI Service Layer.

Generates evidence-grounded faculty appraisal summaries using the Groq Python SDK
(`openai/gpt-oss-120b`) backed strictly by verified SQLite FDP records and
SQLAlchemy-calculated statistics.
"""

import json
import logging
from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    Groq,
    GroqError,
    RateLimitError,
)
from sqlalchemy.orm import Session

from app.config import settings
from app.exceptions import AIServiceUnavailableError, BadRequestError
from app.models import AISummary, Faculty, FDPRecord
from app.schemas.fdp import validate_academic_year_format
from app.services.analytics_service import (
    get_academic_year_analytics,
    get_category_analytics,
)
from app.services.faculty_service import get_faculty_by_id

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an academic faculty appraisal assistant preparing formal Faculty Development Programme (FDP) appraisal summaries for higher education institutions.

STRICT GROUNDING AND INTEGRITY RULES:
1. Use ONLY the verified faculty metadata, calculated statistics, and FDP records supplied in the user prompt.
2. NEVER invent, guess, or extrapolate FDP programmes, dates, institutions, durations, certificates, or achievements.
3. NEVER assume skills, competencies, or classroom/research outcomes that are not explicitly supported by the supplied programme titles or descriptions.
4. Clearly distinguish documented PARTICIPATION (attendance, hours, modes) from DEMONSTRATED LEARNING OUTCOMES (which are not independently verified unless explicitly recorded).
5. Do NOT exaggerate or inflate accomplishments; maintain an objective, formal, appraisal-ready tone.
6. Whenever optional details (such as designation, programme descriptions, or certificate references) are missing or null, explicitly state that they were not recorded.

REQUIRED STRUCTURE (use these exact headings):
1. Faculty Participation Overview
2. Programme Categories Attended
3. Academic-Year Participation
4. Skills and Professional Development Areas
5. Overall Faculty Development Progress
6. Formal Appraisal-Ready Conclusion"""


def _normalize_academic_year(academic_year: str | None) -> str | None:
    """Validate and normalize an optional academic year string."""
    if academic_year is None:
        return None
    cleaned = academic_year.strip()
    if not cleaned:
        return None
    try:
        return validate_academic_year_format(cleaned)
    except ValueError as exc:
        raise BadRequestError(str(exc)) from exc


def _build_verified_payload(
    db: Session,
    faculty: Faculty,
    records: list[FDPRecord],
    academic_year: str | None,
) -> tuple[dict, int, float]:
    """
    Assemble verified database records and SQLAlchemy/Python-calculated totals
    into a structured JSON-serializable dictionary for the LLM prompt.
    """
    total_records = len(records)
    total_hours = round(sum(float(r.duration_hours) for r in records), 2)

    category_stats = get_category_analytics(
        db, faculty_pk=faculty.id, academic_year=academic_year
    )
    year_stats = get_academic_year_analytics(db, faculty_pk=faculty.id)
    if academic_year:
        year_stats = [y for y in year_stats if y.academic_year == academic_year]

    structured_data = {
        "faculty_details": {
            "faculty_id": faculty.faculty_id,
            "full_name": faculty.full_name,
            "department": faculty.department,
            "designation": faculty.designation or "Not recorded",
        },
        "scope": {
            "academic_year_filter": academic_year or "All recorded academic years",
            "verified_total_records": total_records,
            "verified_total_hours": total_hours,
        },
        "category_distribution": [
            {
                "programme_type": item.programme_type,
                "record_count": item.record_count,
                "total_hours": item.total_hours,
                "percentage": item.percentage,
            }
            for item in category_stats
        ],
        "academic_year_distribution": [
            {
                "academic_year": item.academic_year,
                "record_count": item.record_count,
                "total_hours": item.total_hours,
            }
            for item in year_stats
        ],
        "verified_fdp_records": [
            {
                "programme_title": rec.programme_title,
                "programme_type": rec.programme_type,
                "organizing_institution": rec.organizing_institution,
                "start_date": rec.start_date.isoformat(),
                "end_date": rec.end_date.isoformat(),
                "duration_hours": rec.duration_hours,
                "academic_year": rec.academic_year,
                "mode": rec.mode,
                "certificate_reference": rec.certificate_reference or "Not recorded",
                "description": rec.description or "Not recorded",
            }
            for rec in records
        ],
    }
    return structured_data, total_records, total_hours


def _create_groq_client() -> Groq:
    """Instantiate a Groq SDK client using the configured API key."""
    api_key = (settings.GROQ_API_KEY or "").strip()
    if not api_key or api_key == "your_groq_api_key":
        raise AIServiceUnavailableError(
            "GROQ_API_KEY is not configured. Please set a valid Groq API key in the backend .env file."
        )
    return Groq(api_key=api_key, timeout=30.0)


def _request_summary_from_groq(verified_payload: dict) -> str:
    """Call Groq chat completions API and validate the generated summary text."""
    client = _create_groq_client()
    user_prompt = (
        "Generate a formal faculty appraisal summary strictly based on the following "
        "verified database records and pre-calculated statistics. Do not fabricate or "
        "assume any unrecorded facts.\n\n"
        f"{json.dumps(verified_payload, indent=2)}"
    )

    try:
        completion = client.chat.completions.create(
            model=settings.GROQ_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
            max_tokens=1500,
        )
    except APITimeoutError as exc:
        logger.warning("Groq API request timed out: %s", exc)
        raise AIServiceUnavailableError(
            "The AI summary service timed out. Please try again shortly."
        ) from exc
    except RateLimitError as exc:
        logger.warning("Groq API rate limit reached: %s", exc)
        raise AIServiceUnavailableError(
            "The AI summary service is temporarily rate-limited. Please try again later."
        ) from exc
    except (APIConnectionError, APIStatusError, GroqError) as exc:
        logger.error("Groq API error: %s", exc)
        raise AIServiceUnavailableError(
            "Unable to generate AI summary due to an external AI service error."
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error communicating with Groq API: %s", exc)
        raise AIServiceUnavailableError(
            "An unexpected error occurred while contacting the AI summary service."
        ) from exc

    choices = getattr(completion, "choices", None)
    if not choices:
        raise AIServiceUnavailableError(
            "AI service returned an empty response. No summary was saved."
        )

    message = getattr(choices[0], "message", None)
    content = getattr(message, "content", None) if message else None
    summary_text = content.strip() if isinstance(content, str) else ""

    if not summary_text:
        raise AIServiceUnavailableError(
            "AI service returned blank summary content. No summary was saved."
        )

    return summary_text


def generate_faculty_summary(
    db: Session,
    faculty_pk: int,
    academic_year: str | None = None,
) -> AISummary:
    """
    Verify faculty & FDP records, compute verified stats, invoke Groq to generate
    a grounded appraisal summary, and persist it in `ai_summaries`.
    """
    faculty = get_faculty_by_id(db, faculty_pk)
    validated_year = _normalize_academic_year(academic_year)

    query = db.query(FDPRecord).filter(FDPRecord.faculty_id == faculty_pk)
    if validated_year is not None:
        query = query.filter(FDPRecord.academic_year == validated_year)

    records = query.order_by(FDPRecord.start_date.asc(), FDPRecord.id.asc()).all()

    if not records:
        scope_desc = (
            f" for academic year {validated_year}" if validated_year else ""
        )
        raise BadRequestError(
            f"No FDP participation records found for {faculty.full_name}{scope_desc}. "
            "At least one verified FDP record is required to generate an AI appraisal summary."
        )

    verified_payload, total_records, total_hours = _build_verified_payload(
        db, faculty, records, validated_year
    )
    summary_text = _request_summary_from_groq(verified_payload)

    ai_summary = AISummary(
        faculty_id=faculty.id,
        academic_year=validated_year,
        summary_text=summary_text,
        total_records=total_records,
        total_hours=total_hours,
    )
    db.add(ai_summary)
    db.commit()
    db.refresh(ai_summary)
    return ai_summary


def get_faculty_summaries(
    db: Session,
    faculty_pk: int,
    academic_year: str | None = None,
) -> list[AISummary]:
    """Retrieve previously generated AI summaries for a faculty member."""
    get_faculty_by_id(db, faculty_pk)
    validated_year = _normalize_academic_year(academic_year)

    query = db.query(AISummary).filter(AISummary.faculty_id == faculty_pk)
    if validated_year is not None:
        query = query.filter(AISummary.academic_year == validated_year)

    return query.order_by(AISummary.generated_at.desc(), AISummary.id.desc()).all()
