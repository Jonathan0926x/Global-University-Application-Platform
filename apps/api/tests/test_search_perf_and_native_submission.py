"""
Comprehensive Regression & Performance Test Suite for:
- Part A: Global University Search & Autocomplete Performance, GIN Trigram Index,
  Abbreviation/Country/Accent-Insensitive Matching, Pagination, Public Catalog Caching,
  and Automatic Cache Invalidation.
- Parts B–G: Pathway-Separated 9-Section Native Application Builder, Dynamic Conditional
  Question Engine, Reusable vs University-Specific Answer Boundaries, Isolated Confidential
  Recommender Portal, University Submission Integration Registry, and Provider-Independent
  ApplicationSubmissionProvider Engine (Authorized Native Submission, Idempotency, Timeout
  Reconciliation Guard, Missing Authorization / Unavailable Provider Fail-Closed, Honest
  External Portal Handoff, Self-Reported External Submission, and Withdrawal).
"""

import time
import uuid

from app.api.v1.institutions import _PUBLIC_CATALOG_CACHE
from app.config import settings
from app.database import SessionLocal
from app.models.application import Application
from app.models.institution import Institution
from app.models.submission import (
    ApplicationSubmissionAttempt,
    ApplicationSubmissionReceipt,
    UniversitySubmissionIntegration,
)
from app.models.workspace import ApplicationRecommendation
from app.services.submission_engine import set_provider_transport_for_testing


def _register_pathway_student(client, pathway: str = "first_year", prefix: str = "student"):
    email = f"{prefix}.{pathway}.{uuid.uuid4().hex[:10]}@uniglobe.edu"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "HaitiScholar2026!Secure",
            "first_name": "Nadine" if pathway == "first_year" else "Marc",
            "last_name": "Jean-Louis",
            "citizenship_country": "HT",
            "country_of_residence": "HT",
            "preferred_language": "fr-FR",
            "applicant_type": pathway,
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    return body, {"Authorization": f"Bearer {body['access_token']}"}


def _find_pathway_institution(client, pathway: str, query: str = "McGill University") -> str:
    param_key = "accepts_first_year" if pathway == "first_year" else "accepts_transfer"
    res = client.get(
        "/api/v1/institutions/autocomplete",
        params={"q": query, param_key: "true", "page_size": 5},
    )
    assert res.status_code == 200, res.text
    items = res.json()["items"]
    if items:
        return items[0]["id"]
    fallback = client.get(
        "/api/v1/institutions/autocomplete",
        params={param_key: "true", "page_size": 5},
    ).json()["items"]
    assert len(fallback) >= 1
    return fallback[0]["id"]


