"""
Deterministic, Idempotent Global Catalog & Admissions Intelligence Bootstrap.

Solves ISS-01 (Production 740 vs. Local 7,411 Catalog Parity) without requiring
gitignored raw 25MB US Dept. of Education ZIPs in production containers and without
ever modifying or deleting existing users, student profiles, or application workspaces.

Usage:
  # Export compressed snapshot from normalized local PostgreSQL catalog:
  python -m app.ingestion.production_catalog_bootstrap --export

  # Run idempotent production bootstrap (safe for Render preDeployCommand):
  python -m app.ingestion.production_catalog_bootstrap
"""

import argparse
from datetime import datetime, timezone
import gzip
import json
import os
from typing import Any, Dict, List, Optional
import uuid

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.ingestion.articulation_seed import seed_articulation_intelligence
from app.ingestion.countries_seed import seed_countries
from app.ingestion.global_mvp_seed import seed_global_mvp_institutions
from app.ingestion.phase4_batch1_seed import seed_phase4_batch1_africa_caribbean
from app.ingestion.phase4_batch2_seed import seed_phase4_batch2_latin_america
from app.ingestion.phase4_batch3_seed import seed_phase4_batch3_asia_pacific
from app.ingestion.phase4_batch4_seed import seed_phase4_batch4_europe
from app.ingestion.phase4_catalog_audit_remediation import remediate_and_verify_catalog
from app.ingestion.phase4_seed import seed_phase4_financial_and_credentials
from app.ingestion.priority8_enrichment_seed import seed_priority8_enrichment
from app.ingestion.question_prompts_seed import seed_application_question_prompts
from app.ingestion.requirements_seed import seed_verified_requirements
from app.ingestion.routing_seed import seed_verified_application_routes
from app.ingestion.user_catalog_seed import seed_user_catalog
from app.models.institution import AcademicProgram, Institution, InstitutionCost
from app.models.rag import ScholarshipProgram


SNAPSHOT_PATH = os.path.join(
    os.path.dirname(__file__),
    "snapshots",
    "global_catalog_v1.json.gz",
)

