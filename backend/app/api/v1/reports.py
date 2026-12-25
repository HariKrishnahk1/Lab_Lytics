"""Report upload, listing, detail, page preview, export, and cascading deletion routes."""
from datetime import date
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import Response
from sqlalchemy.orm import Session, joinedload

from app.core.audit import write_audit_log
from app.core.config import get_settings
from app.core.deps import get_current_user
from app.core.encryption import decrypt_text, encrypt_text
from app.core.safety import MEDICAL_DISCLAIMER
from app.db.models import ReportResult, ReportType, Upload, User
from app.db.session import get_db
from app.services.export_service import build_results_csv, build_results_pdf
from app.services.extraction_job import process_upload_extraction
from app.services.ocr_pipeline import render_page_preview_png
from app.services.range_service import describe_range_status
from app.services.settings_service import get_setting_value
from app.services.upload_service import (
    UploadValidationError,
    delete_encrypted_upload,
    read_decrypted_upload,
    save_encrypted_upload,
    validate_and_inspect_upload,
)

router = APIRouter(prefix="/reports", tags=["Reports"])


def _serialize_result(r: ReportResult) -> dict[str, Any]:
    val_str = decrypt_text(r.value_numeric_enc)
    val_num = float(val_str) if val_str is not None else None
    val_text = decrypt_text(r.value_text_enc)
    return {
        "id": r.id,
        "canonical_name": r.canonical_name,
        "printed_test_name": r.printed_test_name,
        "value_numeric": val_num,
        "value_text": val_text,
        "unit": r.unit,
        "normalized_unit": r.normalized_unit,
        "reference_low": r.reference_low,
        "reference_high": r.reference_high,
        "reference_text": r.reference_text,
        "range_status": r.range_status,
        "range_status_label": describe_range_status(r.range_status),
        "specimen": r.specimen,
        "method": r.method,
        "source_page": r.source_page,
        "bbox": r.bbox_json,
        "confidence": r.confidence,
        "field_status": r.field_status,
        "is_verified": r.is_verified,
        "verified_by": r.verified_by,
        "verified_at": r.verified_at.isoformat() if r.verified_at else None,
    }


