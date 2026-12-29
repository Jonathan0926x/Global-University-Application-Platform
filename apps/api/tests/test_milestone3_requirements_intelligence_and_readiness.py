import io
import uuid

from app.database import SessionLocal
from app.models.requirements import REQUIREMENT_CATEGORIES_26, REQUIREMENT_VERIFICATION_STATUSES_7


def _register_and_headers(client, pathway: str, prefix: str) -> tuple[dict, str]:
    uid = uuid.uuid4().hex[:10]
    email = f"{prefix}_{uid}@uniglobe.edu"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "first_name": "Claire",
            "last_name": "Desrosiers",
            "email": email,
            "password": "StrongPassword!2026",
            "confirm_password": "StrongPassword!2026",
            "applicant_type": pathway,
            "citizenship_country": "US" if prefix.startswith("dom") else "HT",
            "residence_country": "US" if prefix.startswith("dom") else "HT",
            "preferred_language": "en-US",
            "terms_accepted": True,
        },
    )
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, email


def _find_inst_id(client, q: str, country: str | None = None) -> str:
    url = f"/api/v1/institutions/search?q={q}"
    if country:
        url += f"&country={country}"
    res = client.get(url)
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) >= 1, f"Missing institution {q} ({country})"
    return items[0]["id"]


def test_first_year_scenario_onboarding_documents_recommendations_and_readiness_progression(client):
    """
    Section 15 FIRST-YEAR SCENARIO:
    1. Register First-Year student.
    2. Complete onboarding (secondary school, academic goals).
    3. Select Howard University (US - 131520, SAT/ACT optional, 1 Counselor + 1 Teacher Rec, HS Transcript, Personal Statement).
    4. Create First-Year application & open `/applications/{id}/requirements`.
    5. Verify optional SAT/ACT & optional Portfolio do NOT reduce readiness, and incomplete mandatory items keep readiness < 100%.
    6. Connect Document Vault HS transcript, write Personal Statement, and submit Counselor & Teacher recommendations.
    7. Confirm readiness deterministically reaches 100% (`ready_for_review`) with non-admission-probability & non-submission disclaimers.
    """
    headers, _ = _register_and_headers(client, "first_year", "dom_fy_m3")

    # Complete First-Year profile & secondary academic record
    p_res = client.put(
        "/api/v1/first-year/profile",
        headers=headers,
        json={
            "secondary_school_name": "Boston Latin Academy",
            "secondary_school_country": "US",
            "secondary_school_city": "Boston",
            "graduation_status": "currently_enrolled",
            "graduation_date": "2027-06-01",
            "high_school_curriculum": "US High School Diploma + AP",
            "grading_scale_type": "scale_4",
            "reported_grade_value": "3.92",
            "secondary_gpa": 3.92,
            "secondary_gpa_scale": 4.0,
        },
    )
    assert p_res.status_code == 200, p_res.text

    howard_id = _find_inst_id(client, "131520", "US")
    app_res = client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "institution_id": howard_id,
            "applicant_type": "first_year",
            "intended_major": "Political Science",
            "intended_term": "Fall 2027",
        },
    )
    assert app_res.status_code == 201, app_res.text
    app_id = app_res.json()["id"]

    # Initial requirements evaluation: mandatory verified items are missing -> readiness < 100%
    ev0 = client.get(f"/api/v1/applications/{app_id}/requirements", headers=headers)
    assert ev0.status_code == 200, ev0.text
    body0 = ev0.json()
    assert body0["readiness"]["applicant_pathway"] == "first_year"
    assert body0["readiness"]["applicant_classification"] == "domestic"
    assert body0["readiness"]["mandatory_verified_total"] >= 4
    assert body0["readiness"]["readiness_percentage"] < 100
    assert body0["readiness"]["readiness_status"] in ("not_started", "in_progress")
    assert "NEVER an admission probability" in body0["readiness"]["non_admission_probability_disclaimer"]
    assert "does NOT submit" in body0["readiness"]["non_submission_disclaimer"]
    # Optional SAT/ACT & Fine Arts Portfolio appear in optional_requirements and do NOT count toward mandatory denominator
    opt_cats = {r["requirement_category"] for r in body0["optional_requirements"]}
    assert "standardized_examinations" in opt_cats
    assert all(not r["counts_toward_readiness"] for r in body0["optional_requirements"])

    # Verify all 6 readiness dimensions are present
    dims0 = {d["dimension"]: d for d in body0["readiness"]["dimensions"]}
    assert set(dims0.keys()) == {
        "academic_qualifications",
        "documents",
        "essays",
        "recommendations",
        "examinations",
        "program_prerequisites",
    }

    # Connect High School Transcript via Document Vault + version-pinned attachment
    up_res = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={
            "file": (
                "boston_high_school_transcript.txt",
                io.BytesIO(b"Official High School Transcript GPA 3.92/4.0 AP US History 5"),
                "text/plain",
            )
        },
        data={"document_category": "high_school_transcript", "display_name": "Official High School Transcript"},
    )
    assert up_res.status_code in (200, 201), up_res.text
    doc_id = up_res.json()["id"]

    att_res = client.post(
        f"/api/v1/applications/{app_id}/documents/attach",
        headers=headers,
        json={"document_id": doc_id, "is_required": True, "confirm_attachment": True},
    )
    assert att_res.status_code in (200, 201), att_res.text

    # Write Personal Statement in Application Builder Essay Workspace
    essay_res = client.post(
        "/api/v1/workspace/essays",
        headers=headers,
        json={
            "application_id": app_id,
            "essay_type": "personal_statement",
            "title": "Common App Personal Statement",
            "body_text": " ".join(["Community leadership, constitutional law research, and public service."] * 12),
        },
    )
    assert essay_res.status_code == 201, essay_res.text

    # Create & submit Counselor + Teacher recommendations and assign to application
    for role_type, rec_role, name, email_addr in [
        ("counselor", "counselor", "Ms. Angela Brooks", "abrooks.counselor@uniglobe.edu"),
        ("teacher", "academic_teacher", "Dr. Marcus Vance", "mvance.teacher@uniglobe.edu"),
    ]:
        rec_c = client.post(
            "/api/v1/workspace/recommenders",
            headers=headers,
            json={
                "recommender_type": role_type,
                "full_name": name,
                "title_or_subject": role_type.title(),
                "institution_or_organization": "Boston Latin Academy",
                "email": email_addr,
                "relationship_description": f"High School {role_type.title()}",
            },
        )
        assert rec_c.status_code == 201, rec_c.text
        rec_id = rec_c.json()["id"]

        # Create invitation with send_now=False, then submit via recommender portal token simulation or direct invitation token
        inv_res = client.post(
            "/api/v1/recommendations/invitations",
            headers=headers,
            json={
                "recommender_id": rec_id,
                "application_id": app_id,
                "recommendation_type": "counselor" if role_type == "counselor" else "academic_teacher",
                "is_confidential": True,
                "student_waived_right_of_access": True,
                "allow_reuse": True,
                "send_now": False,
            },
        )
        assert inv_res.status_code in (200, 201), inv_res.text
        inv_id = inv_res.json()["id"]

        # Mark linked ApplicationRecommendation submitted_to_portal via workspace update (or recommender submission)
        ar_list = client.get(f"/api/v1/workspace/recommendations?application_id={app_id}", headers=headers).json()
        matching_ar = next(a for a in ar_list if a["recommender_id"] == rec_id)
        upd_ar = client.patch(
            f"/api/v1/workspace/recommendations/{matching_ar['id']}",
            headers=headers,
            json={"status": "submitted_to_portal", "requirement_role": rec_role},
        )
        assert upd_ar.status_code == 200, upd_ar.text
        assert inv_id is not None

    # Refresh readiness and verify 100% (`ready_for_review`)
    ref_res = client.post(f"/api/v1/applications/{app_id}/requirements/refresh", headers=headers)
    assert ref_res.status_code == 200, ref_res.text
    ready_body = ref_res.json()["readiness"]
    assert ready_body["mandatory_verified_missing"] == 0
    assert ready_body["readiness_percentage"] == 100
    assert ready_body["readiness_status"] == "ready_for_review"