# Verified flagship metadata enrichment (zero fabricated URLs; real official institutional pages only)
FLAGSHIP_ENRICHMENTS: List[Dict[str, Any]] = [
    {
        "official_name": "University of Haiti",
        "country_code": "HT",
        "local_name": "Université d'État d'Haïti",
        "abbreviation": "UEH",
        "add_aliases": ["Université d'État d'Haïti", "State University of Haiti", "UEH"],
        "admissions_website": "https://admission.ueh.edu.ht/",
        "undergraduate_admissions_website": "https://admission.ueh.edu.ht/",
    },
    {
        "official_name": "Quisqueya University",
        "country_code": "HT",
        "local_name": "Université Quisqueya",
        "abbreviation": "UniQ",
        "add_aliases": ["Université Quisqueya", "UniQ"],
        "admissions_website": "https://uniq.edu.ht/",
    },
    {
        "official_name": "Université de Montréal",
        "country_code": "CA",
        "local_name": "Université de Montréal",
        "abbreviation": "UdeM",
        "add_aliases": ["University of Montreal", "UdeM"],
        "official_website": "https://www.umontreal.ca",
        "admissions_website": "https://admission.umontreal.ca/",
        "undergraduate_admissions_website": "https://admission.umontreal.ca/",
        "international_admissions_website": "https://admission.umontreal.ca/admission/etudiants-internationaux/",
    },
    {
        "official_name": "Université du Québec à Montréal (UQAM)",
        "country_code": "CA",
        "local_name": "Université du Québec à Montréal",
        "abbreviation": "UQAM",
        "add_aliases": ["UQAM", "University of Quebec in Montreal"],
        "admissions_website": "https://etudier.uqam.ca/",
    },
    {
        "official_name": "McGill University",
        "country_code": "CA",
        "local_name": "Université McGill",
        "abbreviation": "McGill",
        "add_aliases": ["Université McGill"],
        "admissions_website": "https://www.mcgill.ca/undergraduate-admissions/",
        "undergraduate_admissions_website": "https://www.mcgill.ca/undergraduate-admissions/",
        "graduate_admissions_website": "https://www.mcgill.ca/gradapplicants/",
        "transfer_admissions_website": "https://www.mcgill.ca/undergraduate-admissions/apply/requirements/university",
        "international_admissions_website": "https://www.mcgill.ca/undergraduate-admissions/apply/requirements/international",
    },
    {
        "official_name": "University of Oxford",
        "country_code": "GB",
        "abbreviation": "Oxford",
        "add_aliases": ["Oxford University"],
        "admissions_website": "https://www.ox.ac.uk/admissions",
        "undergraduate_admissions_website": "https://www.ox.ac.uk/admissions/undergraduate",
        "graduate_admissions_website": "https://www.ox.ac.uk/admissions/graduate",
        "international_admissions_website": "https://www.ox.ac.uk/admissions/undergraduate/applying-to-oxford/for-international-students",
    },
    {
        "official_name": "Harvard University",
        "country_code": "US",
        "abbreviation": "Harvard",
        "add_aliases": ["Harvard College"],
        "admissions_website": "https://college.harvard.edu/admissions",
        "undergraduate_admissions_website": "https://college.harvard.edu/admissions/apply",
        "transfer_admissions_website": "https://college.harvard.edu/admissions/apply/transfer-applicants",
        "international_admissions_website": "https://college.harvard.edu/admissions/apply/international-applicants",
    },
    {
        "official_name": "Sciences Po",
        "country_code": "FR",
        "local_name": "Institut d'études politiques de Paris",
        "abbreviation": "Sciences Po",
        "add_aliases": ["IEP de Paris", "Paris Institute of Political Studies"],
        "official_website": "https://www.sciencespo.fr",
        "admissions_website": "https://www.sciencespo.fr/admissions/en/",
        "undergraduate_admissions_website": "https://www.sciencespo.fr/admissions/en/undergraduate/",
        "graduate_admissions_website": "https://www.sciencespo.fr/admissions/en/graduate/",
    },
    {
        "official_name": "Sorbonne Université",
        "country_code": "FR",
        "local_name": "Sorbonne Université",
        "abbreviation": "Sorbonne",
        "add_aliases": ["Sorbonne University"],
        "admissions_website": "https://www.sorbonne-universite.fr/en/admissions",
    },
    {
        "official_name": "University of Cape Town",
        "country_code": "ZA",
        "abbreviation": "UCT",
        "add_aliases": ["UCT", "Universiteit van Kaapstad"],
        "official_website": "https://www.uct.ac.za",
        "admissions_website": "https://www.uct.ac.za/apply",
    },
]

INSTITUTION_SCALAR_FIELDS = [
    "official_name",
    "local_name",
    "alternative_names",
    "abbreviation",
    "campus_name",
    "is_main_campus",
    "country_code",
    "state_province",
    "city",
    "postal_code",
    "latitude",
    "longitude",
    "institution_type",
    "control_type",
    "carnegie_classification",
    "official_website",
    "admissions_website",
    "undergraduate_admissions_website",
    "graduate_admissions_website",
    "transfer_admissions_website",
    "financial_aid_website",
    "international_admissions_website",
    "net_price_calculator_url",
    "application_portal_url",
    "accreditation_status",
    "accrediting_body",
    "accreditation_details",
    "open_admissions",
    "calendar_system",
    "undergrad_application_fee",
    "total_enrollment",
    "undergraduate_enrollment",
    "graduate_enrollment",
    "acceptance_rate",
    "student_faculty_ratio",
    "sat_math_25",
    "sat_math_75",
    "sat_ebrw_25",
    "sat_ebrw_75",
    "act_composite_25",
    "act_composite_75",
    "gpa_25",
    "gpa_75",
    "completion_rate_4yr",
    "completion_rate_less_4yr",
    "retention_rate",
    "median_earnings_10yr",
    "median_debt",
    "pct_international",
    "pct_pell",
    "student_demographics",
    "tuition_in_state",
    "tuition_out_of_state",
    "avg_net_price",
    "cost_of_attendance",
    "currency",
    "ipeds_unit_id",
    "ope_id",
    "ope6_id",
    "ucas_code",
    "ror_id",
    "openalex_id",
    "external_ids",
    "accepts_transfer",
    "accepts_first_year",
    "accepts_international",
    "data_completeness_score",
    "data_reporting_year",
    "primary_source",
    "is_verified",
    "is_published",
]


