#!/usr/bin/env python3
"""Synthetic Lab Report Generator for LABLYTICS testing and demos.

Generates clearly watermarked ("SYNTHETIC - NOT A REAL REPORT") PDF and image
fixtures covering:
  - CBC (Complete Blood Count)
  - KFT (Kidney Function Test)
  - LFT (Liver Function Test)
  - Lipid Profile
  - Unrecognized / custom report (fallback path)
  - Password-protected PDF (for PASSWORD_REQUIRED detection tests)
  - Image variants: clean, blurred, rotated, and noisy PNG/JPG

All names, IDs, and values are 100% fake/synthetic. Output goes to
tests/fixtures/synthetic/.
"""
from __future__ import annotations

import io
from pathlib import Path
import random

import cv2
import fitz  # PyMuPDF
import numpy as np
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "tests" / "fixtures" / "synthetic"

SYNTHETIC_REPORTS = {
    "cbc_sample": {
        "title": "COMPLETE BLOOD COUNT (CBC)",
        "lab": "SYNTHETIC Demo Pathology Laboratory",
        "date": "2026-11-15",
        "patient": "SYNTHETIC TEST PERSON A",
        "id": "SYN-CBC-0001",
        "age": "32 yrs",
        "sex": "Male",
        "rows": [
            ["Test Name", "Result", "Unit", "Reference Range", "Method"],
            ["Hemoglobin (Hb)", "13.8", "g/dL", "13.0 - 17.0", "Cyanmethemoglobin"],
            ["RBC Count", "4.82", "10^6/uL", "4.5 - 5.9", "Impedance"],
            ["WBC Count (TLC)", "6.4", "10^3/uL", "4.0 - 11.0", "Flow cytometry"],
            ["Hematocrit (PCV)", "41.5", "%", "40.0 - 50.0", "Calculated"],
            ["MCV", "86.1", "fL", "80.0 - 100.0", "Calculated"],
            ["Platelet Count", "245", "10^3/uL", "150 - 410", "Impedance"],
        ],
    },
    "kft_sample": {
        "title": "KIDNEY FUNCTION TEST (KFT)",
        "lab": "SYNTHETIC Renal Demo Labs",
        "date": "2026-11-20",
        "patient": "SYNTHETIC TEST PERSON B",
        "id": "SYN-KFT-0002",
        "age": "45 yrs",
        "sex": "Female",
        "rows": [
            ["Test Name", "Result", "Unit", "Reference Range", "Method"],
            ["Serum Creatinine", "0.88", "mg/dL", "0.6 - 1.2", "Jaffe kinetic"],
            ["Blood Urea", "28.0", "mg/dL", "15.0 - 45.0", "Urease"],
            ["BUN", "13.1", "mg/dL", "7.0 - 20.0", "Calculated"],
            ["Uric Acid", "4.9", "mg/dL", "2.6 - 6.0", "Uricase"],
            ["Sodium (Na+)", "140", "mmol/L", "136 - 145", "ISE"],
            ["Potassium (K+)", "4.2", "mmol/L", "3.5 - 5.1", "ISE"],
        ],
    },
    "lft_sample": {
        "title": "LIVER FUNCTION TEST (LFT)",
        "lab": "SYNTHETIC Hepatic Demo Labs",
        "date": "2026-11-25",
        "patient": "SYNTHETIC TEST PERSON C",
        "id": "SYN-LFT-0003",
        "age": "38 yrs",
        "sex": "Male",
        "rows": [
            ["Test Name", "Result", "Unit", "Reference Range", "Method"],
            ["Total Bilirubin", "0.8", "mg/dL", "0.2 - 1.2", "Diazo"],
            ["Direct Bilirubin", "0.2", "mg/dL", "0.0 - 0.3", "Diazo"],
            ["SGPT (ALT)", "29", "U/L", "7 - 56", "IFCC"],
            ["SGOT (AST)", "24", "U/L", "10 - 40", "IFCC"],
            ["Alkaline Phosphatase", "78", "U/L", "44 - 147", "PNPP"],
            ["Total Protein", "7.1", "g/dL", "6.0 - 8.3", "Biuret"],
            ["Albumin", "4.4", "g/dL", "3.5 - 5.0", "BCG"],
        ],
    },
    "lipid_sample": {
        "title": "LIPID PROFILE",
        "lab": "SYNTHETIC Wellness Demo Laboratories",
        "date": "2026-12-01",
        "patient": "SYNTHETIC TEST PERSON D",
        "id": "SYN-LIP-0004",
        "age": "50 yrs",
        "sex": "Female",
        "rows": [
            ["Test Name", "Result", "Unit", "Reference Range", "Method"],
            ["Total Cholesterol", "192", "mg/dL", "< 200", "CHOD-PAP"],
            ["Triglycerides", "134", "mg/dL", "< 150", "GPO-PAP"],
            ["HDL Cholesterol", "52", "mg/dL", "> 40", "Direct"],
            ["LDL Cholesterol", "113", "mg/dL", "< 100", "Calculated"],
            ["VLDL Cholesterol", "27", "mg/dL", "", "Calculated"],  # missing printed range intentionally
        ],
    },
    "unrecognized_sample": {
        "title": "CUSTOM ENVIRONMENTAL PANEL",
        "lab": "SYNTHETIC Specialty Demo Lab",
        "date": "2026-12-05",
        "patient": "SYNTHETIC TEST PERSON E",
        "id": "SYN-UNK-0005",
        "age": "29 yrs",
        "sex": "Other",
        "rows": [
            ["Test Name", "Result", "Unit", "Reference Range", "Method"],
            ["Demo Marker Alpha", "4.2", "units", "1.0 - 5.0", "Assay-X"],
            ["Demo Marker Beta", "11.5", "units", "8.0 - 15.0", "Assay-Y"],
        ],
    },
}


