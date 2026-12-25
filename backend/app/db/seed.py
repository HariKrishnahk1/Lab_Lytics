"""Idempotent database seed script.

Reads admin/demo user credentials strictly from environment variables.
NEVER hardcodes real credentials or real patient data.
"""
from datetime import date, datetime, timedelta, timezone
import os

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.encryption import encrypt_json, encrypt_text
from app.core.security import hash_password
from app.db.models import (
    CanonicalTest,
    ExtractionRun,
    MLModel,
    ReportResult,
    ReportType,
    Role,
    TestSynonym,
    Upload,
    User,
)
from app.db.session import SessionLocal
from app.parsers.base import normalize_name
from app.parsers.registry import get_parser_registry
from app.services.ml_service import train_synthetic_cohort_model
from app.services.range_service import evaluate_range_status
from app.services.settings_service import ensure_default_settings


def seed_roles_and_catalog(db: Session) -> dict[str, Role]:
    role_defs = [
        ("USER", "Standard user who can upload, verify, and track their own lab reports."),
        ("ADMIN", "Administrator who manages users, parsers, settings, models, and audit logs."),
    ]
    roles: dict[str, Role] = {}
    for name, desc in role_defs:
        r = db.query(Role).filter(Role.name == name).first()
        if r is None:
            r = Role(name=name, description=desc)
            db.add(r)
            db.flush()
        roles[name] = r

    # Seed report types, canonical tests, and versioned synonyms from YAML configs
    registry = get_parser_registry()
    for parser in registry.parsers:
        rt = db.query(ReportType).filter(ReportType.code == parser.report_type_code).first()
        if rt is None:
            rt = ReportType(
                code=parser.report_type_code,
                name=parser.display_name,
                description=f"{parser.display_name} report family parser",
                parser_version=parser.parser_version,
                is_active=True,
            )
            db.add(rt)
            db.flush()

        for canonical_name, spec in parser.tests.items():
            ct = db.query(CanonicalTest).filter(CanonicalTest.canonical_name == canonical_name).first()
            if ct is None:
                ct = CanonicalTest(
                    canonical_name=canonical_name,
                    display_name=spec.get("display_name", canonical_name),
                    report_type_id=rt.id,
                    standard_unit=spec.get("standard_unit", ""),
                    sort_order=int(spec.get("sort_order", 0)),
                )
                db.add(ct)
                db.flush()
            existing_syns = {
                s.normalized_synonym
                for s in db.query(TestSynonym).filter(TestSynonym.canonical_test_id == ct.id).all()
            }
            for syn in spec.get("synonyms", []):
                norm = normalize_name(syn)
                if norm and norm not in existing_syns:
                    db.add(
                        TestSynonym(
                            canonical_test_id=ct.id,
                            synonym=syn,
                            normalized_synonym=norm,
                            source_version=parser.parser_version,
                        )
                    )
                    existing_syns.add(norm)

    # UNKNOWN fallback report type
    if db.query(ReportType).filter(ReportType.code == "UNKNOWN").first() is None:
        db.add(
            ReportType(
                code="UNKNOWN",
                name="Unrecognized / Custom Report",
                description="Fallback manual entry format when report family is not recognized.",
                parser_version="1.0.0",
                is_active=True,
            )
        )

    db.commit()
    ensure_default_settings(db)
    return roles


def seed_initial_ml_model(db: Session) -> None:
    if db.query(MLModel).first() is not None:
        return
    try:
        info = train_synthetic_cohort_model(version="syn-1.0.0", n_samples=400, seed=42)
        db.add(
            MLModel(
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
            )
        )
        db.commit()
    except Exception:
        db.rollback()


