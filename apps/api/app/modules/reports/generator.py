from __future__ import annotations

import io
from datetime import datetime
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

REPORT_VERSION = "2.1"

ACCENT_TEAL = colors.HexColor("#0F766E")
ACCENT_SOFT = colors.HexColor("#E6F5F2")
TEXT_PRIMARY = colors.HexColor("#14211F")
TEXT_SECONDARY = colors.HexColor("#64748B")
SURFACE_SOFT = colors.HexColor("#F7F9FC")
ROW_ALT = colors.HexColor("#FAFCFF")
BORDER_COLOR = colors.HexColor("#E2E8F0")
WARNING_BG = colors.HexColor("#FEF3C7")
WARNING_TEXT = colors.HexColor("#92400E")


def _format_label(raw: str | None) -> str:
    if not raw:
        return "Unavailable"
    return raw.replace("_", " ").title()


def _safe(text: Any) -> str:
    return escape(str(text)) if text is not None else "—"


def _draw_page_chrome(canvas, doc) -> None:
    """Clean top accent bar and footer with page number on every page."""
    canvas.saveState()
    w, h = A4
    # Top 3mm teal bar
    canvas.setFillColor(ACCENT_TEAL)
    canvas.rect(0, h - 3 * mm, w, 3 * mm, fill=1, stroke=0)

    # Bottom footer rule & text
    canvas.setStrokeColor(BORDER_COLOR)
    canvas.setLineWidth(0.5)
    canvas.line(18 * mm, 13 * mm, w - 18 * mm, 13 * mm)

    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(TEXT_SECONDARY)
    canvas.drawString(18 * mm, 9 * mm, "NailScan-AI — Explainable Intelligent Nail Screening Report")
    canvas.drawRightString(w - 18 * mm, 9 * mm, f"Page {doc.page}")
    canvas.restoreState()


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
    content_width = 174 * mm  # A4 (210mm) - 18mm left - 18mm right

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=18 * mm,
        title=f"NailScan-AI Screening Report {screening_id}",
        author="NailScan-AI",
    )

    styles = getSampleStyleSheet()
    brand_title = ParagraphStyle(
        "NS_Brand",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=23,
        textColor=TEXT_PRIMARY,
        spaceAfter=1,
    )
    brand_sub = ParagraphStyle(
        "NS_Sub",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9.5,
        leading=12,
        textColor=ACCENT_TEAL,
    )
    meta_right = ParagraphStyle(
        "NS_MetaRight",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=TEXT_SECONDARY,
        alignment=TA_RIGHT,
        wordWrap="CJK",
    )
    h2_style = ParagraphStyle(
        "NS_H2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=14,
        textColor=TEXT_PRIMARY,
        spaceBefore=12,
        spaceAfter=5,
        keepWithNext=True,
    )
    body_style = ParagraphStyle(
        "NS_Body",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=TEXT_PRIMARY,
    )
    muted_style = ParagraphStyle(
        "NS_Muted",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=TEXT_SECONDARY,
    )
    caption_style = ParagraphStyle(
        "NS_Caption",
        parent=muted_style,
        alignment=TA_CENTER,
    )
    cell_label = ParagraphStyle(
        "NS_CellLabel",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10.5,
        textColor=TEXT_SECONDARY,
    )
    cell_val = ParagraphStyle(
        "NS_CellVal",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        textColor=TEXT_PRIMARY,
        wordWrap="CJK",
    )
    cell_val_bold = ParagraphStyle(
        "NS_CellValBold",
        parent=cell_val,
        fontName="Helvetica-Bold",
    )
    cell_val_right = ParagraphStyle(
        "NS_CellValRight",
        parent=cell_val,
        alignment=TA_RIGHT,
    )
    th_white = ParagraphStyle(
        "NS_ThWhite",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=colors.white,
    )
    th_white_right = ParagraphStyle("NS_ThWhiteRight", parent=th_white, alignment=TA_RIGHT)
    th_dark = ParagraphStyle(
        "NS_ThDark",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10.5,
        textColor=TEXT_PRIMARY,
    )
    kpi_label = ParagraphStyle(
        "NS_KpiLabel",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.2,
        leading=9.5,
        textColor=TEXT_SECONDARY,
    )
    kpi_value = ParagraphStyle(
        "NS_KpiValue",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=14,
        textColor=TEXT_PRIMARY,
    )
    kpi_accent = ParagraphStyle(
        "NS_KpiAccent",
        parent=kpi_value,
        textColor=ACCENT_TEAL,
    )

    story: list[Any] = []

    # 1. Clean Two-Column Brand Header
    header_tbl = Table(
        [
            [
                [
                    Paragraph("NailScan-AI", brand_title),
                    Paragraph("AI-Assisted Nail Screening Report", brand_sub),
                ],
                Paragraph(
                    f"<b>Report ID:</b> {_safe(screening_id)}<br/>"
                    f"<b>Generated:</b> {created_at.strftime('%Y-%m-%d %H:%M UTC')}",
                    meta_right,
                ),
            ]
        ],
        colWidths=[96 * mm, 78 * mm],
    )
    header_tbl.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(header_tbl)
    story.append(HRFlowable(width="100%", thickness=1.2, color=ACCENT_TEAL, spaceAfter=8))

    # 2. Executive KPI Summary Strip (4 clean cards)
    conf_str = f"{calibrated_confidence * 100:.1f}%" if calibrated_confidence is not None else "Unavailable"
    kpi_tbl = Table(
        [
            [
                [Paragraph("PREDICTED CATEGORY", kpi_label), Spacer(1, 2), Paragraph(_safe(_format_label(predicted_class)), kpi_value)],
                [Paragraph("CALIBRATED CONFIDENCE", kpi_label), Spacer(1, 2), Paragraph(conf_str, kpi_accent)],
                [Paragraph("SCREENING OUTCOME", kpi_label), Spacer(1, 2), Paragraph(_safe((outcome or "PENDING").replace("_", " ").title()), kpi_value)],
                [Paragraph("IMAGE QUALITY", kpi_label), Spacer(1, 2), Paragraph(_safe((quality_status or "N/A").title()), kpi_value)],
            ]
        ],
        colWidths=[54 * mm, 40 * mm, 48 * mm, 32 * mm],
    )
    kpi_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SURFACE_SOFT),
                ("BOX", (0, 0), (-1, -1), 0.6, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(kpi_tbl)
    story.append(Spacer(1, 8))

    # 3. Wrapped Technical Metadata Table (zero text overflow!)
    meta_rows = [
        [
            Paragraph("Screening ID", cell_label),
            Paragraph(_safe(screening_id), cell_val),
            Paragraph("Model Version", cell_label),
            Paragraph(_safe(f"{model_version} ({model_architecture})"), cell_val),
        ],
        [
            Paragraph("Timestamp (UTC)", cell_label),
            Paragraph(created_at.strftime("%Y-%m-%d %H:%M:%S UTC"), cell_val),
            Paragraph("Inference Time", cell_label),
            Paragraph(f"{inference_duration_ms} ms" if inference_duration_ms is not None else "Unavailable", cell_val),
        ],
    ]
    if user_display_name or body_site:
        meta_rows.append(
            [
                Paragraph("Participant", cell_label),
                Paragraph(_safe(user_display_name or "Guest / Unspecified"), cell_val),
                Paragraph("Nail Site", cell_label),
                Paragraph(_safe(body_site or "Not specified"), cell_val),
            ]
        )

    meta_table = Table(meta_rows, colWidths=[30 * mm, 57 * mm, 30 * mm, 57 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), SURFACE_SOFT),
                ("BACKGROUND", (2, 0), (2, -1), SURFACE_SOFT),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 6))

    # 4. Visual Evidence & Explainability (Side-by-Side)
    img_cells: list[Any] = []
    img_captions: list[Any] = []
    if original_image_bytes:
        img_cells.append(RLImage(io.BytesIO(original_image_bytes), width=76 * mm, height=56 * mm, kind="proportional"))
        img_captions.append(Paragraph("Original Submitted Photograph (EXIF Stripped)", caption_style))
    if overlay_image_bytes:
        img_cells.append(RLImage(io.BytesIO(overlay_image_bytes), width=76 * mm, height=56 * mm, kind="proportional"))
        img_captions.append(Paragraph("Grad-CAM Visual Attention Overlay", caption_style))

    if img_cells:
        if len(img_cells) == 1:
            img_cells.append(Paragraph("Grad-CAM explanation unavailable for this screening.", caption_style))
            img_captions.append(Paragraph("", caption_style))
        vis_table = Table([img_cells, img_captions], colWidths=[85 * mm, 85 * mm], spaceBefore=2)
        vis_table.setStyle(
            TableStyle(
                [
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("BACKGROUND", (0, 0), (-1, -1), SURFACE_SOFT),
                    ("BOX", (0, 0), (0, -1), 0.6, BORDER_COLOR),
                    ("BOX", (1, 0), (1, -1), 0.6, BORDER_COLOR),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, 0), 8),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
                    ("TOPPADDING", (0, 1), (-1, 1), 2),
                    ("BOTTOMPADDING", (0, 1), (-1, 1), 7),
                ]
            )
        )
        story.append(KeepTogether([Paragraph("Visual Evidence & Explainability", h2_style), vis_table]))
        story.append(Spacer(1, 6))

    # 5. Calibrated Probability Distribution
    if predictions:
        pred_rows = [
            [
                Paragraph("Rank", th_white),
                Paragraph("Condition Category", th_white),
                Paragraph("Calibrated Probability", th_white_right),
            ]
        ]
        for p in predictions:
            is_top = p.get("ranking") == 1
            st_lbl = cell_val_bold if is_top else cell_val
            st_prob = ParagraphStyle("p_top", parent=cell_val_right, fontName="Helvetica-Bold" if is_top else "Helvetica")
            pred_rows.append(
                [
                    Paragraph(f"#{p['ranking']}", st_lbl),
                    Paragraph(_safe(_format_label(p["class_label"])), st_lbl),
                    Paragraph(f"{p['probability'] * 100:.2f}%", st_prob),
                ]
            )
        pred_table = Table(pred_rows, colWidths=[20 * mm, 108 * mm, 46 * mm])
        pred_style = [
            ("BACKGROUND", (0, 0), (-1, 0), ACCENT_TEAL),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("BACKGROUND", (0, 1), (-1, 1), ACCENT_SOFT),
        ]
        for r_idx in range(2, len(pred_rows)):
            if r_idx % 2 == 1:
                pred_style.append(("BACKGROUND", (0, r_idx), (-1, r_idx), ROW_ALT))
        pred_table.setStyle(TableStyle(pred_style))
        story.append(
            KeepTogether([Paragraph("Calibrated Class Probabilities (Temperature Scaled)", h2_style), pred_table])
        )
        story.append(Spacer(1, 6))

    # 6. Professional Consultation Guidance (A05)
    if guidance_result and guidance_result.get("consultation_recommendation"):
        attn = (guidance_result.get("attention_category") or "GENERAL_PROFESSIONAL_REVIEW").replace("_", " ").title()
        g_parts: list[Any] = [
            Paragraph(f"<b>Attention Category:</b> {_safe(attn)}", body_style),
            Spacer(1, 3),
            Paragraph(_safe(guidance_result["consultation_recommendation"]), body_style),
        ]
        for w in guidance_result.get("safety_warnings") or []:
            g_parts.append(Spacer(1, 2))
            g_parts.append(Paragraph(f"• {_safe(w)}", muted_style))
        g_box = Table([[g_parts]], colWidths=[content_width])
        g_box.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), SURFACE_SOFT),
                    ("BOX", (0, 0), (-1, -1), 0.6, BORDER_COLOR),
                    ("LINEBEFORE", (0, 0), (0, -1), 3, ACCENT_TEAL),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 7),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ]
            )
        )
        story.append(KeepTogether([Paragraph("Consultation Guidance", h2_style), g_box]))
        story.append(Spacer(1, 6))

    # 7. Educational Condition Reference & Citations (A04)
    if knowledge_result and knowledge_result.get("knowledge_status") == "AVAILABLE":
        k_items: list[Any] = [Paragraph("Condition Reference & Verified Citations", h2_style)]
        if knowledge_result.get("educational_summary"):
            k_items.append(Paragraph(_safe(knowledge_result["educational_summary"]), body_style))
            k_items.append(Spacer(1, 4))
        citations = knowledge_result.get("citations") or []
        if citations:
            k_items.append(Paragraph("<b>Verified Medical Sources:</b>", cell_val_bold))
            for cit in citations:
                k_items.append(
                    Paragraph(
                        f"• <b>{_safe(cit.get('organization', ''))}</b> — {_safe(cit.get('title', ''))} "
                        f"({_safe(cit.get('source_url', ''))})",
                        muted_style,
                    )
                )
        story.append(KeepTogether(k_items))
        story.append(Spacer(1, 6))

    # 8. Image Quality Assessment Table (A01)
    if quality_details and quality_details.get("checks"):
        q_rows = [
            [
                Paragraph("Check", th_dark),
                Paragraph("Status", th_dark),
                Paragraph("Measured", th_dark),
                Paragraph("Threshold", th_dark),
            ]
        ]
        for chk in quality_details["checks"]:
            q_rows.append(
                [
                    Paragraph(_safe(_format_label(chk.get("name"))), cell_val),
                    Paragraph(_safe(chk.get("status")), cell_val_bold),
                    Paragraph(_safe(chk.get("measured")), cell_val),
                    Paragraph(_safe(chk.get("threshold")), cell_val),
                ]
            )
        q_table = Table(q_rows, colWidths=[48 * mm, 26 * mm, 44 * mm, 56 * mm])
        q_style = [
            ("BACKGROUND", (0, 0), (-1, 0), SURFACE_SOFT),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]
        for r_idx in range(1, len(q_rows)):
            if r_idx % 2 == 0:
                q_style.append(("BACKGROUND", (0, r_idx), (-1, r_idx), ROW_ALT))
        q_table.setStyle(TableStyle(q_style))
        story.append(KeepTogether([Paragraph("Image Quality Assessment", h2_style), q_table]))
        story.append(Spacer(1, 6))

    # 9. Multi-Agent Execution Summary (A07)
    if agent_summary:
        ag_rows = [
            [
                Paragraph("Agent", th_dark),
                Paragraph("Status", th_dark),
                Paragraph("Duration", ParagraphStyle("th_r", parent=th_dark, alignment=TA_RIGHT)),
            ]
        ]
        for aid in sorted(agent_summary.keys()):
            rec = agent_summary[aid]
            dur = rec.get("duration_ms")
            ag_rows.append(
                [
                    Paragraph(_safe(f"{aid} — {rec.get('agent_name', aid)}"), cell_val),
                    Paragraph(_safe(rec.get("status", "—")), cell_val_bold),
                    Paragraph(f"{dur} ms" if dur is not None else "—", cell_val_right),
                ]
            )
        ag_table = Table(ag_rows, colWidths=[96 * mm, 42 * mm, 36 * mm])
        ag_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), SURFACE_SOFT),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(KeepTogether([Paragraph("Multi-Agent Execution Summary", h2_style), ag_table]))

    doc.build(story, onFirstPage=_draw_page_chrome, onLaterPages=_draw_page_chrome)
    return buf.getvalue()
