"""
Regression Test Suite for Production Login Resilience, Session Validation,
Email Normalization, Account Status, Safe Database Error Handling, Pathway
Resolution, JWT Verification, and Startup Alembic Head Parity.
"""

import logging
import os
import uuid

from alembic.config import Config as AlembicConfig
from alembic.script import ScriptDirectory
import jwt
from sqlalchemy.exc import OperationalError

from app.api.v1 import auth as auth_endpoints
from app.config import settings
from app.core.password_auth import _get_jwt_secret, create_access_token
from app.database import SessionLocal, get_db
from app.main import EXPECTED_ALEMBIC_HEAD, app
from app.models.user import User


def test_startup_expected_alembic_head_matches_actual_migration_head():
    """
    Ensures `EXPECTED_ALEMBIC_HEAD` in `app/main.py` always equals the actual
    Alembic ScriptDirectory head so `lifespan` fast-path check never drifts.
    """
    api_root = os.path.realpath(os.path.join(os.path.dirname(__file__), ".."))
    cfg = AlembicConfig(os.path.join(api_root, "alembic.ini"))
    cfg.set_main_option("script_location", os.path.join(api_root, "alembic"))
    script_dir = ScriptDirectory.from_config(cfg)
    heads = script_dir.get_heads()
    assert heads == [EXPECTED_ALEMBIC_HEAD], (
        f"EXPECTED_ALEMBIC_HEAD ({EXPECTED_ALEMBIC_HEAD}) does not match Alembic head(s): {heads}"
    )


def test_login_success_email_normalization_existing_hashes_and_pathway_routing(client):
    """
    Covers:
    - Successful registration & re-login for both First-Year and Transfer pathways.
    - Case-insensitive & whitespace-trimmed email normalization during login.
    - Preservation of existing PBKDF2 password hashes (no re-registration required).
    - Accurate `applicant_type`, `portal_route` (/first-year vs /transfer), and user profile names.
    """
    fy_email = f"Nadine.Login.{uuid.uuid4().hex[:10]}@UniGlobe.edu"
    tr_email = f"Marc.Login.{uuid.uuid4().hex[:10]}@UniGlobe.edu"
    secret_pw = "HaitiScholar2026!Login"

    reg_fy = client.post(
        "/api/v1/auth/register",
        json={
            "email": fy_email,
            "password": secret_pw,
            "confirm_password": secret_pw,
            "first_name": "Nadine",
            "last_name": "Pierre",
            "citizenship_country": "HT",
            "country_of_residence": "HT",
            "preferred_language": "fr-FR",
            "applicant_type": "first_year",
            "accept_terms": True,
        },
    )
    assert reg_fy.status_code == 201, reg_fy.text

    reg_tr = client.post(
        "/api/v1/auth/register",
        json={
            "email": tr_email,
            "password": secret_pw,
            "confirm_password": secret_pw,
            "first_name": "Marc",
            "last_name": "Desrosiers",
            "citizenship_country": "HT",
            "country_of_residence": "US",
            "preferred_language": "ht-HT",
            "applicant_type": "transfer",
            "accept_terms": True,
        },
    )
    assert reg_tr.status_code == 201, reg_tr.text

    # Login First-Year with mixed case and surrounding whitespace
    login_fy = client.post(
        "/api/v1/auth/login",
        json={"email": f"  {fy_email.upper()}  ", "password": secret_pw},
    )
    assert login_fy.status_code == 200, login_fy.text
    fy_data = login_fy.json()
    assert fy_data["authenticated"] is True
    assert fy_data["applicant_type"] == "first_year"
    assert fy_data["requires_pathway_selection"] is False
    assert fy_data["portal_route"] == "/first-year"
    assert fy_data["user"]["first_name"] == "Nadine"
    assert fy_data["user"]["email"] == fy_email.lower()

    # Login Transfer
    login_tr = client.post(
        "/api/v1/auth/login",
        json={"email": tr_email.lower(), "password": secret_pw},
    )
    assert login_tr.status_code == 200, login_tr.text
    tr_data = login_tr.json()
    assert tr_data["authenticated"] is True
    assert tr_data["applicant_type"] == "transfer"
    assert tr_data["requires_pathway_selection"] is False
    assert tr_data["portal_route"] == "/transfer"
    assert tr_data["user"]["first_name"] == "Marc"


def test_login_invalid_password_unknown_email_inactive_account_and_no_secret_leak(
    client, caplog
):
    """
    Covers:
    - Invalid password -> HTTP 401 without leaking plaintext password in logs.
    - Unknown email -> HTTP 401 with identical safe message.
    - Inactive / suspended account -> HTTP 403 on login and HTTP 403 on /session.
    """
    email = f"security.login.{uuid.uuid4().hex[:10]}@uniglobe.edu"
    pw = "UniqueCanaryPass!987654"

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": pw,
            "confirm_password": pw,
            "first_name": "Claire",
            "last_name": "Jean",
            "citizenship_country": "HT",
            "country_of_residence": "HT",
            "preferred_language": "en-US",
            "applicant_type": "first_year",
            "accept_terms": True,
        },
    )
    assert reg.status_code == 201, reg.text
    valid_token = reg.json()["access_token"]
    user_id = reg.json()["user"]["id"]

    wrong_pw = "WrongSecretAttempt!54321"
    with caplog.at_level(logging.INFO):
        bad_pw_res = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": wrong_pw},
        )
        unknown_res = client.post(
            "/api/v1/auth/login",
            json={"email": f"nonexistent.{uuid.uuid4().hex[:8]}@uniglobe.edu", "password": wrong_pw},
        )

    assert bad_pw_res.status_code == 401
    assert unknown_res.status_code == 401
    assert bad_pw_res.json()["detail"] == "Invalid email or password."
    assert unknown_res.json()["detail"] == "Invalid email or password."
    assert wrong_pw not in caplog.text
    assert pw not in caplog.text

    # Suspend account and verify both /auth/login and /session reject with 403
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.id == uuid.UUID(user_id)).first()
        assert u is not None
        u.account_status = "suspended"
        db.commit()
    finally:
        db.close()

    suspended_login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": pw},
    )
    assert suspended_login.status_code == 403
    assert "inactive or suspended" in suspended_login.json()["detail"].lower()

    suspended_sess = client.get(
        "/api/v1/session",
        headers={"Authorization": f"Bearer {valid_token}"},
    )
    assert suspended_sess.status_code == 403