def normalize_multicampus_and_flagships(db: Session) -> Dict[str, int]:
    """
    Ensures same-city multi-campus records have explicit `campus_name` and `parent_institution_id`
    distinctions, applies verified flagship enrichments, and updates PostgreSQL `search_vector`.
    """
    dup_groups = db.execute(
        text(
            """
            SELECT lower(official_name) AS nm,
                   coalesce(lower(city), '') AS ct,
                   coalesce(lower(state_province), '') AS st,
                   trim(country_code) AS cc
            FROM institutions
            GROUP BY 1, 2, 3, 4
            HAVING COUNT(*) > 1
            """
        )
    ).fetchall()

    labeled = 0
    for grp in dup_groups:
        members = (
            db.query(Institution)
            .filter(
                func.lower(Institution.official_name) == grp.nm,
                func.coalesce(func.lower(Institution.city), "") == grp.ct,
                func.coalesce(func.lower(Institution.state_province), "") == grp.st,
                func.trim(Institution.country_code) == grp.cc,
            )
            .order_by(Institution.is_main_campus.desc(), Institution.ipeds_unit_id.asc())
            .all()
        )
        main_inst = next((m for m in members if m.is_main_campus), members[0])
        for idx, m in enumerate(members):
            if not m.campus_name:
                suffix = (m.ope_id or "")[-2:] if m.ope_id and len(m.ope_id) >= 2 else f"{idx + 1:02d}"
                if m.id == main_inst.id and m.is_main_campus and suffix in ("00", "01", ""):
                    m.campus_name = "Main Campus"
                else:
                    m.campus_name = f"Branch Campus ({m.ipeds_unit_id or suffix})"
                labeled += 1
            if m.id != main_inst.id and m.parent_institution_id is None:
                m.parent_institution_id = main_inst.id

    enriched = 0
    for f in FLAGSHIP_ENRICHMENTS:
        inst = (
            db.query(Institution)
            .filter(
                Institution.official_name == f["official_name"],
                Institution.country_code == f["country_code"],
            )
            .first()
        )
        if not inst:
            continue
        for key in (
            "local_name",
            "abbreviation",
            "official_website",
            "admissions_website",
            "undergraduate_admissions_website",
            "graduate_admissions_website",
            "transfer_admissions_website",
            "international_admissions_website",
        ):
            val = f.get(key)
            if val and not getattr(inst, key, None):
                setattr(inst, key, val)
        existing_aliases = list(inst.alternative_names or [])
        for alias in f.get("add_aliases", []):
            if alias not in existing_aliases and alias != inst.official_name:
                existing_aliases.append(alias)
        inst.alternative_names = existing_aliases
        enriched += 1

    db.commit()

    # Rebuild full-text `search_vector` combining English stemming + accent-stripped tokens
    db.execute(
        text(
            """
            UPDATE institutions
            SET search_vector =
                setweight(to_tsvector('simple', uniglobe_unaccent(coalesce(official_name, '') || ' ' || coalesce(local_name, '') || ' ' || coalesce(abbreviation, ''))), 'A')
                || setweight(to_tsvector('simple', uniglobe_unaccent(coalesce(alternative_names::text, '') || ' ' || coalesce(city, '') || ' ' || coalesce(state_province, ''))), 'B')
                || setweight(to_tsvector('english', coalesce(official_name, '') || ' ' || coalesce(carnegie_classification, '')), 'C')
            """
        )
    )
    db.commit()
    return {"campuses_labeled": labeled, "flagships_enriched": enriched}


def _json_safe(val: Any) -> Any:
    if val is None or isinstance(val, (str, int, bool)):
        return val
    if isinstance(val, float):
        return round(val, 6)
    if isinstance(val, list):
        return [
            _json_safe(item)
            for item in val
            if item not in (None, "", "[", "]")
        ]
    if isinstance(val, dict):
        return {str(k): _json_safe(v) for k, v in val.items()}
    if hasattr(val, "__float__"):
        return float(val)
    return str(val)


def _coerce_json_list(val: Any) -> List[str]:
    if isinstance(val, list):
        return [str(x).strip() for x in val if x is not None and str(x).strip() not in ("", "[", "]")]
    if isinstance(val, str):
        s = val.strip()
        if not s or s in ("[]", "['[', ']']"):
            return []
        if s.startswith("["):
            try:
                parsed = json.loads(s)
                if isinstance(parsed, list):
                    return [str(x).strip() for x in parsed if x is not None and str(x).strip() not in ("", "[", "]")]
            except Exception:
                return []
    return []


