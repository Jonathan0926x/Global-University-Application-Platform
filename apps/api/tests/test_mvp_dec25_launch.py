import uuid
import pytest

from app.config import settings
from app.core.auth_provider import SecurityConfigurationError, get_auth_provider
from app.core.password_auth import create_access_token
from app.database import SessionLocal
from app.models.institution import Institution
from app.models.provenance import DataQualityFlag


def test_mvp_all_40_requested_countries_discoverable_and_honest(client):
    requested = [
        "FR", "GB", "BE", "CH", "LU", "MC", "DE", "NL", "SE", "DK",
        "AT", "FI", "NO", "IT", "ES", "CA", "US", "KR", "TW", "CN",
        "HK", "JP", "SG", "MY", "TH", "ID", "IN", "IL", "SA", "AE",
        "QA", "ZA", "MA", "EG", "NG", "UG", "GH", "TN", "MW", "ET",
    ]
    filters = client.get("/api/v1/institutions/filters").json()
    present = {c["code"].strip(): c["count"] for c in filters["countries"]}
    missing = [cc for cc in requested if present.get(cc, 0) == 0]
    assert missing == [], f"Missing requested countries: {missing}"
    assert any(r["region"] == "Europe" for r in filters["regions"])

    # Newly seeded institutions must never fabricate tuition or claim verified status
    db = SessionLocal()
    try:
        lu = db.query(Institution).filter(Institution.country_code == "LU").first()
        assert lu is not None
        assert lu.is_verified is False
        assert lu.tuition_out_of_state is None
        assert lu.application_portal_url is None
        flag = db.query(DataQualityFlag).filter(DataQualityFlag.entity_id == lu.id).first()
        assert flag is not None
    finally:
        db.close()

    # Region, language, and degree_level filters work
    res_eu = client.get("/api/v1/institutions/search?region=Europe&limit=5")
    assert res_eu.status_code == 200 and res_eu.json()["total"] >= 30

    res_fr = client.get("/api/v1/institutions/search?language=fr&limit=10")
    assert res_fr.status_code == 200 and res_fr.json()["total"] >= 10

    res_grad = client.get("/api/v1/institutions/search?country=CH&degree_level=graduate")
    assert res_grad.status_code == 200 and res_grad.json()["total"] >= 4


def test_mvp_local_jwt_register_login_reset_and_logout_flow(client):
    email = f"haiti.mvp.{uuid.uuid4().hex[:8]}@exemple.ht"
    password = "SecurePassword2026!"
    new_password = "UpdatedPassword2027!"

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "first_name": "Nadège",
            "last_name": "Pierre",
            "preferred_language": "fr-FR",
            "citizenship_country": "HT",
            "applicant_type": "first_year",
        },
    )
    assert reg.status_code == 201, reg.text
    reg_data = reg.json()
    assert reg_data["user"]["role"] == "student"
    assert reg_data["user"]["preferred_language"] == "fr-FR"
    token = reg_data["access_token"]

    # Duplicate email rejected
    dup = client.post("/api/v1/auth/register", json={"email": email, "password": password, "applicant_type": "first_year"})
    assert dup.status_code == 409

    # Session check works with real Bearer JWT
    sess = client.get("/api/v1/session", headers={"Authorization": f"Bearer {token}"})
    assert sess.status_code == 200 and sess.json()["user"]["email"] == email

    # Wrong password rejected
    bad_login = client.post("/api/v1/auth/login", json={"email": email, "password": "wrong-password"})
    assert bad_login.status_code == 401

    # Valid login works
    good_login = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert good_login.status_code == 200

    # Forgot + reset password works
    forgot = client.post("/api/v1/auth/forgot-password", json={"email": email})
    assert forgot.status_code == 200
    reset_tok = forgot.json()["dev_reset_token"]
    assert reset_tok

    reset = client.post("/api/v1/auth/reset-password", json={"token": reset_tok, "new_password": new_password})
    assert reset.status_code == 200
    assert client.post("/api/v1/auth/login", json={"email": email, "password": password}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": email, "password": new_password}).status_code == 200

    # Logout endpoint returns clean success
    lo = client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert lo.status_code == 200 and lo.json()["logged_out"] is True


def test_mvp_production_local_jwt_requires_strong_secret(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "AUTH_PROVIDER", "local_jwt")
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "too-short")
    with pytest.raises(SecurityConfigurationError):
        get_auth_provider()

    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "x" * 48)
    prov = get_auth_provider()
    tok = create_access_token(external_auth_id="local_prod_1", email="s@exemple.ht")
    assert tok.count(".") == 2
    assert prov is not None

    # Mock auth must strictly fail in production
    monkeypatch.setattr(settings, "AUTH_PROVIDER", "mock")
    with pytest.raises(SecurityConfigurationError):
        get_auth_provider()


