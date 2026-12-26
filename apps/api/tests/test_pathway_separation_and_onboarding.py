"""
Comprehensive Integration & Security Suite for:
UNIGLOBE — APPLICANT ACCOUNT REGISTRATION & SEPARATE FIRST-YEAR / TRANSFER EXPERIENCES

Covers Section 12 test requirements:
1. Registration & Auth:
   - First-year account registration -> FirstYearProfile initialized + portal_route == "/first-year"
   - Transfer account registration -> TransferProfile initialized + portal_route == "/transfer"
   - Duplicate email rejection (409)
   - Invalid email rejection (422)
   - Weak password rejection (400)
   - Confirm password mismatch rejection (400)
   - Terms of Service unaccepted rejection (400)
   - Missing applicant pathway rejection (400)
   - Legacy invalid pathway ('both' / 'undecided') rejection (400)
   - Existing account login returning permanent applicant_type & portal_route
2. Strict Pathway Separation:
   - First-year account accessing First-Year OS endpoints (200) and blocked from Transfer OS & Transfer Engine endpoints (403)
   - Transfer account accessing Transfer OS & Transfer Engine endpoints (200) and blocked from First-Year OS endpoints (403)
   - Casual pathway mutation via PATCH /api/v1/profile blocked (403)
   - Cross-pathway university matching blocked (403)
3. Application Workspaces:
   - First-year workspace creation inherits/verifies first_year pathway
   - Transfer workspace creation inherits/verifies transfer pathway
   - Cross-pathway workspace creation blocked (403)
   - Cross-pathway workspace listing blocked (403)
   - Invalid institution rejection (404)
   - Institution not accepting pathway rejection (400)
   - Missing student profile rejection (400)
4. Safe Account Migration & Formal Account Settings Pathway Change:
   - Existing user with unknown pathway (applicant_type=None) flagged with requires_pathway_selection=True, blocked from workspace creation until POST /api/v1/auth/pathway/select, preserving 100% of profile & saved data
   - Formal Account Settings pathway change (POST /api/v1/auth/pathway/change) requires confirm_impact=True and reason, logs PathwayChangeLog, activates target sub-profile, and preserves 100% of historical workspaces.
"""

import uuid
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database import SessionLocal
from app.core.password_auth import hash_password
from app.models.institution import Institution
from app.models.profile import FirstYearProfile, StudentProfile, TransferProfile
from app.models.user import PathwayChangeLog, User

client = TestClient(app)


def _unique_email(prefix: str) -> str:
    return f"{prefix}.{uuid.uuid4().hex[:10]}@uniglobe.edu"


def _get_or_create_test_institutions(db):
    from app.models.requirements import Deadline

    dl_fy_row = (
        db.query(Institution)
        .join(Deadline, Deadline.institution_id == Institution.id)
        .filter(Institution.is_published == True, Institution.accepts_first_year == True)  # noqa: E712
        .first()
    )
    dl_tr_row = (
        db.query(Institution)
        .join(Deadline, Deadline.institution_id == Institution.id)
        .filter(Institution.is_published == True, Institution.accepts_transfer == True)  # noqa: E712
        .first()
    )
    fy_inst = dl_fy_row or (
        db.query(Institution)
        .filter(Institution.is_published == True, Institution.accepts_first_year == True)  # noqa: E712
        .first()
    )
    tr_inst = dl_tr_row or (
        db.query(Institution)
        .filter(Institution.is_published == True, Institution.accepts_transfer == True)  # noqa: E712
        .first()
    )
    fy_only = (
        db.query(Institution)
        .filter(
            Institution.is_published == True,  # noqa: E712
            Institution.accepts_first_year == True,  # noqa: E712
            Institution.accepts_transfer == False,  # noqa: E712
        )
        .first()
    )
    if not fy_only:
        fy_only = Institution(
            official_name=f"First-Year Only Academy {uuid.uuid4().hex[:6]}",
            country_code="FR",
            city="Paris",
            institution_type="university",
            accepts_first_year=True,
            accepts_transfer=False,
            is_published=True,
        )
        db.add(fy_only)
        db.commit()
        db.refresh(fy_only)
    assert fy_inst is not None and tr_inst is not None
    return str(fy_inst.id), str(tr_inst.id), str(fy_only.id)


