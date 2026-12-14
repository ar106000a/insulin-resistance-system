"""
ReportGenerator (SDD §5, SRS §3.4.3 Report System).
Compiles one assessment (risk, factors, lifestyle impact, recommendations)
into a downloadable PDF the patient can take to a doctor.
"""
import io
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .prediction_engine import DISCLAIMER

RISK_COLOURS = {"Low": colors.HexColor("#15803d"), "Medium": colors.HexColor("#b45309"),
                "High": colors.HexColor("#b91c1c")}
TEAL = colors.HexColor("#0f766e")


def _table(rows, widths, header=True):
    t = Table(rows, colWidths=widths, hAlign="LEFT")
    style = [("FONTSIZE", (0, 0), (-1, -1), 9),
             ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#cbd5e1")),
             ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("TOPPADDING", (0, 0), (-1, -1), 5)]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f1f5f9")),
                  ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]
    t.setStyle(TableStyle(style))
    return t


def build_pdf(patient: dict, record: dict) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title="Insulin Resistance Risk Report")
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Title"], textColor=TEAL, fontSize=18, alignment=0)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], textColor=TEAL, fontSize=12,
                        spaceBefore=10, spaceAfter=4)
    body = ParagraphStyle("body", parent=ss["BodyText"], fontSize=9.5, leading=13)
    small = ParagraphStyle("small", parent=body, fontSize=8, textColor=colors.grey)
    cell = ParagraphStyle("cell", parent=body, fontSize=9, leading=11.5)

    created = datetime.fromisoformat(record["created_at"]).strftime("%d %B %Y, %H:%M UTC")
    risk = record["risk_level"]
    story = [
        Paragraph("Insulin Resistance Risk Report", h1),
        Paragraph(f"Generated {datetime.utcnow().strftime('%d %B %Y')} &middot; "
                  f"Assessment of {created}", small),
        Spacer(1, 6),
        _table([["Patient", patient["name"], "Age / Gender",
                 f"{record['age']} / {patient['gender'].capitalize()}"],
                ["Email", patient["email"], "Report ID", record["id"][:8].upper()]],
               [24 * mm, 66 * mm, 28 * mm, 56 * mm], header=False),
        Paragraph("Result", h2),
        Paragraph(f'<font color="{RISK_COLOURS[risk].hexval()}" size="14"><b>{risk.upper()} RISK'
                  f'</b></font> &nbsp; risk score {record["risk_percent"]}/100', body),
        Spacer(1, 4),
        Paragraph(record["explanation"], body),
        Paragraph("Inputs", h2),
        _table([["Weight", "Height", "BMI", "Fasting glucose", "Family history"],
                [f"{record['weight_kg']:.1f} kg", f"{record['height_cm']:.0f} cm",
                 f"{record['bmi']}", f"{record['glucose']:.0f} mg/dL",
                 "Yes" if record["family_history"] else "No"]],
               [34 * mm] * 5),
        Paragraph("What drove this result", h2),
        _table([["Factor", "Value", "Impact", "Note"]] +
               [[f["factor"], str(f["value"]), f["impact"], Paragraph(f["note"], cell)]
                for f in record["factors"]],
               [30 * mm, 22 * mm, 24 * mm, 98 * mm]),
    ]
    probs = record.get("probabilities") or {}
    if probs:
        story += [Spacer(1, 4), Paragraph(
            "Model class probabilities: " + ", ".join(
                f"{k} {v * 100:.0f}%" for k, v in probs.items()), small)]

    ls = record.get("lifestyle")
    if ls:
        rep = ls["report"]
        story += [Paragraph("Lifestyle impact", h2), Paragraph(rep.get("summary", ""), body),
                  Spacer(1, 4),
                  _table([["Habit", "Value", "Impact", "Note"]] +
                         [[k.capitalize(), str(h["value"]), h["impact"], Paragraph(h["note"], cell)]
                          for k, h in rep.get("habits", {}).items()],
                         [24 * mm, 24 * mm, 22 * mm, 104 * mm]),
                  Spacer(1, 4),
                  Paragraph(f"Lifestyle score {ls['lifestyle_score']}/100 &middot; contribution "
                            f"to risk: {rep.get('contribution', '-')}", small)]

    if record["recommendations"]:
        story += [Paragraph("Personalised recommendations", h2),
                  _table([["#", "Area", "Recommendation"]] +
                         [[str(r["priority"]), r["category"].capitalize(),
                           Paragraph(f"<b>{r['title']}</b><br/>{r['detail']}<br/>"
                                     f"<i>Why: {r['rationale']}</i>", cell)]
                          for r in record["recommendations"]],
                         [8 * mm, 24 * mm, 142 * mm])]

    story += [Spacer(1, 12), Paragraph(DISCLAIMER, small),
              Paragraph(f"Engine: {record['model_version']}"
                        f"{' (rule-based fallback)' if record['used_fallback'] else ''}", small)]
    doc.build(story)
    return buf.getvalue()