def test_mvp_security_cors_parser_reset_hiding_role_locking_and_isolation(client, monkeypatch):
    # Comma-separated CORS_ORIGINS parsing (Render / Vercel env var compatibility)
    from app.config import Settings

    assert Settings.parse_cors_origins("https://uniglobe.vercel.app, https://www.uniglobe.ht") == [
        "https://uniglobe.vercel.app",
        "https://www.uniglobe.ht",
    ]
    assert Settings.parse_cors_origins('["https://a.example", "https://b.example"]') == [
        "https://a.example",
        "https://b.example",
    ]

    # Register two distinct Haitian students; client-supplied role="admin" must be ignored
    email_a = f"iso.a.{uuid.uuid4().hex[:8]}@exemple.ht"
    email_b = f"iso.b.{uuid.uuid4().hex[:8]}@exemple.ht"
    reg_a = client.post(
        "/api/v1/auth/register",
        json={
            "email": email_a,
            "password": "StrongPasswordA1!",
            "first_name": "Alice",
            "last_name": "Toussaint",
            "citizenship_country": "HT",
            "applicant_type": "first_year",
            "role": "admin",
        },
    )
    reg_b = client.post(
        "/api/v1/auth/register",
        json={
            "email": email_b,
            "password": "StrongPasswordB1!",
            "first_name": "Benoit",
            "last_name": "Dessalines",
            "citizenship_country": "HT",
            "applicant_type": "first_year",
        },
    )
    assert reg_a.status_code == 201 and reg_b.status_code == 201
    assert reg_a.json()["user"]["role"] == "student"

    hdr_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}
    hdr_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    # Student A creates an application; Student B must NOT be able to view or mutate it
    inst = client.get("/api/v1/institutions/search?country=CA&q=McGill&limit=1").json()["items"][0]
    created_a = client.post(
        "/api/v1/applications",
        json={"institution_id": inst["id"], "applicant_type": "first_year"},
        headers=hdr_a,
    )
    assert created_a.status_code == 201
    app_a_id = created_a.json()["id"]

    apps_b = client.get("/api/v1/applications", headers=hdr_b).json()
    assert all(a["id"] != app_a_id for a in apps_b)
    assert client.post(f"/api/v1/applications/{app_a_id}/status", json={"status": "withdrawn"}, headers=hdr_b).status_code in (403, 404)
    assert client.get("/api/v1/profile", headers=hdr_b).json()["first_name"] == "Benoit"

    # Password reset token must NEVER be returned in production / staging
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    forgot_prod = client.post("/api/v1/auth/forgot-password", json={"email": email_a})
    assert forgot_prod.status_code == 200
    assert forgot_prod.json()["dev_reset_token"] is None

    monkeypatch.setattr(settings, "ENVIRONMENT", "staging")
    forgot_staging = client.post("/api/v1/auth/forgot-password", json={"email": email_a})
    assert forgot_staging.status_code == 200
    assert forgot_staging.json()["dev_reset_token"] is None


def test_mvp_priority8_enrichment_and_upmc_merger_flag():
    db = SessionLocal()
    try:
        p8 = ["FR", "CA", "BE", "GB", "DE", "CH", "KR", "TW"]
        missing_cities = (
            db.query(Institution)
            .filter(Institution.country_code.in_(p8), (Institution.city.is_(None)) | (Institution.city == ""))
            .count()
        )
        assert missing_cities == 0

        # Ensure false positives were NOT assigned Nantes Université website
        guyane = db.query(Institution).filter(Institution.official_name == "Université de Guyane").first()
        if guyane:
            assert not (guyane.official_website and "univ-nantes" in guyane.official_website)

        # Ensure UPMC is preserved and flagged as historical merger
        upmc = db.query(Institution).filter(Institution.official_name == "Université Pierre-et-Marie-Curie").first()
        assert upmc is not None
        flag = (
            db.query(DataQualityFlag)
            .filter(DataQualityFlag.entity_id == upmc.id, DataQualityFlag.flag_type == "historical_merger_alias")
            .first()
        )
        assert flag is not None

        # Spot-check EURECOM gained verified ROR website & city while remaining is_verified=False for admissions
        eurecom = db.query(Institution).filter(Institution.official_name == "EURECOM").first()
        assert eurecom is not None
        assert eurecom.city == "Valbonne"
        assert eurecom.official_website == "https://www.eurecom.fr"
        assert eurecom.is_verified is False
        assert eurecom.tuition_out_of_state is None
    finally:
        db.close()


