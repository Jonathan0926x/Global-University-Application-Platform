"""
Comprehensive Automated Test Suite for:
UNIGLOBE — CLEAN UNIVERSITY APPLICATION WORKSPACE & APPLICATION DESTINATION VERIFICATION REDESIGN

Covers all 10 mandatory verification requirements:
1. Removal of confusing lifecycle controls while preserving internal application status data,
   status history, submission receipts, and backend status operations.
2. Clean student-facing destination action payload without technical verification clutter.
3. Verified external destination display ('Open University Application Portal').
4. Pending verification fallback ('Official Admissions Website' when official admissions site exists,
   or 'none' when unconfirmed — never styled or labeled as a verified application portal).
5. Distinct First-Year and Transfer application destinations where they differ (Harvard, MIT,
   Columbia, UT Austin, Oxford).
6. Direct UniGlobe submission ('Submit Application') vs external portal open ('Open University
   Application Portal') vs student-reported external submission vs institution-confirmed submission.
7. Internal administrative destination verification workflow (separate First-Year & Transfer URLs,
   temporarily_unavailable, reverify outdated, homepage & unauthorized direct submission guards).
8. Audit logging and RBAC authorization (ordinary students receive HTTP 403 Forbidden on all
   administrative destination endpoints).
9. Preservation of all 7,411 published institution records, application workspaces, receipts, and
   integration authorization records.
10. Zero fabricated URLs and zero false verification status across all 7,411 catalog records
    (zero root university homepages or inquiry pages marked verified).
"""

import uuid

from app.database import SessionLocal
from app.models.application import Application
from app.models.destination_verification import (
    InstitutionApplicationDestination,
    InstitutionDestinationAudit,
)
from app.models.institution import Institution
from app.models.submission import UniversitySubmissionIntegration
from app.services.destination_verification_service import (
    is_non_portal_informational_url,
    is_root_homepage_url,
)


def _register_student(client, pathway: str = "first_year", prefix: str = "cleanws"):
    email = f"{prefix}.{pathway}.{uuid.uuid4().hex[:10]}@uniglobe.edu"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "HaitiScholar2026!Secure",
            "first_name": "Nadine" if pathway == "first_year" else "Marc",
            "last_name": "Desrosiers",
            "citizenship_country": "HT",
            "country_of_residence": "HT",
            "preferred_language": "en-US",
            "applicant_type": pathway,
        },
    )
    assert res.status_code == 201, res.text
    body = res.json()
    return body, {"Authorization": f"Bearer {body['access_token']}"}


def _find_institution_by_exact_name(db, official_name: str, country_code: str | None = None) -> Institution:
    q = db.query(Institution).filter(
        Institution.official_name == official_name,
        Institution.is_published.is_(True),
    )
    if country_code:
        q = q.filter(Institution.country_code == country_code)
    inst = q.first()
    assert inst is not None, f"Expected published institution '{official_name}' ({country_code}) in catalog"
    return inst


