# =========================================================
# SECUREX PDF AUTHENTICITY REPORT GENERATOR
# =========================================================
# Generates a clean, downloadable PDF authenticity report
# using ReportLab from stored PostgreSQL analysis metadata.
# =========================================================

import io
from typing import Any


def generate_authenticity_pdf(record_dict: dict[str, Any]) -> bytes:
    """Build a structured PDF byte stream for one MediaAnalysis record."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
        title=f"SecureX Authenticity Report #{record_dict.get('id')}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SXTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#06374b"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "SXSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#4f6575"),
        spaceAfter=14,
    )
    h2_style = ParagraphStyle(
        "SXH2",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#0a4a63"),
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "SXBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#1d2935"),
    )

    def esc(val: Any) -> str:
        s = "" if val is None else str(val)
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    story = []
    story.append(Paragraph("SecureX — Digital Media Authenticity Report", title_style))
    story.append(
        Paragraph(
            f"PS-CYBER-02 Multimodal Deepfake Detection &amp; Verification  |  Report ID: #{esc(record_dict.get('id'))}",
            subtitle_style,
        )
    )

    meta_rows = [
        ["File Name", esc(record_dict.get("filename"))],
        ["Media Type", esc(record_dict.get("media_type", "")).upper()],
        ["SHA-256 Hash", esc(record_dict.get("media_sha256"))],
        ["File Size", f"{record_dict.get('file_size_bytes', 0):,} bytes"],
        ["Analysis Timestamp", esc(record_dict.get("created_at"))],
        ["Processing Time", f"{record_dict.get('processing_time_ms', 0)} ms"],
        ["Primary Model", esc(record_dict.get("primary_model_id") or "Unavailable")],
        ["Model Version", esc(record_dict.get("primary_model_version") or "N/A")],
        ["Assessment Category", esc(record_dict.get("assessment_category"))],
        [
            "Uncalibrated Score",
            f"{record_dict.get('manipulation_score')} (NOT a calibrated probability)"
            if record_dict.get("manipulation_score") is not None
            else "Unavailable",
        ],
    ]
    tbl = Table(meta_rows, colWidths=[4.8 * cm, 12.2 * cm])
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef6fa")),
            ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#06374b")),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.8),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9dce6")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 5),
        ])
    )
    story.append(tbl)
    story.append(Spacer(1, 10))

    story.append(Paragraph("Assessment Explanation", h2_style))
    story.append(Paragraph(esc(record_dict.get("summary_explanation") or ""), body_style))

    story.append(Paragraph("Score Calibration &amp; Uncertainty Notice", h2_style))
    story.append(Paragraph(esc(record_dict.get("confidence_note") or ""), body_style))

    warnings = record_dict.get("quality_warnings") or []
    if warnings:
        story.append(Paragraph("Quality Warnings", h2_style))
        for w in warnings:
            story.append(Paragraph(f"• {esc(w)}", body_style))

    evidence = record_dict.get("evidence_items") or []
    if evidence:
        story.append(Paragraph("Evidence &amp; Limitations", h2_style))
        for item in evidence:
            sev = esc(item.get("severity", "info")).upper()
            src = esc(item.get("source_agent", ""))
            msg = esc(item.get("message", ""))
            story.append(Paragraph(f"<b>[{sev}] ({src}):</b> {msg}", body_style))

    tools = record_dict.get("tools_executed") or []
    if tools:
        story.append(Paragraph("Executed Orchestration Agents", h2_style))
        t_rows = [["Agent / Tool", "Status", "Time (ms)"]]
        for t in tools:
            t_rows.append([
                esc(t.get("agent")),
                esc(t.get("status")),
                esc(t.get("processing_time_ms", 0)),
            ])
        tt = Table(t_rows, colWidths=[9.5 * cm, 4.0 * cm, 3.5 * cm])
        tt.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#06374b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9dce6")),
                ("PADDING", (0, 0), (-1, -1), 4),
            ])
        )
        story.append(tt)

    story.append(Paragraph("Recommended User Action", h2_style))
    story.append(Paragraph(esc(record_dict.get("recommended_action") or ""), body_style))

    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "Privacy Notice: Raw uploaded media was processed locally on CPU and deleted after analysis. "
            "Only metadata and anonymized assessment results are retained in PostgreSQL.",
            subtitle_style,
        )
    )

    doc.build(story)
    return buffer.getvalue()
