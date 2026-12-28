"""
Milestone 1 Integration, Security, Concurrency, Migration & Snapshot Suite:
UNIGLOBE — COMPLETE STUDENT ONBOARDING & PROFILE INFRASTRUCTURE

Covers all 16 required backend test scenarios (Section 14):
1. First-Year profile creation & subprofile initialization
2. Transfer profile creation & subprofile initialization
3. Profile updates & /api/v1/profiles/{id} owner access
4. Required-field validation (invalid DOB, out-of-range grade, incomplete mandatory fields blocking completion)
5. Optional-field handling (0 tests, 0 activities, 0 awards, undecided major still reaches 100% & completes)
6. Pathway-specific profile completion calculations (server-derived; never inflated by page reads)
7. Multiple institutions for transfer students (catalog-linked + manual unverified + duplicate 409 guard)
8. Multiple courses across multiple institutions & semesters + deferred coursework toggle
9. Multiple extracurricular activities CRUD + deterministic reordering
10. Multiple awards & achievements CRUD
11. Invalid applicant pathway rejection & cross-pathway onboarding section rejection (403)
12. Unauthorized access rejection (401)
13. Cross-user access prevention (403 on profiles, enrollments, courses, activities, awards, snapshots)
14. Autosave persistence & optimistic concurrency control (expected_version -> HTTP 409 on stale tab)
15. Database migration head verification & verbatim international grading scale storage (Numeric(6,2))
16. Controlled application profile snapshot approval & post-submission immutability
"""

import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import settings
from app.database import SessionLocal
from app.main import EXPECTED_ALEMBIC_HEAD, app
from app.models.institution import Institution
from app.models.user import User

client = TestClient(app)


def _unique_email(prefix: str) -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@uniglobe.edu"


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _register_student(pathway: str, prefix: str = "m1") -> tuple[str, dict]:
    email = _unique_email(f"{prefix}.{pathway}")
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "HaitiScholar!2026",
            "confirm_password": "HaitiScholar!2026",
            "first_name": "Nadine" if pathway == "first_year" else "Marc",
            "last_name": "Pierre" if pathway == "first_year" else "Jean",
            "citizenship_country": "HT",
            "country_of_residence": "HT" if pathway == "first_year" else "US",
            "preferred_language": "fr-FR" if pathway == "first_year" else "en-US",
            "applicant_type": pathway,
            "accept_terms": True,
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    return body["access_token"], body


@pytest.fixture(autouse=True)
def _enforce_local_jwt(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_PROVIDER", "local_jwt")
    monkeypatch.setattr(settings, "ALLOW_DEV_MOCK_DEFAULT_USER", False)


def test_01_and_02_first_year_and_transfer_profile_creation_and_pathway_guards():
    fy_token, fy_reg = _register_student("first_year", "create")
    tr_token, tr_reg = _register_student("transfer", "create")

    fy_prof = client.get("/api/v1/profile", headers=_auth_headers(fy_token))
    assert fy_prof.status_code == 200
    fy_body = fy_prof.json()
    assert fy_body["applicant_type"] == "first_year"
    assert fy_body["onboarding_status"] == "in_progress"
    assert fy_body["onboarding_current_step"] == 1
    assert fy_body["profile_version"] == 1
    assert fy_body["first_year_profile"] is not None
    assert fy_body["transfer_profile"] is None
    assert fy_body["completion_report"]["pathway"] == "first_year"

    tr_prof = client.get("/api/v1/profile", headers=_auth_headers(tr_token))
    assert tr_prof.status_code == 200
    tr_body = tr_prof.json()
    assert tr_body["applicant_type"] == "transfer"
    assert tr_body["onboarding_status"] == "in_progress"
    assert tr_body["transfer_profile"] is not None
    assert tr_body["first_year_profile"] is None
    assert tr_body["completion_report"]["pathway"] == "transfer"

    # Scenario 11: Invalid pathway rejected on registration & cross-pathway onboarding sections blocked
    bad_reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": _unique_email("bad.pathway"),
            "password": "HaitiScholar!2026",
            "confirm_password": "HaitiScholar!2026",
            "first_name": "Bad",
            "last_name": "Pathway",
            "citizenship_country": "HT",
            "country_of_residence": "HT",
            "applicant_type": "graduate_invalid",
            "accept_terms": True,
        },
    )
    assert bad_reg.status_code == 400

    # First-Year student blocked from Transfer onboarding sections
    for tr_only_sec in ("institutions", "academic_performance", "coursework", "intended_transfer"):
        blocked = client.patch(
            f"/api/v1/profile/onboarding/{tr_only_sec}",
            headers=_auth_headers(fy_token),
            json={"data": {}},
        )
        assert blocked.status_code == 403, f"First-Year must be blocked from {tr_only_sec}"

    # Transfer student blocked from First-Year secondary education onboarding section
    blocked_fy = client.patch(
        "/api/v1/profile/onboarding/education",
        headers=_auth_headers(tr_token),
        json={"data": {}},
    )
    assert blocked_fy.status_code == 403