def test_mvp_email_adapter_and_prod_document_upload_fail_closed(client, monkeypatch):
    from app.services.document_vault import get_vault_storage_provider, is_production_document_vault_ready
    from app.services.email_service import send_password_reset_email

    # Unconfigured email provider returns False safely without raising
    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "none")
    assert send_password_reset_email(to_email="test@exemple.ht", raw_token="tok_secret_1234567890", preferred_language="fr-FR") is False

    # Production document uploads fail closed until private S3/R2 + ClamAV + ENABLE_DOCUMENT_UPLOADS=true
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "ENABLE_DOCUMENT_UPLOADS", False)
    monkeypatch.setattr(settings, "STORAGE_PROVIDER", "local")
    monkeypatch.setattr(settings, "SCANNER_BACKEND", "heuristic")

    ready, reason = is_production_document_vault_ready()
    assert ready is False and "disabled" in reason.lower()
    with pytest.raises(RuntimeError):
        get_vault_storage_provider()

    # Upload endpoint itself returns 503 when vault is not production-ready
    monkeypatch.setattr(settings, "AUTH_PROVIDER", "local_jwt")
    monkeypatch.setattr(settings, "JWT_SECRET_KEY", "z" * 48)
    tok = create_access_token(external_auth_id="local_upload_guard", email="guard@exemple.ht")
    resp = client.post(
        "/api/v1/documents/upload",
        files={"file": ("transcript.txt", b"Sample grades", "text/plain")},
        headers={"Authorization": f"Bearer {tok}"},
    )
    assert resp.status_code == 503

    # Even if ENABLE_DOCUMENT_UPLOADS=True, local storage or heuristic scanner still blocks uploads
    monkeypatch.setattr(settings, "ENABLE_DOCUMENT_UPLOADS", True)
    ready2, _ = is_production_document_vault_ready()
    assert ready2 is False


def test_mvp_expanded_application_tracker_statuses_preserve_honesty(client):
    email = f"tracker.{uuid.uuid4().hex[:8]}@exemple.ht"
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "StrongPassword123!", "first_name": "Jean", "last_name": "Louis", "citizenship_country": "HT", "applicant_type": "first_year"},
    )
    hdr = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    inst = client.get("/api/v1/institutions/search?country=FR&q=Sorbonne&limit=1").json()["items"][0]
    created = client.post(
        "/api/v1/applications",
        json={"institution_id": inst["id"], "applicant_type": "first_year"},
        headers=hdr,
    )
    assert created.status_code == 201
    app_id = created.json()["id"]

    for st in ("interested", "researching", "preparing", "ready_to_apply", "under_review", "accepted", "rejected", "withdrawn"):
        r = client.post(f"/api/v1/applications/{app_id}/status", json={"status": st}, headers=hdr)
        assert r.status_code == 200, f"Status {st} failed: {r.text}"
        assert r.json()["status"] == st

    # Student still CANNOT self-certify submission_confirmed
    forbidden = client.post(f"/api/v1/applications/{app_id}/status", json={"status": "submission_confirmed"}, headers=hdr)
    assert forbidden.status_code == 403


def test_mvp_user_supplied_catalog_searchable_and_applicable(client):
    # Spot-check coverage across key newly added countries, regions, and bilingual aliases
    for qs, min_count in [
        ("country=MO", 3),
        ("country=MC", 2),
        ("country=LU", 4),
        ("country=BE", 25),
        ("country=CH", 54),
        ("country=FR", 100),
        ("country=GB", 91),
        ("country=CA", 110),
        ("country=KR", 44),
        ("country=TW", 47),
        ("country=CN", 36),
        ("q=Pavillon+Bosio", 1),
        ("q=UNIVDA", 1),
        ("q=ENSAM", 1),
        ("q=University+of+Macau", 1),
        ("q=Yukon+University", 1),
        ("q=Memorial+University+of+Newfoundland", 1),
    ]:
        res = client.get(f"/api/v1/institutions/search?{qs}")
        assert res.status_code == 200, qs
        assert res.json()["total"] >= min_count, f"{qs}: expected >= {min_count}, got {res.json()['total']}"

    # Verify a student can create both first-year and transfer workspaces for unverified user-supplied schools
    email_fy = f"catalog.fy.{uuid.uuid4().hex[:8]}@exemple.ht"
    reg_fy = client.post(
        "/api/v1/auth/register",
        json={"email": email_fy, "password": "StrongPassword123!", "first_name": "Marc", "last_name": "Jean", "citizenship_country": "HT", "applicant_type": "first_year"},
    )
    email_tr = f"catalog.tr.{uuid.uuid4().hex[:8]}@exemple.ht"
    reg_tr = client.post(
        "/api/v1/auth/register",
        json={"email": email_tr, "password": "StrongPassword123!", "first_name": "Nadine", "last_name": "Jean", "citizenship_country": "HT", "applicant_type": "transfer"},
    )
    hdr_fy = {"Authorization": f"Bearer {reg_fy.json()['access_token']}"}
    hdr_tr = {"Authorization": f"Bearer {reg_tr.json()['access_token']}"}
    for search_q, pathway, hdr in [
        ("University+of+Macau", "first_year", hdr_fy),
        ("Université+de+Moncton", "transfer", hdr_tr),
        ("Pavillon+Bosio", "first_year", hdr_fy),
    ]:
        inst = client.get(f"/api/v1/institutions/search?q={search_q}&limit=1").json()["items"][0]
        assert inst["accepts_first_year"] is True and inst["accepts_transfer"] is True
        app_res = client.post(
            "/api/v1/applications",
            json={"institution_id": inst["id"], "applicant_type": pathway},
            headers=hdr,
        )
        assert app_res.status_code == 201, f"Failed to apply to {inst['official_name']}: {app_res.text}"
        assert app_res.json()["external_portal_url"] is None