def _seed_synthetic_user_history(db: Session, user: User) -> None:
    """Create 6 clearly-marked SYNTHETIC confirmed CBC/Lipid reports for demo charts."""
    if db.query(Upload).filter(Upload.user_id == user.id).count() > 0:
        return
    cbc_rt = db.query(ReportType).filter(ReportType.code == "CBC").first()
    lipid_rt = db.query(ReportType).filter(ReportType.code == "LIPID").first()
    canonicals = {c.canonical_name: c for c in db.query(CanonicalTest).all()}
    now = datetime.now(timezone.utc)

    # 6 synthetic CBC reports spaced ~2 months apart, with one deliberate statistical outlier
    # and one intentionally missing platelet value (demonstrating gap breaking).
    cbc_series = [
        # (days_ago, hb, wbc, rbc, plt)
        (330, 13.4, 6.2, 4.7, 245.0),
        (270, 13.6, 6.5, 4.8, 252.0),
        (210, 13.5, 6.4, 4.75, None),  # missing platelet value -> gap in trend chart
        (150, 13.7, 6.6, 4.82, 248.0),
        (90, 13.5, 6.3, 4.78, 255.0),
        (25, 11.2, 11.8, 4.65, 260.0),  # statistical outlier vs synthetic history
    ]
    for idx, (days_ago, hb, wbc, rbc, plt_val) in enumerate(cbc_series, start=1):
        rep_date = date.today() - timedelta(days=days_ago)
        upload = Upload(
            user_id=user.id,
            original_filename_enc=encrypt_text(f"SYNTHETIC_CBC_Report_{idx}.pdf"),
            stored_filename=f"synthetic-demo-{user.id[:8]}-cbc-{idx}.pdf.enc",
            encrypted_path="/synthetic/non-disk-demo-fixture",
            mime_type="application/pdf",
            file_extension="pdf",
            file_size_bytes=42000 + idx * 120,
            sha256_hash=f"synthetic_sha256_cbc_{user.id[:8]}_{idx}",
            page_count=1,
            status="VERIFIED",
            malware_scan_status="CLEAN_SYNTHETIC",
            report_type_id=cbc_rt.id if cbc_rt else None,
            report_date=rep_date,
            lab_name_enc=encrypt_text("SYNTHETIC Demo Diagnostics (Not a Real Report)"),
            patient_age_display="32 yrs",
            patient_sex_display="Male",
            is_verified=True,
            verified_by=user.id,
            verified_at=now - timedelta(days=max(0, days_ago - 1)),
        )
        db.add(upload)
        db.flush()

        rows_data = [
            ("hemoglobin", "Hemoglobin", hb, "g/dL", 13.0, 17.0, "13.0 - 17.0"),
            ("wbc_count", "WBC Count", wbc, "10^3/uL", 4.0, 11.0, "4.0 - 11.0"),
            ("rbc_count", "RBC Count", rbc, "10^6/uL", 4.5, 5.9, "4.5 - 5.9"),
        ]
        if plt_val is not None:
            rows_data.append(("platelets", "Platelet Count", plt_val, "10^3/uL", 150.0, 410.0, "150 - 410"))

        run = ExtractionRun(
            upload_id=upload.id,
            parser_name="cbc_parser",
            parser_version="1.0.0",
            extraction_method="text_layer",
            raw_ocr_enc=encrypt_text(f"SYNTHETIC - NOT A REAL REPORT\nCBC Date: {rep_date.isoformat()}"),
            parsed_rows_enc=encrypt_json([{"canonical_name": r[0], "value_numeric": r[2]} for r in rows_data]),
            quality_metrics_json={"synthetic_seed": True, "warnings": ["SYNTHETIC - NOT A REAL REPORT"]},
            mean_confidence=0.96,
            needs_review_count=0,
            status="COMPLETED",
        )
        db.add(run)
        db.flush()

        for cname, pname, val, unit, rlow, rhigh, rtext in rows_data:
            ct = canonicals.get(cname)
            db.add(
                ReportResult(
                    upload_id=upload.id,
                    user_id=user.id,
                    extraction_run_id=run.id,
                    canonical_test_id=ct.id if ct else None,
                    canonical_name=cname,
                    printed_test_name=pname,
                    value_numeric_enc=encrypt_text(str(val)),
                    value_text_enc=encrypt_text(str(val)),
                    unit=unit,
                    normalized_unit=unit,
                    reference_low=rlow,
                    reference_high=rhigh,
                    reference_text=rtext,
                    range_status=evaluate_range_status(val, rlow, rhigh),
                    source_page=1,
                    confidence=0.96,
                    field_status="OK",
                    is_verified=True,
                    verified_by=user.id,
                    verified_at=upload.verified_at,
                )
            )

    # 2 synthetic Lipid reports to show trend chart + missing reference range behavior
    for idx, (days_ago, tc, hdl, ldl, tg) in enumerate(
        [(180, 188.0, 48.0, 112.0, 140.0), (40, 204.0, 51.0, 125.0, 138.0)], start=1
    ):
        rep_date = date.today() - timedelta(days=days_ago)
        upload = Upload(
            user_id=user.id,
            original_filename_enc=encrypt_text(f"SYNTHETIC_Lipid_Report_{idx}.pdf"),
            stored_filename=f"synthetic-demo-{user.id[:8]}-lipid-{idx}.pdf.enc",
            encrypted_path="/synthetic/non-disk-demo-fixture",
            mime_type="application/pdf",
            file_extension="pdf",
            file_size_bytes=39500 + idx * 110,
            sha256_hash=f"synthetic_sha256_lipid_{user.id[:8]}_{idx}",
            page_count=1,
            status="VERIFIED",
            malware_scan_status="CLEAN_SYNTHETIC",
            report_type_id=lipid_rt.id if lipid_rt else None,
            report_date=rep_date,
            lab_name_enc=encrypt_text("SYNTHETIC Demo Diagnostics (Not a Real Report)"),
            is_verified=True,
            verified_by=user.id,
            verified_at=now - timedelta(days=max(0, days_ago - 1)),
        )
        db.add(upload)
        db.flush()
        lipid_rows = [
            ("total_cholesterol", "Total Cholesterol", tc, "mg/dL", None, 200.0, "< 200"),
            ("hdl_cholesterol", "HDL Cholesterol", hdl, "mg/dL", 40.0, None, "> 40"),
            ("ldl_cholesterol", "LDL Cholesterol", ldl, "mg/dL", None, 100.0, "< 100"),
            ("triglycerides", "Triglycerides", tg, "mg/dL", None, None, None),  # no printed range
        ]
        for cname, pname, val, unit, rlow, rhigh, rtext in lipid_rows:
            ct = canonicals.get(cname)
            db.add(
                ReportResult(
                    upload_id=upload.id,
                    user_id=user.id,
                    canonical_test_id=ct.id if ct else None,
                    canonical_name=cname,
                    printed_test_name=pname,
                    value_numeric_enc=encrypt_text(str(val)),
                    value_text_enc=encrypt_text(str(val)),
                    unit=unit,
                    normalized_unit=unit,
                    reference_low=rlow,
                    reference_high=rhigh,
                    reference_text=rtext,
                    range_status=evaluate_range_status(val, rlow, rhigh),
                    source_page=1,
                    confidence=0.95,
                    field_status="OK" if rtext else "NEEDS_REVIEW",
                    is_verified=True,
                    verified_by=user.id,
                    verified_at=upload.verified_at,
                )
            )
    db.commit()


