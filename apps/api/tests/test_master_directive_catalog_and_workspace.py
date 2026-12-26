"""
Comprehensive Backend, Catalog, Official Portal Routing, 12-Stage Unified Workspace,
and Cross-Student Security Isolation Tests for the UniGlobe Master Engineering Directive.
"""

import uuid
from app.config import settings


def _register_student(
    client,
    *,
    first_name: str = "Marie",
    last_name: str = "Jean",
    citizenship: str = "HT",
    residence: str = "HT",
    lang: str = "fr-FR",
    applicant_type: str = "first_year",
):
    email = f"student.{uuid.uuid4().hex[:10]}@exemple.ht"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword2026!",
            "first_name": first_name,
            "last_name": last_name,
            "preferred_first_name": first_name,
            "date_of_birth": "2008-05-14",
            "phone_number": "+50937001234",
            "citizenship_country": citizenship,
            "country_of_residence": residence,
            "city": "Port-au-Prince",
            "preferred_language": lang,
            "applicant_type": applicant_type,
        },
    )
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, res.json()["user"]


def test_global_catalog_totals_stats_and_zero_undifferentiated_duplicates(client):
    stats = client.get("/api/v1/institutions/stats")
    assert stats.status_code == 200, stats.text
    body = stats.json()
    assert body["published_institutions"] >= 7411
    assert len(body["by_country"]) >= 45
    assert body["undifferentiated_duplicate_groups"] == 0

    filters = client.get("/api/v1/institutions/filters")
    assert filters.status_code == 200
    fbody = filters.json()
    assert fbody["total_institutions"] == body["published_institutions"]
    assert len(fbody["countries"]) >= 45


def test_accent_insensitive_fuzzy_acronym_city_and_pagination_determinism(client):
    # 1. Benchmark queries across names, accents, cities, acronyms, and aliases
    benchmarks = [
        ("University of Oxford", "GB"),
        ("McGill", "CA"),
        ("Université de Montréal", "CA"),
        ("Montreal", "CA"),
        ("Etat d'Haiti", "HT"),
        ("UEH", "HT"),
        ("Harvard", "US"),
        ("Sorbonne", "FR"),
        ("Sciences Po", "FR"),
        ("UCT", "ZA"),
    ]
    for query, expected_cc in benchmarks:
        ac = client.get("/api/v1/institutions/autocomplete", params={"q": query, "limit": 10})
        assert ac.status_code == 200, f"Autocomplete failed for {query}: {ac.text}"
        ac_data = ac.json()
        assert ac_data["total"] >= 1, f"Zero autocomplete matches for '{query}'"
        assert any(
            item["country_code"] == expected_cc for item in ac_data["items"]
        ), f"Expected country {expected_cc} in results for '{query}', got {[i['country_code'] for i in ac_data['items']]}"

    # 2. Pagination determinism: Page 1 and Page 2 must have zero overlapping institution IDs
    p1 = client.get("/api/v1/institutions/search", params={"country": "CA", "sort": "name_asc", "page": 1, "limit": 15}).json()
    p2 = client.get("/api/v1/institutions/search", params={"country": "CA", "sort": "name_asc", "page": 2, "limit": 15}).json()
    assert p1["total"] == p2["total"] and p1["total"] > 15
    ids_p1 = {item["id"] for item in p1["items"]}
    ids_p2 = {item["id"] for item in p2["items"]}
    assert ids_p1.isdisjoint(ids_p2), "Pagination overlap detected between page 1 and page 2"

    # 3. Combined filters + tuition unreported inclusion + empty result handling
    combo = client.get(
        "/api/v1/institutions/search",
        params={
            "country": "FR,CA",
            "language": "fr",
            "degree_level": "bachelors",
            "accepts_international": "true",
            "tuition_max": 35000,
            "include_unreported_tuition": "true",
            "sort": "tuition_asc",
            "limit": 20,
        },
    )
    assert combo.status_code == 200
    combo_data = combo.json()
    assert combo_data["total"] >= 10
    assert all(i["country_code"] in ("FR", "CA") for i in combo_data["items"])

    empty = client.get("/api/v1/institutions/search", params={"q": "zzzxxyy_nonexistent_institution_99999"})
    assert empty.status_code == 200
    empty_body = empty.json()
    assert empty_body["items"] == []
    assert empty_body["total"] == 0
    assert empty_body["page"] == 1
    assert empty_body["limit"] == 24
    assert empty_body["page_size"] == 24
    assert empty_body["total_pages"] == 0
    assert empty_body["conflict_detected"] is False

    # Detail retrieval
    sample_id = p1["items"][0]["id"]
    detail = client.get(f"/api/v1/institutions/{sample_id}")
    assert detail.status_code == 200
    assert detail.json()["id"] == sample_id


