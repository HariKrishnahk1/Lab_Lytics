"""Unit and integration tests for validators, encryption, OCR, parsers, units, and ranges."""
from pathlib import Path
import sys

import pytest

from app.core.safety import MEDICAL_DISCLAIMER, contains_forbidden_diagnostic_language
from app.parsers.registry import get_parser_registry
from app.services.ml_service import detect_personal_outliers
from app.services.ocr_pipeline import extract_document_content, preprocess_image_for_ocr
from app.services.range_service import evaluate_range_status
from app.services.unit_service import convert_value
from app.services.upload_service import UploadValidationError, validate_and_inspect_upload

SYNTHETIC_DIR = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "synthetic"
ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR / "scripts"))
from check_no_real_uploads import is_blocked  # noqa: E402


def test_upload_validator_rejects_bad_extensions_and_spoofed_magic_bytes():
    # Executable renamed to .txt
    with pytest.raises(UploadValidationError) as exc:
        validate_and_inspect_upload(filename="notes.txt", content_type="text/plain", content=b"hello")
    assert exc.value.code == "UNSUPPORTED_FORMAT"

    # Fake PDF (wrong magic bytes)
    with pytest.raises(UploadValidationError) as exc2:
        validate_and_inspect_upload(
            filename="fake.pdf",
            content_type="application/pdf",
            content=b"MZ\x90\x00not really a pdf",
        )
    assert exc2.value.code == "INVALID_FILE_SIGNATURE"

    # MIME mismatch
    with pytest.raises(UploadValidationError) as exc3:
        validate_and_inspect_upload(
            filename="report.pdf",
            content_type="image/png",
            content=b"%PDF-1.4\nfake",
        )
    assert exc3.value.code == "MIME_TYPE_MISMATCH"

    # Empty file
    with pytest.raises(UploadValidationError) as exc4:
        validate_and_inspect_upload(filename="empty.pdf", content_type="application/pdf", content=b"")
    assert exc4.value.code == "EMPTY_FILE"


def test_password_protected_pdf_detection_and_one_time_unlock():
    pdf_bytes = (SYNTHETIC_DIR / "cbc_password_protected.pdf").read_bytes()

    with pytest.raises(UploadValidationError) as exc:
        validate_and_inspect_upload(
            filename="locked.pdf",
            content_type="application/pdf",
            content=pdf_bytes,
        )
    assert exc.value.code == "PASSWORD_REQUIRED"

    with pytest.raises(UploadValidationError) as exc_bad:
        validate_and_inspect_upload(
            filename="locked.pdf",
            content_type="application/pdf",
            content=pdf_bytes,
            pdf_password="wrong-password",
        )
    assert exc_bad.value.code == "PASSWORD_REQUIRED"

    ok = validate_and_inspect_upload(
        filename="locked.pdf",
        content_type="application/pdf",
        content=pdf_bytes,
        pdf_password="test1234",
    )
    assert ok.page_count == 1
    assert ok.password_used is True


@pytest.mark.parametrize(
    "fixture,expected_type,expected_test",
    [
        ("cbc_sample.pdf", "CBC", "hemoglobin"),
        ("kft_sample.pdf", "KFT", "creatinine"),
        ("lft_sample.pdf", "LFT", "alt"),
        ("lipid_sample.pdf", "LIPID", "total_cholesterol"),
    ],
)
def test_parsers_extract_synthetic_pdf_families(fixture, expected_type, expected_test):
    pdf_bytes = (SYNTHETIC_DIR / fixture).read_bytes()
    ocr = extract_document_content(pdf_bytes, mime_type="application/pdf")
    assert ocr.extraction_method == "text_layer"

    parsed = get_parser_registry().parse_document(
        raw_text=ocr.raw_text,
        tables=ocr.tables,
        page_confidences={p.page_number: p.confidence for p in ocr.pages},
    )
    assert parsed.recognized is True
    assert parsed.report_type_code == expected_type
    by_name = {r.canonical_name: r for r in parsed.rows}
    assert expected_test in by_name
    assert by_name[expected_test].value_numeric is not None


def test_unrecognized_report_falls_back_to_manual_entry():
    pdf_bytes = (SYNTHETIC_DIR / "unrecognized_sample.pdf").read_bytes()
    ocr = extract_document_content(pdf_bytes, mime_type="application/pdf")
    parsed = get_parser_registry().parse_document(
        raw_text=ocr.raw_text,
        tables=ocr.tables,
        page_confidences={p.page_number: p.confidence for p in ocr.pages},
    )
    assert parsed.recognized is False
    assert parsed.report_type_code == "UNKNOWN"
    assert any("not recognized" in w.lower() for w in parsed.warnings)