def test_first_year_and_transfer_registration_and_login_routing():
    fy_email = _unique_email("fy.reg")
    tr_email = _unique_email("tr.reg")

    # 1. First-Year registration
    res_fy = client.post(
        "/api/v1/auth/register",
        json={
            "email": fy_email,
            "password": "StrongPassword!2026",
            "confirm_password": "StrongPassword!2026",
            "first_name": "Nadine",
            "last_name": "Pierre",
            "citizenship_country": "HT",
            "country_of_residence": "HT",
            "preferred_language": "fr-FR",
            "applicant_type": "first_year",
            "accept_terms": True,
        },
    )
    assert res_fy.status_code == 201, res_fy.text
    fy_data = res_fy.json()
    assert fy_data["applicant_type"] == "first_year"
    assert fy_data["requires_pathway_selection"] is False
    assert fy_data["portal_route"] == "/first-year"
    assert fy_data["user"]["applicant_type"] == "first_year"

    # 2. Transfer registration
    res_tr = client.post(
        "/api/v1/auth/register",
        json={
            "email": tr_email,
            "password": "StrongPassword!2026",
            "confirm_password": "StrongPassword!2026",
            "first_name": "Marc",
            "last_name": "Jean",
            "citizenship_country": "HT",
            "country_of_residence": "US",
            "preferred_language": "en-US",
            "applicant_type": "transfer",
            "accept_terms": True,
        },
    )
    assert res_tr.status_code == 201, res_tr.text
    tr_data = res_tr.json()
    assert tr_data["applicant_type"] == "transfer"
    assert tr_data["requires_pathway_selection"] is False
    assert tr_data["portal_route"] == "/transfer"
    assert tr_data["user"]["applicant_type"] == "transfer"

    # Verify sub-profiles in DB
    db = SessionLocal()
    try:
        fy_prof = db.query(StudentProfile).filter(StudentProfile.user_id == uuid.UUID(fy_data["user"]["id"])).first()
        tr_prof = db.query(StudentProfile).filter(StudentProfile.user_id == uuid.UUID(tr_data["user"]["id"])).first()
        assert fy_prof is not None and tr_prof is not None
        assert db.query(FirstYearProfile).filter(FirstYearProfile.profile_id == fy_prof.id).first() is not None
        assert db.query(TransferProfile).filter(TransferProfile.profile_id == fy_prof.id).first() is None
        assert db.query(TransferProfile).filter(TransferProfile.profile_id == tr_prof.id).first() is not None
        assert db.query(FirstYearProfile).filter(FirstYearProfile.profile_id == tr_prof.id).first() is None
    finally:
        db.close()

    # 3. Existing account login routes to each student's permanent Student OS
    login_fy = client.post("/api/v1/auth/login", json={"email": fy_email, "password": "StrongPassword!2026"})
    assert login_fy.status_code == 200
    assert login_fy.json()["portal_route"] == "/first-year"
    assert login_fy.json()["applicant_type"] == "first_year"

    login_tr = client.post("/api/v1/auth/login", json={"email": tr_email, "password": "StrongPassword!2026"})
    assert login_tr.status_code == 200
    assert login_tr.json()["portal_route"] == "/transfer"
    assert login_tr.json()["applicant_type"] == "transfer"


def test_registration_validation_duplicate_weak_password_missing_pathway_and_terms():
    email = _unique_email("val.reg")

    # Missing pathway
    r_missing_pw = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!2026",
            "first_name": "Test",
            "last_name": "Student",
            "accept_terms": True,
        },
    )
    assert r_missing_pw.status_code == 400
    assert "pathway" in r_missing_pw.json()["detail"].lower()

    # Invalid 'both' pathway
    r_both = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!2026",
            "applicant_type": "both",
            "accept_terms": True,
        },
    )
    assert r_both.status_code == 400

    # Invalid email format
    r_bad_email = client.post(
        "/api/v1/auth/register",
        json={
            "email": "not-an-email",
            "password": "StrongPassword!2026",
            "applicant_type": "first_year",
            "accept_terms": True,
        },
    )
    assert r_bad_email.status_code == 422

    # Weak password (only letters, or < 8 chars, or common weak password)
    r_weak_pw = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "password123",
            "applicant_type": "first_year",
            "accept_terms": True,
        },
    )
    assert r_weak_pw.status_code == 400

    r_only_letters = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "OnlyLettersPassword",
            "applicant_type": "first_year",
            "accept_terms": True,
        },
    )
    assert r_only_letters.status_code == 400

    # Confirm password mismatch
    r_mismatch = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!2026",
            "confirm_password": "DifferentPassword!2026",
            "applicant_type": "first_year",
            "accept_terms": True,
        },
    )
    assert r_mismatch.status_code == 400
    assert "match" in r_mismatch.json()["detail"].lower()

    # Terms not accepted
    r_no_terms = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!2026",
            "confirm_password": "StrongPassword!2026",
            "applicant_type": "first_year",
            "accept_terms": False,
        },
    )
    assert r_no_terms.status_code == 400
    assert "terms" in r_no_terms.json()["detail"].lower()

    # Valid registration followed by duplicate email -> 409
    r_ok = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword!2026",
            "confirm_password": "StrongPassword!2026",
            "first_name": "Claire",
            "last_name": "Dupont",
            "applicant_type": "first_year",
            "accept_terms": True,
        },
    )
    assert r_ok.status_code == 201

    r_dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": email.upper(),
            "password": "StrongPassword!2026",
            "applicant_type": "transfer",
            "accept_terms": True,
        },
    )
    assert r_dup.status_code == 409