def _complete_all_required_builder_sections(client, headers: dict, app_id: str, pathway: str):
    """Populates required personal, pathway-specific education, academic, essay, and dynamic questions."""
    state = client.get(f"/api/v1/applications/{app_id}/builder", headers=headers).json()

    # Create a personal statement essay so Section 5 passes validation
    es_res = client.post(
        "/api/v1/workspace/essays",
        headers=headers,
        json={
            "title": "Personal & Academic Statement",
            "essay_type": "personal_statement",
            "application_id": app_id,
            "word_limit": 650,
            "body_text": (
                "Growing up in Port-au-Prince taught me how resilient infrastructure and thoughtful computer "
                "systems empower communities during critical moments. I am eager to contribute to rigorous "
                "undergraduate research and collaborative engineering projects."
            ),
        },
    )
    assert es_res.status_code in (200, 201), es_res.text

    # Answer every visible required dynamic question (defaulting first-gen to "No" unless caller overrides)
    q_answers = []
    for q in state["sections"]["university_questions"]:
        if not q["is_required"]:
            continue
        qkey = q["question_key"]
        itype = q["input_type"]
        if qkey == "shared_first_generation_status":
            q_answers.append({"question_key": qkey, "response_text": "No", "save_to_shared_profile": True})
        elif itype in ("yes_no", "single_choice", "multiple_choice"):
            opts = q.get("options_json") or ["No"]
            choice = "No" if "No" in opts else str(opts[0])
            q_answers.append({"question_key": qkey, "response_text": choice})
        elif itype == "multi_select":
            opts = q.get("options_json") or ["Academic Research"]
            q_answers.append(
                {
                    "question_key": qkey,
                    "response_text": str(opts[0]),
                    "response_json": [str(opts[0])],
                }
            )
        elif itype == "number":
            q_answers.append({"question_key": qkey, "response_text": "2"})
        elif itype == "date":
            q_answers.append({"question_key": qkey, "response_text": "2026-06-15"})
        else:
            q_answers.append(
                {
                    "question_key": qkey,
                    "response_text": "Prepared dedicated academic response tailored to this institution's curriculum.",
                }
            )

    patch_body = {
        "personal_info": {
            "first_name": "Nadine" if pathway == "first_year" else "Marc",
            "last_name": "Jean-Louis",
            "date_of_birth": "2008-04-12" if pathway == "first_year" else "2005-09-18",
            "country_code": "HT",
            "country_of_residence": "HT",
            "city": "Port-au-Prince",
        },
        "academic_interests": {
            "intended_major": "Computer Science",
            "degree_type": "bachelors",
            "intended_term": "Fall 2027",
        },
        "question_answers": q_answers,
    }
    if pathway == "first_year":
        patch_body["first_year_education"] = {
            "secondary_school_name": "Collège Saint-Louis de Bourdon",
            "secondary_school_country": "HT",
            "graduation_date": "2026-06-25",
            "high_school_curriculum": "Baccalauréat Haïtien (NS4)",
            "examination_system": "MENFP Baccalauréat Unique",
            "secondary_gpa": 16.8,
            "secondary_gpa_scale": 20.0,
        }
    else:
        patch_body["transfer_education"] = {
            "current_institution_name": "Université d'État d'Haïti",
            "current_institution_country": "HT",
            "academic_standing": "good_standing",
            "cumulative_college_gpa": 3.72,
            "gpa_scale": 4.0,
            "earned_credits": 45.0,
            "credit_system": "semester_hours",
            "transcript_status": "official_ready",
            "syllabus_status": "ready",
        }

    saved = client.patch(f"/api/v1/applications/{app_id}/builder", headers=headers, json=patch_body)
    assert saved.status_code == 200, saved.text
    return saved.json()


# ============================================================================
# PART A — GLOBAL UNIVERSITY SEARCH & AUTOCOMPLETE TESTS
# ============================================================================

