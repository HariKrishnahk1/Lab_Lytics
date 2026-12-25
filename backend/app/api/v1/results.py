"""Results, catalog, dashboard summary, and trend analysis routes."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.core.deps import get_current_user
from app.core.safety import MEDICAL_DISCLAIMER
from app.db.models import CanonicalTest, ReportResult, ReportType, Upload, User
from app.db.session import get_db
from app.services.settings_service import get_setting_value
from app.services.trend_service import build_trend_response

router = APIRouter(prefix="/results", tags=["Results & Trends"])


@router.get("/dashboard")
def user_dashboard(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    uploads = (
        db.query(Upload)
        .options(joinedload(Upload.report_type))
        .filter(Upload.user_id == current_user.id)
        .order_by(Upload.created_at.desc())
        .all()
    )
    total_reports = len(uploads)
    verified_count = sum(1 for u in uploads if u.is_verified)
    pending_verification = sum(1 for u in uploads if u.status == "NEEDS_VERIFICATION")
    last_upload_date = uploads[0].created_at.isoformat() if uploads else None

    recent = [
        {
            "id": u.id,
            "report_type": u.report_type.code if u.report_type else "UNKNOWN",
            "report_date": u.report_date.isoformat() if u.report_date else None,
            "status": u.status,
            "is_verified": u.is_verified,
            "created_at": u.created_at.isoformat(),
        }
        for u in uploads[:5]
    ]
    return {
        "total_reports": total_reports,
        "verified_reports": verified_count,
        "pending_verification": pending_verification,
        "last_upload_date": last_upload_date,
        "recent_reports": recent,
        "disclaimer": MEDICAL_DISCLAIMER,
    }


@router.get("/catalog")
def get_test_catalog(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return canonical tests grouped by report type, annotated with user's confirmed count."""
    report_types = (
        db.query(ReportType)
        .options(joinedload(ReportType.canonical_tests))
        .filter(ReportType.code != "UNKNOWN")
        .order_by(ReportType.id.asc())
        .all()
    )
    # Count confirmed results per canonical test for this user only
    counts: dict[str, int] = {}
    user_results = (
        db.query(ReportResult.canonical_name)
        .join(Upload, ReportResult.upload_id == Upload.id)
        .filter(
            ReportResult.user_id == current_user.id,
            ReportResult.is_verified.is_(True),
            Upload.is_verified.is_(True),
        )
        .all()
    )
    for (cname,) in user_results:
        counts[cname] = counts.get(cname, 0) + 1

    groups = []
    for rt in report_types:
        tests = sorted(rt.canonical_tests, key=lambda t: t.sort_order)
        groups.append(
            {
                "report_type_code": rt.code,
                "report_type_name": rt.name,
                "tests": [
                    {
                        "canonical_name": t.canonical_name,
                        "display_name": t.display_name,
                        "standard_unit": t.standard_unit,
                        "confirmed_count": counts.get(t.canonical_name, 0),
                    }
                    for t in tests
                ],
            }
        )
    return {"groups": groups, "disclaimer": MEDICAL_DISCLAIMER}


@router.get("/trends")
def get_trends(
    test: str = Query(..., min_length=1, description="Canonical test name, e.g. hemoglobin"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stability_pct = float(get_setting_value(db, "trend_stability_threshold_pct"))
    min_ml_samples = int(get_setting_value(db, "ml_min_samples"))
    return build_trend_response(
        db,
        user_id=current_user.id,
        canonical_name=test.strip().lower(),
        stability_threshold_pct=stability_pct,
        min_ml_samples=min_ml_samples,
    )
