"""
Regression Suite for UniGlobe University Search, Dedicated Country Filter (Filter A),
Dedicated University Filter (Filter B), Composable Server-Side Filtering, and Conflict Detection.
"""

import uuid


def _register_student(client):
    email = f"filter.student.{uuid.uuid4().hex[:10]}@exemple.ht"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword2026!",
            "first_name": "Jean",
            "last_name": "Baptiste",
            "citizenship_country": "HT",
            "country_of_residence": "HT",
            "preferred_language": "fr-FR",
            "applicant_type": "first_year",
        },
    )
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_catalog_countries_endpoint_represents_entire_catalog_accurately(client):
    stats = client.get("/api/v1/institutions/stats").json()
    res = client.get("/api/v1/institutions/countries")
    assert res.status_code == 200, res.text
    countries = res.json()

    assert len(countries) >= 45
    codes = {c["code"] for c in countries}
    for required in ("FR", "CA", "HT", "GB", "US", "DE", "IN", "AU"):
        assert required in codes, f"Expected {required} in catalog countries"

    # Counts across all catalog countries must equal total published institutions
    assert sum(c["count"] for c in countries) == stats["published_institutions"]

    # Searching countries endpoint by ISO-2, ISO-3, alias, and country name works
    assert any(c["code"] == "FR" for c in client.get("/api/v1/institutions/countries", params={"q": "FR"}).json())
    assert any(c["code"] == "FR" for c in client.get("/api/v1/institutions/countries", params={"q": "FRA"}).json())
    assert any(c["code"] == "GB" for c in client.get("/api/v1/institutions/countries", params={"q": "UK"}).json())
    assert any(c["code"] == "HT" for c in client.get("/api/v1/institutions/countries", params={"q": "Ayiti"}).json())


def test_fr_ca_ht_uk_us_iso_codes_and_country_names_in_autocomplete_and_search(client):
    cases = [
        ("FR", "FR"),
        ("  fr  ", "FR"),
        ("FRA", "FR"),
        ("France", "FR"),
        ("CA", "CA"),
        ("CAN", "CA"),
        ("Canada", "CA"),
        ("HT", "HT"),
        ("HTI", "HT"),
        ("Haiti", "HT"),
        ("Haïti", "HT"),
        ("Ayiti", "HT"),
        ("GB", "GB"),
        ("UK", "GB"),
        ("United Kingdom", "GB"),
        ("US", "US"),
        ("USA", "US"),
        ("United States", "US"),
    ]
    for raw_q, expected_cc in cases:
        for endpoint in ("/api/v1/institutions/autocomplete", "/api/v1/institutions/search"):
            resp = client.get(
                endpoint,
                params={"q": raw_q, "accepts_first_year": "true", "page_size": 15},
            )
            assert resp.status_code == 200, f"{endpoint} failed for q={raw_q!r}: {resp.text}"
            body = resp.json()
            assert body["total"] >= 1, f"Expected >=1 result for q={raw_q!r} on {endpoint}, got 0"
            assert body["items"][0]["country_code"] == expected_cc, (
                f"Top result for q={raw_q!r} on {endpoint} had country {body['items'][0]['country_code']} instead of {expected_cc}"
            )
            # Short ISO code 'FR' must NOT surface Swiss/German 'Franklin'/'Free' false positives
            if raw_q.strip().upper() in ("FR", "FRA", "CA", "CAN", "HT", "HTI", "GB", "UK", "US", "USA"):
                assert all(
                    item["country_code"] == expected_cc or (item.get("abbreviation") or "").upper() == raw_q.strip().upper()
                    for item in body["items"]
                ), f"Unexpected cross-country substring pollution for {raw_q!r}: {[i['country_code'] for i in body['items']]}"