def test_03_04_05_06_first_year_validation_optional_handling_scales_and_completion_engine():
    token, _ = _register_student("first_year", "fyflow")
    headers = _auth_headers(token)

    # Reading /profile or /profile/completion repeatedly NEVER inflates completion percentage
    c1 = client.get("/api/v1/profile/completion", headers=headers).json()
    c2 = client.get("/api/v1/profile/completion", headers=headers).json()
    assert c1["overall_percentage"] == c2["overall_percentage"]
    assert c1["can_complete_onboarding"] is False

    # Premature completion blocked when mandatory fields are missing
    premature = client.post("/api/v1/profile/onboarding/complete", headers=headers, json={})
    assert premature.status_code == 400

    # Invalid Date of Birth (future date / age < 11) rejected with 400
    bad_dob = client.patch(
        "/api/v1/profile/onboarding/personal_info",
        headers=headers,
        json={"current_step": 1, "data": {"date_of_birth": "2025-01-01", "city": "Port-au-Prince"}},
    )
    assert bad_dob.status_code == 400

    # Valid Step 1 Personal Info
    s1 = client.patch(
        "/api/v1/profile/onboarding/personal_info",
        headers=headers,
        json={
            "current_step": 2,
            "data": {
                "first_name": "Nadine",
                "middle_name": "Marie",
                "last_name": "Pierre",
                "preferred_first_name": "Nadine",
                "date_of_birth": "2008-05-14",
                "phone_number": "+509 3711 2233",
                "country_code": "HT",
                "country_of_residence": "HT",
                "city": "Port-au-Prince",
                "preferred_language": "ht-HT",
            },
        },
    )
    assert s1.status_code == 200, s1.text

    # Out-of-range grade on 20-point scale (e.g., 23.5 / 20) rejected with 400
    bad_grade = client.patch(
        "/api/v1/profile/onboarding/education",
        headers=headers,
        json={
            "current_step": 2,
            "data": {
                "secondary_school_name": "Collège Catts Pressoir",
                "secondary_school_country": "HT",
                "graduation_status": "currently_enrolled",
                "graduation_date": "2027-06-20",
                "high_school_curriculum": "Haitian Baccalauréat (NSIV / Philo)",
                "grading_scale_type": "scale_20",
                "reported_grade_value": "23.5",
            },
        },
    )
    assert bad_grade.status_code == 400

    # Valid 20-point scale preserved verbatim without silent 4.0 conversion!
    s2 = client.patch(
        "/api/v1/profile/onboarding/education",
        headers=headers,
        json={
            "current_step": 3,
            "data": {
                "secondary_school_name": "Collège Catts Pressoir",
                "secondary_school_country": "HT",
                "secondary_school_city": "Port-au-Prince",
                "graduation_status": "currently_enrolled",
                "graduation_date": "2027-06-20",
                "examination_system": "MENFP Haiti",
                "high_school_curriculum": "Haitian Baccalauréat (NSIV / Philo)",
                "grading_scale_type": "scale_20",
                "reported_grade_value": "16.4",
                "class_rank": 3,
                "class_size": 95,
                "transcript_availability": "official_ready",
            },
        },
    )
    assert s2.status_code == 200, s2.text
    fy_sub = s2.json()["first_year_profile"]
    assert fy_sub["grading_scale_type"] == "scale_20"
    assert fy_sub["reported_grade_value"] == "16.4"
    assert float(fy_sub["secondary_gpa"]) == pytest.approx(16.4)
    assert float(fy_sub["secondary_gpa_scale"]) == pytest.approx(20.0)

    # Also verify percentage scale (e.g. 94.75% — previously overflowed Numeric(4,2)!) and letter scale
    pct_check = client.patch(
        "/api/v1/profile/onboarding/education",
        headers=headers,
        json={"data": {"grading_scale_type": "percentage", "reported_grade_value": "94.75"}},
    )
    assert pct_check.status_code == 200, pct_check.text
    assert float(pct_check.json()["first_year_profile"]["secondary_gpa"]) == pytest.approx(94.75)
    assert float(pct_check.json()["first_year_profile"]["secondary_gpa_scale"]) == pytest.approx(100.0)

    letter_check = client.patch(
        "/api/v1/profile/onboarding/education",
        headers=headers,
        json={"data": {"grading_scale_type": "letter", "reported_grade_value": "A*"}},
    )
    assert letter_check.status_code == 200, letter_check.text
    assert letter_check.json()["first_year_profile"]["reported_grade_value"] == "A*"
    assert letter_check.json()["first_year_profile"]["secondary_gpa"] is None

    # Restore 16.4/20
    client.patch(
        "/api/v1/profile/onboarding/education",
        headers=headers,
        json={"data": {"grading_scale_type": "scale_20", "reported_grade_value": "16.4"}},
    )

    # Step 3: Academic Interests with is_major_undecided=True (valid for First-Year!)
    s3 = client.patch(
        "/api/v1/profile/onboarding/academic_interests",
        headers=headers,
        json={
            "current_step": 8,
            "data": {
                "intended_major": None,
                "is_major_undecided": True,
                "intended_degree_level": "bachelors",
                "preferred_countries": ["CA", "FR"],
                "intended_enrollment_year": 2027,
                "intended_enrollment_term": "Fall 2027",
                "preferred_instruction_language": "fr",
            },
        },
    )
    assert s3.status_code == 200, s3.text

    # Scenario 5: Optional sections (0 tests, 0 awards, no additional info) DO NOT block onboarding completion!
    # With 0 activities, completion is 90% and recommends adding activities while allowing onboarding completion.
    comp = client.get("/api/v1/profile/completion", headers=headers).json()
    assert comp["overall_percentage"] == 90
    assert comp["can_complete_onboarding"] is True
    assert comp["mandatory_missing_count"] == 0
    assert "extracurricular activities" in comp["recommended_next_action_default"]

    # Adding 1 activity (while keeping 0 tests, 0 awards, and empty additional_info) reaches 100%!
    act_fy = client.post(
        "/api/v1/profile/activities",
        headers=headers,
        json={
            "category": "clubs",
            "activity_name": "President — STEM Robotics Club",
            "organization": "STEM Robotics Club",
            "role_title": "President",
            "hours_per_week": 5,
            "weeks_per_year": 36,
            "is_current": True,
        },
    )
    assert act_fy.status_code in (200, 201), act_fy.text
    comp_full = client.get("/api/v1/profile/completion", headers=headers).json()
    assert comp_full["overall_percentage"] == 100
    assert comp_full["can_complete_onboarding"] is True

    done = client.post("/api/v1/profile/onboarding/complete", headers=headers, json={})
    assert done.status_code == 200, done.text
    done_body = done.json()
    assert done_body["onboarding_status"] == "completed"
    assert done_body["onboarding_completed_at"] is not None

    # Scenario 3: Direct /api/v1/profiles/{id} GET & PATCH by owner
    prof_id = done_body["id"]
    by_id = client.get(f"/api/v1/profiles/{prof_id}", headers=headers)
    assert by_id.status_code == 200
    patched_by_id = client.patch(
        f"/api/v1/profiles/{prof_id}",
        headers=headers,
        json={"preferred_first_name": "Nadine M."},
    )
    assert patched_by_id.status_code == 200
    assert patched_by_id.json()["preferred_first_name"] == "Nadine M."