def test_transfer_scenario_deferred_coursework_and_prerequisite_evaluation(client):
    """
    Section 15 TRANSFER SCENARIO:
    1. Register Transfer student & complete Transfer onboarding with `coursework_entry_status='intentionally_deferred'`.
    2. Create Transfer application to Howard University (`131520`).
    3. Verify deferred coursework is NEVER treated as an academic failure, surfaces `deferred_coursework_notice`,
       marks program prerequisites `deferred_coursework_pending` (`needs_attention`), and never claims 100% readiness.
    4. Record English & Mathematics coursework -> confirm program prerequisites transition to `completed`.
    """
    headers, _ = _register_and_headers(client, "transfer", "dom_tr_m3")

    tr_res = client.put(
        "/api/v1/transfer/profile",
        headers=headers,
        json={
            "current_institution_name": "Montgomery College",
            "current_institution_country": "US",
            "previous_institutions": [{"name": "Northern Virginia Community College", "country": "US"}],
            "academic_standing": "good_standing",
            "grading_scale_type": "scale_4",
            "reported_gpa_value": "3.45",
            "cumulative_college_gpa": 3.45,
            "gpa_scale": 4.0,
            "earned_credits": 36.0,
            "credit_system": "semester_hours",
            "import_coursework_later": True,
            "coursework_entry_status": "intentionally_deferred",
            "intended_transfer_major": "Economics",
        },
    )
    assert tr_res.status_code == 200, tr_res.text

    howard_id = _find_inst_id(client, "131520", "US")
    app_res = client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "institution_id": howard_id,
            "applicant_type": "transfer",
            "intended_major": "Economics",
            "intended_term": "Fall 2027",
        },
    )
    assert app_res.status_code == 201, app_res.text
    app_id = app_res.json()["id"]

    ev_deferred = client.get(f"/api/v1/applications/{app_id}/requirements", headers=headers).json()
    assert ev_deferred["readiness"]["applicant_pathway"] == "transfer"
    assert ev_deferred["readiness"]["deferred_coursework_notice"] is not None
    assert "never treated as an academic failure" in ev_deferred["readiness"]["deferred_coursework_notice"].lower()
    assert ev_deferred["readiness"]["readiness_status"] == "needs_attention"
    assert ev_deferred["readiness"]["readiness_percentage"] < 100

    prereq_items = [
        r for r in ev_deferred["applicable_requirements"]
        if r["requirement_category"] == "program_prerequisites"
    ]
    assert len(prereq_items) == 1
    assert prereq_items[0]["evaluation_state"] == "deferred_coursework_pending"
    assert "NOT an academic failure" in prereq_items[0]["reason"]

    # Now add college enrollment + required English & Math courses
    enr = client.post(
        "/api/v1/profile/enrollments",
        headers=headers,
        json={
            "institution_name_manual": "Montgomery College",
            "institution_country": "US",
            "enrollment_type": "community_college",
            "cumulative_gpa": 3.45,
            "gpa_scale": 4.0,
            "total_credits_earned": 36.0,
        },
    ).json()
    for code, cname in [("ENGL 101", "English Composition I"), ("MATH 181", "Calculus I")]:
        c_res = client.post(
            f"/api/v1/profile/enrollments/{enr['id']}/courses",
            headers=headers,
            json={"course_code": code, "course_name": cname, "credit_hours": 4.0, "grade": "A", "status": "completed"},
        )
        assert c_res.status_code in (200, 201)

    client.put(
        "/api/v1/transfer/profile",
        headers=headers,
        json={"import_coursework_later": False, "coursework_entry_status": "completed"},
    )

    ev_after = client.get(f"/api/v1/applications/{app_id}/requirements", headers=headers).json()
    prereq_after = next(
        r for r in ev_after["applicable_requirements"]
        if r["requirement_category"] == "program_prerequisites"
    )
    assert prereq_after["evaluation_state"] == "completed"
    assert len(prereq_after["matched_evidence"]) == 2


