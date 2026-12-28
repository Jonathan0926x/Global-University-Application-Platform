"""
Milestone 2 Comprehensive Automated Test Suite:
UniGlobe Secure Document Vault & Recommendation Management System (All 22 Required Scenarios).
"""

from datetime import datetime, timedelta, timezone
import hashlib
import io
import re
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text

from app.config import settings
from app.database import SessionLocal
from app.main import EXPECTED_ALEMBIC_HEAD, app
from app.models.application import Application
from app.models.institution import Institution
from app.models.workspace import RecommenderInvitation
from app.services import email_service
from app.services.document_vault import EICAR_TEST_SIGNATURE
from app.services.profile_completion_engine import freeze_application_snapshot_on_submit


client = TestClient(app)


def _create_student(pathway: str = "first_year", tag: str = "m2"):
    uid = uuid.uuid4().hex[:10]
    email = f"m2_{pathway}_{tag}_{uid}@uniglobe.test"
    headers = {"Authorization": f"Bearer mock_{email}"}
    res = client.post(
        "/api/v1/profile",
        headers=headers,
        json={
            "first_name": "Nadia" if pathway == "first_year" else "Jean",
            "last_name": "Auguste",
            "applicant_type": pathway,
            "country_code": "HT",
            "country_of_residence": "HT",
        },
    )
    assert res.status_code == 201, res.text
    return headers, res.json()


def _get_two_institutions(pathway: str = "first_year"):
    db = SessionLocal()
    try:
        q = db.query(Institution).filter(Institution.is_published == True)  # noqa: E712
        if pathway == "transfer":
            q = q.filter(Institution.accepts_transfer == True)  # noqa: E712
        else:
            q = q.filter(Institution.accepts_first_year == True)  # noqa: E712
        rows = q.limit(2).all()
        assert len(rows) == 2
        return [str(r.id) for r in rows]
    finally:
        db.close()