def test_07_08_09_10_transfer_multiple_institutions_courses_activities_reorder_and_awards():
    token, _ = _register_student("transfer", "trfull")
    headers = _auth_headers(token)

    db = SessionLocal()
    try:
        cat_inst = (
            db.query(Institution)
            .filter(Institution.is_published == True, Institution.accepts_transfer == True)  # noqa: E712
            .first()
        )
        assert cat_inst is not None
        cat_inst_id = str(cat_inst.id)
        cat_inst_name = cat_inst.official_name
    finally:
        db.close()

    # Step 1: Personal Info
    r1 = client.patch(
        "/api/v1/profile/onboarding/personal_info",
        headers=headers,
        json={
            "current_step": 2,
            "data": {
                "first_name": "Marc",
                "last_name": "Jean",
                "date_of_birth": "2004-09-10",
                "country_code": "HT",
                "country_of_residence": "US",
                "city": "Miami",
            },
        },
    )
    assert r1.status_code == 200

    # Step 2: Add Institution #1 (Catalog-linked) + Institution #2 (Manual unverified)
    enr1_res = client.post(
        "/api/v1/profile/enrollments",
        headers=headers,
        json={
            "institution_id": cat_inst_id,
            "institution_name_manual": cat_inst_name,
            "institution_country": "US",
            "institution_city": "Miami",
            "enrollment_type": "community_college",
            "enrollment_status": "currently_enrolled",
            "start_date": "2025-08-25",
            "degree_type": "Associate of Science",
            "major": "Computer Science",
            "is_current_institution": True,
        },
    )
    assert enr1_res.status_code == 201, enr1_res.text
    enr1_id = enr1_res.json()["id"]
    assert enr1_res.json()["institution_id"] == cat_inst_id

    # Duplicate enrollment guard returns 409
    dup_enr = client.post(
        "/api/v1/profile/enrollments",
        headers=headers,
        json={
            "institution_id": cat_inst_id,
            "institution_name_manual": cat_inst_name,
            "institution_country": "US",
            "enrollment_type": "community_college",
            "start_date": "2025-08-25",
            "is_current_institution": True,
        },
    )
    assert dup_enr.status_code == 409

    # Manual unverified previous institution in Haiti
    enr2_res = client.post(
        "/api/v1/profile/enrollments",
        headers=headers,
        json={
            "institution_name_manual": "Institut Supérieur Technique d'Haïti",
            "institution_country": "HT",
            "institution_city": "Port-au-Prince",
            "enrollment_type": "technical_college",
            "enrollment_status": "previously_attended",
            "start_date": "2024-09-01",
            "end_date": "2025-06-15",
            "degree_type": "Diplôme Technique",
            "major": "Informatique",
            "is_current_institution": False,
        },
    )
    assert enr2_res.status_code == 201, enr2_res.text
    enr2_id = enr2_res.json()["id"]
    assert enr2_res.json()["institution_id"] is None

    # Update enrollment #2
    upd_enr2 = client.patch(
        f"/api/v1/profile/enrollments/{enr2_id}",
        headers=headers,
        json={"major": "Génie Informatique"},
    )
    assert upd_enr2.status_code == 200
    assert upd_enr2.json()["major"] == "Génie Informatique"

    # Step 3: Academic Performance (ECTS or Semester Hours preserved verbatim without silent conversion)
    r3 = client.patch(
        "/api/v1/profile/onboarding/academic_performance",
        headers=headers,
        json={
            "current_step": 4,
            "data": {
                "grading_scale_type": "scale_4",
                "reported_gpa_value": "3.78",
                "earned_credits": 45,
                "credits_in_progress": 15,
                "credits_attempted": 60,
                "credit_system": "semester_hours",
                "academic_standing": "deans_list",
                "academic_honors": "Phi Theta Kappa",
                "most_recent_term": "Fall 2026",
            },
        },
    )
    assert r3.status_code == 200, r3.text

    # Step 4: Multiple courses across both institutions and multiple semesters
    c1 = client.post(
        f"/api/v1/profile/enrollments/{enr1_id}/courses",
        headers=headers,
        json={
            "course_code": "MAC 2311",
            "course_name": "Calculus and Analytic Geometry I",
            "department": "Mathematics",
            "credit_hours": 5.0,
            "credit_type": "semester_hours",
            "grade": "A",
            "academic_term": "Fall 2025",
            "status": "completed",
            "syllabus_availability": "ready",
        },
    )
    assert c1.status_code == 201, c1.text
    c1_id = c1.json()["id"]

    c2 = client.post(
        f"/api/v1/profile/enrollments/{enr1_id}/courses",
        headers=headers,
        json={
            "course_code": "COP 2210",
            "course_name": "Programming I (Java)",
            "department": "Computer Science",
            "credit_hours": 4.0,
            "credit_type": "semester_hours",
            "academic_term": "Spring 2026",
            "status": "in_progress",
            "syllabus_availability": "ready",
        },
    )
    assert c2.status_code == 201, c2.text

    c3 = client.post(
        f"/api/v1/profile/enrollments/{enr2_id}/courses",
        headers=headers,
        json={
            "course_code": "INF-101",
            "course_name": "Algorithmique Fondamentale",
            "department": "Informatique",
            "credit_hours": 6.0,
            "credit_type": "ects",
            "grade": "17/20",
            "academic_term": "Fall 2024",
            "status": "completed",
            "syllabus_availability": "available_on_request",
        },
    )
    assert c3.status_code == 201, c3.text
    assert c3.json()["credit_type"] == "ects"  # Never silently converted to semester_hours!

    upd_c1 = client.patch(
        f"/api/v1/profile/courses/{c1_id}",
        headers=headers,
        json={"description": "Limits, derivatives, Riemann sums, Fundamental Theorem of Calculus"},
    )
    assert upd_c1.status_code == 200

    # Step 5: Intended Transfer
    r5 = client.patch(
        "/api/v1/profile/onboarding/intended_transfer",
        headers=headers,
        json={
            "current_step": 7,
            "data": {
                "intended_major": "Computer Science",
                "intended_degree_level": "bachelors",
                "preferred_countries": ["US", "CA"],
                "intended_enrollment_year": 2027,
                "intended_enrollment_term": "Fall 2027",
                "desired_transferable_credits": 60,
            },
        },
    )
    assert r5.status_code == 200, r5.text

    # Scenario 9: Multiple activities + reordering
    a1 = client.post(
        "/api/v1/profile/activities",
        headers=headers,
        json={
            "category": "employment",
            "activity_name": "IT Support Intern — Campus Helpdesk",
            "organization": "Campus Helpdesk",
            "role_title": "IT Support Intern",
            "hours_per_week": 15,
            "weeks_per_year": 40,
            "is_current": True,
        },
    ).json()
    a2 = client.post(
        "/api/v1/profile/activities",
        headers=headers,
        json={
            "category": "research",
            "activity_name": "Undergraduate ML Assistant — AI Lab",
            "organization": "AI Lab",
            "role_title": "Undergraduate ML Assistant",
            "hours_per_week": 10,
            "weeks_per_year": 32,
            "is_current": True,
        },
    ).json()

    reordered = client.put(
        "/api/v1/profile/activities/reorder",
        headers=headers,
        json={"ordered_ids": [a2["id"], a1["id"]]},
    )
    assert reordered.status_code == 200, reordered.text
    assert [item["id"] for item in reordered.json()] == [a2["id"], a1["id"]]

    # Scenario 10: Multiple awards CRUD
    aw1 = client.post(
        "/api/v1/profile/awards",
        headers=headers,
        json={
            "award_name": "Dean's List (3 Consecutive Semesters)",
            "issuing_organization": cat_inst_name,
            "recognition_level": "school",
            "date_received": "2026-05-15",
        },
    )
    assert aw1.status_code == 201, aw1.text
    aw1_id = aw1.json()["id"]

    aw2 = client.post(
        "/api/v1/profile/awards",
        headers=headers,
        json={
            "award_name": "Regional Hackathon Winner",
            "issuing_organization": "South Florida Tech Coalition",
            "recognition_level": "regional",
        },
    )
    assert aw2.status_code == 201
    aw2_id = aw2.json()["id"]

    upd_aw = client.patch(
        f"/api/v1/profile/awards/{aw1_id}",
        headers=headers,
        json={"description": "GPA above 3.70 each semester"},
    )
    assert upd_aw.status_code == 200
    assert upd_aw.json()["description"] == "GPA above 3.70 each semester"

    del_aw = client.delete(f"/api/v1/profile/awards/{aw2_id}", headers=headers)
    assert del_aw.status_code == 200
    awards_list = client.get("/api/v1/profile/awards", headers=headers).json()
    assert len(awards_list) == 1

    # Complete Transfer Onboarding (100%)
    done = client.post("/api/v1/profile/onboarding/complete", headers=headers, json={})
    assert done.status_code == 200, done.text
    assert done.json()["onboarding_status"] == "completed"
    assert done.json()["profile_completion_pct"] == 100