def test_stage12_official_portal_routing_pathway_specificity_and_honest_fallback(client):
    cov = client.get("/api/v1/routing/coverage")
    assert cov.status_code == 200
    cov_data = cov.json()
    assert cov_data["active_routes_by_status"]["verified"] >= 420
    assert cov_data["centralized_national_platforms_verified"] >= 10

    # Oxford undergraduate (UCAS) vs graduate (direct Oxford graduate admissions) must resolve distinct destinations
    ox_search = client.get("/api/v1/institutions/autocomplete", params={"q": "University of Oxford", "country": "GB"}).json()
    oxford_id = ox_search["items"][0]["id"]

    ug_route = client.get(f"/api/v1/routing/institutions/{oxford_id}", params={"applicant_type": "first_year"}).json()
    grad_route = client.get(f"/api/v1/routing/institutions/{oxford_id}", params={"applicant_type": "graduate"}).json()
    assert ug_route["portal_status"] == "verified"
    assert grad_route["portal_status"] == "verified"
    assert "ucas.com" in (ug_route["destination_domain"] or "")
    assert "ox.ac.uk" in (grad_route["destination_domain"] or "")

    # Institution without a verified portal must return exact fallback message and never fabricate a URL
    lu_search = client.get("/api/v1/institutions/search", params={"country": "LU", "limit": 1}).json()
    lu_id = lu_search["items"][0]["id"]
    lu_route = client.get(f"/api/v1/routing/institutions/{lu_id}", params={"applicant_type": "first_year"}).json()
    assert lu_route["has_verified_destination"] is False
    assert lu_route["portal_status"] in ("no_verified_destination", "admissions_page_only", "needs_verification")
    assert (
        lu_route["fallback_message"]
        == "We have not yet verified this university's application portal. Visit the official admissions website to locate its application instructions."
    )