def test_search_autocomplete_names_abbreviations_country_codes_accents_empty_pagination_cache_and_latency(
    client,
):
    _PUBLIC_CATALOG_CACHE.clear()

    # 1. Name, abbreviation, ISO country code, and accent-insensitive matching
    harvard = client.get("/api/v1/institutions/autocomplete", params={"q": "Harvard University", "page_size": 10})
    assert harvard.status_code == 200
    assert harvard.headers.get("X-Catalog-Cache") == "MISS"
    assert any("Harvard University" in i["official_name"] for i in harvard.json()["items"])

    # Repeat identical request hits public catalog cache immediately
    harvard_cached = client.get("/api/v1/institutions/autocomplete", params={"q": "Harvard University", "page_size": 10})
    assert harvard_cached.status_code == 200
    assert harvard_cached.headers.get("X-Catalog-Cache") == "HIT"
    assert harvard_cached.json()["total"] == harvard.json()["total"]

    # Abbreviation search (UEH -> Université d'État d'Haïti)
    ueh = client.get("/api/v1/institutions/autocomplete", params={"q": "UEH", "page_size": 10}).json()
    assert ueh["total"] >= 1
    assert any("Haïti" in i["official_name"] or i.get("abbreviation") == "UEH" for i in ueh["items"])

    # Accent-insensitive equivalence (Montréal == Montreal, Haïti == Haiti)
    acc_m = client.get("/api/v1/institutions/autocomplete", params={"q": "Université de Montréal"}).json()
    plain_m = client.get("/api/v1/institutions/autocomplete", params={"q": "Universite de Montreal"}).json()
    assert acc_m["total"] >= 1 and plain_m["total"] >= 1
    assert acc_m["items"][0]["id"] == plain_m["items"][0]["id"]

    # Country code search (FR, FRA, UK, HT)
    fr_res = client.get("/api/v1/institutions/autocomplete", params={"q": "FR", "page_size": 10}).json()
    assert fr_res["total"] >= 50
    assert all(i["country_code"] == "FR" for i in fr_res["items"])

    # Empty result handling
    empty_res = client.get(
        "/api/v1/institutions/autocomplete",
        params={"q": "NonExistentQuantumMarsUniversity99999"},
    ).json()
    assert empty_res["total"] == 0
    assert empty_res["items"] == []
    assert empty_res["has_more"] is False

    # Server-side pagination returns disjoint pages and never dumps all 7,400+ rows
    p1 = client.get("/api/v1/institutions/autocomplete", params={"country_codes": "FR", "page": 1, "page_size": 10}).json()
    p2 = client.get("/api/v1/institutions/autocomplete", params={"country_codes": "FR", "page": 2, "page_size": 10}).json()
    assert len(p1["items"]) == 10
    assert len(p2["items"]) == 10
    assert p1["has_more"] is True
    assert {i["id"] for i in p1["items"]}.isdisjoint({i["id"] for i in p2["items"]})

    # Automatic cache invalidation when an Institution record changes
    with SessionLocal() as real_db:
        temp_inst = Institution(
            official_name=f"Institut Test Cache Invalidation {uuid.uuid4().hex[:8]}",
            country_code="HT",
            city="Cap-Haïtien",
            institution_type="university",
            accepts_first_year=True,
            accepts_transfer=True,
            accepts_international=True,
            is_published=True,
            is_verified=True,
        )
        real_db.add(temp_inst)
        real_db.commit()
        temp_inst_id = temp_inst.id
    try:
        after_mutation = client.get(
            "/api/v1/institutions/autocomplete",
            params={"q": "Harvard University", "page_size": 10},
        )
        assert after_mutation.headers.get("X-Catalog-Cache") == "MISS"
    finally:
        with SessionLocal() as real_db:
            real_db.query(Institution).filter_by(id=temp_inst_id).delete()
            real_db.commit()

    # Latency benchmark assertion across diverse queries
    queries = ["Harvard", "Montréal", "Sorbonne", "UEH", "FR", "Oxford", "McGill", "Tokyo"]
    _PUBLIC_CATALOG_CACHE.clear()
    uncached_ms = []
    for q in queries:
        t0 = time.perf_counter()
        r = client.get("/api/v1/institutions/autocomplete", params={"q": q, "page_size": 15})
        uncached_ms.append((time.perf_counter() - t0) * 1000.0)
        assert r.status_code == 200

    cached_ms = []
    for q in queries:
        t0 = time.perf_counter()
        r = client.get("/api/v1/institutions/autocomplete", params={"q": q, "page_size": 15})
        cached_ms.append((time.perf_counter() - t0) * 1000.0)
        assert r.headers.get("X-Catalog-Cache") == "HIT"

    uncached_p95 = sorted(uncached_ms)[int(len(uncached_ms) * 0.95) - 1]
    cached_p95 = sorted(cached_ms)[int(len(cached_ms) * 0.95) - 1]
    assert uncached_p95 < 250.0, f"Uncached autocomplete p95 regression: {uncached_p95:.2f}ms"
    assert cached_p95 < 40.0, f"Cached autocomplete p95 regression: {cached_p95:.2f}ms"


# ============================================================================
# PART B — PATHWAY-SEPARATED NATIVE BUILDER, DYNAMIC QUESTIONS & RECOMMENDERS
# ============================================================================