def test_international_qualification_haiti_ib_uk_france_canada_and_zero_fake_gpa_conversion(client):
    """
    Section 5 & Section 15 INTERNATIONAL QUALIFICATION SCENARIO:
    1. Verify `/api/v1/qualifications` covers HT, FR, GB, US, CA, and IB with structured education_stages.
    2. Enter Haitian First-Year background (`Lycée`, `Terminale (NSIV)`, `Baccalauréat`, `16.40 / 20`, subject grades).
    3. Evaluate against Université de Montréal (CA - `106.75 CAD` native currency) & UC Berkeley (US - `3.0` 4.0-scale rule).
    4. Confirm original `16.4` / `20` grade is preserved intact, zero fake 4.0 GPA conversion is manufactured,
       manual evaluation is required, and missing equivalency evidence (MENFP certificate / translation / evaluation) is flagged.
    """
    for code, expected_stage in [
        ("HT", "Terminale"),
        ("FR", "Seconde"),
        ("GB", "BTEC"),
        ("US", "AP courses"),
        ("CA", "Ontario"),
        ("IB", "Extended Essay (EE)"),
    ]:
        q_res = client.get(f"/api/v1/qualifications?country={code}")
        assert q_res.status_code == 200
        rows = q_res.json()
        assert len(rows) >= 1, f"Missing qualifications for {code}"
        all_stages = " ".join(" ".join(r.get("education_stages") or []) for r in rows)
        assert expected_stage.lower() in all_stages.lower(), f"Expected stage '{expected_stage}' in {code}: {all_stages}"

    headers, _ = _register_and_headers(client, "first_year", "intl_ht_m3")
    fy_up = client.put(
        "/api/v1/first-year/profile",
        headers=headers,
        json={
            "secondary_school_name": "Institution Saint-Louis de Gonzague",
            "secondary_school_country": "HT",
            "secondary_school_city": "Port-au-Prince",
            "graduation_status": "currently_enrolled",
            "graduation_date": "2027-07-01",
            "high_school_curriculum": "Baccalauréat haïtien (Terminale / NSIV)",
            "examination_system": "MENFP Baccalauréat",
            "grading_scale_type": "scale_20",
            "reported_grade_value": "16.40/20",
            "secondary_gpa": 16.40,
            "secondary_gpa_scale": 20.0,
            "subject_grades": [
                {"subject": "Mathématiques", "level": "Terminale NSIV", "grade": "17.5/20"},
                {"subject": "Physique", "level": "Terminale NSIV", "grade": "16.0/20"},
                {"subject": "Philosophie", "level": "Terminale NSIV", "grade": "15.8/20"},
            ],
            "education_system_details": {"education_stage": "Terminale (NSIV / Philo)"},
        },
    )
    assert fy_up.status_code == 200, fy_up.text

    udem_id = _find_inst_id(client, "Université de Montréal", "CA")
    app_udem = client.post(
        "/api/v1/applications",
        headers=headers,
        json={"institution_id": udem_id, "applicant_type": "first_year", "intended_major": "Informatique"},
    )
    assert app_udem.status_code == 201, app_udem.text
    udem_app_id = app_udem.json()["id"]

    ev_udem = client.get(f"/api/v1/applications/{udem_app_id}/requirements", headers=headers).json()
    iq = ev_udem["international_qualification"]
    assert iq["system_code"] == "HT"
    assert "16.4" in (iq["original_grade_display"] or "")
    assert "20" in (iq["original_grade_display"] or "")
    assert "4.0" not in (iq["original_grade_display"] or "")
    assert iq["requires_manual_evaluation"] is True
    assert len(iq["missing_equivalency_evidence"]) >= 1
    assert len(iq["subject_records"]) == 3

    # Native CAD fee preserved without fake USD conversion
    assert any(
        f["fee_currency"] == "CAD" and abs(f["fee_amount"] - 106.75) < 0.01
        for f in ev_udem["application_fees"]
    )
    assert len(ev_udem["manual_review_requirements"]) >= 1