def test_01_to_08_vault_auth_validation_malware_scan_rescan_signed_url_and_isolation(monkeypatch):
    """
    Covers Backend Requirements 1, 2, 3, 4, 5, 6, 7, 8, and 22 (migration head):
    1. Authenticated document upload (2-step upload-authorization -> upload-complete + duplicate guard).
    2. Unauthorized upload rejection (401).
    3. File type validation (415 / 400).
    4. File size validation (413).
    5. Malware scan integration (EICAR -> quarantined, blocks download & attachment).
    6. Scan failure handling & rescan retry recovery (and quarantined permanent block).
    7. Private signed download URL generation & tampered/expired link rejection.
    8. Cross-user document & upload-session access denial.
    """
    # Verify Alembic head matches EXPECTED_ALEMBIC_HEAD == 'd8a3f6c14b52'
    db = SessionLocal()
    try:
        ver = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
        assert ver == EXPECTED_ALEMBIC_HEAD == "d8a3f6c14b52"
    finally:
        db.close()

    headers_a, _ = _create_student("first_year", "vault_a")
    headers_b, _ = _create_student("transfer", "vault_b")

    # 2. Unauthorized upload rejection (disable dev mock default user fallback)
    monkeypatch.setattr(settings, "ALLOW_DEV_MOCK_DEFAULT_USER", False)
    unauth_status = client.get("/api/v1/documents/vault-status")
    assert unauth_status.status_code == 401
    unauth_up = client.post(
        "/api/v1/documents/upload",
        files={"file": ("transcript.pdf", b"%PDF-1.4\nclean", "application/pdf")},
        data={"document_category": "high_school_transcript"},
    )
    assert unauth_up.status_code == 401

    # Pathway-specific vault status & categories
    st_fy = client.get("/api/v1/documents/vault-status", headers=headers_a)
    assert st_fy.status_code == 200
    assert st_fy.json()["applicant_pathway"] == "first_year"
    assert len(st_fy.json()["categories"]) >= 24

    st_tr = client.get("/api/v1/documents/vault-status", headers=headers_b)
    assert st_tr.status_code == 200
    assert st_tr.json()["applicant_pathway"] == "transfer"
    cat_by_id = {c["id"]: c for c in st_tr.json()["categories"]}
    assert cat_by_id["course_syllabus"]["is_pathway_priority"] is True
    assert cat_by_id["college_transcript"]["is_pathway_priority"] is True

    # 3. File type validation (blocked executable & magic-byte mismatch)
    bad_exe = client.post(
        "/api/v1/documents/upload-authorization",
        headers=headers_a,
        json={
            "filename": "payload.exe",
            "content_type": "application/octet-stream",
            "size_bytes": 128,
            "document_category": "high_school_transcript",
        },
    )
    assert bad_exe.status_code == 415

    fake_pdf = client.post(
        "/api/v1/documents/upload",
        headers=headers_a,
        files={"file": ("fake.pdf", b"NOT_A_VALID_PDF_HEADER", "application/pdf")},
        data={"document_category": "high_school_transcript"},
    )
    assert fake_pdf.status_code in (400, 415)

    # 4. File size validation (413)
    monkeypatch.setattr(settings, "VAULT_MAX_UPLOAD_SIZE_BYTES", 200)
    too_big_auth = client.post(
        "/api/v1/documents/upload-authorization",
        headers=headers_a,
        json={
            "filename": "huge_transcript.pdf",
            "content_type": "application/pdf",
            "size_bytes": 500,
            "document_category": "high_school_transcript",
        },
    )
    assert too_big_auth.status_code == 413
    monkeypatch.setattr(settings, "VAULT_MAX_UPLOAD_SIZE_BYTES", 25 * 1024 * 1024)

    # 1. Authenticated 2-step upload (upload-authorization -> upload-complete)
    pdf_bytes = b"%PDF-1.4\n1 0 obj <<>> endobj\nLycee Alexandre Petion Baccalaureat NS4 16.5/20\n"
    auth_res = client.post(
        "/api/v1/documents/upload-authorization",
        headers=headers_a,
        json={
            "filename": "baccalaureat_ns4.pdf",
            "content_type": "application/pdf",
            "size_bytes": len(pdf_bytes),
            "document_category": "high_school_transcript",
            "display_name": "Official Baccalauréat NS4 Transcript",
        },
    )
    assert auth_res.status_code == 201, auth_res.text
    sess_id = auth_res.json()["upload_session_id"]
    up_tok = auth_res.json()["upload_token"]

    # 8a. Cross-user upload-complete blocked (403)
    cross_complete = client.post(
        f"/api/v1/documents/upload-complete/{sess_id}",
        headers=headers_b,
        files={"file": ("baccalaureat_ns4.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        data={"upload_token": up_tok},
    )
    assert cross_complete.status_code == 403

    complete_res = client.post(
        f"/api/v1/documents/upload-complete/{sess_id}",
        headers=headers_a,
        files={"file": ("baccalaureat_ns4.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        data={"upload_token": up_tok, "prevent_duplicate": "true"},
    )
    assert complete_res.status_code == 201, complete_res.text
    clean_doc = complete_res.json()
    doc_id = clean_doc["id"]
    assert clean_doc["display_name"] == "Official Baccalauréat NS4 Transcript"
    assert clean_doc["scan_status"] == "scan_clean"
    assert clean_doc["current_version_number"] == 1
    assert clean_doc["is_usable_in_applications"] is True
    assert len(clean_doc["versions"]) == 1

    # Duplicate upload prevention (409 Conflict)
    dup_res = client.post(
        "/api/v1/documents/upload",
        headers=headers_a,
        files={"file": ("baccalaureat_ns4_copy.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        data={"document_category": "high_school_transcript", "prevent_duplicate": "true"},
    )
    assert dup_res.status_code == 409

    # 7. Private signed download URL generation, inline preview CSP, & tampered signature rejection
    ps_res = client.get(f"/api/v1/documents/{doc_id}/presigned-url?disposition=inline", headers=headers_a)
    assert ps_res.status_code == 200
    dl_url = ps_res.json()["download_url"]
    dl_res = client.get(dl_url, headers=headers_a)
    assert dl_res.status_code == 200
    assert dl_res.content == pdf_bytes
    assert "inline" in dl_res.headers["content-disposition"]
    assert "sandbox" in dl_res.headers["content-security-policy"]
    assert client.get(f"/api/v1/documents/{doc_id}/download?expires=100&sig=bad", headers=headers_a).status_code == 403

    # 8b. Cross-user document access denial (Student B cannot inspect, download, rename, replace, or delete Student A's doc)
    assert client.get(f"/api/v1/documents/{doc_id}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/documents/{doc_id}/presigned-url", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/documents/{doc_id}/download", headers=headers_b).status_code == 404
    assert client.patch(f"/api/v1/documents/{doc_id}", headers=headers_b, json={"display_name": "Hijack"}).status_code == 404
    assert client.delete(f"/api/v1/documents/{doc_id}", headers=headers_b).status_code == 404

    # 5. EICAR Malware scan integration -> quarantined & blocked from download + application attach
    eicar_payload = b"Transcript\n" + EICAR_TEST_SIGNATURE
    eicar_up = client.post(
        "/api/v1/documents/upload",
        headers=headers_a,
        files={"file": ("infected.txt", io.BytesIO(eicar_payload), "text/plain")},
        data={"document_category": "essay"},
    )
    assert eicar_up.status_code == 201
    eicar_id = eicar_up.json()["id"]
    assert eicar_up.json()["scan_status"] == "quarantined"
    assert client.get(f"/api/v1/documents/{eicar_id}/download", headers=headers_a).status_code == 422
    assert client.post(f"/api/v1/documents/{eicar_id}/rescan", headers=headers_a).status_code == 422

    # 6. Scan failure / pending_scan blocks download & attach (409), then rescan recovers to scan_clean!
    monkeypatch.setattr(settings, "DOCUMENT_ASYNC_SCAN", True)
    pend_up = client.post(
        "/api/v1/documents/upload",
        headers=headers_a,
        files={"file": ("pending_resume.txt", io.BytesIO(b"Clean student resume content"), "text/plain")},
        data={"document_category": "resume"},
    )
    assert pend_up.status_code == 201
    pend_id = pend_up.json()["id"]
    assert pend_up.json()["scan_status"] == "pending_scan"
    assert client.get(f"/api/v1/documents/{pend_id}/download", headers=headers_a).status_code == 409

    inst_id = _get_two_institutions("first_year")[0]
    app_res = client.post(
        "/api/v1/applications",
        headers=headers_a,
        json={"institution_id": inst_id, "applicant_type": "first_year"},
    )
    assert app_res.status_code == 201
    app_id = app_res.json()["id"]

    # Unscanned & quarantined files MUST NEVER attach to an application!
    assert (
        client.post(
            f"/api/v1/applications/{app_id}/documents/attach",
            headers=headers_a,
            json={"document_id": pend_id, "confirm_attachment": True},
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/applications/{app_id}/documents/attach",
            headers=headers_a,
            json={"document_id": eicar_id, "confirm_attachment": True},
        ).status_code
        == 422
    )

    monkeypatch.setattr(settings, "DOCUMENT_ASYNC_SCAN", False)
    rescan_res = client.post(f"/api/v1/documents/{pend_id}/rescan", headers=headers_a)
    assert rescan_res.status_code == 200
    assert rescan_res.json()["scan_status"] == "scan_clean"
    assert client.get(f"/api/v1/documents/{pend_id}/download", headers=headers_a).status_code == 200


def test_09_to_12_versioning_reusable_attachment_submitted_snapshot_immutability_and_safe_deletion():
    """
    Covers Backend Requirements 9, 10, 11, and 12:
    9. Document rename, replacement, and immutable version history (v1 -> v2).
    10. Document deletion (deletes unused file; archives while preserving bytes when referenced by submitted app).
    11. Reusable cross-application attachment requiring explicit student confirmation.
    12. Submitted application snapshot preservation when master document is replaced or deleted!
    """
    headers, _ = _create_student("transfer", "versioning")
    inst_1, inst_2 = _get_two_institutions("transfer")

    app1 = client.post(
        "/api/v1/applications",
        headers=headers,
        json={"institution_id": inst_1, "applicant_type": "transfer", "intended_major": "Computer Science"},
    ).json()
    app2 = client.post(
        "/api/v1/applications",
        headers=headers,
        json={"institution_id": inst_2, "applicant_type": "transfer", "intended_major": "Computer Science"},
    ).json()

    v1_bytes = b"%PDF-1.4\n1 0 obj <<>> endobj\nMiami Dade College Transcript Version 1 (30 credits)\n"
    v1_sha = hashlib.sha256(v1_bytes).hexdigest()
    up_v1 = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("mdc_transcript_v1.pdf", io.BytesIO(v1_bytes), "application/pdf")},
        data={"document_category": "college_transcript", "display_name": "MDC Transcript Spring"},
    )
    assert up_v1.status_code == 201
    doc_id = up_v1.json()["id"]

    # Rename metadata
    ren = client.patch(
        f"/api/v1/documents/{doc_id}",
        headers=headers,
        json={"display_name": "Miami Dade College Official Transcript"},
    )
    assert ren.status_code == 200
    assert ren.json()["display_name"] == "Miami Dade College Official Transcript"

    # 11. Explicit confirmation required to attach
    no_confirm = client.post(
        f"/api/v1/applications/{app1['id']}/documents/attach",
        headers=headers,
        json={"document_id": doc_id, "confirm_attachment": False},
    )
    assert no_confirm.status_code == 400

    # Reuse the SAME document across BOTH transfer applications!
    att1 = client.post(
        f"/api/v1/applications/{app1['id']}/documents/attach",
        headers=headers,
        json={"document_id": doc_id, "requirement_label": "Official College Transcript", "confirm_attachment": True},
    )
    assert att1.status_code in (200, 201)
    assert att1.json()["approved_version_number"] == 1
    assert att1.json()["approved_file_sha256"] == v1_sha

    att2 = client.post(
        f"/api/v1/applications/{app2['id']}/documents/attach",
        headers=headers,
        json={"document_id": doc_id, "requirement_label": "Official College Transcript", "confirm_attachment": True},
    )
    assert att2.status_code in (200, 201)

    # Verify Vault library reports attached_applications == 2
    lib = client.get("/api/v1/documents/library", headers=headers).json()
    assert lib["total"] == 1
    assert len(lib["items"][0]["attached_applications"]) == 2

    # Submit Application 1 and freeze its snapshot!
    db = SessionLocal()
    try:
        app1_row = db.query(Application).filter(Application.id == uuid.UUID(app1["id"])).first()
        app1_row.status = "submitted_through_uniglobe"
        freeze_application_snapshot_on_submit(db, app1_row, app1_row.profile)
        db.commit()
        assert len(app1_row.profile_snapshot.get("attached_vault_documents", [])) == 1
        assert app1_row.profile_snapshot["attached_vault_documents"][0]["approved_version_number"] == 1
    finally:
        db.close()

    # 9 & 12. Student replaces master document with Version 2 (60 credits)!
    v2_bytes = b"%PDF-1.4\n1 0 obj <<>> endobj\nMiami Dade College Transcript Version 2 (60 credits)\n"
    v2_sha = hashlib.sha256(v2_bytes).hexdigest()
    rep = client.post(
        f"/api/v1/documents/{doc_id}/replace",
        headers=headers,
        files={"file": ("mdc_transcript_v2.pdf", io.BytesIO(v2_bytes), "application/pdf")},
        data={"change_notes": "Added Fall semester grades"},
    )
    assert rep.status_code == 200
    assert rep.json()["current_version_number"] == 2
    assert rep.json()["file_sha256"] == v2_sha
    assert len(rep.json()["versions"]) == 2

    # Both v1 and v2 remain individually downloadable with verified SHA-256!
    dl_v1 = client.get(f"/api/v1/documents/{doc_id}/download?version_number=1", headers=headers)
    dl_v2 = client.get(f"/api/v1/documents/{doc_id}/download?version_number=2", headers=headers)
    assert dl_v1.status_code == 200 and dl_v1.content == v1_bytes
    assert dl_v2.status_code == 200 and dl_v2.content == v2_bytes

    # Submitted Application 1 MUST STILL reference Version 1 & v1_sha (immutable)!
    chk1 = client.get(f"/api/v1/applications/{app1['id']}/documents/checklist", headers=headers).json()
    assert chk1["is_submitted_locked"] is True
    assert chk1["attached_documents"][0]["approved_version_number"] == 1
    assert chk1["attached_documents"][0]["approved_file_sha256"] == v1_sha
    assert chk1["attached_documents"][0]["is_locked_on_submit"] is True

    # Cannot attach/overwrite or detach on a submitted application!
    assert (
        client.post(
            f"/api/v1/applications/{app1['id']}/documents/attach",
            headers=headers,
            json={"document_id": doc_id, "confirm_attachment": True},
        ).status_code
        == 409
    )
    assert (
        client.delete(
            f"/api/v1/applications/{app1['id']}/documents/{att1.json()['id']}",
            headers=headers,
        ).status_code
        == 409
    )

    # Unsubmitted Application 2 flags has_newer_master_version == True and CAN upgrade to v2
    chk2 = client.get(f"/api/v1/applications/{app2['id']}/documents/checklist", headers=headers).json()
    assert chk2["attached_documents"][0]["has_newer_master_version"] is True
    up_att2 = client.post(
        f"/api/v1/applications/{app2['id']}/documents/attach",
        headers=headers,
        json={"document_id": doc_id, "confirm_attachment": True},
    )
    assert up_att2.status_code in (200, 201)
    assert up_att2.json()["approved_version_number"] == 2

    # 10. Deleting a document referenced by a submitted application archives it from the active Vault
    # WITHOUT destroying the submitted application's pinned snapshot!
    del_res = client.delete(f"/api/v1/documents/{doc_id}", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True
    assert del_res.json()["archived_for_submitted_applications"] is True

    # Also verify full deletion of an unreferenced temporary document
    temp_up = client.post(
        "/api/v1/documents/upload",
        headers=headers,
        files={"file": ("scratch_syllabus.txt", io.BytesIO(b"Course syllabus CS101"), "text/plain")},
        data={"document_category": "course_syllabus"},
    ).json()
    del_temp = client.delete(f"/api/v1/documents/{temp_up['id']}", headers=headers)
    assert del_temp.status_code == 200
    assert del_temp.json()["deleted"] is True
    assert del_temp.json()["archived_for_submitted_applications"] is False


def test_13_to_22_recommendations_email_honesty_portal_written_upload_confidentiality_and_isolation(monkeypatch):
    """
    Covers Backend Requirements 13, 14, 15, 16, 17, 18, 19, 20, 21, and 22:
    13. Recommendation invitation creation with dispatched localized email.
    14. Invitation expiration (410 Gone).
    15. Invitation revocation / cancellation (410 Gone).
    16. Recommender token authentication (scoped view, opening link NEVER marks submitted, accept & draft).
    17. Written recommendation submission (Method A -> confirmation code, immutable).
    18. Uploaded recommendation submission (Method B -> PDF scanned clean; EICAR upload rejected & quarantined).
    19. Confidential recommendation restriction (student 403 on confidential read & 403 on all student edits).
    20. Application recommendation assignment (reusable across eligible apps; non-reusable & cross-pathway blocked).
    21. Email delivery failure handling (EMAIL_PROVIDER='none' -> HTTP 503 + status='delivery_failed', zero false success).
    22. Cross-user recommendation access denial (403).
    """
    headers_fy, _ = _create_student("first_year", "rec_fy")
    headers_other, _ = _create_student("transfer", "rec_other")
    fy_inst_1, fy_inst_2 = _get_two_institutions("first_year")
    tr_inst_1 = _get_two_institutions("transfer")[0]

    app_fy_1 = client.post(
        "/api/v1/applications",
        headers=headers_fy,
        json={"institution_id": fy_inst_1, "applicant_type": "first_year"},
    ).json()
    app_fy_2 = client.post(
        "/api/v1/applications",
        headers=headers_fy,
        json={"institution_id": fy_inst_2, "applicant_type": "first_year"},
    ).json()
    app_tr_other = client.post(
        "/api/v1/applications",
        headers=headers_other,
        json={"institution_id": tr_inst_1, "applicant_type": "transfer"},
    ).json()

    # Create Recommenders
    rec_teacher = client.post(
        "/api/v1/recommendations/recommenders",
        headers=headers_fy,
        json={
            "full_name": "Prof. Marie-Claire Jean",
            "email": "mcjean@lyceepetion.edu.ht",
            "institution_or_organization": "Lycée Alexandre Pétion",
            "title_or_subject": "Mathematics Chair",
            "recommender_type": "academic_teacher",
            "relationship_description": "NS4 Mathematics Teacher",
        },
    )
    assert rec_teacher.status_code == 201
    teacher_id = rec_teacher.json()["id"]

    rec_counselor = client.post(
        "/api/v1/recommendations/recommenders",
        headers=headers_fy,
        json={
            "full_name": "M. Joseph Pierre",
            "email": "jpierre@lyceepetion.edu.ht",
            "institution_or_organization": "Lycée Alexandre Pétion",
            "title_or_subject": "Guidance Counselor",
            "recommender_type": "counselor",
        },
    ).json()

    # 21. Email delivery failure handling when EMAIL_PROVIDER == 'none':
    # MUST return HTTP 503, email_dispatched == False, and persist status == 'delivery_failed'!
    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "none")
    fail_inv = client.post(
        "/api/v1/recommendations/invitations",
        headers=headers_fy,
        json={
            "recommender_id": teacher_id,
            "recommendation_type": "academic_teacher",
            "purpose_note": "Mathematics recommendation",
            "is_confidential": True,
        },
    )
    assert fail_inv.status_code == 503, fail_inv.text
    fail_body = fail_inv.json()
    assert fail_body["code"] == "email_delivery_unavailable"
    assert fail_body["email_dispatched"] is False
    assert fail_body["invitation"]["status"] == "delivery_failed"
    failed_inv_id = fail_body["invitation"]["id"]

    # Student can cleanly remove an unused delivery_failed invitation
    assert client.delete(f"/api/v1/recommendations/invitations/{failed_inv_id}", headers=headers_fy).status_code == 200

    # 13. Now configure simulated dispatched email capture to verify live invitation workflow!
    captured_emails = []

    def _mock_dispatch_invitation_email(**kwargs):
        captured_emails.append(kwargs)
        return True, "sent", None

    from app.api.v1 import recommendations as rec_api

    monkeypatch.setattr(rec_api, "send_recommender_invitation_email", _mock_dispatch_invitation_email)
    monkeypatch.setattr(
        rec_api,
        "inspect_email_provider_status",
        lambda: {"configured": True, "provider": "smtp", "missing_configuration": [], "reason": "ok"},
    )

    inv_res = client.post(
        "/api/v1/recommendations/invitations",
        headers=headers_fy,
        json={
            "recommender_id": teacher_id,
            "application_id": app_fy_1["id"],
            "recommendation_type": "academic_teacher",
            "purpose_note": "Please highlight my national mathematics olympiad project.",
            "allow_reuse": True,
            "is_confidential": True,
            "student_waived_right_of_access": True,
        },
    )
    assert inv_res.status_code == 201, inv_res.text
    inv_data = inv_res.json()
    inv_id = inv_data["id"]
    assert inv_data["status"] == "invitation_pending"
    assert inv_data["email_dispatched"] is True
    assert len(captured_emails) == 1
    raw_token = captured_emails[-1]["raw_token"]
    assert len(raw_token) >= 24

    # Also verify email_service template localization in French & Haitian Creole
    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "none")
    ok_none, st_none, _ = email_service.send_recommender_invitation_email(
        to_email="test@school.ht",
        raw_token="tok_12345678901234567890",
        student_name="Nadia Auguste",
        recommender_name="Prof. Jean",
        purpose_description="Academic Teacher",
        expires_at=datetime.now(timezone.utc) + timedelta(days=14),
        preferred_language="ht-HT",
    )
    assert ok_none is False and st_none == "unconfigured"

    # 22. Cross-user recommendation access denial (403)
    assert client.get(f"/api/v1/recommendations/invitations/{inv_id}", headers=headers_other).status_code == 403
    assert client.post(f"/api/v1/recommendations/invitations/{inv_id}/cancel", headers=headers_other).status_code == 403
    assert (
        client.post(
            "/api/v1/recommendations/assignments",
            headers=headers_other,
            json={"invitation_id": inv_id, "application_id": app_tr_other["id"]},
        ).status_code
        == 403
    )

    # 16. Recommender opens scoped portal link:
    # - Returns ONLY scoped invitation metadata (NO student profile, NO vault docs, NO other applications)
    # - Opening the link NEVER marks it submitted!
    portal_view = client.get(f"/api/v1/recommendations/portal/{raw_token}")
    assert portal_view.status_code == 200
    pv = portal_view.json()
    assert pv["already_submitted"] is False
    assert pv["status"] == "invitation_pending"
    assert "profile" not in pv and "documents" not in pv and "applications" not in pv

    # Step 1: Recommender confirms identity & relationship -> status becomes 'invitation_accepted'
    acc_res = client.post(
        f"/api/v1/recommendations/portal/{raw_token}/accept",
        json={"confirm_identity": True, "confirmed_relationship": "Taught Nadia in NS4 Calculus (2025-2026)"},
    )
    assert acc_res.status_code == 200
    assert acc_res.json()["status"] == "invitation_accepted"

    # Step 2: Recommender saves draft -> status becomes 'in_progress' (still NOT submitted)
    draft_res = client.patch(
        f"/api/v1/recommendations/portal/{raw_token}/draft",
        json={
            "letter_text": "Nadia is one of the strongest mathematics students I have taught in fifteen years.",
            "recommender_signature": "Prof. Marie-Claire Jean",
        },
    )
    assert draft_res.status_code == 200
    assert draft_res.json()["status"] == "in_progress"

    # 17. Written recommendation submission (Method A)
    sub_res = client.post(
        f"/api/v1/recommendations/portal/{raw_token}/submit",
        json={
            "confirmed_relationship": "Taught Nadia in NS4 Calculus (2025-2026)",
            "letter_text": (
                "Nadia Auguste ranked first among 140 graduating students in NS4 Mathematics at "
                "Lycée Alexandre Pétion and demonstrated extraordinary analytical rigor and leadership."
            ),
            "recommender_title": "Chair of Mathematics",
            "recommender_organization": "Lycée Alexandre Pétion",
            "recommender_signature": "Prof. Marie-Claire Jean",
            "confirm_original_authorship": True,
        },
    )
    assert sub_res.status_code in (200, 201), sub_res.text
    assert sub_res.json()["status"] == "submitted"
    assert re.match(r"^UG-REC-[0-9A-F]{10}$", sub_res.json()["confirmation_code"])

    # Duplicate submission via same token is blocked (409)
    assert (
        client.post(
            f"/api/v1/recommendations/portal/{raw_token}/submit",
            json={
                "confirmed_relationship": "Teacher",
                "letter_text": "Attempting a second overwrite of an already sealed letter that should fail.",
                "recommender_signature": "Prof. Marie-Claire Jean",
                "confirm_original_authorship": True,
            },
        ).status_code
        == 409
    )

    # 19. Confidential recommendation restriction:
    # - Student dashboard overview NEVER exposes confidential letter_text
    # - Student GET /submission-content returns 403 Forbidden
    # - Student PATCH /submission-content returns 403 Forbidden
    ov = client.get("/api/v1/recommendations/overview", headers=headers_fy).json()
    assert "ranking first" not in str(ov).lower()
    assert (
        client.get(f"/api/v1/recommendations/invitations/{inv_id}/submission-content", headers=headers_fy).status_code
        == 403
    )
    assert (
        client.patch(f"/api/v1/recommendations/invitations/{inv_id}/submission-content", headers=headers_fy).status_code
        == 403
    )

    # 20. Assign reusable submitted recommendation to a second First-Year application (succeeds),
    # while cross-pathway assignment is rejected (403)!
    assign_2 = client.post(
        "/api/v1/recommendations/assignments",
        headers=headers_fy,
        json={
            "invitation_id": inv_id,
            "application_id": app_fy_2["id"],
            "requirement_role": "academic_teacher",
        },
    )
    assert assign_2.status_code in (200, 201)
    assert assign_2.json()["status"] == "submitted_to_portal"

    # 18. Uploaded PDF/DOCX recommendation submission (Method B) + malware EICAR upload rejection
    inv_upload_res = client.post(
        "/api/v1/recommendations/invitations",
        headers=headers_fy,
        json={
            "recommender_id": rec_counselor["id"],
            "recommendation_type": "counselor",
            "allow_reuse": False,
            "is_confidential": False,
            "student_waived_right_of_access": False,
        },
    )
    assert inv_upload_res.status_code == 201
    upload_inv_id = inv_upload_res.json()["id"]
    upload_tok = captured_emails[-1]["raw_token"]

    # Infected PDF upload from recommender MUST be quarantined and rejected (422) without marking submitted!
    infected_letter = b"%PDF-1.4\n" + EICAR_TEST_SIGNATURE
    inf_sub = client.post(
        f"/api/v1/recommendations/portal/{upload_tok}/submit-upload",
        files={"file": ("infected_letter.pdf", io.BytesIO(infected_letter), "application/pdf")},
        data={
            "confirmed_relationship": "School Counselor (2023-2026)",
            "recommender_signature": "M. Joseph Pierre",
            "confirm_original_authorship": "true",
        },
    )
    assert inf_sub.status_code == 422

    # Clean PDF upload succeeds and seals recommendation
    clean_letter_pdf = b"%PDF-1.4\n1 0 obj <<>> endobj\nOfficial Counselor Letter for Nadia Auguste\n"
    clean_sub = client.post(
        f"/api/v1/recommendations/portal/{upload_tok}/submit-upload",
        files={"file": ("counselor_letter.pdf", io.BytesIO(clean_letter_pdf), "application/pdf")},
        data={
            "confirmed_relationship": "School Counselor (2023-2026)",
            "recommender_signature": "M. Joseph Pierre",
            "confirm_original_authorship": "true",
            "letter_text": "Official signed school counselor evaluation attached.",
        },
    )
    assert clean_sub.status_code in (200, 201), clean_sub.text
    assert clean_sub.json()["submission_method"] in ("uploaded_file", "written_and_uploaded")
    assert clean_sub.json()["status"] == "submitted"
    assert re.match(r"^UG-REC-[0-9A-F]{10}$", clean_sub.json()["confirmation_code"])

    # Non-confidential letter CAN be viewed read-only by student, STILL CANNOT be edited (403),
    # and recommender's uploaded file is NOT leaked into student's Document Vault!
    non_conf_read = client.get(
        f"/api/v1/recommendations/invitations/{upload_inv_id}/submission-content",
        headers=headers_fy,
    )
    assert non_conf_read.status_code == 200
    assert "Official signed school counselor evaluation" in (non_conf_read.json()["letter_text"] or "")
    assert (
        client.patch(
            f"/api/v1/recommendations/invitations/{upload_inv_id}/submission-content",
            headers=headers_fy,
        ).status_code
        == 403
    )
    student_docs = client.get("/api/v1/documents", headers=headers_fy).json()
    assert all(d["original_filename"] != "counselor_letter.pdf" for d in student_docs)

    # Non-reusable (`allow_reuse=False`) letter can be assigned once, and blocks a second assignment (409)!
    assert (
        client.post(
            "/api/v1/recommendations/assignments",
            headers=headers_fy,
            json={"invitation_id": upload_inv_id, "application_id": app_fy_1["id"], "require_confidential": False},
        ).status_code
        in (200, 201)
    )
    assert (
        client.post(
            "/api/v1/recommendations/assignments",
            headers=headers_fy,
            json={"invitation_id": upload_inv_id, "application_id": app_fy_2["id"], "require_confidential": False},
        ).status_code
        in (400, 409)
    )

    # 14 & 15. Invitation revocation/cancellation (410) & invitation expiration (410)
    rec_extra_1 = client.post(
        "/api/v1/recommendations/recommenders",
        headers=headers_fy,
        json={"full_name": "Dr. Claire Noel", "email": "cnoel@school.ht", "recommender_type": "mentor"},
    ).json()
    inv_cancel = client.post(
        "/api/v1/recommendations/invitations",
        headers=headers_fy,
        json={"recommender_id": rec_extra_1["id"], "recommendation_type": "mentor"},
    ).json()
    cancel_tok = captured_emails[-1]["raw_token"]
    assert client.post(f"/api/v1/recommendations/invitations/{inv_cancel['id']}/cancel", headers=headers_fy).status_code == 200
    assert client.get(f"/api/v1/recommendations/portal/{cancel_tok}").status_code == 410

    rec_extra_2 = client.post(
        "/api/v1/recommendations/recommenders",
        headers=headers_fy,
        json={"full_name": "Dr. Paul Henri", "email": "phenri@school.ht", "recommender_type": "personal"},
    ).json()
    inv_exp = client.post(
        "/api/v1/recommendations/invitations",
        headers=headers_fy,
        json={"recommender_id": rec_extra_2["id"], "recommendation_type": "personal"},
    ).json()
    exp_tok = captured_emails[-1]["raw_token"]

    db = SessionLocal()
    try:
        row = db.query(RecommenderInvitation).filter(RecommenderInvitation.id == uuid.UUID(inv_exp["id"])).first()
        row.expires_at = datetime.now(timezone.utc) - timedelta(hours=2)
        db.commit()
    finally:
        db.close()

    assert client.get(f"/api/v1/recommendations/portal/{exp_tok}").status_code == 410