def test_pathway_separated_builder_dynamic_questions_reuse_guard_and_confidential_recommenders(
    client, monkeypatch
):
    _, fy_headers = _register_pathway_student(client, "first_year", "fy.builder")
    _, tr_headers = _register_pathway_student(client, "transfer", "tr.builder")

    mcgill_id = _find_pathway_institution(client, "first_year", "McGill University")
    tr_inst_id = _find_pathway_institution(client, "transfer", "McGill University")

    fy_app = client.post(
        "/api/v1/applications",
        headers=fy_headers,
        json={"institution_id": mcgill_id, "applicant_type": "first_year", "intended_major": "Computer Science"},
    ).json()
    tr_app = client.post(
        "/api/v1/applications",
        headers=tr_headers,
        json={"institution_id": tr_inst_id, "applicant_type": "transfer", "intended_major": "Economics"},
    ).json()

    # 1. Strict First-Year vs Transfer Section Separation & Cross-Pathway Blocking
    fy_state = client.get(f"/api/v1/applications/{fy_app['id']}/builder", headers=fy_headers)
    assert fy_state.status_code == 200
    assert fy_state.json()["sections"]["first_year_education"] is not None
    assert fy_state.json()["sections"]["transfer_education"] is None

    tr_state = client.get(f"/api/v1/applications/{tr_app['id']}/builder", headers=tr_headers)
    assert tr_state.status_code == 200
    assert tr_state.json()["sections"]["transfer_education"] is not None
    assert tr_state.json()["sections"]["first_year_education"] is None

    # Cross-user / cross-pathway builder access rejected
    assert (
        client.patch(
            f"/api/v1/applications/{fy_app['id']}/builder",
            headers=fy_headers,
            json={"transfer_education": {"current_institution_name": "Illegal Cross-Pathway College"}},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/applications/{tr_app['id']}/builder",
            headers=tr_headers,
            json={"first_year_education": {"secondary_school_name": "Illegal High School"}},
        ).status_code
        == 403
    )

    # Fail-closed document upload flag respected in Section 7 when ENABLE_DOCUMENT_UPLOADS=False (production setting)
    monkeypatch.setattr(settings, "ENABLE_DOCUMENT_UPLOADS", False)
    fy_locked_docs = client.get(f"/api/v1/applications/{fy_app['id']}/builder", headers=fy_headers)
    assert fy_locked_docs.json()["sections"]["documents"]["uploads_enabled"] is False
    assert fy_locked_docs.json()["sections"]["documents"]["upload_security_notice"]

    # 2. Dynamic Conditional Question Engine:
    # `shared_first_gen_family_context` starts hidden; answering "Yes" to `shared_first_generation_status` activates it!
    q_before = {
        q["question_key"]: q for q in fy_state.json()["sections"]["university_questions"]
    }
    assert "shared_first_gen_family_context" in q_before
    assert q_before["shared_first_gen_family_context"]["is_currently_visible"] is False

    after_yes = client.patch(
        f"/api/v1/applications/{fy_app['id']}/builder",
        headers=fy_headers,
        json={
            "question_answers": [
                {"question_key": "shared_first_generation_status", "response_text": "Yes", "save_to_shared_profile": True}
            ]
        },
    ).json()
    q_after_yes = {q["question_key"]: q for q in after_yes["sections"]["university_questions"]}
    assert q_after_yes["shared_first_gen_family_context"]["is_currently_visible"] is True
    assert any(
        "shared_first_gen_family_context" in iss["field"]
        for iss in after_yes["validation"]["blocking_issues"]
    ), "Conditional required follow-up question must be enforced when visible!"

    # Confirm review must fail with 400 while blocking issues exist
    premature_confirm = client.post(
        f"/api/v1/applications/{fy_app['id']}/builder/confirm-review",
        headers=fy_headers,
        json={"confirm_answers_accurate": True},
    )
    assert premature_confirm.status_code == 400

    # 3. Institution-Specific Prompt (`allow_reuse=False`) blocks automatic shared reuse
    inst_specific = [
        q for q in after_yes["sections"]["university_questions"] if not q["allow_reuse"]
    ]
    if inst_specific:
        reuse_attempt = client.patch(
            f"/api/v1/applications/{fy_app['id']}/builder",
            headers=fy_headers,
            json={
                "question_answers": [
                    {"question_key": inst_specific[0]["question_key"], "reuse_shared_answer": True}
                ]
            },
        )
        assert reuse_attempt.status_code == 400

    # 4. Confidential Recommender Invitation & Isolated Unauthenticated Recommender Portal
    rec_dir = client.post(
        "/api/v1/workspace/recommenders",
        headers=fy_headers,
        json={
            "recommender_type": "teacher",
            "full_name": "Prof. Claire Desrosiers",
            "email": "c.desrosiers@stlouis.edu.ht",
            "title_or_subject": "Mathematics Chair",
        },
    ).json()
    rec_link = client.post(
        "/api/v1/workspace/recommendations",
        headers=fy_headers,
        json={
            "application_id": fy_app["id"],
            "recommender_id": rec_dir["id"],
            "requirement_role": "Mathematics Teacher Evaluation",
        },
    ).json()

    invite = client.post(
        f"/api/v1/applications/{fy_app['id']}/recommendations/{rec_link['id']}/invite",
        headers=fy_headers,
        json={"is_confidential": True, "student_waived_right_of_access": True},
    )
    assert invite.status_code == 200, invite.text
    portal_path = invite.json()["portal_path"]
    assert portal_path.startswith("/recommend/")
    raw_token = portal_path.split("/recommend/")[1]

    # DB stores SHA-256 hash only, NEVER the raw recommender token!
    with SessionLocal() as real_db:
        rec_row = real_db.query(ApplicationRecommendation).filter_by(id=uuid.UUID(rec_link["id"])).first()
        assert rec_row is not None
        assert rec_row.invite_token_hash != raw_token

    # Recommender inspects & submits WITHOUT any student Bearer token
    pub_view = client.get(f"/api/v1/recommender-portal/{raw_token}")
    assert pub_view.status_code == 200
    assert pub_view.json()["is_confidential"] is True
    assert pub_view.json()["already_submitted"] is False

    confidential_secret_phrase = "CONFIDENTIAL_FACULTY_ASSESSMENT_TOP_1_PERCENT_IN_HAITI"
    sub_letter = client.post(
        f"/api/v1/recommender-portal/{raw_token}/submit",
        json={
            "letter_text": f"Nadine is an extraordinary mathematician. {confidential_secret_phrase}.",
            "recommender_signature": "Prof. Claire Desrosiers, Chair of Mathematics",
            "confirm_original_authorship": True,
        },
    )
    assert sub_letter.status_code == 200, sub_letter.text

    # Replay submission on sealed recommendation is rejected with 409
    replay_letter = client.post(
        f"/api/v1/recommender-portal/{raw_token}/submit",
        json={
            "letter_text": "Attempting to overwrite sealed recommendation letter content.",
            "recommender_signature": "Attacker",
            "confirm_original_authorship": True,
        },
    )
    assert replay_letter.status_code == 409

    # Student attempting to tamper with confidential letter gets 403 AND builder payload NEVER leaks confidential text!
    tamper = client.patch(
        f"/api/v1/applications/{fy_app['id']}/recommendations/{rec_link['id']}/confidential-letter",
        headers=fy_headers,
    )
    assert tamper.status_code == 403

    refreshed_builder = client.get(f"/api/v1/applications/{fy_app['id']}/builder", headers=fy_headers)
    assert confidential_secret_phrase not in refreshed_builder.text
    assigned_rec = refreshed_builder.json()["sections"]["recommendations"]["assigned"][0]
    assert assigned_rec["submitted_via_uniglobe"] is True
    assert assigned_rec["letter_content_visible_to_student"] is False


