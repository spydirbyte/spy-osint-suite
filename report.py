"""
Report generator — compiles everything logged to a case into a dossier,
exportable as Markdown (always available) or PDF (via reportlab, pure
Python, no system dependencies).
"""

import json
from datetime import datetime
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)


def _pretty_finding(module, result_json):
    """Turn a stored finding's raw JSON back into readable lines for the report."""
    try:
        data = json.loads(result_json)
    except (TypeError, ValueError):
        return [str(result_json)]

    lines = []

    def walk(obj, prefix=""):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, (dict, list)) and v:
                    walk(v, f"{prefix}{k}.")
                elif v not in (None, "", []):
                    lines.append(f"{prefix}{k}: {v}")
        elif isinstance(obj, list):
            for i, item in enumerate(obj):
                if isinstance(item, dict):
                    summary = " | ".join(f"{k}={v}" for k, v in item.items() if v)
                    lines.append(f"{prefix}[{i}] {summary}")
                else:
                    lines.append(f"{prefix}[{i}] {item}")

    walk(data)
    return lines or ["(no data)"]


def build_markdown_report(case, findings):
    lines = []
    lines.append(f"# CASE FILE — {case['label']}")
    lines.append("")
    lines.append(f"**Case ID:** {case['id']}")
    lines.append(f"**Opened:** {case['created_at']}")
    lines.append(f"**Generated:** {datetime.utcnow().isoformat()}Z")
    if case.get("notes"):
        lines.append(f"**Notes:** {case['notes']}")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(
        "> This dossier compiles OSINT findings gathered from public sources "
        "(search engines, DNS, certificate transparency logs, breach databases, "
        "public metadata). No source here required bypassing authentication or "
        "accessing non-public systems."
    )
    lines.append("")

    by_module = {}
    for f in findings:
        by_module.setdefault(f["module"], []).append(f)

    for module, items in by_module.items():
        lines.append(f"## {module.upper()}")
        lines.append("")
        for item in items:
            lines.append(f"### Subject: `{item['subject']}`")
            lines.append(f"*Logged: {item['created_at']}*")
            lines.append("")
            for line in _pretty_finding(module, item["result_json"]):
                lines.append(f"- {line}")
            lines.append("")

    return "\n".join(lines)


def build_pdf_report(case, findings):
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=LETTER,
        topMargin=0.75 * inch, bottomMargin=0.75 * inch,
        leftMargin=0.75 * inch, rightMargin=0.75 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DossierTitle", parent=styles["Title"], textColor=colors.HexColor("#1a1713"),
        fontName="Courier-Bold", fontSize=20,
    )
    meta_style = ParagraphStyle(
        "Meta", parent=styles["Normal"], textColor=colors.HexColor("#555044"),
        fontName="Courier", fontSize=9,
    )
    section_style = ParagraphStyle(
        "Section", parent=styles["Heading2"], textColor=colors.HexColor("#a8291f"),
        fontName="Courier-Bold", fontSize=13, spaceBefore=16, spaceAfter=6,
    )
    subject_style = ParagraphStyle(
        "Subject", parent=styles["Heading3"], textColor=colors.HexColor("#a8873c"),
        fontName="Courier-Bold", fontSize=11, spaceBefore=10, spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "Body", parent=styles["Normal"], fontName="Courier", fontSize=8.5, leading=12,
    )
    disclaimer_style = ParagraphStyle(
        "Disclaimer", parent=styles["Normal"], fontName="Courier-Oblique",
        fontSize=8, textColor=colors.HexColor("#555044"),
    )

    story = []
    story.append(Paragraph(f"CASE FILE &mdash; {case['label']}", title_style))
    story.append(Spacer(1, 10))
    story.append(Paragraph(f"Case ID: {case['id']}", meta_style))
    story.append(Paragraph(f"Opened: {case['created_at']}", meta_style))
    story.append(Paragraph(f"Generated: {datetime.utcnow().isoformat()}Z", meta_style))
    if case.get("notes"):
        story.append(Paragraph(f"Notes: {case['notes']}", meta_style))
    story.append(Spacer(1, 14))
    story.append(Paragraph(
        "This dossier compiles OSINT findings gathered from public sources "
        "(search engines, DNS, certificate transparency logs, breach databases, "
        "public file metadata). No source here required bypassing authentication "
        "or accessing non-public systems.",
        disclaimer_style,
    ))
    story.append(Spacer(1, 10))

    by_module = {}
    for f in findings:
        by_module.setdefault(f["module"], []).append(f)

    for module, items in by_module.items():
        story.append(Paragraph(module.upper().replace("_", " "), section_style))
        for item in items:
            story.append(Paragraph(f"Subject: {item['subject']}", subject_style))
            story.append(Paragraph(f"Logged: {item['created_at']}", meta_style))
            story.append(Spacer(1, 3))
            pretty_lines = _pretty_finding(module, item["result_json"])
            table_data = [[Paragraph(line.replace("&", "&amp;").replace("<", "&lt;"), body_style)]
                          for line in pretty_lines]
            t = Table(table_data, colWidths=[6.5 * inch])
            t.setStyle(TableStyle([
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#d8d4c8")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#e8e4d8")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#faf8f2")),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ]))
            story.append(t)
            story.append(Spacer(1, 8))

    if not findings:
        story.append(Paragraph("No findings logged to this case yet.", body_style))

    doc.build(story)
    buf.seek(0)
    return buf.getvalue()
