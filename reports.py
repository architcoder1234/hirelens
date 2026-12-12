"""CSV and PDF exports for screening comparisons."""

import io

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def csv_report(results: list[dict]) -> bytes:
    """Serialize comparison rows to UTF-8 CSV bytes."""
    return pd.DataFrame(results).to_csv(index=False).encode("utf-8-sig")


def pdf_report(job_summary: dict, results: list[dict]) -> bytes:
    """Generate a compact, printable PDF report from comparison results."""
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )
    styles = getSampleStyleSheet()
    styles["Title"].alignment = TA_CENTER
    body = styles["BodyText"]
    body.fontSize = 7.5
    body.leading = 9
    safe = lambda value: str(value).encode("latin-1", "replace").decode("latin-1")

    story = [Paragraph("Resume Screening Comparison", styles["Title"]), Spacer(1, 5 * mm)]
    story.append(Paragraph(f"Detected skills: {safe(', '.join(job_summary.get('skills', [])) or 'None')}", body))
    story.append(Paragraph(f"Education terms: {safe(', '.join(job_summary.get('education_requirements', [])) or 'Not stated/detected')}", body))
    experience = job_summary.get("minimum_experience_years")
    story.append(Paragraph(f"Minimum experience: {safe(str(experience) + ' years' if experience is not None else 'Not stated/detected')}", body))
    scoring_weights = job_summary.get("scoring_weights")
    if scoring_weights:
        story.append(Paragraph(f"Scoring weights: {safe(scoring_weights)}", body))
    story.append(Spacer(1, 4 * mm))

    columns = [
        "Candidate", "Evidence score", "Skills evidence", "Education", "Experience",
        "Projects detected", "Matched skills", "Not detected in text", "Text similarity",
    ]
    data = [[Paragraph(f"<b>{safe(column)}</b>", body) for column in columns]]
    for row in results:
        values = [
            row.get("Candidate file", ""),
            row.get("Evidence score (%)", "Not assessed"),
            row.get("Skills evidence (%)", "Not assessed"),
            row.get("Education evidence", "Not assessed"),
            row.get("Experience evidence", "Not detected"),
            row.get("Projects detected", "Not detected"),
            row.get("Matched skills", "—"),
            row.get("Not detected in text", "—"),
            row.get("Text similarity (%)", "Not assessed"),
        ]
        data.append([Paragraph(safe(value), body) for value in values])

    table = Table(data, repeatRows=1, colWidths=[27 * mm, 20 * mm, 21 * mm, 22 * mm, 22 * mm, 34 * mm, 36 * mm, 40 * mm, 22 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF5")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#182230")),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#B7C2CF")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F9FB")]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(table)
    story.extend([Spacer(1, 4 * mm), Paragraph(
        "Scores summarize information detected in uploaded text; they are not hiring decisions. "
        "Not detected does not prove a candidate lacks a skill or credential. Review original resumes.", body
    )])
    document.build(story)
    return buffer.getvalue()