def _draw_watermark(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica-Bold", 34)
    canvas.setFillColor(colors.Color(0.85, 0.2, 0.2, alpha=0.16))
    canvas.translate(300, 400)
    canvas.rotate(38)
    canvas.drawCentredString(0, 0, "SYNTHETIC - NOT A REAL REPORT")
    canvas.restoreState()


def build_pdf_bytes(spec: dict) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, topMargin=0.6 * inch, bottomMargin=0.6 * inch)
    styles = getSampleStyleSheet()
    story = [
        Paragraph(f"<b>{spec['lab']}</b>", styles["Heading2"]),
        Paragraph(f"<b>{spec['title']}</b>", styles["Title"]),
        Paragraph(
            f"Patient: {spec['patient']} | ID: {spec['id']} | "
            f"Age: {spec['age']} | Sex: {spec['sex']} | Date: {spec['date']}",
            styles["Normal"],
        ),
        Paragraph(
            "<font color='red'><b>SYNTHETIC - NOT A REAL REPORT (TEST FIXTURE ONLY)</b></font>",
            styles["Normal"],
        ),
        Spacer(1, 14),
    ]
    tbl = Table(spec["rows"], colWidths=[2.1 * inch, 0.9 * inch, 0.9 * inch, 1.5 * inch, 1.5 * inch])
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#94A3B8")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("PADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(tbl)
    story.append(Spacer(1, 18))
    story.append(
        Paragraph(
            "Note: Reference ranges printed here are synthetic demonstration fixtures only.",
            styles["Italic"],
        )
    )
    doc.build(story, onFirstPage=_draw_watermark, onLaterPages=_draw_watermark)
    return buf.getvalue()


def generate_all(output_dir: Path = OUT_DIR) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    random.seed(42)
    np.random.seed(42)

    for key, spec in SYNTHETIC_REPORTS.items():
        pdf_bytes = build_pdf_bytes(spec)
        pdf_path = output_dir / f"{key}.pdf"
        pdf_path.write_bytes(pdf_bytes)
        created.append(pdf_path)

    # Password-protected synthetic CBC PDF (password: "test1234" strictly for unit tests)
    cbc_doc = fitz.open(stream=(output_dir / "cbc_sample.pdf").read_bytes(), filetype="pdf")
    enc_path = output_dir / "cbc_password_protected.pdf"
    cbc_doc.save(
        str(enc_path),
        encryption=fitz.PDF_ENCRYPT_AES_256,
        user_pw="test1234",
        owner_pw="owner1234",
    )
    cbc_doc.close()
    created.append(enc_path)

    # Image variants rendered from synthetic CBC PDF
    cbc_doc = fitz.open(stream=(output_dir / "cbc_sample.pdf").read_bytes(), filetype="pdf")
    pix = cbc_doc.load_page(0).get_pixmap(dpi=160)
    clean_png_bytes = pix.tobytes("png")
    cbc_doc.close()

    clean_png = output_dir / "cbc_clean.png"
    clean_png.write_bytes(clean_png_bytes)
    created.append(clean_png)

    img = cv2.imdecode(np.frombuffer(clean_png_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)

    # Blurred variant
    blurred = cv2.GaussianBlur(img, (15, 15), 4.0)
    blur_path = output_dir / "cbc_blurred.jpg"
    cv2.imwrite(str(blur_path), blurred, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
    created.append(blur_path)

    # Rotated variant (6 degrees)
    h, w = img.shape[:2]
    mat = cv2.getRotationMatrix2D((w // 2, h // 2), 6.0, 1.0)
    rotated = cv2.warpAffine(img, mat, (w, h), borderValue=(255, 255, 255))
    rot_path = output_dir / "cbc_rotated.png"
    cv2.imwrite(str(rot_path), rotated)
    created.append(rot_path)

    # Noisy variant
    noise = np.random.normal(0, 18, img.shape).astype(np.int16)
    noisy = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    noisy_path = output_dir / "cbc_noisy.jpg"
    cv2.imwrite(str(noisy_path), noisy, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
    created.append(noisy_path)

    return created


if __name__ == "__main__":
    paths = generate_all()
    print(f"Generated {len(paths)} synthetic fixtures in {OUT_DIR}:")
    for p in paths:
        print(f"  - {p.name} ({p.stat().st_size} bytes)")