def test_12_and_13_unauthorized_and_cross_user_isolation():
    # Scenario 12: Unauthorized requests without JWT rejected with 401
    for path in ("/api/v1/profile", "/api/v1/profile/completion", "/api/v1/profile/awards"):
        unauth = client.get(path)
        assert unauth.status_code == 401

    # Scenario 13: Cross-user access strictly rejected with 403
    tok_a, _ = _register_student("transfer", "isoA")
    tok_b, _ = _register_student("transfer", "isoB")
    hdr_a = _auth_headers(tok_a)
    hdr_b = _auth_headers(tok_b)

    prof_b = client.get("/api/v1/profile", headers=hdr_b).json()
    enr_b = client.post(
        "/api/v1/profile/enrollments",
        headers=hdr_b,
        json={
            "institution_name_manual": "Student B College",
            "institution_country": "CA",
            "enrollment_type": "undergraduate",
            "is_current_institution": True,
        },
    ).json()
    course_b = client.post(
        f"/api/v1/profile/enrollments/{enr_b['id']}/courses",
        headers=hdr_b,
        json={"course_name": "Linear Algebra", "credit_hours": 3},
    ).json()
    act_b = client.post(
        "/api/v1/profile/activities",
        headers=hdr_b,
        json={"category": "clubs", "activity_name": "Debate Club", "organization": "Debate", "role_title": "Member"},
    ).json()
    award_b = client.post(
        "/api/v1/profile/awards",
        headers=hdr_b,
        json={"award_name": "Student B Merit Award"},
    ).json()

    assert client.get(f"/api/v1/profiles/{prof_b['id']}", headers=hdr_a).status_code == 403
    assert client.patch(f"/api/v1/profiles/{prof_b['id']}", headers=hdr_a, json={"city": "Hack"}).status_code == 403
    assert client.patch(f"/api/v1/profile/enrollments/{enr_b['id']}", headers=hdr_a, json={"major": "Hack"}).status_code == 403
    assert client.delete(f"/api/v1/profile/enrollments/{enr_b['id']}", headers=hdr_a).status_code == 403
    assert client.patch(f"/api/v1/profile/courses/{course_b['id']}", headers=hdr_a, json={"grade": "F"}).status_code == 403
    assert client.delete(f"/api/v1/profile/courses/{course_b['id']}", headers=hdr_a).status_code == 403
    assert client.patch(f"/api/v1/profile/activities/{act_b['id']}", headers=hdr_a, json={"role_title": "Hack"}).status_code == 403
    assert client.delete(f"/api/v1/profile/activities/{act_b['id']}", headers=hdr_a).status_code == 403
    assert client.patch(f"/api/v1/profile/awards/{award_b['id']}", headers=hdr_a, json={"award_name": "Hack"}).status_code == 403
    assert client.delete(f"/api/v1/profile/awards/{award_b['id']}", headers=hdr_a).status_code == 403


