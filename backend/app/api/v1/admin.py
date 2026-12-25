"""Admin Portal routes.

STRICT PRIVACY RULE:
Admins manage users, aggregated metrics, upload metadata, parsers/synonyms,
ML models, system settings, and audit logs. Admins CANNOT read a user's report
values by default. Viewing a specific report requires an explicit break-glass
action with a mandatory written reason recorded in audit_logs.
"""
from collections import Counter
import csv
import io
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from sqlalchemy.orm import Session, joinedload

from app.api.v1.reports import _serialize_result, _serialize_upload_summary
from app.core.audit import write_audit_log
from app.core.deps import require_admin
from app.core.encryption import decrypt_text
from app.core.safety import MEDICAL_DISCLAIMER, NON_DIAGNOSTIC_ML_NOTE
from app.core.security import hash_password
from app.db.models import (
    AuditLog,
    CanonicalTest,
    ExtractionRun,
    MLModel,
    ParserChangeHistory,
    ReportType,
    Role,
    SystemSetting,
    TestSynonym,
    Upload,
    User,
)
from app.db.session import get_db
from app.parsers.base import normalize_name
from app.schemas.api_schemas import (
    AddSynonymRequest,
    AdminBreakGlassRequest,
    AdminUpdateUserRequest,
    RetrainModelRequest,
    UpdateSettingsRequest,
)
from app.services.ml_service import train_synthetic_cohort_model
from app.services.settings_service import get_all_settings_map

router = APIRouter(prefix="/admin", tags=["Admin Portal"])


