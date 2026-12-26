import uuid


def test_institutions_and_application_workspaces(client):
    uid = uuid.uuid4().hex[:8]
    headers_tr = {"Authorization": f"Bearer mock_app_tr_{uid}@univ.edu"}
    headers_fy = {"Authorization": f"Bearer mock_app_fy_{uid}@univ.edu"}

    # 1. Initialize dedicated Transfer and First-Year user profiles
    client.post(
        "/api/v1/profile",
        json={"first_name": "Maya", "last_name": "Lin", "applicant_type": "transfer", "intended_major": "Architecture"},
        headers=headers_tr,
    )
    client.post(
        "/api/v1/profile",
        json={"first_name": "Leo", "last_name": "Chen", "applicant_type": "first_year", "intended_major": "Computer Science"},
        headers=headers_fy,
    )

    # 2. List institutions
    inst_res = client.get("/api/v1/institutions")
    assert inst_res.status_code == 200
    institutions = inst_res.json()
    assert len(institutions) >= 3
    berkeley = next((i for i in institutions if "Berkeley" in i["official_name"]), None)
    assert berkeley is not None

    # 3. Create Transfer Application Workspace under Transfer account
    transfer_app_payload = {
        "institution_id": berkeley["id"],
        "applicant_type": "transfer",
        "intended_major": "Architecture"
    }
    app_res = client.post("/api/v1/applications", json=transfer_app_payload, headers=headers_tr)
    assert app_res.status_code == 201
    transfer_app = app_res.json()
    assert transfer_app["applicant_type"] == "transfer"
    assert transfer_app["status"] == "not_started"
    assert len(transfer_app["requirements_status"]) > 0
    assert len(transfer_app["status_history"]) >= 1
    assert transfer_app["status_history"][0]["to_status"] == "not_started"

    # Verify Transfer checklist items
    titles = [req["title"] for req in transfer_app["requirements_status"]]
    assert any("College Transcript" in t for t in titles)
    assert any("Transfer" in t for t in titles)

    # Cross-pathway guard: Transfer account cannot create First-Year workspace
    sfsu = next((i for i in institutions if "San Francisco State" in i["official_name"]), None)
    first_year_app_payload = {
        "institution_id": sfsu["id"],
        "applicant_type": "first_year",
        "intended_major": "Computer Science"
    }
    assert client.post("/api/v1/applications", json=first_year_app_payload, headers=headers_tr).status_code == 403

    # 4. Create First-Year Application Workspace under First-Year account
    fy_res = client.post("/api/v1/applications", json=first_year_app_payload, headers=headers_fy)
    assert fy_res.status_code == 201
    fy_app = fy_res.json()
    assert fy_app["applicant_type"] == "first_year"

    # Verify First-Year checklist items
    fy_titles = [req["title"] for req in fy_app["requirements_status"]]
    assert any("High School" in t for t in fy_titles)

    # 5. Test Pathway-Scoped Application Listing & Cross-Pathway Query Rejection
    list_transfer = client.get("/api/v1/applications?applicant_type=transfer", headers=headers_tr)
    assert len(list_transfer.json()) == 1
    assert list_transfer.json()[0]["applicant_type"] == "transfer"
    assert client.get("/api/v1/applications?applicant_type=first_year", headers=headers_tr).status_code == 403

    list_fy = client.get("/api/v1/applications?applicant_type=first_year", headers=headers_fy)
    assert list_fy.json()[0]["applicant_type"] == "first_year"


def test_transfer_workspace_idempotent_duplicate_prevention(client):
    uid = uuid.uuid4().hex[:8]
    headers = {"Authorization": f"Bearer mock_dup_{uid}@univ.edu"}
    client.post(
        "/api/v1/profile",
        json={"first_name": "Nadine", "last_name": "Pierre", "applicant_type": "transfer", "intended_major": "Biology"},
        headers=headers,
    )

    insts = client.get("/api/v1/institutions", params={"accepts_transfer": "true", "limit": 5}).json()
    target = insts[0]

    first = client.post(
        "/api/v1/applications",
        json={"institution_id": target["id"], "applicant_type": "transfer", "intended_major": "Biology"},
        headers=headers,
    )
    assert first.status_code == 201, first.text

    # Re-submitting the same target + pathway returns the existing workspace rather than creating duplicates
    second = client.post(
        "/api/v1/applications",
        json={"institution_id": target["id"], "applicant_type": "transfer", "intended_major": "Biochemistry"},
        headers=headers,
    )
    assert second.status_code == 201, second.text
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["intended_major"] == "Biochemistry"

    all_transfer = client.get("/api/v1/applications?applicant_type=transfer", headers=headers).json()
    assert len(all_transfer) == 1