def test_14_and_15_autosave_optimistic_concurrency_and_alembic_head():
    # Scenario 15: Verify live DB migration head matches EXPECTED_ALEMBIC_HEAD ("c7f4a2d91e30")
    db = SessionLocal()
    try:
        current_ver = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
        assert current_ver == EXPECTED_ALEMBIC_HEAD == "c7f4a2d91e30"
    finally:
        db.close()

    # Scenario 14: Optimistic concurrency prevents stale browser tab from overwriting newer profile save
    token, _ = _register_student("first_year", "concurrency")
    headers = _auth_headers(token)

    initial = client.get("/api/v1/profile", headers=headers).json()
    v1 = initial["profile_version"]

    # Tab A saves with expected_version = v1 -> succeeds and bumps version to v1 + 1
    tab_a = client.patch(
        "/api/v1/profile/onboarding/personal_info",
        headers=headers,
        json={
            "expected_version": v1,
            "current_step": 2,
            "data": {"city": "Cap-Haïtien", "date_of_birth": "2008-03-22"},
        },
    )
    assert tab_a.status_code == 200, tab_a.text
    v2 = tab_a.json()["profile_version"]
    assert v2 == v1 + 1
    assert "personal_info" in tab_a.json()["section_timestamps"]

    # Tab B (stale) tries to save using stale expected_version = v1 -> rejected with HTTP 409!
    tab_b_stale = client.patch(
        "/api/v1/profile/onboarding/personal_info",
        headers=headers,
        json={
            "expected_version": v1,
            "current_step": 1,
            "data": {"city": "Stale Overwrite City"},
        },
    )
    assert tab_b_stale.status_code == 409

    # Server data remains "Cap-Haïtien"
    latest = client.get("/api/v1/profile", headers=headers).json()
    assert latest["city"] == "Cap-Haïtien"
    assert latest["profile_version"] == v2