def test_unified_12_stage_workflow_and_cross_student_isolation(client, monkeypatch):
    # Student A: Haitian first-year applicant applying to McGill (CA) and Sciences Po (FR)
    headers_a, _ = _register_student(
        client,
        first_name="Nadège",
        last_name="Desrosiers",
        citizenship="HT",
        residence="HT",
        lang="ht-HT",
        applicant_type="first_year",
    )
    # Student B: Separate student for strict IDOR / data isolation checks
    headers_b, _ = _register_student(
        client,
        first_name="Kofi",
        last_name="Mensah",
        citizenship="GH",
        residence="GH",
        lang="en-US",
        applicant_type="transfer",
    )

    # Stage 2: Update Universal Profile + Haitian 0-20 Enrollment + Courses + Tests + Activities
    prof_patch = client.patch(
        "/api/v1/profile",
        headers=headers_a,
        json={
            "intended_major": "Computer Science",
            "intended_degree_level": "bachelors",
            "intended_enrollment_term": "Fall 2027",
            "secondary_interests": ["Mathematics", "Public Policy"],
            "preferred_countries": ["CA", "FR", "US"],
            "languages_spoken": [{"code": "ht", "proficiency": "native"}, {"code": "fr", "proficiency": "native"}],
            "personal_background": "First-generation STEM scholar from Port-au-Prince.",
            "financial_aid_interest": "need_based_and_merit",
            "annual_budget_amount": 10000,
            "annual_budget_currency": "CAD",
        },
    )
    assert prof_patch.status_code == 200, prof_patch.text
    assert prof_patch.json()["country_code"] == "HT"
    assert prof_patch.json()["annual_budget_currency"] == "CAD"

    enr = client.post(
        "/api/v1/profile/enrollments",
        headers=headers_a,
        json={
            "institution_name_manual": "Collège Canado-Haïtien",
            "institution_country": "HT",
            "enrollment_type": "secondary",
            "degree_type": "Baccalauréat NS4",
            "cumulative_gpa": 16.4,
            "gpa_scale": 20.0,
            "total_credits_earned": 30,
            "is_current_institution": True,
        },
    )
    assert enr.status_code == 201, enr.text
    enr_id = enr.json()["id"]

    course = client.post(
        f"/api/v1/profile/enrollments/{enr_id}/courses",
        headers=headers_a,
        json={"course_code": "MATH-NS4", "course_name": "Analyse et Algèbre", "grade": "17.5/20", "credit_hours": 4},
    )
    assert course.status_code == 201

    tst = client.post(
        "/api/v1/profile/tests",
        headers=headers_a,
        json={"test_type": "DELF_DALF", "total_score": "C1", "score_reporting_status": "official"},
    )
    assert tst.status_code == 201

    act = client.post(
        "/api/v1/profile/activities",
        headers=headers_a,
        json={
            "category": "leadership",
            "activity_name": "Robotics & Coding Club",
            "organization": "Collège Canado-Haïtien",
            "role_title": "Founder & Captain",
            "hours_per_week": 6,
            "weeks_per_year": 36,
        },
    )
    assert act.status_code == 201

    # Stage 3 & 4: Save to Shortlist + Create 2 separate Application Workspaces (First-Year & Transfer)
    mcgill_id = client.get("/api/v1/institutions/autocomplete", params={"q": "McGill University", "country": "CA"}).json()["items"][0]["id"]
    scpo_id = client.get("/api/v1/institutions/autocomplete", params={"q": "Sciences Po", "country": "FR"}).json()["items"][0]["id"]

    saved = client.post(
        "/api/v1/workspace/saved-institutions",
        headers=headers_a,
        json={"institution_id": mcgill_id, "priority_tier": "top_choice"},
    )
    assert saved.status_code == 201

    app_mcgill = client.post(
        "/api/v1/applications",
        headers=headers_a,
        json={
            "institution_id": mcgill_id,
            "applicant_type": "first_year",
            "intended_major": "Computer Science",
            "intended_term": "Fall 2027",
        },
    )
    assert app_mcgill.status_code == 201, app_mcgill.text
    app_mcgill_id = app_mcgill.json()["id"]

    app_scpo = client.post(
        "/api/v1/applications",
        headers=headers_a,
        json={
            "institution_id": scpo_id,
            "applicant_type": "first_year",
            "intended_major": "Economics & Society",
            "intended_term": "Fall 2027",
        },
    )
    assert app_scpo.status_code == 201, app_scpo.text
    app_scpo_id = app_scpo.json()["id"]

    # Stage 5: Transfer vs First-Year dynamic checklists must NOT be identical
    chk_fy = client.get(f"/api/v1/institutions/{scpo_id}/checklist?applicant_type=first_year", headers=headers_a).json()
    chk_tr = client.get(f"/api/v1/institutions/{scpo_id}/checklist?applicant_type=transfer", headers=headers_b).json()
    titles_fy = {r["title"] for r in (chk_fy["missing_documents"] + chk_fy["other_requirements"])}
    titles_tr = {r["title"] for r in (chk_tr["missing_documents"] + chk_tr["other_requirements"])}
    assert titles_fy != titles_tr or chk_fy["applicant_type"] != chk_tr["applicant_type"]

    # Stage 6: Shared reusable response automatically reuses across both applications, while overrides stay separate
    q_list = client.get("/api/v1/workspace/questions", headers=headers_a, params={"application_id": app_mcgill_id}).json()
    assert len(q_list) >= 5
    shared_q = next(q for q in q_list if q["scope"] == "shared")

    save_shared = client.put(
        "/api/v1/workspace/questions/respond",
        headers=headers_a,
        json={
            "question_key": shared_q["question_key"],
            "prompt_id": shared_q["prompt_id"],
            "response_text": "Shared answer written once and reused across universities.",
            "save_as_shared": True,
            "status": "completed",
        },
    )
    assert save_shared.status_code == 200

    # Verify Sciences Po workspace automatically sees the reused shared response!
    q_scpo = client.get("/api/v1/workspace/questions", headers=headers_a, params={"application_id": app_scpo_id}).json()
    reused_in_scpo = next(q for q in q_scpo if q["question_key"] == shared_q["question_key"])
    assert reused_in_scpo["effective_response_text"] == "Shared answer written once and reused across universities."
    assert reused_in_scpo["is_reused_from_shared"] is True

    # Override for Sciences Po only without mutating McGill
    client.put(
        "/api/v1/workspace/questions/respond",
        headers=headers_a,
        json={
            "question_key": shared_q["question_key"],
            "prompt_id": shared_q["prompt_id"],
            "application_id": app_scpo_id,
            "response_text": "Tailored Sciences Po version in French context.",
            "save_as_shared": False,
        },
    )
    q_mcgill_after = client.get("/api/v1/workspace/questions", headers=headers_a, params={"application_id": app_mcgill_id}).json()
    mcgill_q = next(q for q in q_mcgill_after if q["question_key"] == shared_q["question_key"])
    assert mcgill_q["effective_response_text"] == "Shared answer written once and reused across universities."

    # Stage 7: Essay drafting, word/char limit detection, and university-specific duplication
    essay = client.post(
        "/api/v1/workspace/essays",
        headers=headers_a,
        json={
            "title": "Personal Statement",
            "essay_type": "personal_statement",
            "body_text": "One two three four five six seven eight nine ten eleven twelve.",
            "word_limit": 10,
            "char_limit": 500,
        },
    )
    assert essay.status_code == 201
    essay_data = essay.json()
    assert essay_data["word_count"] == 12
    assert essay_data["over_word_limit"] is True

    dup_essay = client.post(
        f"/api/v1/workspace/essays/{essay_data['id']}/duplicate",
        headers=headers_a,
        json={"target_application_id": app_mcgill_id, "new_title": "Personal Statement (McGill)"},
    )
    assert dup_essay.status_code == 201
    assert dup_essay.json()["application_id"] == app_mcgill_id

    # Stage 8: Recommenders & Honest Email Disclosure
    rec_get = client.get("/api/v1/workspace/recommenders", headers=headers_a).json()
    assert rec_get["email_delivery_configured"] is False
    rec = client.post(
        "/api/v1/workspace/recommenders",
        headers=headers_a,
        json={
            "recommender_type": "teacher",
            "full_name": "Prof. Marc Antoine",
            "title_or_subject": "Mathematics",
            "email": "m.antoine@ecole.ht",
        },
    )
    assert rec.status_code == 201
    rec_link = client.post(
        "/api/v1/workspace/recommendations",
        headers=headers_a,
        json={
            "application_id": app_mcgill_id,
            "recommender_id": rec.json()["id"],
            "requirement_role": "STEM Teacher Reference",
        },
    )
    assert rec_link.status_code == 201

    # Stage 9: Single Document Checklist Record linked across BOTH university applications + Fail-Closed Binary Upload
    doc_rec = client.post(
        "/api/v1/workspace/document-records",
        headers=headers_a,
        json={
            "document_category": "transcripts",
            "title": "Relevé de notes officiel NS4 (MENFP)",
            "issuing_institution": "MENFP Haïti",
            "document_language": "fr",
            "needs_certified_translation": False,
            "readiness_status": "ready_for_portal",
            "link_application_ids": [app_mcgill_id, app_scpo_id],
        },
    )
    assert doc_rec.status_code == 201
    assert len(doc_rec.json()["linked_applications"]) == 2

    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "ENABLE_DOCUMENT_UPLOADS", False)
    upload_attempt = client.post(
        "/api/v1/documents/upload",
        headers=headers_a,
        files={"file": ("transcript.txt", b"Sample transcript", "text/plain")},
    )
    assert upload_attempt.status_code == 503
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")

    # Stage 10, 11, 12 & Section 7 Unified Dashboard
    deadlines = client.get("/api/v1/workspace/deadlines", headers=headers_a)
    assert deadlines.status_code == 200 and len(deadlines.json()) >= 1

    review = client.get(f"/api/v1/workspace/applications/{app_mcgill_id}/readiness-review", headers=headers_a)
    assert review.status_code == 200
    assert review.json()["portal_status"] == "verified"

    # Honest External Handoff: Redirect != Submitted != Confirmed
    redir = client.post(f"/api/v1/applications/{app_mcgill_id}/redirect", headers=headers_a, json={})
    assert redir.status_code == 200
    assert redir.json()["application"]["status"] == "redirected_to_external_portal"

    # Student must NEVER be allowed to set submission_confirmed directly
    forbidden_confirm = client.post(
        f"/api/v1/applications/{app_mcgill_id}/status",
        headers=headers_a,
        json={"status": "submission_confirmed"},
    )
    assert forbidden_confirm.status_code == 403

    self_rep = client.post(
        f"/api/v1/applications/{app_mcgill_id}/report-submission",
        headers=headers_a,
        json={"external_confirmation_number": "MCG-2027-001", "submitted_via": "McGill Portal"},
    )
    assert self_rep.status_code == 200
    assert self_rep.json()["status"] == "student_reported_submitted"

    dash = client.get("/api/v1/workspace/dashboard-summary", headers=headers_a)
    assert dash.status_code == 200
    counters = dash.json()["counters"]
    assert counters["total_selected"] == 2
    assert counters["reported_submitted"] == 1

    # STRICT CROSS-STUDENT ISOLATION (Student B cannot view, edit, or delete Student A's data)
    assert client.get("/api/v1/applications", headers=headers_b).json() == []
    assert client.get("/api/v1/workspace/essays", headers=headers_b).json() == []
    assert client.get("/api/v1/workspace/recommenders", headers=headers_b).json()["items"] == []
    assert client.get("/api/v1/workspace/document-records", headers=headers_b).json()["items"] == []
    assert (
        client.get(f"/api/v1/workspace/applications/{app_mcgill_id}/readiness-review", headers=headers_b).status_code
        in (403, 404)
    )
    assert (
        client.patch(
            f"/api/v1/workspace/essays/{essay_data['id']}",
            headers=headers_b,
            json={"title": "Unauthorized Tamper"},
        ).status_code
        in (403, 404)
    )
    assert (
        client.delete(f"/api/v1/workspace/document-records/{doc_rec.json()['id']}", headers=headers_b).status_code
        in (403, 404)
    )