# ============================================================================
# PARTS C, D, E, F — SUBMISSION PROVIDER ENGINE & INTEGRATION REGISTRY TESTS
# ============================================================================

def test_integration_directory_and_honest_external_portal_fallback_plus_self_report(client):
    # 1. Integration Directory lists all 8 statuses accurately and keeps unintegrated schools disabled for native transmit
    dir_res = client.get("/api/v1/integrations/directory")
    assert dir_res.status_code == 200
    dir_body = dir_res.json()
    for expected_status in (
        "not_integrated",
        "researching",
        "in_development",
        "pending_authorization",
        "approved",
        "active",
        "temporarily_unavailable",
        "deprecated",
    ):
        assert expected_status in dir_body["status_counts"]

    _, fy_headers = _register_pathway_student(client, "first_year", "fy.handoff")
    harvard_id = _find_pathway_institution(client, "first_year", "Harvard University")

    inst_int = client.get(f"/api/v1/integrations/institutions/{harvard_id}").json()
    assert inst_int["direct_native_submission_enabled"] is False

    app = client.post(
        "/api/v1/applications",
        headers=fy_headers,
        json={"institution_id": harvard_id, "applicant_type": "first_year", "intended_major": "Computer Science"},
    ).json()

    _complete_all_required_builder_sections(client, fy_headers, app["id"], "first_year")
    conf = client.post(
        f"/api/v1/applications/{app['id']}/builder/confirm-review",
        headers=fy_headers,
        json={"confirm_answers_accurate": True},
    )
    assert conf.status_code == 200, conf.text
    assert conf.json()["status"] == "ready_to_submit"

    # 2. Attempting forced `submission_mode="native"` without authorization fails closed with `missing_authorization`
    unauth_native = client.post(
        f"/api/v1/applications/{app['id']}/submit",
        headers=fy_headers,
        json={
            "idempotency_key": f"idem-unauth-{uuid.uuid4().hex[:10]}",
            "submission_mode": "native",
            "confirm_submission_consent": True,
        },
    )
    assert unauth_native.status_code == 200
    assert unauth_native.json()["submitted_natively"] is False
    assert unauth_native.json()["application_status"] == "submission_failed"
    assert unauth_native.json()["attempt"]["error_classification"] == "missing_authorization"

    # Re-confirm review after failure and run honest External Portal Handoff (`auto` / `external_handoff`)
    client.post(
        f"/api/v1/applications/{app['id']}/builder/confirm-review",
        headers=fy_headers,
        json={"confirm_answers_accurate": True},
    )
    handoff = client.post(
        f"/api/v1/applications/{app['id']}/submit",
        headers=fy_headers,
        json={
            "idempotency_key": f"idem-handoff-{uuid.uuid4().hex[:10]}",
            "submission_mode": "auto",
            "confirm_submission_consent": True,
        },
    )
    assert handoff.status_code == 200, handoff.text
    hbody = handoff.json()
    assert hbody["submitted_natively"] is False
    assert hbody["external_handoff_only"] is True
    assert hbody["application_status"] == "ready_to_submit", "External handoff MUST NEVER fake a submitted state!"
    assert hbody["receipt"]["receipt_number"].startswith("UG-HANDOFF-")
    assert len(hbody["receipt"]["reentry_fields_required"]) >= 3

    # 3. Student self-reports external submission distinctly (`submitted_externally_self_reported`)
    ext_self = client.post(
        f"/api/v1/applications/{app['id']}/submit/report-external",
        headers=fy_headers,
        json={
            "external_confirmation_number": "CA-EXT-2026-9941",
            "submitted_via": "Common Application Official Portal",
            "note": "Completed final payment and submission on Common App.",
        },
    )
    assert ext_self.status_code == 200, ext_self.text
    assert ext_self.json()["receipt_number"].startswith("UG-EXTSELF-")
    assert ext_self.json()["submission_channel"] == "external_self_reported"

    status_view = client.get(f"/api/v1/applications/{app['id']}/submission-status", headers=fy_headers).json()
    assert status_view["application_status"] == "submitted_externally_self_reported"


