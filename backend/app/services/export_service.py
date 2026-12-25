"""CSV and PDF data export with mandatory non-diagnostic disclaimer."""
import csv
import io
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.safety import MEDICAL_DISCLAIMER


def build_results_csv(rows: list[dict[str, Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["DISCLAIMER", MEDICAL_DISCLAIMER])
    writer.writerow([])
    writer.writerow([
        "Report Date",
        "Report Type",
        "Test Name",
        "Canonical Name",
        "Value",
        "Unit",
        "Reference Low",
        "Reference High",
        "Reference Text",
        "Range Status (vs printed report range)",
        "Verified",
        "Verified At",
    ])
    for r in rows:
        writer.writerow([
            r.get("report_date", ""),
            r.get("report_type", ""),
            r.get("printed_test_name", ""),
            r.get("canonical_name", ""),
            r.get("value_numeric", r.get("value_text", "")),
            r.get("unit", ""),
            r.get("reference_low", ""),
            r.get("reference_high", ""),
            r.get("reference_text", ""),
            r.get("range_status_label", r.get("range_status", "")),
            "Yes" if r.get("is_verified") else "No",
            r.get("verified_at", ""),
        ])
    return buf.getvalue().encode("utf-8")


def build_results_pdf(user_label: str, rows: list[dict[str, Any]]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        leftMargin=0.5 * inch,
        rightMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.6 * inch,
    )
    styles = getSampleStyleSheet()
    disclaimer_style = ParagraphStyle(
        "Disclaimer",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=colors.HexColor("#78350F"),
        backColor=colors.HexColor("#FEF3C7"),
        borderColor=colors.HexColor("#F59E0B"),
        borderWidth=0.75,
        borderPadding=6,
        spaceAfter=12,
    )
    elements = [
        Paragraph("<b>LABLYTICS</b> — Personal Lab Value Summary Export", styles["Title"]),
        Paragraph(f"Account: {user_label}", styles["Normal"]),
        Spacer(1, 8),
        Paragraph(f"<b>IMPORTANT:</b> {MEDICAL_DISCLAIMER}", disclaimer_style),
    ]

    if not rows:
        elements.append(Paragraph("No confirmed lab results are available to export yet.", styles["Normal"]))
    else:
        data = [["Date", "Type", "Test", "Value", "Unit", "Report Ref. Range", "Status"]]
        for r in rows:
            val_disp = str(r["value_numeric"]) if r.get("value_numeric") is not None else (r.get("value_text") or "MISSING")
            ref_disp = r.get("reference_text") or "Not provided"
            data.append([
                str(r.get("report_date") or "-"),
                str(r.get("report_type") or "-"),
                str(r.get("printed_test_name") or "")[:28],
                val_disp,
                str(r.get("unit") or "-"),
                str(ref_disp)[:20],
                str(r.get("range_status") or "").replace("_", " ").title()[:22],
            ])
        table = Table(data, repeatRows=1, colWidths=[0.85 * inch, 0.55 * inch, 1.85 * inch, 0.65 * inch, 0.7 * inch, 1.25 * inch, 1.55 * inch])
        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ])
        )
        elements.append(table)

    elements.append(Spacer(1, 16))
    elements.append(Paragraph(f"<i>{MEDICAL_DISCLAIMER}</i>", styles["Normal"]))
    doc.build(elements)
    return buf.getvalue()