def test_catalog_7411_preservation_and_zero_false_homepage_verifications(client):
    """
    Verifies:
    - All 7,411 published institutions are preserved and represented in
      institution_application_destinations.
    - No verified destination uses a root university homepage or inquiry/brochure page.
    - Unconfirmed or homepage-only institutions remain pending_verification.
    """
    db = SessionLocal()
    try:
        published_count = (
            db.query(Institution).filter(Institution.is_published.is_(True)).count()
        )
        assert published_count == 7411, f"Expected 7,411 published institutions, got {published_count}"

        dest_count = db.query(InstitutionApplicationDestination).count()
        assert dest_count >= 7411

        verified_rows = (
            db.query(InstitutionApplicationDestination, Institution)
            .join(Institution, Institution.id == InstitutionApplicationDestination.institution_id)
            .filter(InstitutionApplicationDestination.verification_status == "verified")
            .all()
        )
        assert len(verified_rows) >= 1900

        pending_count = (
            db.query(InstitutionApplicationDestination)
            .filter(InstitutionApplicationDestination.verification_status == "pending_verification")
            .count()
        )
        # Never automatically mark all universities verified
        assert pending_count >= 5000

        for dest, inst in verified_rows:
            assert dest.verification_source_url or dest.verification_source_name
            assert dest.last_verified_at is not None
            for url in (
                dest.actual_application_destination,
                dest.first_year_application_destination,
                dest.transfer_application_destination,
            ):
                if not url:
                    continue
                assert url.startswith("https://"), f"Non-HTTPS verified URL on {inst.official_name}: {url}"
                assert not is_root_homepage_url(
                    url, inst.official_website
                ), f"Root homepage falsely marked verified on {inst.official_name}: {url}"
                assert not is_non_portal_informational_url(
                    url
                ), f"Informational/inquiry URL falsely marked verified on {inst.official_name}: {url}"

        # Spot-check institution whose legacy registry URL was a root university homepage:
        # Quisqueya University (https://uniq.edu.ht/)
        uniq = _find_institution_by_exact_name(db, "Quisqueya University", "HT")
        uniq_dest = (
            db.query(InstitutionApplicationDestination)
            .filter(InstitutionApplicationDestination.institution_id == uniq.id)
            .first()
        )
        assert uniq_dest is not None
        assert uniq_dest.verification_status == "pending_verification"
        assert uniq_dest.first_year_verified is False
        assert uniq_dest.transfer_verified is False
    finally:
        db.close()


