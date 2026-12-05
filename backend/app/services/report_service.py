"""
ReportLab PDF Generation Service Layer.

Generates institutional-grade, multi-page PDF appraisal reports from
verified SQLite faculty, FDP participation, and AI summary records.
"""

from datetime import datetime, timezone
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from app.exceptions import BadRequestError
from app.models import AISummary, Faculty, FDPRecord
from app.schemas.fdp import validate_academic_year_format
from app.services.analytics_service import get_category_analytics
from app.services.faculty_service import get_faculty_by_id

# Institutional color palette
PRIMARY_NAVY = colors.HexColor("#1B365D")
ACCENT_SLATE = colors.HexColor("#335C67")
LIGHT_HEADER_BG = colors.HexColor("#EDF2F7")
ZEBRA_ROW_BG = colors.HexColor("#F8FAFC")
BORDER_GRAY = colors.HexColor("#CBD5E1")
MUTED_TEXT = colors.HexColor("#475569")


class _NumberedCanvas(canvas.Canvas):
    """Canvas subclass that renders 'Page X of Y' footers on every page."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict] = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(total_pages)
            super().showPage()
        super().save()

    def _draw_footer(self, total_pages: int) -> None:
        page_width, _ = A4
        self.saveState()
        self.setStrokeColor(BORDER_GRAY)
        self.setLineWidth(0.5)
        self.line(15 * mm, 14 * mm, page_width - 15 * mm, 14 * mm)

        self.setFont("Helvetica", 8)
        self.setFillColor(MUTED_TEXT)
        self.drawString(
            15 * mm,
            9 * mm,
            "Individual Faculty Development Summary — Institutional Report",
        )
        self.drawRightString(
            page_width - 15 * mm,
            9 * mm,
            f"Page {self._pageNumber} of {total_pages}",
        )
        self.restoreState()


def _safe_text(value: str | None, fallback: str = "Not recorded") -> str:
    """Escape XML entities for ReportLab Paragraph markup."""
    if value is None or not str(value).strip():
        return fallback
    return escape(str(value).strip())


def _build_styles() -> dict[str, ParagraphStyle]:
    """Create reusable ReportLab paragraph styles."""
    base = getSampleStyleSheet()
    return {
        "app_title": ParagraphStyle(
            "AppTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            textColor=PRIMARY_NAVY,
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "ReportSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=10,
            leading=13,
            textColor=MUTED_TEXT,
            spaceAfter=10,
        ),
        "section_heading": ParagraphStyle(
            "SectionHeading",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=15,
            textColor=PRIMARY_NAVY,
            spaceBefore=12,
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "BodyTextClean",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13.5,
            textColor=colors.black,
            spaceAfter=4,
        ),
        "cell": ParagraphStyle(
            "TableCell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            textColor=colors.black,
        ),
        "cell_bold": ParagraphStyle(
            "TableCellBold",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=PRIMARY_NAVY,
        ),
        "header_cell": ParagraphStyle(
            "TableHeaderCell",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=colors.white,
        ),
    }


def _select_relevant_ai_summary(
    db: Session, faculty_pk: int, academic_year: str | None
) -> AISummary | None:
    """
    Fetch the latest stored AI summary matching the requested scope.
    When an academic year is selected, return the latest summary for that year;
    otherwise return the latest overall summary (preferring all-years scope).
    """
    if academic_year is not None:
        return (
            db.query(AISummary)
            .filter(
                AISummary.faculty_id == faculty_pk,
                AISummary.academic_year == academic_year,
            )
            .order_by(AISummary.generated_at.desc(), AISummary.id.desc())
            .first()
        )

    overall = (
        db.query(AISummary)
        .filter(
            AISummary.faculty_id == faculty_pk,
            AISummary.academic_year.is_(None),
        )
        .order_by(AISummary.generated_at.desc(), AISummary.id.desc())
        .first()
    )
    if overall is not None:
        return overall

    return (
        db.query(AISummary)
        .filter(AISummary.faculty_id == faculty_pk)
        .order_by(AISummary.generated_at.desc(), AISummary.id.desc())
        .first()
    )


def generate_faculty_pdf_report(
    db: Session,
    faculty_pk: int,
    academic_year: str | None = None,
) -> tuple[bytes, str]:
    """
    Build a downloadable PDF report for a faculty member using verified
    database records and return `(pdf_bytes, suggested_filename)`.
    """
    faculty: Faculty = get_faculty_by_id(db, faculty_pk)

    validated_year: str | None = None
    if academic_year is not None and academic_year.strip():
        try:
            validated_year = validate_academic_year_format(academic_year)
        except ValueError as exc:
            raise BadRequestError(str(exc)) from exc

    fdp_query = db.query(FDPRecord).filter(FDPRecord.faculty_id == faculty_pk)
    if validated_year is not None:
        fdp_query = fdp_query.filter(FDPRecord.academic_year == validated_year)

    records = fdp_query.order_by(FDPRecord.start_date.asc(), FDPRecord.id.asc()).all()
    total_records = len(records)
    total_hours = round(sum(float(rec.duration_hours) for rec in records), 2)

    category_stats = get_category_analytics(
        db, faculty_pk=faculty_pk, academic_year=validated_year
    )
    ai_summary = _select_relevant_ai_summary(db, faculty_pk, validated_year)
    generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=16 * mm,
        bottomMargin=20 * mm,
        title=f"Faculty Development Report - {faculty.full_name}",
        author="Individual Faculty Development Summary",
    )

    styles = _build_styles()
    story: list = []

    # 1. Application Title & Report Generation Date
    story.append(Paragraph("Individual Faculty Development Summary", styles["app_title"]))
    scope_label = validated_year if validated_year else "All Academic Years"
    story.append(
        Paragraph(
            f"Official Faculty Development Report &nbsp;|&nbsp; "
            f"Scope: <b>{_safe_text(scope_label)}</b> &nbsp;|&nbsp; "
            f"Generated: <b>{escape(generated_utc)}</b>",
            styles["subtitle"],
        )
    )

    # 2. Faculty Details & Summary Metrics
    story.append(Paragraph("1. Faculty Profile & Participation Summary", styles["section_heading"]))
    faculty_meta_rows = [
        [
            Paragraph("Faculty Name", styles["cell_bold"]),
            Paragraph(_safe_text(faculty.full_name), styles["cell"]),
            Paragraph("Faculty ID", styles["cell_bold"]),
            Paragraph(_safe_text(faculty.faculty_id), styles["cell"]),
        ],
        [
            Paragraph("Department", styles["cell_bold"]),
            Paragraph(_safe_text(faculty.department), styles["cell"]),
            Paragraph("Designation", styles["cell_bold"]),
            Paragraph(_safe_text(faculty.designation), styles["cell"]),
        ],
        [
            Paragraph("Email", styles["cell_bold"]),
            Paragraph(_safe_text(faculty.email), styles["cell"]),
            Paragraph("Academic Year", styles["cell_bold"]),
            Paragraph(_safe_text(scope_label), styles["cell"]),
        ],
        [
            Paragraph("Total FDP Records", styles["cell_bold"]),
            Paragraph(str(total_records), styles["cell"]),
            Paragraph("Total FDP Hours", styles["cell_bold"]),
            Paragraph(f"{total_hours:.2f} hrs", styles["cell"]),
        ],
    ]
    meta_table = Table(
        faculty_meta_rows,
        colWidths=[34 * mm, 56 * mm, 34 * mm, 56 * mm],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), LIGHT_HEADER_BG),
                ("BACKGROUND", (2, 0), (2, -1), LIGHT_HEADER_BG),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 8))

    # 3. Category-wise Statistics
    story.append(Paragraph("2. Category-wise Statistics", styles["section_heading"]))
    if category_stats:
        cat_rows = [
            [
                Paragraph("Programme Category", styles["header_cell"]),
                Paragraph("Records", styles["header_cell"]),
                Paragraph("Total Hours", styles["header_cell"]),
                Paragraph("Contribution (%)", styles["header_cell"]),
            ]
        ]
        for stat in category_stats:
            cat_rows.append(
                [
                    Paragraph(_safe_text(stat.programme_type), styles["cell"]),
                    Paragraph(str(stat.record_count), styles["cell"]),
                    Paragraph(f"{stat.total_hours:.2f}", styles["cell"]),
                    Paragraph(f"{stat.percentage:.2f}%", styles["cell"]),
                ]
            )
        cat_table = Table(
            cat_rows,
            colWidths=[88 * mm, 28 * mm, 32 * mm, 32 * mm],
            repeatRows=1,
        )
        cat_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), PRIMARY_NAVY),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA_ROW_BG]),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(cat_table)
    else:
        story.append(
            Paragraph(
                "No category statistics available because no FDP records were found for this scope.",
                styles["body"],
            )
        )

    story.append(Spacer(1, 8))

    # 4. Complete FDP Participation Table (multi-page enabled via repeatRows=1)
    story.append(Paragraph("3. Complete FDP Participation History", styles["section_heading"]))
    if records:
        fdp_rows = [
            [
                Paragraph("#", styles["header_cell"]),
                Paragraph("Programme Title", styles["header_cell"]),
                Paragraph("Category", styles["header_cell"]),
                Paragraph("Institution", styles["header_cell"]),
                Paragraph("Dates", styles["header_cell"]),
                Paragraph("Hrs", styles["header_cell"]),
                Paragraph("Mode", styles["header_cell"]),
                Paragraph("Year", styles["header_cell"]),
            ]
        ]
        for idx, rec in enumerate(records, start=1):
            date_span = f"{rec.start_date.isoformat()} to {rec.end_date.isoformat()}"
            fdp_rows.append(
                [
                    Paragraph(str(idx), styles["cell"]),
                    Paragraph(_safe_text(rec.programme_title), styles["cell"]),
                    Paragraph(_safe_text(rec.programme_type), styles["cell"]),
                    Paragraph(_safe_text(rec.organizing_institution), styles["cell"]),
                    Paragraph(date_span, styles["cell"]),
                    Paragraph(f"{rec.duration_hours:.1f}", styles["cell"]),
                    Paragraph(_safe_text(rec.mode), styles["cell"]),
                    Paragraph(_safe_text(rec.academic_year), styles["cell"]),
                ]
            )

        fdp_table = Table(
            fdp_rows,
            colWidths=[
                9 * mm,
                38 * mm,
                26 * mm,
                32 * mm,
                27 * mm,
                13 * mm,
                16 * mm,
                19 * mm,
            ],
            repeatRows=1,
        )
        fdp_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), ACCENT_SLATE),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA_ROW_BG]),
                    ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GRAY),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(fdp_table)
    else:
        story.append(
            Paragraph(
                "No FDP participation records have been recorded for this faculty member within the selected scope.",
                styles["body"],
            )
        )

    story.append(Spacer(1, 10))

    # 5. AI-Generated Appraisal Summary (if available)
    story.append(Paragraph("4. AI-Generated Appraisal Summary", styles["section_heading"]))
    if ai_summary is not None:
        summary_scope = ai_summary.academic_year or "All Recorded Academic Years"
        summary_date = ai_summary.generated_at.strftime("%Y-%m-%d %H:%M UTC")
        story.append(
            Paragraph(
                f"<i>Scope: {_safe_text(summary_scope)} &nbsp;|&nbsp; "
                f"Verified Records: {ai_summary.total_records} &nbsp;|&nbsp; "
                f"Verified Hours: {ai_summary.total_hours:.2f} &nbsp;|&nbsp; "
                f"Generated On: {escape(summary_date)}</i>",
                styles["subtitle"],
            )
        )
        for paragraph_block in ai_summary.summary_text.splitlines():
            cleaned_line = paragraph_block.strip()
            if cleaned_line:
                story.append(Paragraph(escape(cleaned_line), styles["body"]))
            else:
                story.append(Spacer(1, 3))
    else:
        story.append(
            Paragraph(
                "No AI-generated appraisal summary is available for this faculty member and scope yet.",
                styles["body"],
            )
        )

    doc.build(story, canvasmaker=_NumberedCanvas)

    safe_faculty_code = "".join(
        ch if ch.isalnum() or ch in ("-", "_") else "_"
        for ch in faculty.faculty_id
    )
    year_suffix = f"_{validated_year}" if validated_year else ""
    filename = f"faculty_{safe_faculty_code}{year_suffix}_fdp_report.pdf"

    return buffer.getvalue(), filename