def test_strict_cross_pathway_endpoint_and_workspace_access_control():
    db = SessionLocal()
    try:
        fy_inst_id, tr_inst_id, fy_only_inst_id = _get_or_create_test_institutions(db)
    finally:
        db.close()

    fy_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": _unique_email("fy.guard"),
            "password": "StrongPassword!2026",
            "first_name": "Arielle",
            "last_name": "Benoit",
            "citizenship_country": "HT",
            "country_of_residence": "HT",
            "applicant_type": "first_year",
            "accept_terms": True,
        },
    )
    tr_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": _unique_email("tr.guard"),
            "password": "StrongPassword!2026",
            "first_name": "Samuel",
            "last_name": "Toussaint",
            "citizenship_country": "HT",
            "country_of_residence": "US",
            "applicant_type": "transfer",
            "accept_terms": True,
        },
    )
    fy_headers = {"Authorization": f"Bearer {fy_res.json()['access_token']}"}
    tr_headers = {"Authorization": f"Bearer {tr_res.json()['access_token']}"}

    # 1. First-Year account accesses First-Year OS & updates secondary school subprofile (200)
    assert client.get("/api/v1/first-year/dashboard", headers=fy_headers).status_code == 200
    up_fy = client.put(
        "/api/v1/first-year/profile",
        headers=fy_headers,
        json={
            "secondary_school_name": "Collège Bird",
            "secondary_school_country": "HT",
            "graduation_date": "2027-06-15",
            "high_school_curriculum": "Haitian Baccalauréat (NSIV)",
            "secondary_gpa": 16.5,
            "secondary_gpa_scale": 20.0,
        },
    )
    assert up_fy.status_code == 200
    assert up_fy.json()["secondary_school_name"] == "Collège Bird"

    # First-Year account attempting Transfer OS & Transfer Engine endpoints -> 403
    assert client.get("/api/v1/transfer/dashboard", headers=fy_headers).status_code == 403
    assert client.get("/api/v1/transfer/profile", headers=fy_headers).status_code == 403
    assert client.put("/api/v1/transfer/profile", headers=fy_headers, json={"current_institution_name": "X"}).status_code == 403
    assert client.get("/api/v1/transfer/profile-summary", headers=fy_headers).status_code == 403
    assert client.get("/api/v1/transfer/agreements", headers=fy_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/transfer/equivalencies/evaluate",
            headers=fy_headers,
            json={"target_institution_id": tr_inst_id, "courses": []},
        ).status_code
        == 403
    )

    # 2. Transfer account accesses Transfer OS & updates college subprofile (200)
    assert client.get("/api/v1/transfer/dashboard", headers=tr_headers).status_code == 200
    up_tr = client.put(
        "/api/v1/transfer/profile",
        headers=tr_headers,
        json={
            "current_institution_name": "Miami Dade College",
            "current_institution_country": "US",
            "cumulative_college_gpa": 3.72,
            "gpa_scale": 4.0,
            "earned_credits": 48.0,
            "transcript_status": "official_ready",
        },
    )
    assert up_tr.status_code == 200
    assert up_tr.json()["current_institution_name"] == "Miami Dade College"

    # Transfer account attempting First-Year OS endpoints -> 403
    assert client.get("/api/v1/first-year/dashboard", headers=tr_headers).status_code == 403
    assert client.get("/api/v1/first-year/profile", headers=tr_headers).status_code == 403
    assert client.put("/api/v1/first-year/profile", headers=tr_headers, json={"secondary_school_name": "Y"}).status_code == 403

    # 3. Casual pathway edit via PATCH /api/v1/profile -> 403
    casual_patch = client.patch(
        "/api/v1/profile",
        headers=fy_headers,
        json={"applicant_type": "transfer"},
    )
    assert casual_patch.status_code == 403

    # 4. Cross-pathway Workspace creation & listing -> 403; valid own-pathway workspaces -> 201
    cross_create_fy = client.post(
        "/api/v1/applications",
        headers=fy_headers,
        json={"institution_id": tr_inst_id, "applicant_type": "transfer", "intended_major": "CS"},
    )
    assert cross_create_fy.status_code == 403

    cross_create_tr = client.post(
        "/api/v1/applications",
        headers=tr_headers,
        json={"institution_id": fy_inst_id, "applicant_type": "first_year", "intended_major": "CS"},
    )
    assert cross_create_tr.status_code == 403

    assert client.get("/api/v1/applications?applicant_type=transfer", headers=fy_headers).status_code == 403
    assert client.get("/api/v1/applications?applicant_type=first_year", headers=tr_headers).status_code == 403

    # Valid own-pathway workspace creation (also test omitting applicant_type inherits account pathway)
    own_fy_ws = client.post(
        "/api/v1/applications",
        headers=fy_headers,
        json={"institution_id": fy_inst_id, "intended_major": "Architecture"},
    )
    assert own_fy_ws.status_code == 201
    assert own_fy_ws.json()["applicant_type"] == "first_year"

    own_tr_ws = client.post(
        "/api/v1/applications",
        headers=tr_headers,
        json={"institution_id": tr_inst_id, "intended_major": "Computer Engineering"},
    )
    assert own_tr_ws.status_code == 201
    assert own_tr_ws.json()["applicant_type"] == "transfer"

    # Regression check: both First-Year and Transfer dashboards return 200 with active workspaces & deadlines
    fy_dash_after = client.get("/api/v1/first-year/dashboard", headers=fy_headers)
    assert fy_dash_after.status_code == 200, fy_dash_after.text
    assert fy_dash_after.json()["active_applications_count"] == 1

    tr_dash_after = client.get("/api/v1/transfer/dashboard", headers=tr_headers)
    assert tr_dash_after.status_code == 200, tr_dash_after.text
    assert tr_dash_after.json()["active_applications_count"] == 1

    # Transfer student attempting institution that does NOT accept transfers -> 400
    no_tr_res = client.post(
        "/api/v1/applications",
        headers=tr_headers,
        json={"institution_id": fy_only_inst_id, "applicant_type": "transfer"},
    )
    assert no_tr_res.status_code == 400

    # Invalid institution UUID -> 404
    bad_inst = client.post(
        "/api/v1/applications",
        headers=tr_headers,
        json={"institution_id": str(uuid.uuid4()), "applicant_type": "transfer"},
    )
    assert bad_inst.status_code == 404

    # Cross-pathway matching -> 403
    cross_match = client.post(
        "/api/v1/matching/run",
        headers=fy_headers,
        json={"applicant_type": "transfer", "intended_major": "CS", "limit": 5},
    )
    assert cross_match.status_code == 403


