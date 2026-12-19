"""PDF report generation (ReportLab)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.core.logging import get_logger

logger = get_logger(__name__)

_ACCENT = (14, 116, 144)  # deep cyan
_INK = (34, 39, 46)
_MUTED = (110, 118, 130)


def generate_pdf(ctx: dict[str, Any], out_path: str | Path) -> str:
    """Render ``ctx`` (see report_templates.build_report_context) to a PDF."""
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            Image as RLImage,
            PageBreak,
            Paragraph,
            SimpleDocTemplate,
            Spacer,
            Table,
            TableStyle,
        )
    except Exception as exc:  # pragma: no cover
        raise RuntimeError(f"reportlab is required to generate PDF reports ({exc})") from exc

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], textColor=colors.Color(*[c / 255 for c in _ACCENT]))
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], textColor=colors.Color(*[c / 255 for c in _INK]))
    body = ParagraphStyle("body", parent=styles["BodyText"], textColor=colors.Color(*[c / 255 for c in _INK]),
                          fontSize=9.5, leading=13)
    small = ParagraphStyle("small", parent=body, fontSize=8, textColor=colors.Color(*[c / 255 for c in _MUTED]))
    mono = ParagraphStyle("mono", parent=body, fontName="Courier", fontSize=8, leading=11)

    doc = SimpleDocTemplate(str(out_path), pagesize=A4,
                            leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title=f"{ctx['brand']} report {ctx.get('analysis_id')}")
    flow: list[Any] = []

    flow.append(Paragraph(ctx["brand"], h1))
    flow.append(Paragraph(ctx["subtitle"], small))
    flow.append(Spacer(1, 6))

    meta_rows = [
        ["Analysis ID", str(ctx.get("analysis_id"))],
        ["Execution ID", str(ctx.get("execution_id"))],
        ["Generated (UTC)", str(ctx.get("generated_at"))],
        ["Task", str(ctx.get("task_type"))],
        ["Status", str(ctx.get("status"))],
        ["Processing time", f"{ctx.get('processing_duration_ms')} ms"],
        ["Confidence", "unavailable" if ctx.get("confidence") is None else str(ctx["confidence"])],
        ["Confidence basis", str(ctx.get("confidence_basis") or "n/a")],
    ]
    table = Table(meta_rows, colWidths=[40 * mm, 130 * mm])
    table.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.Color(*[c / 255 for c in _MUTED])),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("LINEBELOW", (0, 0), (-1, -2), 0.25, colors.Color(0.85, 0.87, 0.9)),
    ]))
    flow.append(table)
    flow.append(Spacer(1, 10))

    flow.append(Paragraph("User query", h2))
    flow.append(Paragraph(str(ctx.get("query") or "(none)"), body))
    flow.append(Spacer(1, 8))

    flow.append(Paragraph("Generated response", h2))
    flow.append(Paragraph(str(ctx.get("answer") or "(no textual answer for this task)"), body))
    flow.append(Spacer(1, 8))

    flow.append(Paragraph("Input imagery", h2))
    if ctx.get("images"):
        img_rows = [["Filename", "Modality", "Size", "Bands", "CRS", "Res.", "Acquired"]]
        for img in ctx["images"]:
            img_rows.append([
                str(img.get("filename")), str(img.get("modality")),
                f"{img.get('width')}x{img.get('height')}", str(img.get("band_count")),
                str(img.get("crs")), str(img.get("resolution")), str(img.get("acquisition_date")),
            ])
        t = Table(img_rows, colWidths=[38 * mm, 20 * mm, 24 * mm, 12 * mm, 26 * mm, 16 * mm, 22 * mm])
        t.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("BACKGROUND", (0, 0), (-1, 0), colors.Color(0.94, 0.96, 0.97)),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.Color(0.85, 0.87, 0.9)),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        flow.append(t)
    else:
        flow.append(Paragraph("No imagery attached.", small))
    flow.append(Spacer(1, 8))

    flow.append(Paragraph("Models used", h2))
    for model in ctx.get("selected_models", []):
        version = ctx.get("model_versions", {}).get(model, "")
        flow.append(Paragraph(f"• {model} {version}".rstrip(), body))
    flow.append(Spacer(1, 8))

    if ctx.get("evidence"):
        flow.append(Paragraph("Detected objects / changes / evidence", h2))
        for ev in ctx["evidence"]:
            flow.append(Paragraph(
                f"<b>{ev.get('kind')} · {ev.get('label')}</b> — {ev.get('detail') or ''}", body))
            if ev.get("artifact_path"):
                p = Path(str(ev["artifact_path"]))
                if p.exists() and p.suffix.lower() in {".png", ".jpg", ".jpeg"}:
                    try:
                        flow.append(RLImage(str(p), width=150 * mm, height=110 * mm, kind="proportional"))
                    except Exception:
                        pass
        flow.append(Spacer(1, 8))

    if ctx.get("trace"):
        flow.append(PageBreak())
        flow.append(Paragraph("Execution trace", h2))
        rows = [["#", "Tool", "Status", "Detail", "ms"]]
        for i, step in enumerate(ctx["trace"].get("steps", []), 1):
            rows.append([str(i), str(step.get("tool")), str(step.get("status")),
                         str(step.get("detail") or ""), str(step.get("duration_ms"))])
        t = Table(rows, colWidths=[8 * mm, 40 * mm, 22 * mm, 70 * mm, 16 * mm])
        t.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("BACKGROUND", (0, 0), (-1, 0), colors.Color(0.94, 0.96, 0.97)),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.Color(0.85, 0.87, 0.9)),
        ]))
        flow.append(t)
        flow.append(Spacer(1, 8))

    if ctx.get("warnings"):
        flow.append(Paragraph("Technical warnings", h2))
        for w in ctx["warnings"]:
            flow.append(Paragraph(f"• {w}", body))
        flow.append(Spacer(1, 8))

    flow.append(Paragraph("Model limitations", h2))
    for lim in ctx.get("model_limitations", []):
        flow.append(Paragraph(f"• {lim}", body))
    flow.append(Spacer(1, 6))
    flow.append(Paragraph(ctx.get("disclaimer", ""), small))

    doc.build(flow)
    logger.info("pdf_report_generated", path=str(out_path))
    return str(out_path)


def generate_json(ctx: dict[str, Any], out_path: str | Path) -> str:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(ctx, indent=2, default=str), encoding="utf-8")
    return str(out_path)