def test_university_names_abbreviations_cities_and_accent_insensitivity(client):
    # Oxford
    ox = client.get("/api/v1/institutions/search", params={"q": "Oxford", "page_size": 10}).json()
    assert ox["total"] >= 1
    assert any("University of Oxford" in i["official_name"] for i in ox["items"])

    # Accented vs unaccented names must both resolve the exact flagship universities
    udem_acc = client.get("/api/v1/institutions/autocomplete", params={"q": "Université de Montréal"}).json()
    udem_plain = client.get("/api/v1/institutions/autocomplete", params={"q": "universite de montreal"}).json()
    assert udem_acc["total"] >= 1 and udem_plain["total"] >= 1
    assert udem_acc["items"][0]["id"] == udem_plain["items"][0]["id"]
    assert udem_acc["items"][0]["country_code"] == "CA"

    ueh_acc = client.get("/api/v1/institutions/autocomplete", params={"q": "Université d'État d'Haïti"}).json()
    ueh_plain = client.get("/api/v1/institutions/autocomplete", params={"q": "Universite d'Etat d'Haiti"}).json()
    ueh_abbr = client.get("/api/v1/institutions/autocomplete", params={"q": "UEH"}).json()
    assert ueh_acc["total"] >= 1 and ueh_plain["total"] >= 1 and ueh_abbr["total"] >= 1
    assert ueh_acc["items"][0]["country_code"] == "HT"
    assert ueh_plain["items"][0]["country_code"] == "HT"
    assert any(i["country_code"] == "HT" for i in ueh_abbr["items"])

    sorb_acc = client.get("/api/v1/institutions/autocomplete", params={"q": "Sorbonne Université"}).json()
    sorb_plain = client.get("/api/v1/institutions/autocomplete", params={"q": "Sorbonne Universite"}).json()
    assert sorb_acc["total"] >= 1 and sorb_plain["total"] >= 1
    assert sorb_acc["items"][0]["country_code"] == "FR"
    assert sorb_plain["items"][0]["country_code"] == "FR"


def test_independent_and_composable_country_and_university_filters_with_conflict_detection(client):
    full_catalog = client.get("/api/v1/institutions/search", params={"page_size": 12}).json()
    total_all = full_catalog["total"]
    assert total_all >= 7411

    # Lookup IDs for McGill (CA), Université de Montréal (CA), University of Oxford (GB), Sorbonne (FR)
    mcgill = client.get("/api/v1/institutions/autocomplete", params={"q": "McGill University", "country_codes": "CA"}).json()["items"][0]
    udem = client.get("/api/v1/institutions/autocomplete", params={"q": "Université de Montréal", "country_codes": "CA"}).json()["items"][0]
    oxford = client.get("/api/v1/institutions/autocomplete", params={"q": "University of Oxford", "country_codes": "GB"}).json()["items"][0]
    sorbonne = client.get("/api/v1/institutions/autocomplete", params={"q": "Sorbonne", "country_codes": "FR"}).json()["items"][0]

    # Example A: Country filter independently (France -> all French institutions)
    fr_only = client.get("/api/v1/institutions/search", params={"country_codes": "FR", "page_size": 25}).json()
    assert fr_only["total"] >= 100
    assert all(i["country_code"] == "FR" for i in fr_only["items"])
    assert fr_only["applied_filters"]["country_codes"] == ["FR"]

    # ISO-3 and country-name tokens inside country_codes normalize identically
    fr_iso3 = client.get("/api/v1/institutions/search", params={"country_codes": "FRA"}).json()
    fr_name = client.get("/api/v1/institutions/search", params={"country_codes": "France"}).json()
    assert fr_iso3["total"] == fr_only["total"] == fr_name["total"]

    # Example D: University filter independently (Country: All, University: Oxford)
    ox_only = client.get("/api/v1/institutions/search", params={"institution_ids": oxford["id"]}).json()
    assert ox_only["total"] == 1
    assert ox_only["items"][0]["id"] == oxford["id"]
    assert ox_only["conflict_detected"] is False

    # Multi-University selection independently (McGill + Oxford + Sorbonne)
    multi_univ = client.get(
        "/api/v1/institutions/search",
        params={"institution_ids": f"{mcgill['id']},{oxford['id']},{sorbonne['id']}"},
    ).json()
    assert multi_univ["total"] == 3
    assert {i["id"] for i in multi_univ["items"]} == {mcgill["id"], oxford["id"], sorbonne["id"]}

    # Example C: Multi-Country selection (France + Canada)
    ca_only = client.get("/api/v1/institutions/search", params={"country_codes": "CA"}).json()
    fr_ca = client.get("/api/v1/institutions/search", params={"country_codes": "FR,CA", "page_size": 50}).json()
    assert fr_ca["total"] == fr_only["total"] + ca_only["total"]
    assert all(i["country_code"] in ("FR", "CA") for i in fr_ca["items"])

    # Example B: Country (Canada) + University (McGill) -> 1 result
    ca_mcgill = client.get(
        "/api/v1/institutions/search",
        params={"country_codes": "CA", "institution_ids": mcgill["id"]},
    ).json()
    assert ca_mcgill["total"] == 1
    assert ca_mcgill["items"][0]["id"] == mcgill["id"]
    assert ca_mcgill["conflict_detected"] is False

    # Example E: Country (France + Canada) + University (Université de Montréal) -> 1 result
    fr_ca_udem = client.get(
        "/api/v1/institutions/search",
        params={"country_codes": "FR,CA", "institution_ids": udem["id"]},
    ).json()
    assert fr_ca_udem["total"] == 1
    assert fr_ca_udem["items"][0]["id"] == udem["id"]
    assert fr_ca_udem["conflict_detected"] is False

    # Conflict Detection: Country (France) + University (Université de Montréal in Canada) -> 0 results + explicit explanation
    conflict = client.get(
        "/api/v1/institutions/search",
        params={"country_codes": "FR", "institution_ids": udem["id"]},
    ).json()
    assert conflict["total"] == 0
    assert conflict["items"] == []
    assert conflict["total_pages"] == 0
    assert conflict["conflict_detected"] is True
    assert conflict["conflict_message"] and "CA" in conflict["conflict_message"] and "FR" in conflict["conflict_message"]

    # Clearing filters restores full catalog count
    restored = client.get("/api/v1/institutions/search", params={"page_size": 12}).json()
    assert restored["total"] == total_all
    assert restored["conflict_detected"] is False