def seed_users_from_env(db: Session, roles: dict[str, Role], include_demo_history: bool = True) -> None:
    settings = get_settings()
    admin_email = settings.SEED_ADMIN_EMAIL or os.getenv("SEED_ADMIN_EMAIL", "")
    admin_pw = settings.SEED_ADMIN_PASSWORD or os.getenv("SEED_ADMIN_PASSWORD", "")
    if admin_email and admin_pw:
        if db.query(User).filter(User.email == admin_email.lower()).first() is None:
            db.add(
                User(
                    email=admin_email.lower(),
                    full_name_enc=encrypt_text("Platform Administrator"),
                    password_hash=hash_password(admin_pw),
                    role_id=roles["ADMIN"].id,
                    is_active=True,
                    email_verified=True,
                )
            )
            db.commit()

    demo_users = [
        (
            settings.SEED_USER_EMAIL or os.getenv("SEED_USER_EMAIL", ""),
            settings.SEED_USER_PASSWORD or os.getenv("SEED_USER_PASSWORD", ""),
            "Synthetic Demo User",
            True,
        ),
        (
            settings.SEED_USER2_EMAIL or os.getenv("SEED_USER2_EMAIL", ""),
            settings.SEED_USER2_PASSWORD or os.getenv("SEED_USER2_PASSWORD", ""),
            "Synthetic Second User",
            False,
        ),
    ]
    for email, pw, display_name, add_history in demo_users:
        if not email or not pw:
            continue
        user = db.query(User).filter(User.email == email.lower()).first()
        if user is None:
            user = User(
                email=email.lower(),
                full_name_enc=encrypt_text(display_name),
                password_hash=hash_password(pw),
                role_id=roles["USER"].id,
                is_active=True,
                email_verified=True,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
        if include_demo_history and add_history:
            _seed_synthetic_user_history(db, user)


def run_seed() -> None:
    db = SessionLocal()
    try:
        roles = seed_roles_and_catalog(db)
        seed_initial_ml_model(db)
        seed_users_from_env(db, roles, include_demo_history=True)
        print("LABLYTICS seed completed successfully.")
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()
