"""End-to-end API integration tests for Auth, RBAC, Upload->Verify->Trends, Deletion, and Admin."""
from pathlib import Path

from app.core.safety import MEDICAL_DISCLAIMER, contains_forbidden_diagnostic_language
from tests.conftest import auth_headers

SYNTHETIC_DIR = Path(__file__).resolve().parents[2] / "tests" / "fixtures" / "synthetic"


def test_auth_lockout_refresh_and_logout(client, register_user):
    register_user(email="lock@lablytics.org", password="CorrectPassword1!")

    # Wrong password 5 times triggers lockout
    for _ in range(5):
        r = client.post("/api/v1/auth/login", json={"email": "lock@lablytics.org", "password": "wrong"})
        assert r.status_code == 401

    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "lock@lablytics.org", "password": "CorrectPassword1!"},
    )
    assert locked.status_code == 423

    # Fresh user tests refresh token rotation & logout
    u2 = register_user(email="flow@lablytics.org", password="StrongPassword1!")
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": u2["refresh_token"]})
    assert ref.status_code == 200
    # Old refresh token must be revoked after rotation
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": u2["refresh_token"]})
    assert reused.status_code == 401

    new_access = ref.json()["access_token"]
    new_refresh = ref.json()["refresh_token"]
    out = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_refresh},
        headers=auth_headers(new_access),
    )
    assert out.status_code == 200