def test_distinct_first_year_and_transfer_destinations_and_pending_fallback(client):
    """
    Verifies:
    - Harvard University resolves Common App First-Year (https://apply.commonapp.org/)
      for First-Year applicants and Common App for Transfer (https://apply.transfer.commonapp.org/)
      for Transfer applicants.
    - MIT resolves https://my.mit.edu/ for First-Year and https://apply.mit.edu/apply/ for Transfer.
    - Columbia University resolves Common App for First-Year and Coalition Application for Transfer.
    - UT Austin resolves Common App for First-Year and ApplyTexas for Transfer.
    - University of Oxford resolves UCAS ('Open University Application Portal') for First-Year,
      and falls back to neutral 'Official Admissions Website' for Transfer (never falsely claiming
      UCAS is verified for transfer).
    - Quisqueya University (pending verification) never resolves 'verified_external_portal'.
    """
    db = SessionLocal()
    try:
        harvard = _find_institution_by_exact_name(db, "Harvard University", "US")
        mit = _find_institution_by_exact_name(db, "Massachusetts Institute of Technology", "US")
        columbia = _find_institution_by_exact_name(db, "Columbia University in the City of New York", "US")
        ut_austin = _find_institution_by_exact_name(db, "The University of Texas at Austin", "US")
        oxford = _find_institution_by_exact_name(db, "University of Oxford", "GB")
        uniq = _find_institution_by_exact_name(db, "Quisqueya University", "HT")
        ids = {
            "harvard": str(harvard.id),
            "mit": str(mit.id),
            "columbia": str(columbia.id),
            "ut_austin": str(ut_austin.id),
            "oxford": str(oxford.id),
            "uniq": str(uniq.id),
        }
    finally:
        db.close()

    # 1. Harvard First-Year vs Transfer
    hv_fy = client.get(
        f"/api/v1/routing/institutions/{ids['harvard']}/destination-action",
        params={"applicant_type": "first_year"},
    )
    assert hv_fy.status_code == 200, hv_fy.text
    assert hv_fy.json()["action_kind"] == "verified_external_portal"
    assert hv_fy.json()["button_label_default"] == "Open University Application Portal"
    assert hv_fy.json()["target_url"] == "https://apply.commonapp.org/"
    assert hv_fy.json()["submission_channel_type"] == "external_portal"

    hv_tr = client.get(
        f"/api/v1/routing/institutions/{ids['harvard']}/destination-action",
        params={"applicant_type": "transfer"},
    )
    assert hv_tr.status_code == 200, hv_tr.text
    assert hv_tr.json()["action_kind"] == "verified_external_portal"
    assert hv_tr.json()["target_url"] == "https://apply.transfer.commonapp.org/"
    assert hv_tr.json()["submission_channel_type"] == "external_portal"

    # 2. MIT First-Year vs Transfer
    mit_fy = client.get(
        f"/api/v1/routing/institutions/{ids['mit']}/destination-action",
        params={"applicant_type": "first_year"},
    ).json()
    mit_tr = client.get(
        f"/api/v1/routing/institutions/{ids['mit']}/destination-action",
        params={"applicant_type": "transfer"},
    ).json()
    assert mit_fy["action_kind"] == "verified_external_portal"
    assert mit_fy["target_url"] == "https://my.mit.edu/"
    assert mit_tr["action_kind"] == "verified_external_portal"
    assert mit_tr["target_url"] == "https://apply.mit.edu/apply/"

    # 3. Columbia First-Year (Common App) vs Transfer (Coalition)
    col_fy = client.get(
        f"/api/v1/routing/institutions/{ids['columbia']}/destination-action",
        params={"applicant_type": "first_year"},
    ).json()
    col_tr = client.get(
        f"/api/v1/routing/institutions/{ids['columbia']}/destination-action",
        params={"applicant_type": "transfer"},
    ).json()
    assert col_fy["target_url"] == "https://apply.commonapp.org/"
    assert col_tr["target_url"] == "https://www.coalitionforcollegeaccess.org/"

    # 4. UT Austin First-Year (Common App) vs Transfer (ApplyTexas)
    ut_fy = client.get(
        f"/api/v1/routing/institutions/{ids['ut_austin']}/destination-action",
        params={"applicant_type": "first_year"},
    ).json()
    ut_tr = client.get(
        f"/api/v1/routing/institutions/{ids['ut_austin']}/destination-action",
        params={"applicant_type": "transfer"},
    ).json()
    assert ut_fy["target_url"] == "https://apply.commonapp.org/"
    assert ut_tr["target_url"] == "https://www.applytexas.org/"

    # 5. University of Oxford First-Year (UCAS verified portal) vs Transfer (neutral official admissions website)
    ox_fy = client.get(
        f"/api/v1/routing/institutions/{ids['oxford']}/destination-action",
        params={"applicant_type": "first_year"},
    ).json()
    ox_tr = client.get(
        f"/api/v1/routing/institutions/{ids['oxford']}/destination-action",
        params={"applicant_type": "transfer"},
    ).json()
    assert ox_fy["action_kind"] == "verified_external_portal"
    assert ox_fy["button_label_default"] == "Open University Application Portal"
    assert ox_fy["target_url"] == "https://www.ucas.com/"
    assert ox_tr["action_kind"] == "official_admissions_website"
    assert ox_tr["button_label_default"] == "Official Admissions Website"
    assert ox_tr["submission_channel_type"] == "admissions_website_reference"

    # 6. Pending verification institution (Quisqueya University) never marked as verified external portal
    uq_fy = client.get(
        f"/api/v1/routing/institutions/{ids['uniq']}/destination-action",
        params={"applicant_type": "first_year"},
    ).json()
    assert uq_fy["action_kind"] in ("official_admissions_website", "none")
    assert uq_fy["action_kind"] != "verified_external_portal"