def test_transfer_workspace_missing_profile_returns_clear_actionable_error(client):
    uid = uuid.uuid4().hex[:8]
    # Valid authenticated user token, but NO StudentProfile created yet
    headers = {"Authorization": f"Bearer mock_noprofile_{uid}@univ.edu"}
    inst = client.get("/api/v1/institutions", params={"accepts_transfer": "true", "limit": 1}).json()[0]

    res = client.post(
        "/api/v1/applications",
        json={"institution_id": inst["id"], "applicant_type": "transfer", "intended_major": "Computer Science"},
        headers=headers,
    )
    assert res.status_code == 400
    detail = res.json()["detail"]
    assert "Student profile required" in detail
    assert "/profile" in detail


def test_transfer_workspace_invalid_and_non_transfer_institution_rejected(client):
    uid = uuid.uuid4().hex[:8]
    headers = {"Authorization": f"Bearer mock_invalid_inst_{uid}@univ.edu"}
    client.post(
        "/api/v1/profile",
        json={"first_name": "Jean", "last_name": "Val", "applicant_type": "transfer"},
        headers=headers,
    )

    # 1. Malformed UUID
    malformed = client.post(
        "/api/v1/applications",
        json={"institution_id": "not-a-valid-uuid", "applicant_type": "transfer"},
        headers=headers,
    )
    assert malformed.status_code == 422

    # 2. Non-existent UUID
    missing = client.post(
        "/api/v1/applications",
        json={"institution_id": str(uuid.uuid4()), "applicant_type": "transfer"},
        headers=headers,
    )
    assert missing.status_code == 404
    assert "Target institution not found" in missing.json()["detail"]

    # 3. Institution that does not accept transfer applications
    non_transfer_list = client.get("/api/v1/institutions", params={"accepts_transfer": "false", "limit": 1}).json()
    if non_transfer_list:
        rejected = client.post(
            "/api/v1/applications",
            json={"institution_id": non_transfer_list[0]["id"], "applicant_type": "transfer"},
            headers=headers,
        )
        assert rejected.status_code == 400
        assert "does not currently accept transfer applications" in rejected.json()["detail"]


def test_transfer_workspace_authentication_failure_rejected(client, monkeypatch):
    from app.config import settings

    inst = client.get("/api/v1/institutions", params={"accepts_transfer": "true", "limit": 1}).json()[0]

    # 1. Invalid / expired Bearer token is rejected with 401
    bad_token = client.post(
        "/api/v1/applications",
        json={"institution_id": inst["id"], "applicant_type": "transfer"},
        headers={"Authorization": "Bearer expired_or_invalid_jwt_token"},
    )
    assert bad_token.status_code == 401

    # 2. Missing Authorization header when implicit dev fallback is disabled is rejected with 401
    monkeypatch.setattr(settings, "ALLOW_DEV_MOCK_DEFAULT_USER", False)
    no_header = client.post(
        "/api/v1/applications",
        json={"institution_id": inst["id"], "applicant_type": "transfer"},
    )
    assert no_header.status_code == 401


def test_transfer_workspace_server_error_rolls_back_and_sanitizes_detail(client, monkeypatch):
    import app.api.v1.applications as apps_module

    uid = uuid.uuid4().hex[:8]
    headers = {"Authorization": f"Bearer mock_srv_err_{uid}@univ.edu"}
    client.post(
        "/api/v1/profile",
        json={"first_name": "Claire", "last_name": "Joseph", "applicant_type": "transfer"},
        headers=headers,
    )
    inst = client.get("/api/v1/institutions", params={"accepts_transfer": "true", "limit": 1}).json()[0]

    def _boom(*args, **kwargs):
        raise RuntimeError("SENSITIVE_SQL_INTERNAL_TRACEBACK_DETAIL")

    monkeypatch.setattr(apps_module, "evaluate_dynamic_checklist", _boom)

    err_res = client.post(
        "/api/v1/applications",
        json={"institution_id": inst["id"], "applicant_type": "transfer"},
        headers=headers,
    )
    assert err_res.status_code == 500
    assert "SENSITIVE_SQL_INTERNAL_TRACEBACK_DETAIL" not in err_res.text
    assert err_res.json()["detail"] == "Internal error while initializing application workspace."

    # Transaction must have rolled back cleanly so zero partial workspaces remain
    remaining = client.get("/api/v1/applications?applicant_type=transfer", headers=headers).json()
    assert remaining == []