def test_full_upload_verify_trend_and_delete_flow(client, register_user):
    u1 = register_user(email="alice@lablytics.org")
    u2 = register_user(email="bob@lablytics.org")
    h1 = auth_headers(u1["access_token"])
    h2 = auth_headers(u2["access_token"])

    # 1. Upload synthetic CBC PDF -> encrypted at rest + ready for verification
    cbc_bytes = (SYNTHETIC_DIR / "cbc_sample.pdf").read_bytes()
    up = client.post(
        "/api/v1/reports",
        files={"file": ("cbc_report_1.pdf", cbc_bytes, "application/pdf")},
        data={"report_date": "2026-09-01"},
        headers=h1,
    )
    assert up.status_code == 201, up.text
    report_id = up.json()["report"]["id"]
    assert up.json()["report"]["status"] == "NEEDS_VERIFICATION"
    assert up.json()["disclaimer"] == MEDICAL_DISCLAIMER

    # 2. Bob cannot read Alice's report (strict ownership isolation)
    assert client.get(f"/api/v1/reports/{report_id}", headers=h2).status_code == 403

    # 3. Unverified report MUST NOT appear in trends yet
    pre_trend = client.get("/api/v1/results/trends?test=hemoglobin", headers=h1).json()
    assert pre_trend["compatible_report_count"] == 0
    assert pre_trend["has_trend"] is False
    assert "Upload another report to see trends." == pre_trend["trend_message"]

    # 4. Fetch extraction draft and confirm after review
    draft = client.get(f"/api/v1/reports/{report_id}/extraction", headers=h1)
    assert draft.status_code == 200
    rows = draft.json()["rows"]
    assert len(rows) >= 4

    verify_res = client.put(
        f"/api/v1/reports/{report_id}/extraction/verify",
        json={"report_type_code": "CBC", "report_date": "2026-09-01", "rows": rows},
        headers=h1,
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["report"]["is_verified"] is True

    # 5. With 1 confirmed report, trends shows message to upload another report
    t1 = client.get("/api/v1/results/trends?test=hemoglobin", headers=h1).json()
    assert t1["compatible_report_count"] == 1
    assert t1["has_trend"] is False
    assert t1["trend_message"] == "Upload another report to see trends."

    # 6. Upload a 2nd report where platelet row is intentionally removed (missing data gap test)
    up2 = client.post(
        "/api/v1/reports",
        files={"file": ("cbc_report_2.pdf", cbc_bytes, "application/pdf")},
        data={"report_date": "2026-10-01"},
        headers=h1,
    )
    r2_id = up2.json()["report"]["id"]
    rows2 = client.get(f"/api/v1/reports/{r2_id}/extraction", headers=h1).json()["rows"]
    for row in rows2:
        if row["canonical_name"] == "hemoglobin":
            row["value_numeric"] = 15.2  # > 5% increase over 13.8
    # Drop platelets on report 2
    rows2_no_plt = [r for r in rows2 if r["canonical_name"] != "platelets"]
    assert client.put(
        f"/api/v1/reports/{r2_id}/extraction/verify",
        json={"report_type_code": "CBC", "report_date": "2026-10-01", "rows": rows2_no_plt},
        headers=h1,
    ).status_code == 200

    # 7. Upload a 3rd report with platelets present to confirm gap in middle report (never interpolated)
    up3 = client.post(
        "/api/v1/reports",
        files={"file": ("cbc_report_3.pdf", cbc_bytes, "application/pdf")},
        data={"report_date": "2026-11-01"},
        headers=h1,
    )
    r3_id = up3.json()["report"]["id"]
    rows3 = client.get(f"/api/v1/reports/{r3_id}/extraction", headers=h1).json()["rows"]
    assert client.put(
        f"/api/v1/reports/{r3_id}/extraction/verify",
        json={"report_type_code": "CBC", "report_date": "2026-11-01", "rows": rows3},
        headers=h1,
    ).status_code == 200

    hb_trend = client.get("/api/v1/results/trends?test=hemoglobin", headers=h1).json()
    assert hb_trend["has_trend"] is True
    assert hb_trend["compatible_report_count"] == 3
    assert hb_trend["change_indicator"] == "decreased"  # 15.2 -> 13.8
    assert hb_trend["ml_analysis"]["eligible"] is False
    assert "Not enough data" in hb_trend["ml_analysis"]["message"]
    assert not contains_forbidden_diagnostic_language(str(hb_trend))

    plt_trend = client.get("/api/v1/results/trends?test=platelets", headers=h1).json()
    assert len(plt_trend["points"]) == 3
    assert plt_trend["points"][1]["value"] is None
    assert plt_trend["points"][1]["is_missing"] is True

    # 8. Export CSV & PDF contain disclaimer
    csv_res = client.get("/api/v1/reports/export?format=csv", headers=h1)
    assert csv_res.status_code == 200
    assert MEDICAL_DISCLAIMER in csv_res.text

    pdf_res = client.get("/api/v1/reports/export?format=pdf", headers=h1)
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF-")

    # 9. Cascading delete removes report
    del_res = client.delete(f"/api/v1/reports/{report_id}", headers=h1)
    assert del_res.status_code == 200
    assert client.get(f"/api/v1/reports/{report_id}", headers=h1).status_code == 404


def test_admin_rbac_privacy_and_break_glass_audit(client, register_user, admin_token):
    user = register_user(email="patient@lablytics.org")
    uh = auth_headers(user["access_token"])
    ah = auth_headers(admin_token)

    # Regular user forbidden from all admin routes
    assert client.get("/api/v1/admin/dashboard", headers=uh).status_code == 403
    assert client.get("/api/v1/admin/users", headers=uh).status_code == 403
    assert client.get("/api/v1/admin/audit-logs", headers=uh).status_code == 403

    # Upload a report as regular user
    cbc_bytes = (SYNTHETIC_DIR / "cbc_sample.pdf").read_bytes()
    up = client.post(
        "/api/v1/reports",
        files={"file": ("secret_name.pdf", cbc_bytes, "application/pdf")},
        headers=uh,
    )
    report_id = up.json()["report"]["id"]

    # Admin CANNOT see user report content via normal user endpoint
    assert client.get(f"/api/v1/reports/{report_id}", headers=ah).status_code == 403

    # Admin uploads list shows metadata ONLY (no filename, no extracted values)
    meta = client.get("/api/v1/admin/uploads", headers=ah).json()
    assert meta["total"] == 1
    assert "original_filename" not in meta["items"][0]
    assert "results" not in meta["items"][0]

    # Break-glass requires reason >= 10 chars and creates an audit log
    bad_bg = client.post(f"/api/v1/admin/uploads/{report_id}/inspect", json={"reason": "hi"}, headers=ah)
    assert bad_bg.status_code == 422

    ok_bg = client.post(
        f"/api/v1/admin/uploads/{report_id}/inspect",
        json={"reason": "User requested support ticket #402 verification help"},
        headers=ah,
    )
    assert ok_bg.status_code == 200
    assert ok_bg.json()["audit_recorded"] is True

    # Verify audit log contains the break-glass event & reason
    logs = client.get("/api/v1/admin/audit-logs?action=BREAK_GLASS", headers=ah).json()
    assert logs["total"] == 1
    assert "support ticket #402" in logs["items"][0]["reason"]

    # Parser synonym management & change history
    parsers = client.get("/api/v1/admin/parsers", headers=ah).json()
    hb_id = next(
        t["id"]
        for p in parsers["parsers"]
        if p["code"] == "CBC"
        for t in p["tests"]
        if t["canonical_name"] == "hemoglobin"
    )
    add_syn = client.post(
        "/api/v1/admin/parsers/synonyms",
        json={"canonical_test_id": hb_id, "synonym": "Hemo-G", "parser_version": "1.1.0"},
        headers=ah,
    )
    assert add_syn.status_code == 201
    parsers_after = client.get("/api/v1/admin/parsers", headers=ah).json()
    assert len(parsers_after["change_history"]) >= 1

    # ML retrain requires explicit confirm=true
    assert client.post("/api/v1/admin/models/retrain", json={"confirm": False}, headers=ah).status_code == 400
    rt = client.post("/api/v1/admin/models/retrain", json={"confirm": True, "n_samples": 150}, headers=ah)
    assert rt.status_code == 200

    # Settings update
    set_res = client.put(
        "/api/v1/admin/settings",
        json={"ocr_confidence_threshold": 0.8, "trend_stability_threshold_pct": 4.0},
        headers=ah,
    )
    assert set_res.status_code == 200
    assert set_res.json()["settings"]["ocr_confidence_threshold"] == 0.8