def test_pagination_preserves_selected_filters_without_duplicates(client):
    p1 = client.get(
        "/api/v1/institutions/search",
        params={"country_codes": "FR,CA", "sort": "name_asc", "page": 1, "page_size": 20},
    ).json()
    p2 = client.get(
        "/api/v1/institutions/search",
        params={"country_codes": "FR,CA", "sort": "name_asc", "page": 2, "page_size": 20},
    ).json()
    p3 = client.get(
        "/api/v1/institutions/search",
        params={"country_codes": "FR,CA", "sort": "name_asc", "page": 3, "page_size": 20},
    ).json()

    assert p1["total"] == p2["total"] == p3["total"]
    assert p1["page_size"] == 20
    assert p1["total_pages"] == (p1["total"] + 19) // 20
    assert all(i["country_code"] in ("FR", "CA") for i in p1["items"] + p2["items"] + p3["items"])

    ids_1 = [i["id"] for i in p1["items"]]
    ids_2 = [i["id"] for i in p2["items"]]
    ids_3 = [i["id"] for i in p3["items"]]
    combined = ids_1 + ids_2 + ids_3
    assert len(combined) == len(set(combined)), "Duplicate institution records detected across paginated results"


def test_matching_engine_respects_normalized_country_and_university_filters(client):
    headers = _register_student(client)
    mcgill = client.get("/api/v1/institutions/autocomplete", params={"q": "McGill University", "country_codes": "CA"}).json()["items"][0]

    # Composable match: countries=['Canada', 'FRA'] + institution_ids=[mcgill] -> 1 match
    ok_run = client.post(
        "/api/v1/matching/run",
        headers=headers,
        json={"applicant_type": "first_year", "countries": ["Canada", "FRA"], "institution_ids": [mcgill["id"]]},
    )
    assert ok_run.status_code == 200, ok_run.text
    assert ok_run.json()["total_evaluated"] == 1
    assert ok_run.json()["recommendations"][0]["institution_id"] == mcgill["id"]

    # Conflicting match: countries=['FR'] + institution_ids=[mcgill (CA)] -> 0 matches (never silently ignores country!)
    conflict_run = client.post(
        "/api/v1/matching/run",
        headers=headers,
        json={"applicant_type": "first_year", "countries": ["FR"], "institution_ids": [mcgill["id"]]},
    )
    assert conflict_run.status_code == 200
    assert conflict_run.json()["total_evaluated"] == 0
    assert conflict_run.json()["recommendations"] == []
