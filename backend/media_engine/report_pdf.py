# =========================================================
# SECUREX PDF AUTHENTICITY REPORT GENERATOR
# =========================================================
# Generates a plain-English + technical appendix PDF report
# using ReportLab from stored PostgreSQL analysis metadata.
# =========================================================

import io
from typing import Any


def generate_authenticity_pdf(record_dict: dict[str, Any]) -> bytes:
    """Build a structured, easy-to-read PDF byte stream for one MediaAnalysis record."""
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
        spaceAfter=12,
    )
    h2_style = ParagraphStyle(
        "SXH2",
        parent=styles["Heading2"],
        fontSize=11.5,
        textColor=colors.HexColor("#0a4a63"),
        spaceBefore=11,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "SXBody",
        parent=styles["Normal"],
        fontSize=9.4,
        leading=13.2,
        textColor=colors.HexColor("#1d2935"),
    )

    def esc(val: Any) -> str:
        s = "" if val is None else str(val)
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    import math
    score = record_dict.get("manipulation_score")
    pathway_not_validated = bool(record_dict.get("pathway_not_validated", False))
    pathway_map = {
        "general_ai_image": "General AI-Generated Image Detection (Logos, Artwork, Non-Portrait Photos)",
        "portrait_manipulation": "Portrait Manipulation Detection (Faces & Face Swaps)",
    }
    pathway_label = pathway_map.get(record_dict.get("image_pathway") or "")
    if score is not None:
        score_display = (
            f"{int(math.floor(float(score) * 100.0 + 0.5))}% (raw {float(score):.3f} / 1.000 — UNCALIBRATED score, NOT a probability)"
        )
    elif pathway_not_validated:
        score_display = "Unavailable"
    else:
        score_display = "Unavailable / Not issued"

    story = []
    story.append(Paragraph("SecureX — Digital Media Authenticity Report", title_style))
    story.append(
        Paragraph(
            f"PS-CYBER-02 Multimodal Verification  |  Report ID: #{esc(record_dict.get('id'))}  |  {esc(record_dict.get('created_at'))}",
            subtitle_style,
        )
    )

    summary_rows = [
        ["File Name", esc(record_dict.get("filename"))],
        ["Media Type", esc(record_dict.get("media_type", "")).upper()],
    ]
    if pathway_label:
        summary_rows.append(["Analysis Pathway", esc(pathway_label)])
    summary_rows.extend([
        ["Overall Result", f"<b>{esc(record_dict.get('assessment_category'))}</b>"],
        [
            "AI-generation confidence" if pathway_not_validated else "Model Score",
            esc(score_display),
        ],
        ["Confidence / Reliability", esc(record_dict.get("reliability_status") or "Limited (uncalibrated score)")],
    ])
    if pathway_not_validated:
        summary_rows.append(["Risk Assessment", "Unavailable"])
    tbl = Table(summary_rows, colWidths=[4.8 * cm, 12.2 * cm])
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef6fa")),
            ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#06374b")),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.9),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9dce6")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 5),
        ])
    )
    story.append(tbl)
    story.append(Spacer(1, 8))

    # Plain-English sections
    story.append(Paragraph("What does this result mean?", h2_style))
    story.append(Paragraph(esc(record_dict.get("what_it_means") or record_dict.get("summary_explanation") or ""), body_style))

    why_lines = record_dict.get("why_result_given") or []
    story.append(Paragraph("Why did SecureX give this result?", h2_style))
    if why_lines:
        for line in why_lines:
            story.append(Paragraph(f"• {esc(line)}", body_style))
    else:
        story.append(Paragraph(esc(record_dict.get("summary_explanation") or "No detailed evidence recorded."), body_style))

    # Separate modality breakdown (especially video visual vs audio)
    mods = record_dict.get("modality_summaries") or {}
    if mods:
        story.append(Paragraph("Breakdown by Check Type", h2_style))
        m_rows = [["Check", "Result", "Score", "Summary"]]
        for key, m in mods.items():
            m_sc = (
                "Unavailable"
                if pathway_not_validated
                else f"{m['score_pct']}%" if m.get("score_pct") is not None else "Withheld / N/A"
            )
            m_rows.append([
                esc(m.get("title") or key),
                esc(m.get("category") or ""),
                esc(m_sc),
                Paragraph(esc(m.get("summary") or ""), body_style),
            ])
        mt = Table(m_rows, colWidths=[4.2 * cm, 3.8 * cm, 2.1 * cm, 6.9 * cm])
        mt.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#06374b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9dce6")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 4),
            ])
        )
        story.append(mt)

    if record_dict.get("video_disclosure"):
        story.append(Spacer(1, 6))
        story.append(Paragraph(f"<b>Video Scope Note:</b> {esc(record_dict['video_disclosure'])}", body_style))
    if record_dict.get("identity_disclaimer"):
        story.append(Spacer(1, 4))
        story.append(Paragraph(f"<b>Speaker Identity Notice:</b> {esc(record_dict['identity_disclaimer'])}", body_style))
    if record_dict.get("authenticity_vs_scam_note"):
        story.append(Spacer(1, 4))
        risk_heading = (
            "Risk Assessment:"
            if record_dict.get("risk_assessment_status") == "unavailable"
            else "Authenticity vs. Scam Risk:"
        )
        story.append(Paragraph(f"<b>{risk_heading}</b> {esc(record_dict['authenticity_vs_scam_note'])}", body_style))

    story.append(Paragraph("What should you do next?", h2_style))
    story.append(Paragraph(esc(record_dict.get("what_to_do_next") or record_dict.get("recommended_action") or ""), body_style))

    story.append(Paragraph("Understanding the Score", h2_style))
    if record_dict.get("score_represents"):
        story.append(Paragraph(esc(record_dict["score_represents"]), body_style))
        story.append(Spacer(1, 4))
    story.append(Paragraph(esc(record_dict.get("confidence_note") or ""), body_style))

    # Technical Details appendix
    story.append(Spacer(1, 10))
    story.append(Paragraph("Technical Details (Appendix)", h2_style))
    tech_rows = [
        ["Primary Model", esc(record_dict.get("primary_model_id") or "Unavailable")],
        ["Model Version", esc(record_dict.get("primary_model_version") or "N/A")],
        ["SHA-256 Hash", esc(record_dict.get("media_sha256"))],
        ["File Size", f"{record_dict.get('file_size_bytes', 0):,} bytes"],
        ["Processing Time", f"{record_dict.get('processing_time_ms', 0)} ms"],
    ]
    ttbl = Table(tech_rows, colWidths=[4.2 * cm, 12.8 * cm])
    ttbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f2f6f9")),
            ("FONTSIZE", (0, 0), (-1, -1), 8.2),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9dce6")),
            ("PADDING", (0, 0), (-1, -1), 4),
        ])
    )
    story.append(ttbl)

    evidence = record_dict.get("evidence_items") or []
    if evidence:
        story.append(Spacer(1, 6))
        story.append(Paragraph("<b>Recorded Evidence &amp; Limitations</b>", body_style))
        for item in evidence:
            sev = esc(item.get("severity", "info")).upper()
            src = esc(item.get("source_agent", ""))
            msg = esc(item.get("message", ""))
            story.append(Paragraph(f"[{sev}] ({src}): {msg}", body_style))

    tools = record_dict.get("tools_executed") or []
    if tools:
        story.append(Spacer(1, 8))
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
                ("FONTSIZE", (0, 0), (-1, -1), 8.3),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9dce6")),
                ("PADDING", (0, 0), (-1, -1), 4),
            ])
        )
        story.append(tt)

    story.append(Spacer(1, 12))
    story.append(
        Paragraph(
            "Privacy Notice: Raw uploaded media was processed locally on CPU and deleted after analysis. "
            "Only metadata and anonymized assessment results are retained in PostgreSQL.",
            subtitle_style,
        )
    )

    doc.build(story)
    return buffer.getvalue()
