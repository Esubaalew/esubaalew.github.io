#!/usr/bin/env python3
"""Generate printable Fidel cheat-sheet PDF for /fidel/."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
FIDEL_PATH = ROOT / "src" / "data" / "fidel.json"
FONT_PATH = ROOT / "docs" / "assets" / "AddisAbebaUnicode.ttf"
OUT_DIR = ROOT / "dist" / "fidel"


def main() -> int:
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.units import mm
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    except ImportError:
        print("Install reportlab: pip install reportlab", file=sys.stderr)
        return 1

    if not FIDEL_PATH.exists():
        print(f"Missing {FIDEL_PATH}", file=sys.stderr)
        return 1

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "fidel-cheat-sheet.pdf"

    data = json.loads(FIDEL_PATH.read_text(encoding="utf-8"))
    font_name = "AddisAbeba"
    if FONT_PATH.exists():
        pdfmetrics.registerFont(TTFont(font_name, str(FONT_PATH)))

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("Title", parent=styles["Heading1"], fontName=font_name, fontSize=18)
    body_style = ParagraphStyle("Body", parent=styles["Normal"], fontName=font_name, fontSize=9)

    doc = SimpleDocTemplate(str(out_path), pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm)
    story = []

    meta = data.get("meta", {})
    story.append(Paragraph(meta.get("title", "ፊደል") + " — Amharic Alphabet Cheat Sheet", title_style))
    story.append(Paragraph(meta.get("subtitle", ""), body_style))
    story.append(Spacer(1, 6 * mm))

    key_rows = [["Order", "Vowel", "Sound", "Example"]]
    for item in data.get("pronunciation_key", []):
        key_rows.append([
            str(item.get("order", "")),
            item.get("label", ""),
            item.get("sound", ""),
            item.get("example", ""),
        ])
    key_table = Table(key_rows, colWidths=[18 * mm, 18 * mm, 22 * mm, 45 * mm])
    key_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font_name),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
    ]))
    story.append(key_table)
    story.append(Spacer(1, 6 * mm))

    chart_header = ["Base"] + [item.get("column", "") for item in data.get("pronunciation_key", [])]
    chart_rows = [chart_header]
    for family in data.get("families", []):
        row = [family.get("base_label", "")]
        for letter in family.get("letters", []):
            row.append(f"{letter.get('char', '')} ({letter.get('roman', '')})")
        chart_rows.append(row)

    col_w = 32 * mm
    chart_table = Table(chart_rows, colWidths=[28 * mm] + [col_w] * 7, repeatRows=1)
    chart_table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), font_name),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(chart_table)
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph(
        "* Ejective letters (Q, T', Ch', P', Ts') use a sharp glottal pop.",
        body_style,
    ))

    num_text = "  ".join(f"{n['value']}={n['char']}" for n in data.get("numerals", []))
    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("Numerals: " + num_text, body_style))

    punct = data.get("punctuation", [])
    if punct:
        p_rows = [["Mark", "Name", "Usage"]]
        for p in punct:
            p_rows.append([p.get("char", ""), p.get("english", ""), p.get("usage", "")])
        p_table = Table(p_rows, colWidths=[15 * mm, 30 * mm, 120 * mm])
        p_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), font_name),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ]))
        story.append(Spacer(1, 4 * mm))
        story.append(p_table)

    doc.build(story)
    print(f"Generated {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