def test_authorized_native_submission_idempotency_timeout_guard_and_pathway_isolation(
    client, monkeypatch
):
    secret_value = "SUPER_SECRET_PARTNER_TOKEN_DO_NOT_LOG_9911"
    monkeypatch.setenv("UNIGLOBE_SYNTHETIC_PARTNER_TOKEN", secret_value)

    # Create an isolated synthetic partner university for deterministic adapter verification
    # (cleaned up in `finally` so no real catalog university is ever falsely marked integrated!)
    with SessionLocal() as real_db:
        synth_inst = Institution(
            official_name=f"Synthetic Authorized Partner University {uuid.uuid4().hex[:8]}",
            country_code="CA",
            city="Montréal",
            institution_type="university",
            accepts_first_year=True,
            accepts_transfer=True,
            accepts_international=True,
            is_published=True,
            is_verified=True,
        )
        real_db.add(synth_inst)
        real_db.flush()

        synth_reg = UniversitySubmissionIntegration(
            institution_id=synth_inst.id,
            official_institution_name=synth_inst.official_name,
            supported_applicant_pathways=["first_year", "transfer"],
            submission_method="authorized_institution_integration",
            integration_provider="synthetic_partner_adapter_v1",
            integration_status="active",
            authorization_status="authorized_sandbox",
            authorization_reference="MOU-SYNTH-TEST-2026-01",
            credential_env_key="UNIGLOBE_SYNTHETIC_PARTNER_TOKEN",
            endpoint_url="https://admissions-api.example.edu/v1/uniglobe/submissions",
            supports_status_tracking=True,
            supports_cancellation=True,
        )
        real_db.add(synth_reg)
        real_db.commit()
        synth_inst_id = synth_inst.id

    created_app_ids = []
    try:
        _, tr_headers = _register_pathway_student(client, "transfer", "tr.native")
        _, fy_other_headers = _register_pathway_student(client, "first_year", "fy.other")

        # 1. Successful Authorized Native Transfer Submission + Idempotent Replay + Duplicate Prevention
        app1 = client.post(
            "/api/v1/applications",
            headers=tr_headers,
            json={"institution_id": str(synth_inst_id), "applicant_type": "transfer", "intended_major": "Computer Science"},
        ).json()
        created_app_ids.append(uuid.UUID(app1["id"]))
        _complete_all_required_builder_sections(client, tr_headers, app1["id"], "transfer")
        client.post(
            f"/api/v1/applications/{app1['id']}/builder/confirm-review",
            headers=tr_headers,
            json={"confirm_answers_accurate": True},
        )

        # Cross-pathway spoofing assertion rejected with 403
        spoof = client.post(
            f"/api/v1/applications/{app1['id']}/submit",
            headers=tr_headers,
            json={
                "idempotency_key": "idem-spoof-pathway-01",
                "submission_mode": "native",
                "confirm_submission_consent": True,
                "applicant_pathway_assertion": "first_year",
            },
        )
        assert spoof.status_code == 403

        # Other user cannot access or submit this application
        assert client.get(f"/api/v1/applications/{app1['id']}/builder", headers=fy_other_headers).status_code == 404

        transport_calls = []

        def _ok_transport(endpoint: str, payload: dict, headers: dict):
            transport_calls.append((endpoint, payload, headers))
            assert headers["Authorization"] == f"Bearer {secret_value}"
            assert payload["applicant_type"] == "transfer"
            return 201, {"submission_reference": "PARTNER-CONF-2026-8801", "institution_confirmed": True}

        set_provider_transport_for_testing(_ok_transport)

        idem_ok = f"idem-native-ok-{uuid.uuid4().hex[:10]}"
        sub_ok = client.post(
            f"/api/v1/applications/{app1['id']}/submit",
            headers=tr_headers,
            json={
                "idempotency_key": idem_ok,
                "submission_mode": "native",
                "confirm_submission_consent": True,
                "applicant_pathway_assertion": "transfer",
            },
        )
        assert sub_ok.status_code == 200, sub_ok.text
        ok_body = sub_ok.json()
        assert ok_body["submitted_natively"] is True
        assert ok_body["application_status"] == "submission_confirmed"
        assert ok_body["receipt"]["receipt_number"].startswith("UG-NATIVE-")
        assert ok_body["receipt"]["provider_reference"] == "PARTNER-CONF-2026-8801"
        assert len(transport_calls) == 1

        # Verify secret token is NEVER persisted in DB attempt/receipt rows or API responses!
        assert secret_value not in sub_ok.text
        with SessionLocal() as real_db:
            attempt_row = (
                real_db.query(ApplicationSubmissionAttempt)
                .filter_by(id=uuid.UUID(ok_body["attempt"]["id"]))
                .first()
            )
            assert attempt_row is not None
            assert secret_value not in str(attempt_row.submitted_payload_snapshot)
            assert secret_value not in str(attempt_row.confirmation_details)

        # Idempotent replay with same `idempotency_key` does NOT re-transmit to partner!
        replay_ok = client.post(
            f"/api/v1/applications/{app1['id']}/submit",
            headers=tr_headers,
            json={
                "idempotency_key": idem_ok,
                "submission_mode": "native",
                "confirm_submission_consent": True,
            },
        )
        assert replay_ok.status_code == 200
        assert replay_ok.json()["idempotent_replay"] is True
        assert len(transport_calls) == 1

        # Duplicate submission with a NEW `idempotency_key` is blocked with 409 Conflict!
        dup_sub = client.post(
            f"/api/v1/applications/{app1['id']}/submit",
            headers=tr_headers,
            json={
                "idempotency_key": f"idem-dup-{uuid.uuid4().hex[:10]}",
                "submission_mode": "native",
                "confirm_submission_consent": True,
            },
        )
        assert dup_sub.status_code == 409

        # 2. Timeout Handling: NEVER assumes failure; records `timed_out_pending_verification` (`submitting`) & blocks duplicate send
        _, fy_headers = _register_pathway_student(client, "first_year", "fy.timeout")
        app2 = client.post(
            "/api/v1/applications",
            headers=fy_headers,
            json={"institution_id": str(synth_inst_id), "applicant_type": "first_year", "intended_major": "Physics"},
        ).json()
        created_app_ids.append(uuid.UUID(app2["id"]))
        _complete_all_required_builder_sections(client, fy_headers, app2["id"], "first_year")
        client.post(
            f"/api/v1/applications/{app2['id']}/builder/confirm-review",
            headers=fy_headers,
            json={"confirm_answers_accurate": True},
        )

        def _timeout_transport(_endpoint: str, _payload: dict, _headers: dict):
            raise TimeoutError("Simulated upstream gateway timeout")

        set_provider_transport_for_testing(_timeout_transport)

        sub_timeout = client.post(
            f"/api/v1/applications/{app2['id']}/submit",
            headers=fy_headers,
            json={
                "idempotency_key": f"idem-timeout-{uuid.uuid4().hex[:10]}",
                "submission_mode": "native",
                "confirm_submission_consent": True,
            },
        )
        assert sub_timeout.status_code == 200
        tb = sub_timeout.json()
        assert tb["submitted_natively"] is False
        assert tb["application_status"] == "submitting"
        assert tb["attempt"]["result_status"] == "timed_out_pending_verification"
        assert tb["attempt"]["error_classification"] == "timeout_status_unknown"

        # Blind re-submission while awaiting timeout reconciliation is blocked with 409!
        blind_retry = client.post(
            f"/api/v1/applications/{app2['id']}/submit",
            headers=fy_headers,
            json={
                "idempotency_key": f"idem-blind-retry-{uuid.uuid4().hex[:10]}",
                "submission_mode": "native",
                "confirm_submission_consent": True,
            },
        )
        assert blind_retry.status_code == 409

        # 3. `temporarily_unavailable` & upstream 422 error classification + withdrawal
        _, fy_err_headers = _register_pathway_student(client, "first_year", "fy.upstream")
        app3 = client.post(
            "/api/v1/applications",
            headers=fy_err_headers,
            json={"institution_id": str(synth_inst_id), "applicant_type": "first_year", "intended_major": "Mathematics"},
        ).json()
        created_app_ids.append(uuid.UUID(app3["id"]))
        _complete_all_required_builder_sections(client, fy_err_headers, app3["id"], "first_year")
        client.post(
            f"/api/v1/applications/{app3['id']}/builder/confirm-review",
            headers=fy_err_headers,
            json={"confirm_answers_accurate": True},
        )

        set_provider_transport_for_testing(
            lambda _e, _p, _h: (422, {"detail": "Upstream schema validation error on program code"})
        )
        sub_422 = client.post(
            f"/api/v1/applications/{app3['id']}/submit",
            headers=fy_err_headers,
            json={
                "idempotency_key": f"idem-422-{uuid.uuid4().hex[:10]}",
                "submission_mode": "native",
                "confirm_submission_consent": True,
            },
        ).json()
        assert sub_422["application_status"] == "submission_failed"
        assert sub_422["attempt"]["error_classification"] == "upstream_error"

        with SessionLocal() as real_db:
            real_db.query(UniversitySubmissionIntegration).filter_by(institution_id=synth_inst_id).update(
                {"integration_status": "temporarily_unavailable"}
            )
            real_db.commit()
        client.post(
            f"/api/v1/applications/{app3['id']}/builder/confirm-review",
            headers=fy_err_headers,
            json={"confirm_answers_accurate": True},
        )
        sub_unavail = client.post(
            f"/api/v1/applications/{app3['id']}/submit",
            headers=fy_err_headers,
            json={
                "idempotency_key": f"idem-unavail-{uuid.uuid4().hex[:10]}",
                "submission_mode": "native",
                "confirm_submission_consent": True,
            },
        ).json()
        assert sub_unavail["attempt"]["error_classification"] == "provider_unavailable"

        wd = client.post(
            f"/api/v1/applications/{app3['id']}/withdraw",
            headers=fy_err_headers,
            params={"reason": "Applicant withdrew test workspace"},
        )
        assert wd.status_code == 200
        assert wd.json()["status"] == "withdrawn"

    finally:
        set_provider_transport_for_testing(None)
        with SessionLocal() as real_db:
            if created_app_ids:
                real_db.query(ApplicationSubmissionReceipt).filter(
                    ApplicationSubmissionReceipt.application_id.in_(created_app_ids)
                ).delete(synchronize_session=False)
                real_db.query(ApplicationSubmissionAttempt).filter(
                    ApplicationSubmissionAttempt.application_id.in_(created_app_ids)
                ).delete(synchronize_session=False)
                real_db.query(Application).filter(
                    Application.id.in_(created_app_ids)
                ).delete(synchronize_session=False)
            real_db.query(UniversitySubmissionIntegration).filter_by(institution_id=synth_inst_id).delete()
            real_db.query(Institution).filter_by(id=synth_inst_id).delete()
            real_db.commit()
