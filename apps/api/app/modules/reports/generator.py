from __future__ import annotations

import io
from datetime import datetime
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

ACCENT_TEAL = colors.HexColor("#0F766E")
TEXT_PRIMARY = colors.HexColor("#14211F")
TEXT_SECONDARY = colors.HexColor("#64748B")
SURFACE_SOFT = colors.HexColor("#F7F9FC")
BORDER_COLOR = colors.HexColor("#E2E8F0")
WARNING_BG = colors.HexColor("#FEF3C7")
WARNING_TEXT = colors.HexColor("#92400E")


def _format_label(raw: str | None) -> str:
    if not raw:
        return "Unavailable"
    return raw.replace("_", " ").title()


def generate_screening_pdf(
    *,
    screening_id: str,
    created_at: datetime,
    outcome: str | None,
    predicted_class: str | None,
    calibrated_confidence: float | None,
    predictions: list[dict[str, Any]],
    quality_status: str | None,
    quality_details: dict[str, Any] | None,
    model_architecture: str,
    model_version: str,
    inference_duration_ms: int | None,
    original_image_bytes: bytes | None,
    overlay_image_bytes: bytes | None,
    user_display_name: str | None = None,
    body_site: str | None = None,
    knowledge_result: dict[str, Any] | None = None,
    guidance_result: dict[str, Any] | None = None,
    agent_summary: dict[str, Any] | None = None,
) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=f"NailScan-AI Screening Report {screening_id}",
        author="NailScan-AI Research Platform",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "NS_Title", parent=styles["Heading1"], fontSize=18, textColor=TEXT_PRIMARY, spaceAfter=2
    )
    subtitle_style = ParagraphStyle(
        "NS_Subtitle", parent=styles["Normal"], fontSize=10, textColor=ACCENT_TEAL, spaceAfter=10
    )
    h2_style = ParagraphStyle(
        "NS_H2", parent=styles["Heading2"], fontSize=12, textColor=TEXT_PRIMARY, spaceBefore=10, spaceAfter=4
    )
    body_style = ParagraphStyle(
        "NS_Body", parent=styles["Normal"], fontSize=9.5, leading=13, textColor=TEXT_PRIMARY
    )
    muted_style = ParagraphStyle(
        "NS_Muted", parent=styles["Normal"], fontSize=8.5, leading=11.5, textColor=TEXT_SECONDARY
    )
    disclaimer_style = ParagraphStyle(
        "NS_Disclaimer", parent=styles["Normal"], fontSize=8.5, leading=12, textColor=WARNING_TEXT
    )

    story: list[Any] = []

    # Header
    story.append(Paragraph("NailScan-AI", title_style))
    story.append(Paragraph("AI-Assisted Nail Screening Report", subtitle_style))
    story.append(Spacer(1, 4))

    # Screening Metadata Table
    meta_rows = [
        ["Screening ID", screening_id, "Timestamp (UTC)", created_at.strftime("%Y-%m-%d %H:%M:%S UTC")],
        [
            "Screening Outcome",
            (outcome or "PENDING").replace("_", " "),
            "Model Version",
            f"{model_version} ({model_architecture})",
        ],
        [
            "Predicted Category",
            _format_label(predicted_class),
            "Calibrated Confidence",
            f"{calibrated_confidence * 100:.1f}%" if calibrated_confidence is not None else "Unavailable",
        ],
        [
            "Image Quality",
            quality_status or "Unavailable",
            "Inference Time",
            f"{inference_duration_ms} ms" if inference_duration_ms is not None else "Unavailable",
        ],
    ]
    if user_display_name or body_site:
        meta_rows.append(
            [
                "Participant",
                user_display_name or "Guest / Unspecified",
                "Site / Note",
                body_site or "Not specified",
            ]
        )

    meta_table = Table(meta_rows, colWidths=[34 * mm, 53 * mm, 36 * mm, 51 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), SURFACE_SOFT),
                ("BACKGROUND", (2, 0), (2, -1), SURFACE_SOFT),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TEXTCOLOR", (0, 0), (-1, -1), TEXT_PRIMARY),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 10))

    # Visual Evidence (Original + Grad-CAM Overlay side-by-side)
    story.append(Paragraph("Visual Evidence & Explainability", h2_style))
    img_cells: list[Any] = []
    img_captions: list[Any] = []

    if original_image_bytes:
        orig_img = RLImage(io.BytesIO(original_image_bytes), width=76 * mm, height=58 * mm, kind="proportional")
        img_cells.append(orig_img)
        img_captions.append(Paragraph("Original Submitted Photograph (EXIF Stripped)", muted_style))
    if overlay_image_bytes:
        cam_img = RLImage(io.BytesIO(overlay_image_bytes), width=76 * mm, height=58 * mm, kind="proportional")
        img_cells.append(cam_img)
        img_captions.append(
            Paragraph("Grad-CAM Overlay (Qualitative attention map; not lesion localization proof)", muted_style)
        )

    if img_cells:
        if len(img_cells) == 1:
            img_cells.append(Paragraph("Grad-CAM explanation unavailable for this screening.", muted_style))
            img_captions.append(Paragraph("", muted_style))
        vis_table = Table([img_cells, img_captions], colWidths=[87 * mm, 87 * mm])
        vis_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("BOX", (0, 0), (0, -1), 0.5, BORDER_COLOR),
                    ("BOX", (1, 0), (1, -1), 0.5, BORDER_COLOR),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(vis_table)
        story.append(Spacer(1, 8))

    # Calibrated Probability Distribution
    story.append(Paragraph("Calibrated Class Probabilities (Temperature Scaled)", h2_style))
    pred_rows = [["Rank", "Category", "Calibrated Probability"]]
    for p in predictions:
        pred_rows.append(
            [
                f"#{p['ranking']}",
                _format_label(p["class_label"]),
                f"{p['probability'] * 100:.2f}%",
            ]
        )
    pred_table = Table(pred_rows, colWidths=[18 * mm, 110 * mm, 46 * mm])
    pred_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), ACCENT_TEAL),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("ALIGN", (2, 1), (2, -1), "RIGHT"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(pred_table)
    story.append(Spacer(1, 8))

    # Quality Assessment Summary
    if quality_details and quality_details.get("checks"):
        story.append(Paragraph("Image Quality Assessment Summary", h2_style))
        q_rows = [["Check", "Status", "Measured", "Threshold"]]
        for chk in quality_details["checks"]:
            q_rows.append(
                [
                    chk["name"].replace("_", " ").title(),
                    chk["status"],
                    str(chk["measured"]),
                    str(chk["threshold"]),
                ]
            )
        q_table = Table(q_rows, colWidths=[45 * mm, 26 * mm, 45 * mm, 58 * mm])
        q_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), SURFACE_SOFT),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(q_table)
        story.append(Spacer(1, 6))

    # Screening Guidance (A05)
    if guidance_result and guidance_result.get("consultation_recommendation"):
        story.append(Paragraph("Professional Consultation Guidance (Screening Agent)", h2_style))
        attn = (guidance_result.get("attention_category") or "GENERAL_PROFESSIONAL_REVIEW").replace("_", " ")
        story.append(Paragraph(f"<b>Attention Category:</b> {attn}", body_style))
        story.append(Paragraph(str(guidance_result["consultation_recommendation"]), body_style))
        if guidance_result.get("safety_warnings"):
            for w in guidance_result["safety_warnings"]:
                story.append(Paragraph(f"• Safety Notice: {w}", muted_style))
        story.append(Spacer(1, 6))

    # Retrieved Educational Knowledge & Citations (A04)
    if knowledge_result and knowledge_result.get("knowledge_status") == "AVAILABLE":
        story.append(Paragraph("Educational Condition Reference (Knowledge Agent)", h2_style))
        if knowledge_result.get("educational_summary"):
            story.append(Paragraph(str(knowledge_result["educational_summary"]), body_style))
        citations = knowledge_result.get("citations") or []
        if citations:
            story.append(Spacer(1, 4))
            story.append(Paragraph("<b>Verified References:</b>", body_style))
            for cit in citations:
                story.append(
                    Paragraph(
                        f"• {cit.get('organization', '')}: {cit.get('title', '')} ({cit.get('source_url', '')})",
                        muted_style,
                    )
                )
        story.append(Spacer(1, 6))

    # Multi-Agent Execution Summary (A07)
    if agent_summary:
        story.append(Paragraph("Multi-Agent Execution Summary", h2_style))
        ag_rows = [["Agent", "Status", "Duration (ms)"]]
        for aid in sorted(agent_summary.keys()):
            rec = agent_summary[aid]
            ag_rows.append(
                [
                    f"{aid} — {rec.get('agent_name', aid)}",
                    str(rec.get("status", "—")),
                    str(rec.get("duration_ms", "—")),
                ]
            )
        ag_table = Table(ag_rows, colWidths=[90 * mm, 44 * mm, 40 * mm])
        ag_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), SURFACE_SOFT),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        story.append(ag_table)
        story.append(Spacer(1, 6))

    # Next-Step Guidance & Limitations
    story.append(Paragraph("Next-Step Guidance & Known Limitations", h2_style))
    story.append(
        Paragraph(
            "• A high-confidence output does not confirm a medical condition, and a Healthy Nail output does not "
            "rule out dermatological or systemic disease.<br/>"
            "• The model only recognizes 6 trained categories and cannot reliably detect out-of-distribution images "
            "or conditions outside its training set.<br/>"
            "• If you observe persistent nail discoloration, dark longitudinal bands, structural deformity, pain, or "
            "bleeding, please consult a qualified dermatologist or healthcare provider promptly.",
            body_style,
        )
    )

    doc.build(story)
    return buf.getvalue()
