"""Milestone 1 QA Remediation: completion rules, snapshot integrity, 8 grading systems."""

import uuid
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import SessionLocal
from app.main import app
from app.models.institution import Institution
from app.services.profile_completion_engine import (
    extract_numeric_grade_and_scale_for_storage,
    validate_grade_on_original_scale,
    validate_subject_grades,
)

client = TestClient(app)


@pytest.fixture(autouse=True)
def _local_jwt(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_PROVIDER", "local_jwt")
    monkeypatch.setattr(settings, "ALLOW_DEV_MOCK_DEFAULT_USER", False)


def _register(pathway):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": f"qa.{pathway}.{uuid.uuid4().hex[:10]}@uniglobe.edu",
            "password": "HaitiScholar!2026",
            "confirm_password": "HaitiScholar!2026",
            "first_name": "Qa",
            "last_name": "Student",
            "citizenship_country": "HT",
            "country_of_residence": "HT",
            "applicant_type": pathway,
            "accept_terms": True,
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


PERSONAL = {
    "first_name": "Lycée", "last_name": "Pétion", "date_of_birth": "2007-03-01",
    "country_code": "HT", "country_of_residence": "HT", "city": "Port-au-Prince",
}


def _fy_core(h):
    assert client.patch("/api/v1/profile/onboarding/personal_info", headers=h, json={"data": PERSONAL}).status_code == 200
    assert client.patch("/api/v1/profile/onboarding/education", headers=h, json={"data": {
        "secondary_school_name": "Lycée Alexandre Pétion", "secondary_school_country": "HT",
        "graduation_status": "currently_enrolled", "graduation_date": "2027-06-15",
        "high_school_curriculum": "Haitian Baccalauréat", "grading_scale_type": "scale_20",
        "reported_grade_value": "16.4/20"}}).status_code == 200
    assert client.patch("/api/v1/profile/onboarding/academic_interests", headers=h, json={"data": {
        "is_major_undecided": True, "intended_degree_level": "bachelors", "preferred_countries": ["CA"],
        "intended_enrollment_year": 2027, "intended_enrollment_term": "Fall 2027"}}).status_code == 200


@pytest.mark.parametrize("act_status", ["no_activities", "prefer_not_to_disclose"])
def test_first_year_reaches_100_without_activities(act_status):
    h = _register("first_year")
    _fy_core(h)
    before = client.get("/api/v1/profile/completion", headers=h).json()
    assert before["can_complete_onboarding"] is True
    assert before["overall_percentage"] == 90
    assert next(s for s in before["sections"] if s["section_key"] == "activities")["status"] == "optional"
    r = client.patch("/api/v1/profile/onboarding/activities", headers=h, json={"data": {"activities_status": act_status}})
    assert r.status_code == 200
    comp = client.get("/api/v1/profile/completion", headers=h).json()
    assert comp["overall_percentage"] == 100 and comp["activities_status"] == act_status


def test_first_year_completes_with_empty_activities_untouched():
    h = _register("first_year")
    _fy_core(h)
    done = client.post("/api/v1/profile/onboarding/complete", headers=h, json={})
    assert done.status_code == 200
    assert done.json()["profile_completion_pct"] == 100


def _tr_core(h):
    client.patch("/api/v1/profile/onboarding/personal_info", headers=h, json={"data": PERSONAL})
    enr = client.post("/api/v1/profile/enrollments", headers=h, json={
        "institution_name_manual": "Université d'État d'Haïti", "institution_country": "HT",
        "enrollment_type": "university", "is_current_institution": True})
    assert enr.status_code == 201, enr.text
    client.patch("/api/v1/profile/onboarding/academic_performance", headers=h, json={"data": {
        "grading_scale_type": "scale_4", "reported_gpa_value": "3.875", "earned_credits": 30,
        "credit_system": "semester_hours", "academic_standing": "good_standing"}})
    client.patch("/api/v1/profile/onboarding/intended_transfer", headers=h, json={"data": {
        "intended_major": "Biology", "intended_degree_level": "bachelors", "preferred_countries": ["US"],
        "intended_enrollment_year": 2027, "intended_enrollment_term": "Fall 2027"}})
    return enr.json()["id"]


@pytest.mark.parametrize("cw,expected_pct,can", [
    ("not_entered", 85, False), ("intentionally_deferred", 100, True), ("unavailable", 100, True)])
def test_transfer_coursework_states(cw, expected_pct, can):
    h = _register("transfer")
    _tr_core(h)
    if cw != "not_entered":
        assert client.patch("/api/v1/profile/onboarding/coursework", headers=h,
                            json={"data": {"coursework_entry_status": cw}}).status_code == 200
    comp = client.get("/api/v1/profile/completion", headers=h).json()
    assert comp["overall_percentage"] == expected_pct
    assert comp["can_complete_onboarding"] is can
    assert comp["coursework_entry_status"] == cw
    if cw != "not_entered":
        assert comp["credit_evaluation_ready"] is False


def test_transfer_completed_and_partial_and_gpa_precision():
    h = _register("transfer")
    enr_id = _tr_core(h)
    bad = client.patch("/api/v1/profile/onboarding/coursework", headers=h, json={"data": {"coursework_entry_status": "completed"}})
    assert bad.status_code == 400
    client.post(f"/api/v1/profile/enrollments/{enr_id}/courses", headers=h, json={"course_name": "Biologie I", "credit_hours": 3})
    comp = client.get("/api/v1/profile/completion", headers=h).json()
    assert comp["coursework_entry_status"] == "completed" and comp["credit_evaluation_ready"] is True
    client.patch("/api/v1/profile/onboarding/coursework", headers=h, json={"data": {"import_coursework_later": True}})
    assert client.get("/api/v1/profile/completion", headers=h).json()["coursework_entry_status"] == "partially_entered"
    prof = client.get("/api/v1/profile", headers=h).json()
    assert prof["transfer_profile"]["cumulative_college_gpa"] == pytest.approx(3.875)


# ---------------- Grading systems (8) ----------------
@pytest.mark.parametrize("scale,val,ok", [
    ("scale_20", "16.4", True), ("scale_20", "16.4/20", True), ("scale_20", "20.5", False),
    ("ib_subject_1_7", "6", True), ("ib_subject_1_7", "0", False), ("ib_subject_1_7", "38", False),
    ("ib_subject_1_7", "6.5", False), ("ib_diploma_45", "42", True), ("ib_diploma_45", "46", False),
    ("ib_diploma_45", "38/45", True), ("ib_subject_1_7", "38/45", False),
    ("alevel", "A*AA", True), ("alevel", "A*, A, B", True), ("alevel", "Z++", False), ("alevel", "999", False),
    ("percentage", "94.75", True), ("percentage", "94.75%", True), ("percentage", "101", False), ("percentage", "-1", False),
    ("letter", "A-", True), ("letter", "First Class", True), ("letter", "2:1", True), ("letter", "Très Bien", True),
    ("letter", "999", False), ("letter", "Z++", False),
    ("canadian_provincial", "91.5", True), ("canadian_provincial", "A", True), ("canadian_provincial", "150", False),
])
def test_grade_validation_matrix(scale, val, ok):
    assert validate_grade_on_original_scale(scale, val, None)[0] is ok


def test_other_scale_requires_label_and_never_defaults_4():
    assert validate_grade_on_original_scale("other", "5.5", None)[0] is False
    assert validate_grade_on_original_scale("other", "5.5", None, grading_scale_label="Swiss 1.0–6.0")[0] is True
    assert validate_grade_on_original_scale("other", "7", None, grading_scale_label="Swiss",
                                            education_system_details={"scale_min": 1, "scale_max": 6})[0] is False
    assert extract_numeric_grade_and_scale_for_storage("other", "5.5")[1] is None
    assert extract_numeric_grade_and_scale_for_storage("letter", "A") == (None, None)
    assert extract_numeric_grade_and_scale_for_storage("alevel", "A*AA") == (None, None)
    assert validate_grade_on_original_scale("canadian_provincial", "90", None,
                                            education_system_details={"province": "XX"})[0] is False


def test_subject_grades_kept_separate():
    ok, _, cleaned = validate_subject_grades("ib_diploma_45", [{"subject": "Biology HL", "grade": "7"}])
    assert ok and cleaned[0]["scale"] == "ib_subject_1_7"
    assert validate_subject_grades("ib_diploma_45", [{"subject": "Math", "grade": "8"}])[0] is False
    assert validate_subject_grades("alevel", [{"subject": "Physics", "grade": "A*"}])[0] is True


def test_api_round_trip_ib_alevel_other_percentage():
    h = _register("first_year")
    _fy_core(h)
    def put(d):
        return client.patch("/api/v1/profile/onboarding/education", headers=h, json={"data": d})
    r = put({"grading_scale_type": "ib_diploma_45", "reported_grade_value": "42",
             "subject_grades": [{"subject": "Chemistry HL", "grade": "7"}]})
    fy = r.json()["first_year_profile"]
    assert fy["secondary_gpa"] == 42 and fy["secondary_gpa_scale"] == 45 and fy["subject_grades"][0]["grade"] == "7"
    assert fy["grade_verification_status"] == "self_reported"
    assert put({"grading_scale_type": "ib_subject_1_7", "reported_grade_value": "38"}).status_code == 400
    r = put({"grading_scale_type": "alevel", "reported_grade_value": "A*AA"})
    assert r.json()["first_year_profile"]["secondary_gpa"] is None
    assert r.json()["first_year_profile"]["secondary_gpa_scale"] is None
    assert put({"grading_scale_type": "other", "grading_scale_label": None, "reported_grade_value": "5.5"}).status_code == 400
    r = put({"grading_scale_type": "other", "grading_scale_label": "Swiss 1.0–6.0", "reported_grade_value": "5.5"})
    assert r.status_code == 200 and r.json()["first_year_profile"]["secondary_gpa_scale"] is None
    r = put({"grading_scale_type": "percentage", "reported_grade_value": "94.755"})
    assert r.json()["first_year_profile"]["secondary_gpa"] == pytest.approx(94.755)


# ---------------- Snapshot integrity ----------------
def _first_year_insts(n):
    db = SessionLocal()
    try:
        return [str(i.id) for i in db.query(Institution).filter(
            Institution.is_published == True, Institution.accepts_first_year == True).limit(n).all()]  # noqa: E712
    finally:
        db.close()


def test_snapshot_history_isolation_and_submitted_lock_everywhere():
    h = _register("first_year")
    _fy_core(h)
    a, b, c = [client.post("/api/v1/applications", headers=h, json={"institution_id": i}).json()["id"]
               for i in _first_year_insts(3)]
    for app_id in (a, b, c):
        assert client.post(f"/api/v1/applications/{app_id}/approve-profile-snapshot", headers=h,
                           json={"confirm_approval": True}).status_code == 200
    client.patch("/api/v1/profile/onboarding/personal_info", headers=h, json={"data": {"city": "Jacmel"}})
    re_a = client.post(f"/api/v1/applications/{a}/approve-profile-snapshot", headers=h, json={"confirm_approval": True}).json()
    assert re_a["snapshot_history_count"] == 1
    assert re_a["snapshot_history"][0]["snapshot"]["personal_info"]["city"] == "Port-au-Prince"
    snap_b = client.get(f"/api/v1/applications/{b}/profile-snapshot", headers=h).json()
    assert snap_b["approved_snapshot"]["personal_info"]["city"] == "Port-au-Prince"

    # External self-report safeguards on C
    assert client.post(f"/api/v1/applications/{c}/report-submission", headers=h, json={}).status_code == 400
    assert client.post(f"/api/v1/applications/{c}/report-submission", headers=h,
                       json={"confirm_snapshot_lock": False, "note": "x"}).status_code == 400
    r1 = client.post(f"/api/v1/applications/{c}/report-submission", headers=h, json={"confirm_snapshot_lock": True})
    assert r1.status_code == 200 and r1.json()["status"] == "student_reported_submitted"
    r2 = client.post(f"/api/v1/applications/{c}/report-submission", headers=h, json={"confirm_snapshot_lock": True})
    assert r2.json()["student_reported_submitted_at"] == r1.json()["student_reported_submitted_at"]

    req_id = str(uuid.uuid4())
    blocked = [
        client.post(f"/api/v1/applications/{c}/approve-profile-snapshot", headers=h, json={"confirm_approval": True}),
        client.post(f"/api/v1/applications/{c}/refresh-checklist", headers=h),
        client.post(f"/api/v1/applications/{c}/requirements/{req_id}?item_status=completed", headers=h),
        client.post(f"/api/v1/applications/{c}/status", headers=h, json={"status": "preparing"}),
        client.post(f"/api/v1/applications/{c}/builder/confirm-review", headers=h, json={"confirm_answers_accurate": True}),
        client.post("/api/v1/workspace/essays", headers=h, json={"application_id": c, "title": "Late", "essay_type": "personal_statement"}),
        client.put("/api/v1/workspace/questions/respond", headers=h, json={"question_key": "q", "application_id": c, "response_text": "x"}),
    ]
    for resp in blocked:
        assert resp.status_code == 409, resp.text
    assert client.post("/api/v1/applications", headers=h, json={"institution_id": _first_year_insts(3)[2],
                       "intended_major": "Changed"}).status_code == 409
    # Draft B remains editable
    assert client.post(f"/api/v1/applications/{b}/status", headers=h, json={"status": "preparing"}).status_code == 200


def _admin_headers():
    from app.core.password_auth import create_access_token
    from app.models.user import User

    db = SessionLocal()
    try:
        ext_id = f"local_admin_{uuid.uuid4().hex[:10]}"
        email = f"admin.qa.{uuid.uuid4().hex[:8]}@uniglobe.edu"
        u = User(
            external_auth_id=ext_id,
            email=email,
            role="admin",
        )
        db.add(u)
        db.commit()
        tok = create_access_token(external_auth_id=ext_id, email=email, role="admin")
        return {"Authorization": f"Bearer {tok}"}
    finally:
        db.close()


def test_admin_reopen_only_unverified_self_reports():
    h = _register("first_year")
    _fy_core(h)
    app_id = client.post("/api/v1/applications", headers=h, json={"institution_id": _first_year_insts(1)[0]}).json()["id"]
    client.post(f"/api/v1/applications/{app_id}/report-submission", headers=h, json={"confirm_snapshot_lock": True})
    admin = _admin_headers()
    assert client.post(f"/api/v1/admin/applications/{app_id}/reopen-erroneous-self-report", headers=h,
                       json={"reason": "student mistake here"}).status_code in (401, 403)
    assert client.post(f"/api/v1/admin/applications/{app_id}/reopen-erroneous-self-report", headers=admin,
                       json={"reason": "short"}).status_code == 400
    ok = client.post(f"/api/v1/admin/applications/{app_id}/reopen-erroneous-self-report", headers=admin,
                     json={"reason": "Student clicked report by mistake before submitting."})
    assert ok.status_code == 200, ok.text
    assert ok.json()["status"] in ("ready_to_apply", "redirected_to_external_portal")
    snap = client.get(f"/api/v1/applications/{app_id}/profile-snapshot", headers=h).json()
    assert snap["is_locked"] is False
    assert snap["snapshot_history"][-1]["event"] == "admin_reopened_erroneous_self_report"

    db = SessionLocal()
    try:
        from app.models.application import Application
        row = db.query(Application).filter(Application.id == uuid.UUID(app_id)).first()
        row.status = "submission_confirmed"
        row.profile_snapshot_locked = True
        db.commit()
    finally:
        db.close()
    assert client.post(f"/api/v1/admin/applications/{app_id}/reopen-erroneous-self-report", headers=admin,
                       json={"reason": "Attempt to reopen confirmed submission."}).status_code == 409


def test_phase5_document_upload_fail_closed_gates_and_evidence_versioning(monkeypatch):
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "qa_remediation_production_test_secret_key_32chars_ok")
    h = _register("first_year")
    _fy_core(h)
    app_id = client.post("/api/v1/applications", headers=h, json={"institution_id": _first_year_insts(1)[0]}).json()["id"]

    # 1. Production with ENABLE_DOCUMENT_UPLOADS=False or local storage fails closed (HTTP 503)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "ENABLE_DOCUMENT_UPLOADS", False)
    st_off = client.get("/api/v1/documents/vault-status", headers=h).json()
    assert st_off["uploads_enabled"] is False
    assert "ENABLE_DOCUMENT_UPLOADS=true" in st_off["missing_configuration"]
    assert (
        client.post(
            "/api/v1/documents/upload-authorization",
            headers=h,
            json={"filename": "transcript.pdf", "content_type": "application/pdf", "size_bytes": 2048, "document_category": "high_school_transcript"},
        ).status_code
        == 503
    )

    # Even if ENABLE_DOCUMENT_UPLOADS=True in production, local storage or missing R2/S3 credentials or non-clamav scanner fails closed!
    monkeypatch.setattr(settings, "ENABLE_DOCUMENT_UPLOADS", True)
    monkeypatch.setattr(settings, "STORAGE_PROVIDER", "local")
    monkeypatch.setattr(settings, "SCANNER_BACKEND", "heuristic")
    st_misconf = client.get("/api/v1/documents/vault-status", headers=h).json()
    assert st_misconf["uploads_enabled"] is False
    assert any("STORAGE_PROVIDER" in m for m in st_misconf["missing_configuration"])
    assert "SCANNER_BACKEND=clamav" in st_misconf["missing_configuration"]

    # 2. Local development upload on /evidence records DocumentVersion(v1) and locks snapshot when transitioning to student_reported_submitted
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "ENABLE_DOCUMENT_UPLOADS", True)
    monkeypatch.setattr(settings, "STORAGE_PROVIDER", "local")
    monkeypatch.setattr(settings, "SCANNER_BACKEND", "heuristic")
    ev = client.post(
        f"/api/v1/applications/{app_id}/evidence",
        headers=h,
        data={"evidence_type": "confirmation_email", "external_confirmation_number": "EV-QA-900"},
        files={"file": ("confirm.txt", b"University portal submission receipt EV-QA-900", "text/plain")},
    )
    assert ev.status_code == 201, ev.text
    doc_id = ev.json()["document_id"]
    doc_detail = client.get(f"/api/v1/documents/{doc_id}", headers=h).json()
    assert doc_detail["current_version_number"] == 1
    assert len(doc_detail["versions"]) == 1
    snap_after = client.get(f"/api/v1/applications/{app_id}/profile-snapshot", headers=h).json()
    assert snap_after["is_locked"] is True

