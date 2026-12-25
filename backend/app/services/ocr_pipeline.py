"""OCR and image pre-processing pipeline.

Step A: If PDF has a text layer, use PyMuPDF + pdfplumber table extraction first.
Step B: For scanned PDFs or images, render pages, pre-process with OpenCV
        (grayscale, denoise, deskew, adaptive threshold), score quality
        (Laplacian variance blur score, resolution warning), and run Tesseract.
"""
from dataclasses import dataclass, field
import io
import logging
import shutil
from typing import Any

import cv2
import fitz  # PyMuPDF
import numpy as np
import pdfplumber
from PIL import Image
import pytesseract

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class OCRPageResult:
    page_number: int
    text: str
    method: str  # "text_layer" | "tesseract_ocr" | "ocr_unavailable"
    confidence: float
    blur_score: float | None = None
    blur_detected: bool = False
    width: int | None = None
    height: int | None = None
    low_res_warning: bool = False
    tables: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class OCRDocumentResult:
    raw_text: str
    extraction_method: str
    pages: list[OCRPageResult] = field(default_factory=list)
    tables: list[dict[str, Any]] = field(default_factory=list)
    blur_detected: bool = False
    low_res_warning: bool = False
    mean_confidence: float = 0.0
    warnings: list[str] = field(default_factory=list)


def _configure_tesseract() -> bool:
    settings = get_settings()
    if settings.TESSERACT_CMD:
        pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD
        return True
    found = shutil.which("tesseract")
    if found:
        pytesseract.pytesseract.tesseract_cmd = found
        return True
    return False