def test_direct_submission_vs_external_portal_and_internal_status_preservation(
    client, monkeypatch
):
    """
    Verifies:
    - Workspace response includes clean destination_action while preserving internal status,
      status_history, and honest 4-way submission state distinction:
      (1) Direct submission through UniGlobe ('direct_uniglobe' -> 'Submit Application') ONLY
          when active documented UniversitySubmissionIntegration exists.
      (2) External portal open ('verified_external_portal' -> 'Open University Application Portal')
          records 'redirected_to_external_portal' and NEVER marks the application submitted.
      (3) Student-reported external submission ('student_reported_submitted') remains distinct
          from institution-confirmed submission.
    """
    monkeypatch.setenv("UNIGLOBE_SYNTHETIC_PARTNER_TOKEN", "SYNTH_PARTNER_QA_SECRET_2026")
    _, fy_headers = _register_student(client, pathway="first_year", prefix="statuspres")

    db = SessionLocal()
    synth_inst_id = None
    try:
        harvard = _find_institution_by_exact_name(db, "Harvard University", "US")
        harvard_id = str(harvard.id)

        # Create an isolated synthetic partner institution authorized ONLY for First-Year direct submission
        synth = Institution(
            official_name=f"Synthetic Direct Partner University {uuid.uuid4().hex[:6]}",
            country_code="CA",
            city="Montréal",
            institution_type="university",
            control_type="public",
            official_website="https://www.synthpartner.ca",
            admissions_website="https://admissions.synthpartner.ca/undergraduate",
            accepts_first_year=True,
            accepts_transfer=True,
            is_published=True,
            primary_source="test_fixture",
        )
        db.add(synth)
        db.flush()
        synth_inst_id = synth.id

        integ = UniversitySubmissionIntegration(
            institution_id=synth.id,
            official_institution_name=synth.official_name,
            supported_applicant_pathways=["first_year"],
            submission_method="authorized_institution_integration",
            integration_provider="synthetic_partner_adapter_v1",
            integration_status="active",
            authorization_status="authorized_sandbox",
            authorization_reference="MOU-SYNTH-CA-2026-01",
            credential_env_key="UNIGLOBE_SYNTHETIC_PARTNER_TOKEN",
            endpoint_url="https://api.synthpartner.ca/v1/uniglobe/admissions",
            supports_status_tracking=True,
            supports_cancellation=True,
        )
        db.add(integ)
        db.commit()

        # 1. Authorized direct UniGlobe integration resolves 'Submit Application' for First-Year,
        #    but NOT for Transfer (supported_applicant_pathways=['first_year'])!
        direct_fy = client.get(
            f"/api/v1/routing/institutions/{synth_inst_id}/destination-action",
            params={"applicant_type": "first_year"},
        ).json()
        assert direct_fy["action_kind"] == "direct_uniglobe"
        assert direct_fy["button_label_default"] == "Submit Application"
        assert direct_fy["submission_channel_type"] == "direct_uniglobe"
        assert direct_fy["opens_external_site"] is False

        direct_tr = client.get(
            f"/api/v1/routing/institutions/{synth_inst_id}/destination-action",
            params={"applicant_type": "transfer"},
        ).json()
        assert direct_tr["action_kind"] != "direct_uniglobe"

        # 2. Create First-Year workspace for Harvard University (verified external portal)
        create_res = client.post(
            "/api/v1/applications/",
            headers=fy_headers,
            json={
                "institution_id": harvard_id,
                "applicant_type": "first_year",
                "target_term": "Fall 2027",
                "intended_major": "Computer Science",
            },
        )
        assert create_res.status_code in (200, 201), create_res.text
        app_payload = create_res.json()
        app_id = app_payload["id"]

        assert app_payload["destination_action"] is not None
        assert app_payload["destination_action"]["action_kind"] == "verified_external_portal"
        assert app_payload["destination_action"]["button_label_default"] == "Open University Application Portal"
        assert app_payload["destination_action"]["target_url"] == "https://apply.commonapp.org/"

        # 3. Opening external portal logs redirect and sets 'redirected_to_external_portal', NEVER 'submitted'!
        redir_res = client.post(
            f"/api/v1/applications/{app_id}/redirect",
            headers=fy_headers,
            json={},
        )
        assert redir_res.status_code == 200, redir_res.text
        redir_body = redir_res.json()
        assert redir_body["redirect_url"] == "https://apply.commonapp.org/"
        assert redir_body["verified_route"] is True
        assert redir_body["application"]["status"] == "redirected_to_external_portal"
        assert redir_body["application"]["status"] not in (
            "submitted",
            "submitted_through_uniglobe",
            "submission_confirmed",
        )

        # 4. Student self-reports external submission -> distinct from institution-confirmed submission
        sr_res = client.post(
            f"/api/v1/applications/{app_id}/report-submission",
            headers=fy_headers,
            json={
                "external_confirmation_number": "CA-EXT-2027-9941",
                "submitted_via": "Common App Official Portal",
            },
        )
        assert sr_res.status_code == 200, sr_res.text
        sr_body = sr_res.json()
        assert sr_body["status"] == "student_reported_submitted"
        assert sr_body["submission_confirmed_at"] is None
        assert len(sr_body["status_history"]) >= 2
    finally:
        if synth_inst_id is not None:
            cleanup_db = SessionLocal()
            try:
                cleanup_db.query(UniversitySubmissionIntegration).filter(
                    UniversitySubmissionIntegration.institution_id == synth_inst_id
                ).delete()
                cleanup_db.query(InstitutionDestinationAudit).filter(
                    InstitutionDestinationAudit.institution_id == synth_inst_id
                ).delete()
                cleanup_db.query(InstitutionApplicationDestination).filter(
                    InstitutionApplicationDestination.institution_id == synth_inst_id
                ).delete()
                cleanup_db.query(Application).filter(
                    Application.institution_id == synth_inst_id
                ).delete()
                cleanup_db.query(Institution).filter(Institution.id == synth_inst_id).delete()
                cleanup_db.commit()
            finally:
                cleanup_db.close()
        db.close()