def test_lipid_missing_reference_range_not_imputed():
    pdf_bytes = (SYNTHETIC_DIR / "lipid_sample.pdf").read_bytes()
    ocr = extract_document_content(pdf_bytes, mime_type="application/pdf")
    parsed = get_parser_registry().parse_document(
        raw_text=ocr.raw_text,
        tables=ocr.tables,
        page_confidences={p.page_number: p.confidence for p in ocr.pages},
    )
    by_name = {r.canonical_name: r for r in parsed.rows}
    vldl = by_name["vldl_cholesterol"]
    assert vldl.reference_low is None
    assert vldl.reference_high is None
    assert vldl.range_status == "NO_RANGE_PROVIDED"
    assert vldl.field_status == "NEEDS_REVIEW"


def test_blur_detection_scores_blurred_lower_than_clean():
    clean_bytes = (SYNTHETIC_DIR / "cbc_clean.png").read_bytes()
    blur_bytes = (SYNTHETIC_DIR / "cbc_blurred.jpg").read_bytes()
    _, clean_metrics = preprocess_image_for_ocr(clean_bytes)
    _, blur_metrics = preprocess_image_for_ocr(blur_bytes)
    assert blur_metrics["blur_score"] < clean_metrics["blur_score"]
    assert blur_metrics["blur_detected"] is True


def test_reference_range_evaluation_strictly_uses_report_bounds():
    assert evaluate_range_status(None, 12.0, 16.0) == "MISSING_VALUE"
    assert evaluate_range_status(14.0, None, None) == "NO_RANGE_PROVIDED"
    assert evaluate_range_status(11.5, 12.0, 16.0) == "BELOW_REPORT_RANGE"
    assert evaluate_range_status(17.5, 12.0, 16.0) == "ABOVE_REPORT_RANGE"
    assert evaluate_range_status(14.0, 12.0, 16.0) == "WITHIN_REPORT_RANGE"
    assert evaluate_range_status(190.0, None, 200.0) == "WITHIN_REPORT_RANGE"
    assert evaluate_range_status(220.0, None, 200.0) == "ABOVE_REPORT_RANGE"


def test_unit_conversion_and_mismatch_flagging():
    # Exact conversion: Hb g/L -> g/dL
    res = convert_value("hemoglobin", 140.0, "g/L", "g/dL")
    assert res.converted is True
    assert res.unit_mismatch is False
    assert res.value == pytest.approx(14.0, abs=0.01)

    # Exact alias equivalence: 10^9/L == 10^3/uL for WBC
    res_wbc = convert_value("wbc_count", 6.5, "x10^9/L", "10^3/uL")
    assert res_wbc.unit_mismatch is False
    assert res_wbc.value == pytest.approx(6.5, abs=0.01)

    # Unknown unit -> MUST flag UNIT_MISMATCH, never guess
    bad = convert_value("hemoglobin", 14.0, "arbitrary_unit", "g/dL")
    assert bad.unit_mismatch is True
    assert bad.converted is False


def test_ml_isolation_forest_minimum_samples_and_outlier_label():
    # Below minimum sample size (default 5)
    few = detect_personal_outliers([13.2, 13.5, 13.4, 13.6], min_samples=5)
    assert few.eligible is False
    assert "Not enough data" in few.message

    # Enough samples with a clear injected statistical outlier
    enough = detect_personal_outliers([13.4, 13.5, 13.6, 13.5, 13.4, 21.0], min_samples=5)
    assert enough.eligible is True
    assert enough.point_results[-1].is_outlier is True
    assert "Statistical outlier" in enough.point_results[-1].label
    assert not contains_forbidden_diagnostic_language(enough.message)
    assert not contains_forbidden_diagnostic_language(enough.point_results[-1].label)
    assert not contains_forbidden_diagnostic_language(MEDICAL_DISCLAIMER)


def test_pre_commit_guard_blocks_uploads_and_non_synthetic_pdfs():
    assert is_blocked("uploads/patient.pdf") is not None
    assert is_blocked("backend/storage/secret.png") is not None
    assert is_blocked("random_report.pdf") is not None
    assert is_blocked("tests/fixtures/synthetic/cbc_sample.pdf") is None
    assert is_blocked("README.md") is None