def preprocess_image_for_ocr(image_bytes: bytes) -> tuple[np.ndarray, dict[str, Any]]:
    """Pre-process image with OpenCV: grayscale, denoise, deskew, adaptive threshold.

    Also computes blur score via Laplacian variance and resolution check.
    """
    settings = get_settings()
    np_buf = np.frombuffer(image_bytes, dtype=np.uint8)
    bgr = cv2.imdecode(np_buf, cv2.IMREAD_COLOR)
    if bgr is None:
        pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        bgr = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

    height, width = bgr.shape[:2]
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

    # Blur heuristic: variance of Laplacian (lower variance = blurrier image)
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    blur_detected = blur_score < settings.BLUR_VARIANCE_THRESHOLD
    low_res_warning = width < settings.MIN_IMAGE_WIDTH or height < settings.MIN_IMAGE_HEIGHT

    # Denoise gently while preserving thin digits
    denoised = cv2.fastNlMeansDenoising(gray, h=10, templateWindowSize=7, searchWindowSize=21)

    # Deskew via minAreaRect on inverted Otsu mask
    thresh_for_angle = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    coords = np.column_stack(np.where(thresh_for_angle > 0))
    skew_angle = 0.0
    if coords.size > 0:
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = -(90 + angle)
        elif angle > 45:
            angle = 90 - angle
        else:
            angle = -angle
        if 0.5 < abs(angle) < 15.0:
            skew_angle = float(angle)
            center = (width // 2, height // 2)
            rot_mat = cv2.getRotationMatrix2D(center, skew_angle, 1.0)
            denoised = cv2.warpAffine(
                denoised, rot_mat, (width, height), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
            )

    # Adaptive threshold for crisp black-on-white text
    processed = cv2.adaptiveThreshold(
        denoised,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        11,
    )

    metrics = {
        "width": width,
        "height": height,
        "blur_score": round(blur_score, 2),
        "blur_detected": blur_detected,
        "low_res_warning": low_res_warning,
        "skew_angle_deg": round(skew_angle, 2),
    }
    return processed, metrics


def _run_tesseract_on_array(processed: np.ndarray) -> tuple[str, float, bool]:
    if not _configure_tesseract():
        return "", 0.0, False
    try:
        data = pytesseract.image_to_data(
            processed,
            output_type=pytesseract.Output.DICT,
            config="--oem 3 --psm 6",
        )
        lines: dict[tuple[int, int, int], list[str]] = {}
        confs: list[float] = []
        n = len(data.get("text", []))
        for i in range(n):
            word = (data["text"][i] or "").strip()
            if not word:
                continue
            conf_raw = data["conf"][i]
            try:
                conf = float(conf_raw)
            except (TypeError, ValueError):
                conf = -1.0
            if conf >= 0:
                confs.append(conf / 100.0)
            key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
            lines.setdefault(key, []).append(word)
        text = "\n".join("  ".join(words) for words in lines.values())
        mean_conf = (sum(confs) / len(confs)) if confs else 0.0
        return text, round(mean_conf, 3), True
    except Exception as exc:
        logger.warning("Tesseract OCR failed: %s", exc)
        return "", 0.0, False


def _extract_tables_from_pdf(content: bytes, password: str | None = None) -> dict[int, list[dict[str, Any]]]:
    tables_by_page: dict[int, list[dict[str, Any]]] = {}
    try:
        with pdfplumber.open(io.BytesIO(content), password=password) as pdf:
            for idx, page in enumerate(pdf.pages, start=1):
                extracted = page.extract_tables() or []
                for tbl in extracted:
                    cleaned = [[cell.strip() if isinstance(cell, str) else "" for cell in row] for row in tbl if row]
                    if cleaned:
                        tables_by_page.setdefault(idx, []).append({"page": idx, "rows": cleaned})
    except Exception as exc:
        logger.debug("pdfplumber table extraction skipped: %s", exc)
    return tables_by_page


def extract_document_content(
    content: bytes,
    *,
    mime_type: str,
    pdf_password: str | None = None,
) -> OCRDocumentResult:
    """Extract text, tables, and quality metrics from a PDF or image."""
    warnings: list[str] = []
    pages_out: list[OCRPageResult] = []
    all_tables: list[dict[str, Any]] = []
    raw_chunks: list[str] = []

    if mime_type == "application/pdf":
        tables_by_page = _extract_tables_from_pdf(content, password=pdf_password)
        doc = fitz.open(stream=content, filetype="pdf")
        try:
            if doc.needs_pass and pdf_password:
                doc.authenticate(pdf_password)
            used_methods: set[str] = set()
            for idx in range(doc.page_count):
                page_num = idx + 1
                page = doc.load_page(idx)
                text_layer = (page.get_text("text") or "").strip()
                page_tables = tables_by_page.get(page_num, [])

                if len(text_layer) >= 40:
                    # Step A: Prefer PDF embedded text layer (highest accuracy).
                    used_methods.add("text_layer")
                    pages_out.append(
                        OCRPageResult(
                            page_number=page_num,
                            text=text_layer,
                            method="text_layer",
                            confidence=0.95 if page_tables else 0.90,
                            tables=page_tables,
                        )
                    )
                    all_tables.extend(page_tables)
                    raw_chunks.append(f"--- PAGE {page_num} ---\n{text_layer}")
                else:
                    # Step B: Scanned page -> render & pre-process for OCR.
                    pix = page.get_pixmap(dpi=250)
                    img_bytes = pix.tobytes("png")
                    processed, metrics = preprocess_image_for_ocr(img_bytes)
                    ocr_text, ocr_conf, ok = _run_tesseract_on_array(processed)
                    if ok:
                        used_methods.add("tesseract_ocr")
                        method = "tesseract_ocr"
                    else:
                        used_methods.add("ocr_unavailable")
                        method = "ocr_unavailable"
                        warnings.append(
                            f"Page {page_num} appears scanned, and Tesseract OCR is not installed on this server. Please enter values manually on the verification screen."
                        )
                    pages_out.append(
                        OCRPageResult(
                            page_number=page_num,
                            text=ocr_text,
                            method=method,
                            confidence=ocr_conf,
                            blur_score=metrics["blur_score"],
                            blur_detected=metrics["blur_detected"],
                            width=metrics["width"],
                            height=metrics["height"],
                            low_res_warning=metrics["low_res_warning"],
                            tables=page_tables,
                        )
                    )
                    all_tables.extend(page_tables)
                    raw_chunks.append(f"--- PAGE {page_num} ---\n{ocr_text}")

            extraction_method = (
                "hybrid" if len(used_methods) > 1 else next(iter(used_methods), "text_layer")
            )
        finally:
            doc.close()
    else:
        # Image upload: pre-process & OCR
        processed, metrics = preprocess_image_for_ocr(content)
        ocr_text, ocr_conf, ok = _run_tesseract_on_array(processed)
        if ok:
            method = "tesseract_ocr"
        else:
            method = "ocr_unavailable"
            warnings.append(
                "Tesseract OCR is not installed on this server. You can still enter or review values manually in the verification screen."
            )
        if metrics["blur_detected"]:
            warnings.append(
                f"Image may be blurry (sharpness score {metrics['blur_score']}). Please double-check every extracted value."
            )
        if metrics["low_res_warning"]:
            warnings.append(
                f"Low image resolution ({metrics['width']}x{metrics['height']}). Uploading a sharper photo improves accuracy."
            )
        pages_out.append(
            OCRPageResult(
                page_number=1,
                text=ocr_text,
                method=method,
                confidence=ocr_conf,
                blur_score=metrics["blur_score"],
                blur_detected=metrics["blur_detected"],
                width=metrics["width"],
                height=metrics["height"],
                low_res_warning=metrics["low_res_warning"],
            )
        )
        raw_chunks.append(f"--- PAGE 1 ---\n{ocr_text}")
        extraction_method = method

    blur_any = any(p.blur_detected for p in pages_out)
    low_res_any = any(p.low_res_warning for p in pages_out)
    mean_conf = (
        round(sum(p.confidence for p in pages_out) / len(pages_out), 3) if pages_out else 0.0
    )
    return OCRDocumentResult(
        raw_text="\n".join(raw_chunks),
        extraction_method=extraction_method,
        pages=pages_out,
        tables=all_tables,
        blur_detected=blur_any,
        low_res_warning=low_res_any,
        mean_confidence=mean_conf,
        warnings=warnings,
    )


def render_page_preview_png(content: bytes, mime_type: str, page_number: int = 1) -> bytes:
    """Render a single page preview as PNG bytes for the side-by-side verification UI."""
    if mime_type == "application/pdf":
        doc = fitz.open(stream=content, filetype="pdf")
        try:
            idx = max(0, min(page_number - 1, doc.page_count - 1))
            pix = doc.load_page(idx).get_pixmap(dpi=150)
            return pix.tobytes("png")
        finally:
            doc.close()
    # Image upload -> normalize to PNG preview
    with Image.open(io.BytesIO(content)) as img:
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="PNG")
        return buf.getvalue()
