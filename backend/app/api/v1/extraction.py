"""Extraction draft inspection and mandatory manual verification routes."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload

from app.api.v1.reports import _serialize_result, _serialize_upload_summary
from app.core.audit import write_audit_log
from app.core.deps import get_current_user
from app.core.encryption import decrypt_json, decrypt_text, encrypt_text
from app.core.safety import MEDICAL_DISCLAIMER
from app.db.models import CanonicalTest, ExtractionRun, ReportResult, ReportType, Upload, User
from app.db.session import get_db
from app.parsers.base import normalize_name
from app.schemas.api_schemas import VerifyExtractionRequest
from app.services.range_service import evaluate_range_status
from app.services.unit_service import normalize_unit_string

router = APIRouter(prefix="/reports", tags=["Extraction & Verification"])


@router.get("/{report_id}/extraction")
def get_extraction_draft(
    report_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    upload = (
        db.query(Upload)
        .options(joinedload(Upload.report_type), joinedload(Upload.results))
        .filter(Upload.id == report_id)
        .first()
    )
    if upload is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    if upload.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    latest_run = (
        db.query(ExtractionRun)
        .filter(ExtractionRun.upload_id == upload.id)
        .order_by(ExtractionRun.created_at.desc())
        .first()
    )
    raw_ocr_rows = []
    if latest_run and latest_run.parsed_rows_enc:
        try:
            raw_ocr_rows = decrypt_json(latest_run.parsed_rows_enc)
        except ValueError:
            raw_ocr_rows = []

    results_sorted = sorted(upload.results, key=lambda x: (x.source_page, x.created_at))
    return {
        "report": _serialize_upload_summary(upload),
        "extraction_run": {
            "id": latest_run.id,
            "parser_name": latest_run.parser_name,
            "parser_version": latest_run.parser_version,
            "extraction_method": latest_run.extraction_method,
            "blur_detected": latest_run.blur_detected,
            "low_res_warning": latest_run.low_res_warning,
            "mean_confidence": latest_run.mean_confidence,
            "needs_review_count": latest_run.needs_review_count,
            "quality_metrics": latest_run.quality_metrics_json or {},
            "raw_ocr_preview": (decrypt_text(latest_run.raw_ocr_enc) or "")[:4000] if latest_run.raw_ocr_enc else "",
        } if latest_run else None,
        "raw_ocr_rows": raw_ocr_rows,
        "rows": [_serialize_result(r) for r in results_sorted],
        "disclaimer": MEDICAL_DISCLAIMER,
    }


@router.put("/{report_id}/extraction/verify")
def verify_extraction(
    report_id: str,
    payload: VerifyExtractionRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Persist user-verified results. Nothing is marked confirmed until this endpoint runs."""
    upload = db.query(Upload).filter(Upload.id == report_id).first()
    if upload is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    if upload.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    now = datetime.now(timezone.utc)
    if payload.report_type_code:
        rt = db.query(ReportType).filter(ReportType.code == payload.report_type_code.upper()).first()
        if rt:
            upload.report_type_id = rt.id
    if payload.report_date is not None:
        upload.report_date = payload.report_date
    if payload.lab_name is not None:
        upload.lab_name_enc = encrypt_text(payload.lab_name.strip())
    if payload.patient_age_display is not None:
        upload.patient_age_display = payload.patient_age_display.strip() or None
    if payload.patient_sex_display is not None:
        upload.patient_sex_display = payload.patient_sex_display.strip() or None

    latest_run = (
        db.query(ExtractionRun)
        .filter(ExtractionRun.upload_id == upload.id)
        .order_by(ExtractionRun.created_at.desc())
        .first()
    )

    canonicals = {c.canonical_name: c for c in db.query(CanonicalTest).all()}

    # Replace current report_results with the user-verified set while preserving
    # the original raw OCR output untouched inside extraction_runs.
    db.query(ReportResult).filter(ReportResult.upload_id == upload.id).delete()

    saved_results: list[ReportResult] = []
    for item in payload.rows:
        canonical_key = normalize_name(item.canonical_name).replace(" ", "_") or normalize_name(item.printed_test_name).replace(" ", "_")
        ct = canonicals.get(canonical_key)
        range_status = evaluate_range_status(
            item.value_numeric,
            item.reference_low,
            item.reference_high,
        )
        # Missing value remains explicitly null/MISSING — never imputed.
        if item.value_numeric is None and not item.value_text:
            f_status = "MISSING"
        else:
            f_status = "OK"

        ref_text = item.reference_text
        if not ref_text and (item.reference_low is not None or item.reference_high is not None):
            if item.reference_low is not None and item.reference_high is not None:
                ref_text = f"{item.reference_low} - {item.reference_high}"
            elif item.reference_high is not None:
                ref_text = f"< {item.reference_high}"
            elif item.reference_low is not None:
                ref_text = f"> {item.reference_low}"

        row = ReportResult(
            upload_id=upload.id,
            user_id=current_user.id,
            extraction_run_id=latest_run.id if latest_run else None,
            canonical_test_id=ct.id if ct else None,
            canonical_name=ct.canonical_name if ct else canonical_key,
            printed_test_name=item.printed_test_name.strip(),
            value_numeric_enc=encrypt_text(str(item.value_numeric)) if item.value_numeric is not None else None,
            value_text_enc=encrypt_text(item.value_text) if item.value_text is not None else None,
            unit=(item.unit or "").strip() or None,
            normalized_unit=normalize_unit_string(item.unit),
            reference_low=item.reference_low,
            reference_high=item.reference_high,
            reference_text=ref_text,
            range_status=range_status,
            specimen=item.specimen,
            method=item.method,
            source_page=item.source_page,
            bbox_json=item.bbox,
            confidence=item.confidence,
            field_status=f_status,
            is_verified=True,
            verified_by=current_user.id,
            verified_at=now,
        )
        db.add(row)
        saved_results.append(row)

    upload.is_verified = True
    upload.verified_by = current_user.id
    upload.verified_at = now
    upload.status = "VERIFIED"

    write_audit_log(
        db,
        action="EXTRACTION_VERIFIED",
        resource_type="upload",
        actor=current_user,
        resource_id=upload.id,
        target_user_id=current_user.id,
        request=request,
        metadata={"verified_row_count": len(saved_results)},
    )
    db.commit()
    db.refresh(upload)
    return {
        "message": "Report values verified and saved.",
        "report": _serialize_upload_summary(upload),
        "results": [_serialize_result(r) for r in saved_results],
        "disclaimer": MEDICAL_DISCLAIMER,
    }
