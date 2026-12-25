"""Orchestrates OCR + parser plugins + database persistence for an upload."""
import logging
from typing import Any

from sqlalchemy.orm import Session, joinedload

from app.core.encryption import encrypt_json, encrypt_text
from app.db.models import (
    CanonicalTest,
    ExtractionRun,
    ReportResult,
    ReportType,
    TestSynonym,
    Upload,
)
from app.db.session import SessionLocal
from app.parsers.base import normalize_name
from app.parsers.registry import get_parser_registry
from app.services.ocr_pipeline import extract_document_content
from app.services.settings_service import get_setting_value
from app.services.unit_service import normalize_unit_string
from app.services.upload_service import read_decrypted_upload

logger = logging.getLogger(__name__)


def _load_db_extra_synonyms(db: Session) -> dict[str, dict[str, str]]:
    """Load admin-added synonyms from PostgreSQL/SQLite grouped by report_type.code."""
    extras: dict[str, dict[str, str]] = {}
    rows = (
        db.query(TestSynonym)
        .options(joinedload(TestSynonym.canonical_test).joinedload(CanonicalTest.report_type))
        .all()
    )
    for syn in rows:
        ct = syn.canonical_test
        rt = ct.report_type if ct else None
        if ct and rt:
            extras.setdefault(rt.code, {})[normalize_name(syn.synonym)] = ct.canonical_name
    return extras


def process_upload_extraction(
    upload_id: str,
    *,
    db: Session | None = None,
    pdf_password: str | None = None,
) -> None:
    """Decrypt upload, run OCR + parsing pipeline, and store unverified draft results.

    NOTE: `pdf_password` is kept ONLY in memory for this single call and never saved.
    """
    owns_session = db is None
    session = db or SessionLocal()
    try:
        upload = session.query(Upload).filter(Upload.id == upload_id).first()
        if upload is None:
            return
        upload.status = "PROCESSING"
        session.commit()

        content = read_decrypted_upload(upload.encrypted_path)
        ocr_result = extract_document_content(
            content,
            mime_type=upload.mime_type,
            pdf_password=pdf_password,
        )
        conf_threshold = float(get_setting_value(session, "ocr_confidence_threshold"))
        page_confs = {p.page_number: p.confidence for p in ocr_result.pages}
        extra_synonyms = _load_db_extra_synonyms(session)

        registry = get_parser_registry()
        parsed = registry.parse_document(
            raw_text=ocr_result.raw_text,
            tables=ocr_result.tables,
            page_confidences=page_confs,
            confidence_threshold=conf_threshold,
            blur_detected=ocr_result.blur_detected,
            extra_synonyms_by_type=extra_synonyms,
        )

        rt = session.query(ReportType).filter(ReportType.code == parsed.report_type_code).first()
        if rt:
            upload.report_type_id = rt.id
        if parsed.report_date and not upload.report_date:
            upload.report_date = parsed.report_date
        if parsed.lab_name and not upload.lab_name_enc:
            upload.lab_name_enc = encrypt_text(parsed.lab_name)
        if parsed.patient_age_display:
            upload.patient_age_display = parsed.patient_age_display
        if parsed.patient_sex_display:
            upload.patient_sex_display = parsed.patient_sex_display

        needs_review_count = sum(
            1 for r in parsed.rows if r.field_status in {"NEEDS_REVIEW", "MISSING"}
        )
        quality_metrics: dict[str, Any] = {
            "pages": [
                {
                    "page_number": p.page_number,
                    "method": p.method,
                    "confidence": p.confidence,
                    "blur_score": p.blur_score,
                    "blur_detected": p.blur_detected,
                    "width": p.width,
                    "height": p.height,
                    "low_res_warning": p.low_res_warning,
                }
                for p in ocr_result.pages
            ],
            "warnings": ocr_result.warnings + parsed.warnings,
            "recognized_format": parsed.recognized,
        }

        run = ExtractionRun(
            upload_id=upload.id,
            parser_name=parsed.parser_name,
            parser_version=parsed.parser_version,
            extraction_method=ocr_result.extraction_method,
            raw_ocr_enc=encrypt_text(ocr_result.raw_text),
            parsed_rows_enc=encrypt_json([r.to_dict() for r in parsed.rows]),
            quality_metrics_json=quality_metrics,
            blur_detected=ocr_result.blur_detected,
            low_res_warning=ocr_result.low_res_warning,
            mean_confidence=ocr_result.mean_confidence,
            needs_review_count=needs_review_count,
            status="COMPLETED",
        )
        session.add(run)
        session.flush()

        # Clear any stale unverified draft results if re-running extraction
        session.query(ReportResult).filter(
            ReportResult.upload_id == upload.id,
            ReportResult.is_verified.is_(False),
        ).delete()

        canonicals_map = {
            ct.canonical_name: ct for ct in session.query(CanonicalTest).all()
        }
        for row in parsed.rows:
            ct = canonicals_map.get(row.canonical_name)
            session.add(
                ReportResult(
                    upload_id=upload.id,
                    user_id=upload.user_id,
                    extraction_run_id=run.id,
                    canonical_test_id=ct.id if ct else None,
                    canonical_name=row.canonical_name,
                    printed_test_name=row.printed_test_name,
                    value_numeric_enc=encrypt_text(str(row.value_numeric)) if row.value_numeric is not None else None,
                    value_text_enc=encrypt_text(row.value_text) if row.value_text is not None else None,
                    unit=row.unit,
                    normalized_unit=normalize_unit_string(row.unit),
                    reference_low=row.reference_low,
                    reference_high=row.reference_high,
                    reference_text=row.reference_text,
                    range_status=row.range_status,
                    specimen=row.specimen,
                    method=row.method,
                    source_page=row.source_page,
                    bbox_json=row.bbox,
                    confidence=row.confidence,
                    field_status=row.field_status,
                    is_verified=False,
                )
            )

        upload.status = "NEEDS_VERIFICATION"
        upload.error_code = None
        upload.error_message = None
        session.commit()
    except Exception as exc:
        logger.exception("Extraction failed for upload_id=%s", upload_id)
        session.rollback()
        upload = session.query(Upload).filter(Upload.id == upload_id).first()
        if upload:
            upload.status = "FAILED"
            upload.error_code = "EXTRACTION_ERROR"
            upload.error_message = "We could not automatically read this report. You can still enter values manually."
            session.commit()
    finally:
        if owns_session:
            session.close()