def _coerce_json_dict(val: Any) -> Dict[str, Any]:
    if isinstance(val, dict):
        return val
    if isinstance(val, str) and val.strip().startswith("{"):
        try:
            parsed = json.loads(val)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            return {}
    return {}


def export_catalog_snapshot(db: Session, out_path: str = SNAPSHOT_PATH) -> Dict[str, Any]:
    normalize_multicampus_and_flagships(db)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    insts = (
        db.query(Institution)
        .filter(Institution.is_published == True)
        .order_by(Institution.country_code.asc(), Institution.official_name.asc(), Institution.id.asc())
        .all()
    )

    programs_by_inst: Dict[uuid.UUID, List[Dict[str, Any]]] = {}
    for p in db.query(AcademicProgram).all():
        programs_by_inst.setdefault(p.institution_id, []).append(
            {
                "program_name": p.program_name,
                "degree_level": p.degree_level,
                "cip_code": p.cip_code,
                "language_of_instruction": p.language_of_instruction,
                "delivery_mode": p.delivery_mode,
                "academic_year": p.academic_year,
                "source_url": p.source_url,
                "verification_status": p.verification_status,
            }
        )

    costs_by_inst: Dict[uuid.UUID, List[Dict[str, Any]]] = {}
    for c in db.query(InstitutionCost).filter(InstitutionCost.is_current == True).all():
        costs_by_inst.setdefault(c.institution_id, []).append(
            {
                "academic_year": c.academic_year,
                "student_type": c.student_type,
                "degree_level": c.degree_level,
                "tuition": _json_safe(c.tuition),
                "mandatory_fees": _json_safe(c.mandatory_fees),
                "room_board": _json_safe(c.room_board),
                "books_supplies": _json_safe(c.books_supplies),
                "personal_expenses": _json_safe(c.personal_expenses),
                "total_estimated_cost": _json_safe(c.total_estimated_cost),
                "currency": (c.currency or "USD").strip(),
                "source_url": c.source_url,
                "verification_status": c.verification_status,
            }
        )

    records = []
    for inst in insts:
        row = {field: _json_safe(getattr(inst, field, None)) for field in INSTITUTION_SCALAR_FIELDS}
        row["country_code"] = (inst.country_code or "US").strip()
        row["currency"] = (inst.currency or "USD").strip()
        row["programs"] = programs_by_inst.get(inst.id, [])
        row["costs"] = costs_by_inst.get(inst.id, [])
        records.append(row)

    payload = {
        "schema_version": "uniglobe_global_catalog_v1",
        "total_institutions": len(records),
        "institutions": records,
    }
    raw_bytes = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with gzip.open(out_path, "wb", compresslevel=9) as gz:
        gz.write(raw_bytes)

    return {
        "snapshot_path": out_path,
        "exported_institutions": len(records),
        "compressed_size_kb": round(os.path.getsize(out_path) / 1024.0, 1),
    }


def _natural_name_key(name: str, country_code: str, city: Optional[str], campus_name: Optional[str]) -> tuple:
    return (
        (name or "").strip().lower(),
        (country_code or "").strip().upper(),
        (city or "").strip().lower(),
        (campus_name or "").strip().lower(),
    )