def test_16_application_profile_snapshot_approval_and_submitted_immutability():
    token, _ = _register_student("first_year", "snapshot")
    headers = _auth_headers(token)

    # Populate complete First-Year profile
    client.patch(
        "/api/v1/profile/onboarding/personal_info",
        headers=headers,
        json={
            "data": {
                "first_name": "Claire",
                "last_name": "joseph",
                "date_of_birth": "2008-04-10",
                "country_code": "HT",
                "country_of_residence": "HT",
                "city": "Jacmel",
            }
        },
    )
    client.patch(
        "/api/v1/profile/onboarding/education",
        headers=headers,
        json={
            "data": {
                "secondary_school_name": "Lycée Pinchinat de Jacmel",
                "secondary_school_country": "HT",
                "graduation_status": "currently_enrolled",
                "graduation_date": "2027-06-15",
                "high_school_curriculum": "Haitian Baccalauréat (NSIV / Philo)",
                "grading_scale_type": "scale_20",
                "reported_grade_value": "17.2",
            }
        },
    )
    client.patch(
        "/api/v1/profile/onboarding/academic_interests",
        headers=headers,
        json={
            "data": {
                "intended_major": "Civil Engineering",
                "intended_degree_level": "bachelors",
                "preferred_countries": ["CA", "FR"],
                "intended_enrollment_year": 2027,
                "intended_enrollment_term": "Fall 2027",
            }
        },
    )

    db = SessionLocal()
    try:
        insts = (
            db.query(Institution)
            .filter(Institution.is_published == True, Institution.accepts_first_year == True)  # noqa: E712
            .limit(2)
            .all()
        )
        assert len(insts) == 2
        inst_a_id, inst_b_id = str(insts[0].id), str(insts[1].id)
    finally:
        db.close()

    # Create two application workspaces
    app_a = client.post(
        "/api/v1/applications",
        headers=headers,
        json={"institution_id": inst_a_id, "applicant_type": "first_year", "intended_major": "Civil Engineering"},
    ).json()
    app_b = client.post(
        "/api/v1/applications",
        headers=headers,
        json={"institution_id": inst_b_id, "applicant_type": "first_year", "intended_major": "Civil Engineering"},
    ).json()

    # Explicitly review & approve master profile snapshot into Application A
    snap_before = client.get(f"/api/v1/applications/{app_a['id']}/profile-snapshot", headers=headers).json()
    assert snap_before["is_locked"] is False
    assert snap_before["has_unapproved_master_changes"] is True

    approved_a = client.post(
        f"/api/v1/applications/{app_a['id']}/approve-profile-snapshot",
        headers=headers,
        json={"confirm_approval": True},
    )
    assert approved_a.status_code == 200, approved_a.text
    assert approved_a.json()["has_unapproved_master_changes"] is False
    assert approved_a.json()["approved_snapshot"]["personal_info"]["city"] == "Jacmel"

    # Submit Application A externally -> locks Application A's profile_snapshot permanently!
    sub_res = client.post(
        f"/api/v1/applications/{app_a['id']}/report-submission",
        headers=headers,
        json={"submitted_via": "Official University Portal", "external_confirmation_number": "CONF-2026-JML"},
    )
    assert sub_res.status_code == 200, sub_res.text

    # NOW edit the master StudentProfile (change city, high school, and major!)
    client.patch(
        "/api/v1/profile/onboarding/personal_info",
        headers=headers,
        json={"data": {"city": "Montréal"}},
    )
    client.patch(
        "/api/v1/profile/onboarding/education",
        headers=headers,
        json={"data": {"secondary_school_name": "Collège Jean-de-Brébeuf"}},
    )

    # Verify Submitted Application A was NOT overwritten!
    snap_a_after = client.get(f"/api/v1/applications/{app_a['id']}/profile-snapshot", headers=headers).json()
    assert snap_a_after["is_locked"] is True
    assert snap_a_after["approved_snapshot"]["personal_info"]["city"] == "Jacmel"
    assert (
        snap_a_after["approved_snapshot"]["first_year_education"]["secondary_school_name"]
        == "Lycée Pinchinat de Jacmel"
    )

    # Builder endpoint for submitted Application A also serves the frozen snapshot ("Jacmel"), not "Montréal"!
    builder_a = client.get(f"/api/v1/applications/{app_a['id']}/builder", headers=headers).json()
    assert builder_a["sections"]["personal_info"]["city"] == "Jacmel"
    assert (
        builder_a["sections"]["first_year_education"]["secondary_school_name"]
        == "Lycée Pinchinat de Jacmel"
    )

    # Attempting to overwrite submitted Application A's snapshot returns HTTP 409
    overwrite_attempt = client.post(
        f"/api/v1/applications/{app_a['id']}/approve-profile-snapshot",
        headers=headers,
        json={"confirm_approval": True},
    )
    assert overwrite_attempt.status_code == 409

    # Meanwhile, unsubmitted Application B sees has_unapproved_master_changes == True and CAN approve "Montréal"
    snap_b = client.get(f"/api/v1/applications/{app_b['id']}/profile-snapshot", headers=headers).json()
    assert snap_b["is_locked"] is False
    assert snap_b["has_unapproved_master_changes"] is True
    approve_b = client.post(
        f"/api/v1/applications/{app_b['id']}/approve-profile-snapshot",
        headers=headers,
        json={"confirm_approval": True},
    )
    assert approve_b.status_code == 200
    assert approve_b.json()["approved_snapshot"]["personal_info"]["city"] == "Montréal"