def _serialize_upload_summary(u: Upload) -> dict[str, Any]:
    return {
        "id": u.id,
        "original_filename": decrypt_text(u.original_filename_enc) or "report",
        "mime_type": u.mime_type,
        "file_extension": u.file_extension,
        "file_size_bytes": u.file_size_bytes,
        "page_count": u.page_count,
        "status": u.status,
        "error_code": u.error_code,
        "error_message": u.error_message,
        "report_type": u.report_type.code if u.report_type else None,
        "report_type_name": u.report_type.name if u.report_type else "Pending Detection",
        "report_date": u.report_date.isoformat() if u.report_date else None,
        "lab_name": decrypt_text(u.lab_name_enc),
        "patient_age_display": u.patient_age_display,
        "patient_sex_display": u.patient_sex_display,
        "is_verified": u.is_verified,
        "verified_at": u.verified_at.isoformat() if u.verified_at else None,
        "created_at": u.created_at.isoformat(),
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def upload_report(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    pdf_password: str | None = Form(default=None),
    report_date: date | None = Form(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    content = await file.read()
    max_mb = int(get_setting_value(db, "max_upload_size_mb"))
    max_pages = int(get_setting_value(db, "max_pdf_pages"))
    allowed_fmts = list(get_setting_value(db, "allowed_formats"))

    try:
        validated = validate_and_inspect_upload(
            filename=file.filename or "report",
            content_type=file.content_type,
            content=content,
            pdf_password=pdf_password or None,
            max_size_mb=max_mb,
            max_pages=max_pages,
            allowed_extensions=allowed_fmts,
        )
    except UploadValidationError as exc:
        write_audit_log(
            db,
            action="UPLOAD_REJECTED",
            resource_type="upload",
            actor=current_user,
            reason=exc.code,
            request=request,
            metadata={"error_code": exc.code, "file_size": len(content)},
            commit=True,
        )
        return Response(
            status_code=exc.status_code,
            media_type="application/json",
            content=(
                '{"status":"' + ("PASSWORD_REQUIRED" if exc.code == "PASSWORD_REQUIRED" else "REJECTED") + '",'
                '"error_code":"' + exc.code + '",'
                '"detail":"' + exc.message.replace('"', '\\"') + '",'
                '"disclaimer":"' + MEDICAL_DISCLAIMER.replace('"', '\\"') + '"}'
            ),
        )

    stored_name, encrypted_path = save_encrypted_upload(content, validated.extension)
    upload = Upload(
        user_id=current_user.id,
        original_filename_enc=encrypt_text(file.filename or f"report.{validated.extension}"),
        stored_filename=stored_name,
        encrypted_path=encrypted_path,
        mime_type=validated.mime_type,
        file_extension=validated.extension,
        file_size_bytes=validated.file_size_bytes,
        sha256_hash=validated.sha256_hash,
        page_count=validated.page_count,
        status="PROCESSING",
        malware_scan_status=validated.malware_scan_status,
        report_date=report_date,
    )
    db.add(upload)
    db.flush()

    write_audit_log(
        db,
        action="REPORT_UPLOADED",
        resource_type="upload",
        actor=current_user,
        resource_id=upload.id,
        target_user_id=current_user.id,
        request=request,
        metadata={
            "mime_type": validated.mime_type,
            "file_size_bytes": validated.file_size_bytes,
            "page_count": validated.page_count,
            "password_unlocked_in_memory": validated.password_used,
        },
    )
    db.commit()
    db.refresh(upload)

    settings = get_settings()
    if settings.USE_CELERY:
        from app.celery_app import run_extraction_task

        run_extraction_task.delay(upload.id, pdf_password or None)
    else:
        # Run inline for immediate deterministic verification UX in non-Celery mode.
        process_upload_extraction(upload.id, db=db, pdf_password=pdf_password or None)
        db.refresh(upload)

    return {
        "report": _serialize_upload_summary(upload),
        "message": "Report uploaded and ready for your verification.",
        "disclaimer": MEDICAL_DISCLAIMER,
    }


@router.get("")
def list_reports(
    search: str | None = Query(default=None),
    report_type: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = (
        db.query(Upload)
        .options(joinedload(Upload.report_type))
        .filter(Upload.user_id == current_user.id)
    )
    if report_type and report_type.upper() != "ALL":
        rt = db.query(ReportType).filter(ReportType.code == report_type.upper()).first()
        if rt:
            query = query.filter(Upload.report_type_id == rt.id)
        else:
            return {"items": [], "total": 0, "disclaimer": MEDICAL_DISCLAIMER}
    if date_from:
        query = query.filter(Upload.report_date >= date_from)
    if date_to:
        query = query.filter(Upload.report_date <= date_to)

    uploads = query.order_by(Upload.report_date.desc().nulls_last(), Upload.created_at.desc()).all()
    items = [_serialize_upload_summary(u) for u in uploads]
    if search:
        q = search.strip().lower()
        items = [
            it
            for it in items
            if q in (it["original_filename"] or "").lower()
            or q in (it["report_type"] or "").lower()
            or q in (it["lab_name"] or "").lower()
        ]
    return {"items": items, "total": len(items), "disclaimer": MEDICAL_DISCLAIMER}


@router.get("/export")
def export_my_reports(
    request: Request,
    format: str = Query(default="csv", pattern="^(csv|pdf)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    uploads = (
        db.query(Upload)
        .options(joinedload(Upload.report_type), joinedload(Upload.results))
        .filter(Upload.user_id == current_user.id, Upload.is_verified.is_(True))
        .order_by(Upload.report_date.desc().nulls_last(), Upload.created_at.desc())
        .all()
    )
    export_rows: list[dict[str, Any]] = []
    for u in uploads:
        rt_code = u.report_type.code if u.report_type else "UNKNOWN"
        rep_dt = u.report_date.isoformat() if u.report_date else u.created_at.date().isoformat()
        for r in u.results:
            serialized = _serialize_result(r)
            serialized["report_date"] = rep_dt
            serialized["report_type"] = rt_code
            export_rows.append(serialized)

    write_audit_log(
        db,
        action=f"EXPORT_{format.upper()}",
        resource_type="export",
        actor=current_user,
        target_user_id=current_user.id,
        request=request,
        metadata={"row_count": len(export_rows)},
        commit=True,
    )

    if format == "csv":
        data = build_results_csv(export_rows)
        return Response(
            content=data,
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="lablytics_lab_history.csv"'},
        )
    user_label = decrypt_text(current_user.full_name_enc) or current_user.email
    pdf_bytes = build_results_pdf(user_label, export_rows)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="lablytics_lab_history.pdf"'},
    )


@router.get("/{report_id}")
def get_report_detail(
    report_id: str,
    request: Request,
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
    # Strict privacy rule: only the owner can view report content via user endpoints.
    # Admins must use the logged break-glass endpoint with a stated reason.
    if upload.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view this report.",
        )

    write_audit_log(
        db,
        action="REPORT_VIEWED",
        resource_type="upload",
        actor=current_user,
        resource_id=upload.id,
        target_user_id=current_user.id,
        request=request,
        commit=True,
    )
    results_sorted = sorted(upload.results, key=lambda x: (x.source_page, x.created_at))
    return {
        "report": _serialize_upload_summary(upload),
        "results": [_serialize_result(r) for r in results_sorted],
        "disclaimer": MEDICAL_DISCLAIMER,
    }


@router.get("/{report_id}/preview")
def get_report_page_preview(
    report_id: str,
    page: int = Query(default=1, ge=1),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    upload = db.query(Upload).filter(Upload.id == report_id).first()
    if upload is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    if upload.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    try:
        raw_bytes = read_decrypted_upload(upload.encrypted_path)
        png_bytes = render_page_preview_png(raw_bytes, upload.mime_type, page_number=page)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Preview image is not available for this synthetic seed record.",
        ) from exc
    return Response(content=png_bytes, media_type="image/png")


@router.delete("/{report_id}")
def delete_report(
    report_id: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    upload = db.query(Upload).filter(Upload.id == report_id).first()
    if upload is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    if upload.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only delete your own reports.")

    encrypted_path = upload.encrypted_path
    delete_encrypted_upload(encrypted_path)
    write_audit_log(
        db,
        action="REPORT_DELETED",
        resource_type="upload",
        actor=current_user,
        resource_id=upload.id,
        target_user_id=current_user.id,
        request=request,
        metadata={"cascaded_file_removed": True},
    )
    db.delete(upload)
    db.commit()
    return {"message": "Report and all derived data deleted permanently.", "disclaimer": MEDICAL_DISCLAIMER}