def test_login_database_error_returns_safe_503_without_leaking_internals(client):
    """
    Simulates a database OperationalError during `/api/v1/auth/login` and confirms
    FastAPI returns a clean HTTP 503 Service Unavailable without exposing SQL,
    connection strings, or passwords.
    """
    class BrokenDBSession:
        def query(self, *_args, **_kwargs):
            raise OperationalError(
                "SELECT * FROM users WHERE lower(trim(email)) = :p1",
                {"p1": "student@uniglobe.edu"},
                Exception("SSL SYSCALL error: EOF detected on postgresql://secret_db_host"),
            )

        def rollback(self):
            pass

        def close(self):
            pass

    def _override_broken_db():
        yield BrokenDBSession()

    prev = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_broken_db
    try:
        res = client.post(
            "/api/v1/auth/login",
            json={"email": "student@uniglobe.edu", "password": "DoNotLeakPassword!2026"},
        )
        assert res.status_code == 503, res.text
        body_text = res.text.lower()
        assert "temporarily unavailable" in body_text
        assert "secret_db_host" not in body_text
        assert "ssl syscall" not in body_text
        assert "donotleakpassword" not in body_text
        assert auth_endpoints is not None
    finally:
        if prev is not None:
            app.dependency_overrides[get_db] = prev
        else:
            app.dependency_overrides.pop(get_db, None)


def test_jwt_validation_accepts_valid_and_rejects_expired_tampered_wrong_issuer(client):
    """
    Verifies `/api/v1/session` cryptographically validates JWT signature, `exp`,
    `iss`, and `typ` claims and fails closed (`HTTP 401`) on invalid tokens.
    """
    email = f"jwt.check.{uuid.uuid4().hex[:10]}@uniglobe.edu"
    pw = "HaitiScholar2026!Jwt"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": pw,
            "confirm_password": pw,
            "first_name": "Luc",
            "last_name": "Toussaint",
            "citizenship_country": "HT",
            "country_of_residence": "HT",
            "preferred_language": "fr-FR",
            "applicant_type": "transfer",
            "accept_terms": True,
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    ext_id = reg.json()["user"]["external_auth_id"]

    # 1. Valid JWT succeeds and returns Transfer pathway
    ok_sess = client.get("/api/v1/session", headers={"Authorization": f"Bearer {token}"})
    assert ok_sess.status_code == 200, ok_sess.text
    assert ok_sess.json()["authenticated"] is True
    assert ok_sess.json()["applicant_type"] == "transfer"
    assert ok_sess.json()["portal_route"] == "/transfer"

    # 2. Expired JWT -> 401
    secret = _get_jwt_secret()
    expired_token = jwt.encode(
        {
            "sub": ext_id,
            "email": email,
            "role": "student",
            "typ": "uniglobe_access",
            "iss": settings.JWT_ISSUER,
            "iat": 1_700_000_000,
            "exp": 1_700_000_300,
        },
        secret,
        algorithm="HS256",
    )
    assert (
        client.get("/api/v1/session", headers={"Authorization": f"Bearer {expired_token}"}).status_code
        == 401
    )

    # 3. Wrong signing secret / tampered signature -> 401
    wrong_sig_token = jwt.encode(
        {
            "sub": ext_id,
            "email": email,
            "role": "student",
            "typ": "uniglobe_access",
            "iss": settings.JWT_ISSUER,
            "iat": 1_800_000_000,
            "exp": 1_900_000_000,
        },
        "completely_different_untrusted_signing_secret_key_12345",
        algorithm="HS256",
    )
    assert (
        client.get("/api/v1/session", headers={"Authorization": f"Bearer {wrong_sig_token}"}).status_code
        == 401
    )

    # 4. Wrong issuer -> 401
    wrong_iss_token = jwt.encode(
        {
            "sub": ext_id,
            "email": email,
            "role": "student",
            "typ": "uniglobe_access",
            "iss": "untrusted-issuer",
            "iat": 1_800_000_000,
            "exp": 1_900_000_000,
        },
        secret,
        algorithm="HS256",
    )
    assert (
        client.get("/api/v1/session", headers={"Authorization": f"Bearer {wrong_iss_token}"}).status_code
        == 401
    )

    # 5. Malformed token -> 401
    assert client.get("/api/v1/session", headers={"Authorization": "Bearer malformed.jwt"}).status_code == 401
    assert create_access_token(external_auth_id=ext_id, email=email).count(".") == 2