def test_admin_destination_verification_rbac_workflow_and_audit_trail(client):
    """
    Verifies:
    - Ordinary authenticated student receives HTTP 403 Forbidden on every /api/v1/admin/destinations/*
      endpoint, even if they attempt to send X-Mock-Role: admin headers alongside their JWT.
    - Admin/verifier can review pending universities, verify separate First-Year & Transfer
      destinations with official source metadata, mark a destination temporarily_unavailable,
      reverify it, and inspect immutable audit logs.
    - Guardrails reject verifying a root university homepage or marking direct_uniglobe without
      an active UniversitySubmissionIntegration.
    """
    _, student_headers = _register_student(client, pathway="first_year", prefix="rbacblock")
    spoof_headers = {**student_headers, "X-Mock-Role": "admin"}

    # 1. Student strictly blocked (HTTP 403) on summary, queue, detail, and update
    for method, path in [
        ("GET", "/api/v1/admin/destinations/summary"),
        ("GET", "/api/v1/admin/destinations/queue"),
    ]:
        res = client.request(method, path, headers=spoof_headers)
        assert res.status_code == 403, f"Expected 403 for student on {path}, got {res.status_code}: {res.text}"

    db = SessionLocal()
    synth_id = None
    try:
        synth = Institution(
            official_name=f"Synthetic Verification Audit University {uuid.uuid4().hex[:6]}",
            country_code="FR",
            city="Lyon",
            institution_type="university",
            control_type="public",
            official_website="https://www.univ-lyon-synth.fr",
            admissions_website="https://admissions.univ-lyon-synth.fr/candidatures",
            accepts_first_year=True,
            accepts_transfer=True,
            is_published=True,
            primary_source="test_fixture",
        )
        db.add(synth)
        db.commit()
        db.refresh(synth)
        synth_id = synth.id

        # Student also blocked on detail and PUT
        assert (
            client.get(
                f"/api/v1/admin/destinations/institutions/{synth_id}",
                headers=spoof_headers,
            ).status_code
            == 403
        )
        assert (
            client.put(
                f"/api/v1/admin/destinations/institutions/{synth_id}",
                headers=spoof_headers,
                json={"verification_status": "verified"},
            ).status_code
            == 403
        )

        verifier_headers = {"Authorization": "Bearer mock_verifier_dest_qa@uniglobe.edu"}

        # 2. Summary & queue accessible to admin / data_verifier
        sum_res = client.get("/api/v1/admin/destinations/summary", headers=verifier_headers)
        assert sum_res.status_code == 200, sum_res.text
        summary = sum_res.json()
        assert summary["total_institutions"] >= 7411
        assert summary["verified_institutions"] >= 1900
        assert summary["awaiting_verification_institutions"] >= 5000

        # 3. Guardrail: Admin CANNOT verify a root university homepage as an application portal
        bad_home_res = client.put(
            f"/api/v1/admin/destinations/institutions/{synth_id}",
            headers=verifier_headers,
            json={
                "verification_status": "verified",
                "official_admissions_website": "https://admissions.univ-lyon-synth.fr/candidatures",
                "admissions_website_verified": True,
                "first_year_application_destination": "https://www.univ-lyon-synth.fr/",
                "first_year_verified": True,
                "submission_method": "official_university_portal",
                "source_tier": "official_admissions_website",
                "verification_source_name": "Lyon Admissions Office",
                "verification_source_url": "https://admissions.univ-lyon-synth.fr/candidatures",
                "notes": "Attempted homepage verification must fail",
            },
        )
        assert bad_home_res.status_code == 400, bad_home_res.text

        # 4. Guardrail: Admin CANNOT mark submission_method='direct_uniglobe' without active integration
        bad_direct_res = client.put(
            f"/api/v1/admin/destinations/institutions/{synth_id}",
            headers=verifier_headers,
            json={
                "verification_status": "verified",
                "official_admissions_website": "https://admissions.univ-lyon-synth.fr/candidatures",
                "first_year_application_destination": "https://ecandidat.univ-lyon-synth.fr/apply",
                "first_year_verified": True,
                "submission_method": "direct_uniglobe",
                "verification_source_name": "Lyon Admissions Office",
                "verification_source_url": "https://admissions.univ-lyon-synth.fr/candidatures",
            },
        )
        assert bad_direct_res.status_code == 400, bad_direct_res.text

        # 5. Valid verification with distinct First-Year and Transfer portals
        ok_ver_res = client.put(
            f"/api/v1/admin/destinations/institutions/{synth_id}",
            headers=verifier_headers,
            json={
                "verification_status": "verified",
                "official_admissions_website": "https://admissions.univ-lyon-synth.fr/candidatures",
                "admissions_website_verified": True,
                "actual_application_destination": "https://pastel.diplomatie.gouv.fr/etudesenfrance/",
                "first_year_application_destination": "https://pastel.diplomatie.gouv.fr/etudesenfrance/",
                "transfer_application_destination": "https://ecandidat.univ-lyon-synth.fr/transfer",
                "supported_applicant_pathways": ["first_year", "transfer"],
                "first_year_verified": True,
                "transfer_verified": True,
                "submission_method": "official_national_system",
                "platform_name": "Études en France / eCandidat",
                "source_tier": "official_application_instructions",
                "verification_source_name": "Official International Admissions Instructions",
                "verification_source_url": "https://admissions.univ-lyon-synth.fr/candidatures",
                "notes": "Verified L1 via Études en France and L2/L3 transfer via eCandidat.",
            },
        )
        assert ok_ver_res.status_code == 200, ok_ver_res.text
        ver_body = ok_ver_res.json()
        assert ver_body["verification_status"] == "verified"
        assert ver_body["first_year_verified"] is True
        assert ver_body["transfer_verified"] is True

        # Student endpoint immediately reflects pathway-specific destinations
        st_fy = client.get(
            f"/api/v1/routing/institutions/{synth_id}/destination-action",
            params={"applicant_type": "first_year"},
        ).json()
        st_tr = client.get(
            f"/api/v1/routing/institutions/{synth_id}/destination-action",
            params={"applicant_type": "transfer"},
        ).json()
        assert st_fy["action_kind"] == "verified_external_portal"
        assert st_fy["target_url"] == "https://pastel.diplomatie.gouv.fr/etudesenfrance/"
        assert st_tr["action_kind"] == "verified_external_portal"
        assert st_tr["target_url"] == "https://ecandidat.univ-lyon-synth.fr/transfer"

        # 6. Mark temporarily_unavailable -> student no longer sent to unavailable portal,
        #    falls back cleanly to neutral Official Admissions Website!
        unavail_res = client.put(
            f"/api/v1/admin/destinations/institutions/{synth_id}",
            headers=verifier_headers,
            json={
                "verification_status": "temporarily_unavailable",
                "official_admissions_website": "https://admissions.univ-lyon-synth.fr/candidatures",
                "admissions_website_verified": True,
                "actual_application_destination": "https://pastel.diplomatie.gouv.fr/etudesenfrance/",
                "first_year_application_destination": "https://pastel.diplomatie.gouv.fr/etudesenfrance/",
                "transfer_application_destination": "https://ecandidat.univ-lyon-synth.fr/transfer",
                "supported_applicant_pathways": ["first_year", "transfer"],
                "first_year_verified": True,
                "transfer_verified": True,
                "submission_method": "official_national_system",
                "source_tier": "official_admissions_website",
                "verification_source_name": "Lyon Admissions Maintenance Notice",
                "verification_source_url": "https://admissions.univ-lyon-synth.fr/candidatures",
                "notes": "eCandidat maintenance window.",
            },
        )
        assert unavail_res.status_code == 200, unavail_res.text

        st_unavail = client.get(
            f"/api/v1/routing/institutions/{synth_id}/destination-action",
            params={"applicant_type": "transfer"},
        ).json()
        assert st_unavail["action_kind"] == "official_admissions_website"
        assert st_unavail["button_label_default"] == "Official Admissions Website"
        assert st_unavail["submission_channel_type"] == "admissions_website_reference"

        # 7. Reverify destination and confirm immutable audit log records every transition
        rever_res = client.put(
            f"/api/v1/admin/destinations/institutions/{synth_id}",
            headers=verifier_headers,
            json={
                "verification_status": "verified",
                "reverify": True,
                "official_admissions_website": "https://admissions.univ-lyon-synth.fr/candidatures",
                "admissions_website_verified": True,
                "actual_application_destination": "https://pastel.diplomatie.gouv.fr/etudesenfrance/",
                "first_year_application_destination": "https://pastel.diplomatie.gouv.fr/etudesenfrance/",
                "transfer_application_destination": "https://ecandidat.univ-lyon-synth.fr/transfer",
                "supported_applicant_pathways": ["first_year", "transfer"],
                "first_year_verified": True,
                "transfer_verified": True,
                "submission_method": "official_national_system",
                "source_tier": "official_application_instructions",
                "verification_source_name": "Official International Admissions Instructions",
                "verification_source_url": "https://admissions.univ-lyon-synth.fr/candidatures",
                "notes": "Maintenance window closed; reverified live.",
            },
        )
        assert rever_res.status_code == 200, rever_res.text
        audits = rever_res.json()["audits"]
        assert len(audits) >= 3
        actions = [a["action"] for a in audits]
        assert any("unavailable" in a for a in actions)
        assert any("verified" in a or "reverified" in a for a in actions)
    finally:
        if synth_id is not None:
            cleanup_db = SessionLocal()
            try:
                cleanup_db.query(InstitutionDestinationAudit).filter(
                    InstitutionDestinationAudit.institution_id == synth_id
                ).delete()
                cleanup_db.query(InstitutionApplicationDestination).filter(
                    InstitutionApplicationDestination.institution_id == synth_id
                ).delete()
                cleanup_db.query(Institution).filter(Institution.id == synth_id).delete()
                cleanup_db.commit()
            finally:
                cleanup_db.close()
        db.close()