def bootstrap_production_catalog(db: Session, snapshot_path: str = SNAPSHOT_PATH) -> Dict[str, Any]:
    """
    Idempotently brings any PostgreSQL instance (including Render production) to complete
    7,411-institution parity, preserving existing institution UUIDs and student applications.
    """
    seed_countries(db)
    seed_global_mvp_institutions(db)
    seed_user_catalog(db)
    seed_priority8_enrichment(db)

    created_insts = 0
    updated_insts = 0
    created_programs = 0
    created_costs = 0

    if os.path.exists(snapshot_path):
        with gzip.open(snapshot_path, "rb") as gz:
            payload = json.loads(gz.read().decode("utf-8"))

        existing_all = db.query(Institution).all()
        by_ipeds = {i.ipeds_unit_id: i for i in existing_all if i.ipeds_unit_id}
        by_ror = {i.ror_id: i for i in existing_all if i.ror_id}
        by_openalex = {i.openalex_id: i for i in existing_all if i.openalex_id}
        by_name_city_campus = {
            _natural_name_key(i.official_name, i.country_code, i.city, i.campus_name): i
            for i in existing_all
        }
        by_name_country_unique: Dict[tuple, Optional[Institution]] = {}
        for i in existing_all:
            k = ((i.official_name or "").strip().lower(), (i.country_code or "").strip().upper())
            if k in by_name_country_unique:
                by_name_country_unique[k] = None
            else:
                by_name_country_unique[k] = i

        inst_ids_with_programs = {
            r[0] for r in db.query(AcademicProgram.institution_id).distinct().all()
        }
        inst_ids_with_costs = {
            r[0] for r in db.query(InstitutionCost.institution_id).distinct().all()
        }

        now = datetime.now(timezone.utc)
        new_program_mappings: List[Dict[str, Any]] = []
        new_cost_mappings: List[Dict[str, Any]] = []
        pending_commits = 0

        for rec in payload.get("institutions", []):
            ipeds = rec.get("ipeds_unit_id")
            ror = rec.get("ror_id")
            oa = rec.get("openalex_id")
            nkey = _natural_name_key(
                rec.get("official_name", ""),
                rec.get("country_code", "US"),
                rec.get("city"),
                rec.get("campus_name"),
            )
            short_key = (
                (rec.get("official_name") or "").strip().lower(),
                (rec.get("country_code") or "US").strip().upper(),
            )

            match = (
                (by_ipeds.get(ipeds) if ipeds else None)
                or (by_ror.get(ror) if ror else None)
                or (by_openalex.get(oa) if oa else None)
                or by_name_city_campus.pop(nkey, None)
            )
            if match is None:
                candidate = by_name_country_unique.get(short_key)
                if candidate is not None and not (ipeds and candidate.ipeds_unit_id and candidate.ipeds_unit_id != ipeds):
                    match = by_name_country_unique.pop(short_key, None)
            else:
                if by_name_country_unique.get(short_key) is match:
                    by_name_country_unique.pop(short_key, None)

            if match is not None:
                # Non-destructively enrich missing fields without changing UUID
                changed = False
                for field in (
                    "local_name",
                    "abbreviation",
                    "campus_name",
                    "official_website",
                    "admissions_website",
                    "undergraduate_admissions_website",
                    "graduate_admissions_website",
                    "transfer_admissions_website",
                    "international_admissions_website",
                    "financial_aid_website",
                    "net_price_calculator_url",
                    "application_portal_url",
                    "carnegie_classification",
                    "accreditation_status",
                    "accrediting_body",
                ):
                    if rec.get(field) and not getattr(match, field, None):
                        setattr(match, field, rec[field])
                        changed = True
                # Merge unique alternative names
                snap_alts = _coerce_json_list(rec.get("alternative_names"))
                if snap_alts:
                    cur_alts = _coerce_json_list(match.alternative_names)
                    for a in snap_alts:
                        if a not in cur_alts and a != match.official_name:
                            cur_alts.append(a)
                            changed = True
                    match.alternative_names = cur_alts
                if changed:
                    updated_insts += 1
                target_id = match.id
            else:
                target_id = uuid.uuid4()
                kwargs = {f: rec.get(f) for f in INSTITUTION_SCALAR_FIELDS}
                kwargs["id"] = target_id
                kwargs["country_code"] = (rec.get("country_code") or "US").strip().upper()[:2]
                kwargs["currency"] = (rec.get("currency") or "USD").strip().upper()[:3]
                kwargs["alternative_names"] = _coerce_json_list(rec.get("alternative_names"))
                kwargs["accreditation_details"] = _coerce_json_dict(rec.get("accreditation_details"))
                kwargs["student_demographics"] = _coerce_json_dict(rec.get("student_demographics"))
                kwargs["external_ids"] = _coerce_json_dict(rec.get("external_ids"))
                kwargs["last_verified_at"] = now if rec.get("is_verified") else None
                new_inst = Institution(**kwargs)
                db.add(new_inst)
                if ipeds:
                    by_ipeds[ipeds] = new_inst
                if ror:
                    by_ror[ror] = new_inst
                if oa:
                    by_openalex[oa] = new_inst
                created_insts += 1
                pending_commits += 1

            if target_id not in inst_ids_with_programs and rec.get("programs"):
                for p in rec["programs"]:
                    new_program_mappings.append(
                        {
                            "id": uuid.uuid4(),
                            "institution_id": target_id,
                            "program_name": p["program_name"],
                            "degree_level": p["degree_level"],
                            "cip_code": p.get("cip_code"),
                            "language_of_instruction": p.get("language_of_instruction") or "en",
                            "delivery_mode": p.get("delivery_mode") or "in_person",
                            "is_accepting_applications": True,
                            "academic_year": p.get("academic_year") or "2023-2024",
                            "source_url": p.get("source_url"),
                            "verified_at": now,
                            "verification_status": p.get("verification_status") or "verified",
                            "created_at": now,
                            "updated_at": now,
                        }
                    )
                inst_ids_with_programs.add(target_id)

            if target_id not in inst_ids_with_costs and rec.get("costs"):
                for c in rec["costs"]:
                    new_cost_mappings.append(
                        {
                            "id": uuid.uuid4(),
                            "institution_id": target_id,
                            "academic_year": c.get("academic_year") or "2023-2024",
                            "student_type": c.get("student_type") or "out_of_state",
                            "degree_level": c.get("degree_level") or "bachelors",
                            "tuition": c.get("tuition"),
                            "mandatory_fees": c.get("mandatory_fees"),
                            "room_board": c.get("room_board"),
                            "books_supplies": c.get("books_supplies"),
                            "personal_expenses": c.get("personal_expenses"),
                            "total_estimated_cost": c.get("total_estimated_cost"),
                            "currency": c.get("currency") or "USD",
                            "is_current": True,
                            "source_url": c.get("source_url"),
                            "retrieved_at": now,
                            "verified_at": now,
                            "verification_status": c.get("verification_status") or "verified",
                            "created_at": now,
                        }
                    )
                inst_ids_with_costs.add(target_id)

            if pending_commits >= 1000:
                db.flush()
                pending_commits = 0

        db.commit()

        if new_program_mappings:
            for idx in range(0, len(new_program_mappings), 2500):
                db.bulk_insert_mappings(AcademicProgram, new_program_mappings[idx : idx + 2500])
            db.commit()
            created_programs = len(new_program_mappings)

        if new_cost_mappings:
            for idx in range(0, len(new_cost_mappings), 2500):
                db.bulk_insert_mappings(InstitutionCost, new_cost_mappings[idx : idx + 2500])
            db.commit()
            created_costs = len(new_cost_mappings)

    # Link branch campuses via ope6_id -> main campus where parent_institution_id is NULL
    db.execute(
        text(
            """
            UPDATE institutions child
            SET parent_institution_id = parent.id
            FROM institutions parent
            WHERE child.is_main_campus = false
              AND child.parent_institution_id IS NULL
              AND child.ope6_id IS NOT NULL
              AND parent.ope6_id = child.ope6_id
              AND parent.is_main_campus = true
              AND parent.id != child.id
            """
        )
    )
    db.commit()

    norm_stats = normalize_multicampus_and_flagships(db)
    req_stats = seed_verified_requirements(db)
    art_stats = seed_articulation_intelligence(db)
    route_stats = seed_verified_application_routes(db)

    schol_count = db.query(func.count(ScholarshipProgram.id)).scalar() or 0
    if schol_count < 69:
        seed_phase4_financial_and_credentials(db)
        seed_phase4_batch1_africa_caribbean(db)
        seed_phase4_batch2_latin_america(db)
        seed_phase4_batch3_asia_pacific(db)
        seed_phase4_batch4_europe(db)
        remediate_and_verify_catalog(db)
        schol_count = db.query(func.count(ScholarshipProgram.id)).scalar() or 0

    prompt_stats = seed_application_question_prompts(db)
    final_total = db.query(func.count(Institution.id)).filter(Institution.is_published == True).scalar() or 0

    return {
        "published_institutions": final_total,
        "institutions_created": created_insts,
        "institutions_enriched": updated_insts,
        "programs_created": created_programs,
        "costs_created": created_costs,
        "normalization": norm_stats,
        "requirements": req_stats,
        "articulation": art_stats,
        "routes": route_stats,
        "scholarships_total": schol_count,
        "question_prompts": prompt_stats,
    }


def main():
    parser = argparse.ArgumentParser(description="UniGlobe Production Global Catalog Bootstrap")
    parser.add_argument("--export", action="store_true", help="Export compressed catalog snapshot from local DB")
    args = parser.parse_args()

    db = SessionLocal()
    try:
        if args.export:
            res = export_catalog_snapshot(db)
            print(f"[catalog-export] {json.dumps(res)}")
        else:
            res = bootstrap_production_catalog(db)
            print(f"[catalog-bootstrap] {json.dumps(res)}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