@router.get("/dashboard")
def admin_dashboard(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    total_users = db.query(User).count()
    uploads = db.query(Upload).all()
    total_uploads = len(uploads)
    status_counts = Counter(u.status for u in uploads)
    uploads_per_day_counter = Counter(u.created_at.date().isoformat() for u in uploads)
    uploads_per_day = [
        {"date": d, "count": c} for d, c in sorted(uploads_per_day_counter.items())[-14:]
    ]
    error_reasons = Counter(u.error_code for u in uploads if u.error_code)

    runs = db.query(ExtractionRun).all()
    total_runs = len(runs)
    successful_runs = sum(1 for r in runs if r.status == "COMPLETED")
    ocr_success_rate = round((successful_runs / total_runs) * 100.0, 1) if total_runs else 0.0
    runs_needing_review = sum(1 for r in runs if r.needs_review_count > 0)
    needs_review_rate = round((runs_needing_review / total_runs) * 100.0, 1) if total_runs else 0.0

    return {
        "total_users": total_users,
        "total_uploads": total_uploads,
        "status_breakdown": dict(status_counts),
        "uploads_per_day": uploads_per_day,
        "ocr_success_rate_pct": ocr_success_rate,
        "needs_review_rate_pct": needs_review_rate,
        "failed_upload_reasons": dict(error_reasons),
        "privacy_note": "Aggregated metadata only. No patient report values are displayed here.",
        "disclaimer": MEDICAL_DISCLAIMER,
    }


@router.get("/users")
def admin_list_users(
    search: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    users = db.query(User).options(joinedload(User.role)).order_by(User.created_at.desc()).all()
    items = []
    for u in users:
        full_name = decrypt_text(u.full_name_enc) or ""
        if search:
            q = search.strip().lower()
            if q not in u.email.lower() and q not in full_name.lower():
                continue
        items.append(
            {
                "id": u.id,
                "email": u.email,
                "full_name": full_name,
                "role": u.role.name if u.role else "USER",
                "is_active": u.is_active,
                "email_verified": u.email_verified,
                "failed_login_attempts": u.failed_login_attempts,
                "locked_until": u.locked_until.isoformat() if u.locked_until else None,
                "created_at": u.created_at.isoformat(),
            }
        )
    return {"items": items, "total": len(items), "disclaimer": MEDICAL_DISCLAIMER}


@router.patch("/users/{user_id}")
def admin_update_user(
    user_id: str,
    payload: AdminUpdateUserRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    target = db.query(User).options(joinedload(User.role)).filter(User.id == user_id).first()
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    changes: dict[str, Any] = {}
    if payload.is_active is not None:
        target.is_active = payload.is_active
        changes["is_active"] = payload.is_active
    if payload.role is not None:
        role_upper = payload.role.upper()
        new_role = db.query(Role).filter(Role.name == role_upper).first()
        if new_role is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role name.")
        target.role_id = new_role.id
        target.role = new_role
        changes["role"] = role_upper
    if payload.new_password:
        target.password_hash = hash_password(payload.new_password)
        target.failed_login_attempts = 0
        target.locked_until = None
        changes["password_reset"] = True

    write_audit_log(
        db,
        action="ADMIN_USER_UPDATED",
        resource_type="user",
        actor=admin,
        resource_id=target.id,
        target_user_id=target.id,
        request=request,
        metadata=changes,
    )
    db.commit()
    return {
        "message": "User updated successfully.",
        "changes": changes,
        "disclaimer": MEDICAL_DISCLAIMER,
    }


@router.get("/uploads")
def admin_list_uploads_metadata(
    status_filter: str | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    """Metadata only — NEVER includes report filenames, lab names, or extracted values."""
    q = db.query(Upload).options(joinedload(Upload.report_type)).order_by(Upload.created_at.desc())
    if status_filter and status_filter.upper() != "ALL":
        q = q.filter(Upload.status == status_filter.upper())
    uploads = q.limit(200).all()
    items = [
        {
            "id": u.id,
            "user_id": u.user_id,
            "mime_type": u.mime_type,
            "file_extension": u.file_extension,
            "file_size_bytes": u.file_size_bytes,
            "page_count": u.page_count,
            "status": u.status,
            "error_code": u.error_code,
            "malware_scan_status": u.malware_scan_status,
            "report_type": u.report_type.code if u.report_type else None,
            "is_verified": u.is_verified,
            "created_at": u.created_at.isoformat(),
        }
        for u in uploads
    ]
    return {
        "items": items,
        "total": len(items),
        "privacy_note": "Metadata only. Report contents are hidden unless an audited break-glass reason is submitted.",
        "disclaimer": MEDICAL_DISCLAIMER,
    }


@router.post("/uploads/{upload_id}/inspect")
def admin_break_glass_inspect(
    upload_id: str,
    payload: AdminBreakGlassRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    """Logged break-glass access allowing an admin to view one report ONLY with a stated reason."""
    upload = (
        db.query(Upload)
        .options(joinedload(Upload.report_type), joinedload(Upload.results))
        .filter(Upload.id == upload_id)
        .first()
    )
    if upload is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Upload not found.")

    write_audit_log(
        db,
        action="ADMIN_BREAK_GLASS_REPORT_ACCESS",
        resource_type="upload",
        actor=admin,
        resource_id=upload.id,
        target_user_id=upload.user_id,
        reason=payload.reason.strip(),
        request=request,
        commit=True,
    )
    return {
        "report": _serialize_upload_summary(upload),
        "results": [_serialize_result(r) for r in upload.results],
        "audit_recorded": True,
        "disclaimer": MEDICAL_DISCLAIMER,
    }


@router.get("/parsers")
def admin_get_parsers(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    report_types = (
        db.query(ReportType)
        .options(joinedload(ReportType.canonical_tests).joinedload(CanonicalTest.synonyms))
        .filter(ReportType.code != "UNKNOWN")
        .order_by(ReportType.id.asc())
        .all()
    )
    history = (
        db.query(ParserChangeHistory)
        .order_by(ParserChangeHistory.created_at.desc())
        .limit(50)
        .all()
    )
    return {
        "parsers": [
            {
                "id": rt.id,
                "code": rt.code,
                "name": rt.name,
                "parser_version": rt.parser_version,
                "is_active": rt.is_active,
                "tests": [
                    {
                        "id": ct.id,
                        "canonical_name": ct.canonical_name,
                        "display_name": ct.display_name,
                        "standard_unit": ct.standard_unit,
                        "synonyms": [
                            {"id": s.id, "synonym": s.synonym, "source_version": s.source_version}
                            for s in ct.synonyms
                        ],
                    }
                    for ct in sorted(rt.canonical_tests, key=lambda x: x.sort_order)
                ],
            }
            for rt in report_types
        ],
        "change_history": [
            {
                "id": h.id,
                "report_type_code": h.report_type_code,
                "parser_version": h.parser_version,
                "change_summary": h.change_summary,
                "changed_by": h.changed_by,
                "created_at": h.created_at.isoformat(),
            }
            for h in history
        ],
        "disclaimer": MEDICAL_DISCLAIMER,
    }


@router.post("/parsers/synonyms", status_code=status.HTTP_201_CREATED)
def admin_add_synonym(
    payload: AddSynonymRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    ct = (
        db.query(CanonicalTest)
        .options(joinedload(CanonicalTest.report_type))
        .filter(CanonicalTest.id == payload.canonical_test_id)
        .first()
    )
    if ct is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Canonical test not found.")
    norm = normalize_name(payload.synonym)
    if not norm:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Synonym cannot be blank.")
    exists = (
        db.query(TestSynonym)
        .filter(TestSynonym.canonical_test_id == ct.id, TestSynonym.normalized_synonym == norm)
        .first()
    )
    if exists:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Synonym already exists for this test.")

    syn = TestSynonym(
        canonical_test_id=ct.id,
        synonym=payload.synonym.strip(),
        normalized_synonym=norm,
        source_version=payload.parser_version,
        updated_by=admin.id,
    )
    db.add(syn)
    if ct.report_type:
        ct.report_type.parser_version = payload.parser_version
        db.add(
            ParserChangeHistory(
                report_type_code=ct.report_type.code,
                parser_version=payload.parser_version,
                change_summary=f"Added synonym '{payload.synonym.strip()}' -> {ct.canonical_name}. {payload.change_summary}",
                changed_by=admin.id,
            )
        )
    write_audit_log(
        db,
        action="PARSER_SYNONYM_ADDED",
        resource_type="parser",
        actor=admin,
        resource_id=str(ct.id),
        request=request,
        metadata={"synonym": payload.synonym.strip(), "canonical": ct.canonical_name},
    )
    db.commit()
    return {"message": "Synonym added.", "disclaimer": MEDICAL_DISCLAIMER}


@router.get("/models")
def admin_list_models(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    models = db.query(MLModel).order_by(MLModel.created_at.desc()).all()
    card_path = Path(__file__).resolve().parents[4] / "ml" / "model_card.md"
    model_card_text = card_path.read_text(encoding="utf-8") if card_path.exists() else ""
    return {
        "models": [
            {
                "id": m.id,
                "name": m.name,
                "version": m.version,
                "model_type": m.model_type,
                "scope": m.scope,
                "training_data_source": m.training_data_source,
                "sample_count": m.sample_count,
                "metrics": m.metrics_json or {},
                "model_card_path": m.model_card_path,
                "is_active": m.is_active,
                "created_at": m.created_at.isoformat(),
            }
            for m in models
        ],
        "model_card_markdown": model_card_text,
        "note": NON_DIAGNOSTIC_ML_NOTE,
        "disclaimer": MEDICAL_DISCLAIMER,
    }


@router.post("/models/retrain")
def admin_retrain_model(
    payload: RetrainModelRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if not payload.confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit confirmation is required before retraining the demonstration model.",
        )
    if payload.training_data_source != "synthetic":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only synthetic data cohort retraining is enabled in this build.",
        )
    info = train_synthetic_cohort_model(n_samples=payload.n_samples)
    db.query(MLModel).update({"is_active": False})
    model_rec = MLModel(
        name="IsolationForest Cohort Demo",
        version=info["version"],
        model_type="IsolationForest",
        scope="cohort_synthetic",
        training_data_source="synthetic",
        sample_count=info["sample_count"],
        artifact_path=info["artifact_path"],
        model_card_path="ml/model_card.md",
        metrics_json=info["metrics"],
        is_active=True,
        trained_by=admin.id,
    )
    db.add(model_rec)
    write_audit_log(
        db,
        action="ML_MODEL_RETRAINED",
        resource_type="ml_model",
        actor=admin,
        resource_id=info["version"],
        request=request,
        metadata={"sample_count": info["sample_count"], "source": "synthetic"},
    )
    db.commit()
    return {
        "message": f"Demonstration synthetic model {info['version']} trained.",
        "model": {
            "id": model_rec.id,
            "version": model_rec.version,
            "sample_count": model_rec.sample_count,
            "metrics": info["metrics"],
        },
        "disclaimer": MEDICAL_DISCLAIMER,
    }


@router.get("/audit-logs")
def admin_list_audit_logs(
    action: str | None = Query(default=None),
    resource_type: str | None = Query(default=None),
    export: str | None = Query(default=None, pattern="^(csv)$"),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action.ilike(f"%{action.strip()}%"))
    if resource_type:
        q = q.filter(AuditLog.resource_type == resource_type.strip())
    logs = q.order_by(AuditLog.created_at.desc()).limit(500).all()

    if export == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Timestamp", "Actor Role", "Actor User ID", "Action", "Resource Type", "Resource ID", "Target User ID", "Reason", "IP Address"])
        for l in logs:
            writer.writerow([
                l.created_at.isoformat(),
                l.actor_role,
                l.actor_user_id or "",
                l.action,
                l.resource_type,
                l.resource_id or "",
                l.target_user_id or "",
                l.reason or "",
                l.ip_address or "",
            ])
        return Response(
            content=buf.getvalue().encode("utf-8"),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="lablytics_audit_logs.csv"'},
        )

    return {
        "items": [
            {
                "id": l.id,
                "actor_user_id": l.actor_user_id,
                "actor_role": l.actor_role,
                "action": l.action,
                "resource_type": l.resource_type,
                "resource_id": l.resource_id,
                "target_user_id": l.target_user_id,
                "reason": l.reason,
                "ip_address": l.ip_address,
                "metadata": l.metadata_json or {},
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ],
        "total": len(logs),
        "disclaimer": MEDICAL_DISCLAIMER,
    }


@router.get("/settings")
def admin_get_settings(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    return {"settings": get_all_settings_map(db), "disclaimer": MEDICAL_DISCLAIMER}


@router.put("/settings")
def admin_update_settings(
    payload: UpdateSettingsRequest,
    request: Request,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    updates = payload.model_dump(exclude_none=True)
    for key, val in updates.items():
        if key == "allowed_formats":
            val = [f.lower().lstrip(".") for f in val if f.lower().lstrip(".") in {"pdf", "png", "jpg", "jpeg"}]
        row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
        if row:
            row.value_json = {"value": val}
            row.updated_by = admin.id
        else:
            db.add(SystemSetting(key=key, value_json={"value": val}, updated_by=admin.id))
    write_audit_log(
        db,
        action="SYSTEM_SETTINGS_UPDATED",
        resource_type="settings",
        actor=admin,
        request=request,
        metadata=updates,
    )
    db.commit()
    return {"settings": get_all_settings_map(db), "message": "Settings saved.", "disclaimer": MEDICAL_DISCLAIMER}
