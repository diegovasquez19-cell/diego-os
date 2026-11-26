"""PDF rendering for invoices and quotes (reportlab)."""
from __future__ import annotations

import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from common import money

INK = colors.HexColor("#1a2233")
MUTED = colors.HexColor("#5b6578")
RULE = colors.HexColor("#d5dae3")
BAND = colors.HexColor("#f3f5f9")


def _p(text: str, style) -> Paragraph:
    return Paragraph(escape(text).replace("\n", "<br/>"), style)


def render_commercial_doc(
    *,
    kind: str,  # "INVOICE" or "QUOTE"
    number: str,
    meta_rows: list[tuple[str, str]],
    seller: dict,
    client: dict,
    rows: list[dict],  # description, quantity, unit_price, amount, optional
    totals: list[tuple[str, str, bool]],  # label, value, emphasize
    currency: str,
    notes: str | None,
    footer_block: list[str] | None = None,
) -> bytes:
    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["Normal"], fontSize=9.5, leading=13, textColor=INK)
    small = ParagraphStyle("small", parent=body, fontSize=8.5, textColor=MUTED)
    label = ParagraphStyle("label", parent=small, fontName="Helvetica-Bold", spaceAfter=2)
    title = ParagraphStyle("title", parent=body, fontName="Helvetica-Bold", fontSize=22, leading=26)
    right = ParagraphStyle("right", parent=body, alignment=2)
    right_bold = ParagraphStyle("rb", parent=right, fontName="Helvetica-Bold")

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=LETTER, leftMargin=0.8 * inch, rightMargin=0.8 * inch,
        topMargin=0.7 * inch, bottomMargin=0.7 * inch, title=f"{kind.title()} {number}",
        author=seller.get("name", ""),
    )
    width = doc.width
    story = []

    meta_tbl = Table(
        [[_p(k, small), _p(v, right)] for k, v in meta_rows], colWidths=[1.1 * inch, 1.5 * inch]
    )
    meta_tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                                  ("TOPPADDING", (0, 0), (-1, -1), 1)]))
    head = Table([[_p(kind, title), meta_tbl]], colWidths=[width - 2.6 * inch, 2.6 * inch])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [head, Spacer(1, 0.25 * inch)]

    def party(heading: str, p: dict) -> list:
        out = [_p(heading, label), _p(p.get("name", ""), ParagraphStyle("pn", parent=body, fontName="Helvetica-Bold"))]
        for key in ("address", "email", "phone", "tax_id"):
            if p.get(key):
                out.append(_p(("Tax ID: " if key == "tax_id" else "") + str(p[key]), body))
        return out

    parties = Table([[party("FROM", seller), party("BILL TO" if kind == "INVOICE" else "PREPARED FOR", client)]],
                    colWidths=[width / 2, width / 2])
    parties.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [parties, Spacer(1, 0.3 * inch)]

    data = [[_p("DESCRIPTION", label), _p("QTY", ParagraphStyle("lr", parent=label, alignment=2)),
             _p("UNIT PRICE", ParagraphStyle("lr2", parent=label, alignment=2)),
             _p("AMOUNT", ParagraphStyle("lr3", parent=label, alignment=2))]]
    for r in rows:
        desc = r["description"] + ("  (optional, not in total)" if r.get("optional") else "")
        qty = f"{r['quantity']:g}" + (f" {r['unit']}" if r.get("unit") else "")
        data.append([_p(desc, body), _p(qty, right), _p(money(r["unit_price"], currency), right),
                     _p(money(r["amount"], currency), right)])
    items = Table(data, colWidths=[width - 3.5 * inch, 0.9 * inch, 1.3 * inch, 1.3 * inch], repeatRows=1)
    items.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BAND),
        ("LINEBELOW", (0, 0), (-1, -1), 0.5, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story += [items, Spacer(1, 0.15 * inch)]

    tot = Table([[_p(k, right_bold if em else right), _p(v, right_bold if em else right)] for k, v, em in totals],
                colWidths=[1.8 * inch, 1.3 * inch], hAlign="RIGHT")
    style = [("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    for i, (_, _, em) in enumerate(totals):
        if em:
            style += [("LINEABOVE", (0, i), (-1, i), 1, INK), ("BACKGROUND", (0, i), (-1, i), BAND)]
    tot.setStyle(TableStyle(style))
    story += [tot, Spacer(1, 0.3 * inch)]

    if notes:
        story += [_p("NOTES", label), _p(notes, body), Spacer(1, 0.2 * inch)]
    for line in footer_block or []:
        story.append(_p(line, body))
    doc.build(story)
    return buf.getvalue()