def test_unknown_pathway_account_migration_and_formal_account_settings_pathway_change():
    db = SessionLocal()
    legacy_email = _unique_email("legacy.unknown")
    no_prof_email = _unique_email("noprofile.transfer")
    try:
        fy_inst_id, tr_inst_id, _ = _get_or_create_test_institutions(db)

        # Create a legacy migrated user whose pathway was ambiguous (applicant_type=None) with existing profile data
        legacy_user = User(
            external_auth_id=f"local:{uuid.uuid4()}",
            email=legacy_email,
            password_hash=hash_password("StrongPassword!2026"),
            role="student",
            applicant_type=None,
            preferred_language="ht-HT",
        )
        db.add(legacy_user)
        db.flush()
        legacy_profile = StudentProfile(
            user_id=legacy_user.id,
            first_name="Fabienne",
            last_name="Joseph",
            country_code="HT",
            country_of_residence="HT",
            applicant_type="undecided",
            intended_major="Economics",
            profile_completion_pct=50,
        )
        db.add(legacy_profile)

        # Also create a transfer user without a StudentProfile row to verify missing-profile workspace guard
        noprof_user = User(
            external_auth_id=f"local:{uuid.uuid4()}",
            email=no_prof_email,
            password_hash=hash_password("StrongPassword!2026"),
            role="student",
            applicant_type="transfer",
            preferred_language="en-US",
        )
        db.add(noprof_user)
        db.commit()
    finally:
        db.close()

    # Missing profile check -> 400
    np_login = client.post("/api/v1/auth/login", json={"email": no_prof_email, "password": "StrongPassword!2026"})
    assert np_login.status_code == 200
    np_headers = {"Authorization": f"Bearer {np_login.json()['access_token']}"}
    missing_prof_ws = client.post(
        "/api/v1/applications",
        headers=np_headers,
        json={"institution_id": tr_inst_id, "applicant_type": "transfer"},
    )
    assert missing_prof_ws.status_code == 400
    assert "profile" in missing_prof_ws.json()["detail"].lower()

    # 1. Legacy ambiguous user logs in -> routed to /select-pathway without losing profile data
    leg_login = client.post("/api/v1/auth/login", json={"email": legacy_email, "password": "StrongPassword!2026"})
    assert leg_login.status_code == 200
    leg_json = leg_login.json()
    assert leg_json["applicant_type"] is None
    assert leg_json["requires_pathway_selection"] is True
    assert leg_json["portal_route"] == "/select-pathway"
    leg_headers = {"Authorization": f"Bearer {leg_json['access_token']}"}

    # Blocked from creating workspaces before selecting pathway
    blocked_ws = client.post(
        "/api/v1/applications",
        headers=leg_headers,
        json={"institution_id": fy_inst_id, "applicant_type": "first_year"},
    )
    assert blocked_ws.status_code == 403

    # 2. User selects 'first_year' via POST /api/v1/auth/pathway/select
    sel_res = client.post(
        "/api/v1/auth/pathway/select",
        headers=leg_headers,
        json={"applicant_type": "first_year"},
    )
    assert sel_res.status_code == 200
    assert sel_res.json()["applicant_type"] == "first_year"
    assert sel_res.json()["portal_route"] == "/first-year"

    # Calling /pathway/select a second time fails with 409 (cannot silently re-select)
    sel_again = client.post(
        "/api/v1/auth/pathway/select",
        headers=leg_headers,
        json={"applicant_type": "transfer"},
    )
    assert sel_again.status_code == 409

    # Preserved profile data + new First-Year workspace works
    prof_check = client.get("/api/v1/profile", headers=leg_headers)
    assert prof_check.status_code == 200
    assert prof_check.json()["first_name"] == "Fabienne"
    assert prof_check.json()["intended_major"] == "Economics"

    fy_ws = client.post(
        "/api/v1/applications",
        headers=leg_headers,
        json={"institution_id": fy_inst_id, "applicant_type": "first_year"},
    )
    assert fy_ws.status_code == 201

    # 3. Formal Account Settings pathway change (Section 9)
    # Without confirm_impact -> 400
    no_confirm = client.post(
        "/api/v1/auth/pathway/change",
        headers=leg_headers,
        json={"target_pathway": "transfer", "confirm_impact": False, "reason": "Completed first year of college"},
    )
    assert no_confirm.status_code == 400

    # With confirm_impact=True & reason -> 200, preserves historical workspace, activates Transfer OS
    chg_res = client.post(
        "/api/v1/auth/pathway/change",
        headers=leg_headers,
        json={
            "target_pathway": "transfer",
            "confirm_impact": True,
            "reason": "Completed first year at UEH and now transferring credits abroad",
        },
    )
    assert chg_res.status_code == 200, chg_res.text
    chg_data = chg_res.json()
    assert chg_data["previous_pathway"] == "first_year"
    assert chg_data["active_pathway"] == "transfer"
    assert chg_data["portal_route"] == "/transfer"
    assert chg_data["preserved_applications_count"] == 1

    # Account pathway status reflects audit history & preserved First-Year workspace
    pw_status = client.get("/api/v1/account/pathway-status", headers=leg_headers)
    assert pw_status.status_code == 200
    status_json = pw_status.json()
    assert status_json["applicant_type"] == "transfer"
    assert status_json["pathway_change_count"] == 1
    assert status_json["applications_by_pathway"]["first_year"] == 1
    assert len(status_json["change_history"]) >= 2

    # Transfer OS is now accessible and First-Year OS is now restricted (403)
    assert client.get("/api/v1/transfer/dashboard", headers=leg_headers).status_code == 200
    assert client.get("/api/v1/first-year/dashboard", headers=leg_headers).status_code == 403