def test_administrative_workflow_rbac_security_and_application_integrity(client):
    """
    Section 14 SECURITY & Section 15 ADMINISTRATIVE + APPLICATION INTEGRITY SCENARIOS:
    1. Independent catalog metrics (`7,411` total vs researched vs verified — never inflated).
    2. Ordinary students blocked (`HTTP 403`) from all admin dashboard/create/edit/verify/reject/expire/bulk-import/export routes.
    3. XSS/non-HTTPS inputs rejected (`HTTP 400`); SQLi search inputs handled safely; zero PII on public endpoints.
    4. Admin creates requirement (`official_source_unreviewed`) -> student sees it in `awaiting_verification_requirements`
       (never silently mandatory!) -> admin verifies (`verified_official`) -> student sees it as mandatory verified + audit log recorded.
    5. Two separate applications remain application-specific, and submitted snapshot lock rejects `/requirements/refresh` (`HTTP 409`)
       while preserving frozen snapshot evaluation.
    """
    student_headers, _ = _register_and_headers(client, "first_year", "sec_stu_m3")
    other_student_headers, _ = _register_and_headers(client, "first_year", "sec_other_m3")
    transfer_student_headers, _ = _register_and_headers(client, "transfer", "sec_tr_m3")
    admin_headers = {"Authorization": "Bearer mock_admin_m3@uniglobe.edu"}

    # 1. Ordinary student strictly forbidden (`403`) on every admin endpoint
    assert client.get("/api/v1/admin/university-requirements", headers=student_headers).status_code == 403
    assert client.post("/api/v1/admin/university-requirements", headers=student_headers, json={}).status_code in (403, 422)
    assert client.get("/api/v1/admin/university-requirements/export?format=csv", headers=student_headers).status_code == 403

    # 2. Admin dashboard reports genuine, non-inflated independent coverage metrics
    dash = client.get("/api/v1/admin/university-requirements", headers=admin_headers)
    assert dash.status_code == 200, dash.text
    dbody = dash.json()
    assert dbody["total_catalog_institutions"] == 7411
    assert dbody["institutions_with_researched_requirements"] >= 28
    assert dbody["institutions_with_verified_requirements"] >= 27
    assert dbody["institutions_with_verified_requirements"] < dbody["total_catalog_institutions"]
    assert set(dbody["supported_categories"]) == set(REQUIREMENT_CATEGORIES_26)
    assert set(dbody["supported_verification_statuses"]) == set(REQUIREMENT_VERIFICATION_STATUSES_7)

    # SQL injection attempt on search filter executes safely as parameterized string
    sqli_res = client.get(
        "/api/v1/admin/university-requirements?q=' OR 1=1; DROP TABLE institutions; --",
        headers=admin_headers,
    )
    assert sqli_res.status_code == 200

    # XSS & non-HTTPS source URL rejected with HTTP 400
    ku_id = _find_inst_id(client, "KU Leuven", "BE")
    xss_res = client.post(
        "/api/v1/admin/university-requirements",
        headers=admin_headers,
        json={
            "institution_id": ku_id,
            "requirement_category": "resume_or_cv",
            "title": "<script>alert('xss')</script>",
            "applicant_pathway": "first_year",
            "source": {
                "source_title": "KU Leuven",
                "publishing_institution": "KU Leuven",
                "official_source_url": "https://www.kuleuven.be/english/admissions",
            },
        },
    )
    assert xss_res.status_code == 400

    http_res = client.post(
        "/api/v1/admin/university-requirements",
        headers=admin_headers,
        json={
            "institution_id": ku_id,
            "requirement_category": "resume_or_cv",
            "title": "Chronological Academic CV",
            "applicant_pathway": "first_year",
            "source": {
                "source_title": "KU Leuven",
                "publishing_institution": "KU Leuven",
                "official_source_url": "http://insecure.kuleuven.be/admissions",
            },
        },
    )
    assert http_res.status_code == 400

    # 3. Admin creates an unreviewed requirement on KU Leuven -> verify student sees awaiting_verification, then admin approves!
    created_req = client.post(
        "/api/v1/admin/university-requirements",
        headers=admin_headers,
        json={
            "institution_id": ku_id,
            "requirement_category": "resume_or_cv",
            "title": "Chronological Gap-Year & Academic CV",
            "description": "Required chronological overview of study and activities.",
            "applicant_pathway": "first_year",
            "importance": "required",
            "verification_status": "official_source_unreviewed",
            "source": {
                "source_title": "KU Leuven Application Instructions",
                "publishing_institution": "KU Leuven",
                "official_source_url": "https://www.kuleuven.be/english/application/instructions-degree",
                "evidence_summary": "Chronological CV requested in online degree application dossier.",
            },
        },
    )
    assert created_req.status_code == 201, created_req.text
    created_req_id = created_req.json()["id"]

    try:
        # Student cannot approve the requirement (`403`)
        assert (
            client.post(
                f"/api/v1/admin/university-requirements/{created_req_id}/verify",
                headers=student_headers,
                json={"reviewer_notes": "Attempted student self-approval"},
            ).status_code
            == 403
        )

        # Student creates two separate applications (KU Leuven BE vs Harvard US) -> application-specific isolation
        harvard_id = _find_inst_id(client, "166027", "US")
        app_ku = client.post(
            "/api/v1/applications",
            headers=student_headers,
            json={"institution_id": ku_id, "applicant_type": "first_year", "intended_major": "Engineering Technology"},
        ).json()
        app_harv = client.post(
            "/api/v1/applications",
            headers=student_headers,
            json={"institution_id": harvard_id, "applicant_type": "first_year", "intended_major": "History"},
        ).json()

        ev_ku_before = client.get(f"/api/v1/applications/{app_ku['id']}/requirements", headers=student_headers).json()
        ev_harv = client.get(f"/api/v1/applications/{app_harv['id']}/requirements", headers=student_headers).json()

        # Requirements remain strictly application-specific (EUR 120 vs USD 95; CV on KU Leuven only)
        assert any(f["fee_currency"] == "EUR" for f in ev_ku_before["application_fees"])
        assert any(f["fee_currency"] == "USD" for f in ev_harv["application_fees"])
        assert not any(r["requirement_id"] == created_req_id for r in ev_harv["applicable_requirements"])

        # Unreviewed requirement on KU Leuven is in `awaiting_verification_requirements` and does NOT count toward readiness yet!
        unrev_item = next(r for r in ev_ku_before["awaiting_verification_requirements"] if r["requirement_id"] == created_req_id)
        assert unrev_item["verification_status"] == "official_source_unreviewed"
        assert unrev_item["counts_toward_readiness"] is False

        # Cross-user, cross-pathway, and invalid/unauthenticated token isolation on `/applications/{id}/requirements`
        assert client.get(f"/api/v1/applications/{app_ku['id']}/requirements", headers=other_student_headers).status_code == 403
        assert client.get(f"/api/v1/applications/{app_ku['id']}/requirements", headers=transfer_student_headers).status_code == 403
        assert (
            client.get(
                f"/api/v1/applications/{app_ku['id']}/requirements",
                headers={"Authorization": "Bearer invalid_bad_token"},
            ).status_code
            == 401
        )
        assert client.get(f"/api/v1/applications/{app_ku['id']}/requirements").status_code in (401, 403)

        # Public institution summary never exposes private student data
        pub_sum = client.get(f"/api/v1/institutions/{ku_id}/requirements/summary")
        assert pub_sum.status_code == 200
        pub_txt = pub_sum.text.lower()
        assert "desrosiers" not in pub_txt and "profile_id" not in pub_txt

        # Admin verifies the requirement -> student immediately sees `verified_official` & `counts_toward_readiness == True`
        ver_res = client.post(
            f"/api/v1/admin/university-requirements/{created_req_id}/verify",
            headers=admin_headers,
            json={"reviewer_notes": "Verified directly against official KU Leuven application instructions page."},
        )
        assert ver_res.status_code == 200, ver_res.text
        assert ver_res.json()["verification_status"] == "verified_official"

        ev_ku_after = client.get(f"/api/v1/applications/{app_ku['id']}/requirements", headers=student_headers).json()
        ver_item = next(r for r in ev_ku_after["mandatory_requirements"] if r["requirement_id"] == created_req_id)
        assert ver_item["verification_status"] == "verified_official"
        assert ver_item["counts_toward_readiness"] is True

        # Audit history records both `created` and `verified`
        hist = client.get(
            f"/api/v1/admin/university-requirements/{created_req_id}/history",
            headers=admin_headers,
        )
        assert hist.status_code == 200
        actions = [h["action"] for h in hist.json()]
        assert "created" in actions and "verified" in actions

        # Student reports a requirement discrepancy -> Admin resolves it
        rep = client.post(
            f"/api/v1/applications/{app_ku['id']}/requirements/report-issue",
            headers=student_headers,
            json={
                "requirement_id": created_req_id,
                "issue_type": "outdated_requirement",
                "description": "KU Leuven updated the CV formatting instructions for 2026-2027.",
                "suggested_official_url": "https://www.kuleuven.be/english/application/instructions-degree",
            },
        )
        assert rep.status_code == 201, rep.text
        issue_id = rep.json()["id"]

        res_issue = client.post(
            f"/api/v1/admin/university-requirements/issues/{issue_id}/resolve",
            headers=admin_headers,
            json={"status": "resolved", "admin_resolution_notes": "Confirmed and updated instructions note."},
        )
        assert res_issue.status_code == 200
        assert res_issue.json()["status"] == "resolved"

        # Authorized CSV export works for admin
        csv_exp = client.get("/api/v1/admin/university-requirements/export?format=csv&country=BE", headers=admin_headers)
        assert csv_exp.status_code == 200
        assert "KU Leuven" in csv_exp.text

        # Submitted application snapshot immutability: lock KU Leuven via external self-report confirmation,
        # then verify `/requirements/refresh` returns HTTP 409 Conflict and GET evaluates from frozen snapshot!
        lock_res = client.post(
            f"/api/v1/applications/{app_ku['id']}/report-submission",
            headers=student_headers,
            json={
                "external_confirmation_number": "KUL-2027-99102",
                "submitted_via": "KU Leuven Admissions Portal",
                "confirm_immutable_snapshot_lock": True,
            },
        )
        assert lock_res.status_code == 200, lock_res.text

        refresh_locked = client.post(
            f"/api/v1/applications/{app_ku['id']}/requirements/refresh",
            headers=student_headers,
        )
        assert refresh_locked.status_code == 409

        locked_eval = client.get(f"/api/v1/applications/{app_ku['id']}/requirements", headers=student_headers).json()
        assert locked_eval["readiness"]["is_snapshot_locked"] is True
        assert locked_eval["readiness"]["evaluated_from_frozen_snapshot"] is True
    finally:
        # Clean up test requirement row so seeded baseline counts stay deterministic across test runs
        db = SessionLocal()
        try:
            from app.models.requirements import InstitutionRequirement, RequirementIssueReport

            db.query(RequirementIssueReport).filter(RequirementIssueReport.requirement_id == uuid.UUID(created_req_id)).delete()
            req_del = db.query(InstitutionRequirement).filter(InstitutionRequirement.id == uuid.UUID(created_req_id)).first()
            if req_del:
                db.delete(req_del)
            db.commit()
        finally:
            db.close()
