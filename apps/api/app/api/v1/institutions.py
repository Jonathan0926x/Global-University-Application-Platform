import math
from typing import Any, Dict, List, Optional, Set, Tuple
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, case, cast, exists, func, literal, or_, String, text
from sqlalchemy.orm import Session

from app.api.deps import require_admin_claims
from app.core.auth_provider import UserClaims
from app.database import get_db
from app.models.country import Country
from app.models.institution import AcademicProgram, Institution
from app.models.provenance import DataProvenance, DataQualityFlag, IngestionRun
from app.models.rag import ScholarshipProgram
from app.models.requirements import Deadline, InstitutionRequirement
from app.models.routing import ApplicationRoute
from app.schemas.institution import (
    CatalogCountryOptionSchema,
    CountrySchema,
    DataProvenanceSchema,
    DataQualityFlagSchema,
    IngestionRunSchema,
    InstitutionAutocompleteItemSchema,
    InstitutionAutocompleteResponse,
    InstitutionDetailSchema,
    InstitutionSearchResponse,
    InstitutionSummaryV3Schema,
)
from app.services.country_normalization import (
    COUNTRY_DISPLAY_ALIASES,
    ISO2_TO_ISO3,
    detect_country_in_search_query,
    parse_country_filter_tokens,
    strip_accents_lower,
)

router = APIRouter()


def _split_csv(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


def _unaccent_lower(col):
    return func.uniglobe_unaccent(func.lower(func.coalesce(col, "")))


def _norm_cc_col():
    return func.upper(func.trim(Institution.country_code))


def _load_db_country_maps(db: Session) -> Tuple[Set[str], Dict[str, str], Dict[str, str]]:
    """
    Returns `(valid_iso2_codes, normalized_name_to_iso2, iso2_to_english_name)`
    from the `countries` table + published institutions.
    """
    rows = db.query(Country.code, Country.name, Country.name_local).all()
    valid_codes: Set[str] = set()
    name_map: Dict[str, str] = {}
    code_to_name: Dict[str, str] = {}
    for code, name, name_local in rows:
        cc = (code or "").strip().upper()
        if not cc:
            continue
        valid_codes.add(cc)
        if name:
            code_to_name[cc] = name.strip()
            name_map[strip_accents_lower(name)] = cc
        if name_local:
            for part in name_local.split("/"):
                norm_local = strip_accents_lower(part)
                if norm_local:
                    name_map[norm_local] = cc
    return valid_codes, name_map, code_to_name


def _parse_institution_uuid_list(raw: Optional[str]) -> List[UUID]:
    tokens = _split_csv(raw)
    parsed: List[UUID] = []
    seen: Set[UUID] = set()
    for tok in tokens:
        try:
            uid = UUID(tok)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid institution UUID in institution_ids: '{tok}'",
            )
        if uid not in seen:
            seen.add(uid)
            parsed.append(uid)
    return parsed


def _build_search_filter_and_rank(
    query,
    q: Optional[str],
    joined_country: bool,
    valid_iso2_codes: Set[str],
    extra_name_map: Dict[str, str],
):
    """
    Applies accent-insensitive (`uniglobe_unaccent`), ISO-2 / ISO-3 / country-alias (`FR`, `FRA`,
    `UK` -> `GB`, `USA` -> `US`), country-name (`France`, `Canada`, `Haiti`), official/local/alias
    university name, abbreviation, city, state/province, canonical ID, and `pg_trgm` fuzzy matching.
    """
    if not q or not q.strip():
        return query, None, joined_country

    q_clean = q.strip()
    if not joined_country:
        query = query.outerjoin(Country, func.upper(func.trim(Country.code)) == _norm_cc_col())
        joined_country = True

    q_norm = func.uniglobe_unaccent(func.lower(literal(q_clean)))
    pat_norm = func.concat("%", q_norm, "%")
    prefix_norm = func.concat(q_norm, "%")

    name_norm = _unaccent_lower(Institution.official_name)
    local_norm = _unaccent_lower(Institution.local_name)
    abbr_norm = _unaccent_lower(Institution.abbreviation)
    alts_norm = func.uniglobe_unaccent(func.lower(cast(Institution.alternative_names, String)))
    city_norm = _unaccent_lower(Institution.city)
    state_norm = _unaccent_lower(Institution.state_province)
    country_name_norm = _unaccent_lower(Country.name)
    country_local_norm = _unaccent_lower(Country.name_local)
    cc_col = _norm_cc_col()

    detected_cc, is_short_cc = detect_country_in_search_query(
        q_clean,
        valid_iso2_codes=valid_iso2_codes,
        extra_name_map=extra_name_map,
    )

    # Case 1: Short ISO-2 / ISO-3 / country code alias (e.g., FR, FRA, CA, CAN, HT, HTI, GB, UK, US, USA)
    # Match institutions in that country OR institutions with that exact abbreviation (never random '%fr%' substrings!).
    if detected_cc and is_short_cc:
        query = query.filter(
            or_(
                cc_col == detected_cc,
                abbr_norm == q_norm,
                Institution.ucas_code == q_clean.upper(),
            )
        )
        rank_expr = case(
            (and_(cc_col == detected_cc, abbr_norm == q_norm), 145.0),
            (cc_col == detected_cc, 135.0),
            (abbr_norm == q_norm, 130.0),
            else_=50.0,
        )
        return query, rank_expr, joined_country

    ts_query_en = func.plainto_tsquery("english", q_clean)
    ts_query_simple = func.plainto_tsquery("simple", func.uniglobe_unaccent(q_clean))

    tokens = [t for t in q_clean.replace("’", "'").split() if len(t) >= 2]
    token_clauses = []
    for tok in tokens[:6]:
        tok_cc, tok_is_short = detect_country_in_search_query(
            tok,
            valid_iso2_codes=valid_iso2_codes,
            extra_name_map=extra_name_map,
        )
        tok_pat = func.concat("%", func.uniglobe_unaccent(func.lower(literal(tok))), "%")
        per_tok = [
            name_norm.like(tok_pat),
            local_norm.like(tok_pat),
            alts_norm.like(tok_pat),
            abbr_norm.like(tok_pat),
            city_norm.like(tok_pat),
            country_name_norm.like(tok_pat),
            country_local_norm.like(tok_pat),
        ]
        if tok_cc:
            if tok_is_short:
                per_tok = [cc_col == tok_cc, abbr_norm == func.uniglobe_unaccent(func.lower(literal(tok)))]
            else:
                per_tok.append(cc_col == tok_cc)
        token_clauses.append(or_(*per_tok))

    or_conditions = [
        Institution.search_vector.op("@@")(ts_query_en),
        Institution.search_vector.op("@@")(ts_query_simple),
        name_norm.like(pat_norm),
        local_norm.like(pat_norm),
        abbr_norm.like(pat_norm),
        alts_norm.like(pat_norm),
        city_norm.like(pat_norm),
        state_norm.like(pat_norm),
        country_name_norm.like(pat_norm),
        country_local_norm.like(pat_norm),
        Institution.ipeds_unit_id == q_clean,
        Institution.ror_id == q_clean,
        Institution.ucas_code == q_clean.upper(),
    ]

    if detected_cc:
        or_conditions.append(cc_col == detected_cc)

    if len(tokens) >= 2 and token_clauses:
        or_conditions.append(and_(*token_clauses))
        if len(q_clean) >= 5:
            or_conditions.append(func.similarity(q_norm, name_norm) >= 0.45)
    elif len(q_clean) >= 4:
        or_conditions.append(func.word_similarity(q_norm, name_norm) >= 0.46)

    query = query.filter(or_(*or_conditions))

    rank_expr = (
        case(
            (abbr_norm == q_norm, 130.0),
            (name_norm == q_norm, 125.0),
            (local_norm == q_norm, 122.0),
            (cc_col == detected_cc, 118.0) if detected_cc else (literal(False), 0.0),
            (name_norm.like(prefix_norm), 95.0),
            (local_norm.like(prefix_norm), 92.0),
            (name_norm.like(pat_norm), 80.0),
            (alts_norm.like(pat_norm), 75.0),
            (city_norm.like(pat_norm), 60.0),
            (country_name_norm.like(pat_norm), 55.0),
            else_=0.0,
        )
        + (func.coalesce(func.ts_rank(Institution.search_vector, ts_query_en), 0.0) * 20.0)
        + (func.coalesce(func.word_similarity(q_norm, name_norm), 0.0) * 15.0)
    )

    return query, rank_expr, joined_country


def _detect_country_institution_conflict(
    db: Session,
    country_codes: List[str],
    institution_ids: List[UUID],
    code_to_name: Dict[str, str],
) -> Tuple[bool, Optional[str]]:
    if not country_codes or not institution_ids:
        return False, None
    selected_rows = (
        db.query(Institution.id, Institution.official_name, Institution.country_code)
        .filter(Institution.id.in_(institution_ids), Institution.is_published == True)
        .all()
    )
    if not selected_rows:
        return False, None
    mismatched = []
    allowed = set(country_codes)
    for _, off_name, cc_raw in selected_rows:
        cc = (cc_raw or "").strip().upper()
        if cc not in allowed:
            cname = code_to_name.get(cc, cc)
            mismatched.append(f"{off_name} ({cname} / {cc})")
    if not mismatched:
        return False, None
    selected_country_labels = ", ".join(f"{code_to_name.get(c, c)} ({c})" for c in country_codes)
    schools_str = "; ".join(mismatched[:3])
    msg = (
        f"Filter conflict: {schools_str} does not belong to the selected Country filter "
        f"[{selected_country_labels}]. Clear or update either the Country or University filter."
    )
    return True, msg


@router.get("/countries", response_model=List[CountrySchema], tags=["Global Infrastructure"])
def list_countries(
    region: Optional[str] = Query(None, description="Filter by geographic region"),
    db: Session = Depends(get_db),
):
    query = db.query(Country)
    if region:
        query = query.filter(Country.region.ilike(f"%{region}%"))
    return query.order_by(Country.name.asc()).all()


@router.get(
    "/institutions/countries",
    response_model=List[CatalogCountryOptionSchema],
    tags=["Institutions"],
)
def list_catalog_countries(
    q: Optional[str] = Query(None, description="Search catalog countries by name, local name, ISO-2, ISO-3, or alias"),
    accepts_first_year: Optional[bool] = Query(None),
    accepts_transfer: Optional[bool] = Query(None),
    accepts_international: Optional[bool] = Query(None),
    db: Session = Depends(get_db),
):
    """
    Dedicated backend facet endpoint for Filter A (Country): returns every country represented
    in the published global university catalog with exact eligible institution counts, ISO-2,
    ISO-3, local names, and aliases.
    """
    qry = (
        db.query(
            _norm_cc_col().label("cc"),
            Country.name,
            Country.name_local,
            Country.region,
            func.count(Institution.id).label("cnt"),
        )
        .outerjoin(Country, func.upper(func.trim(Country.code)) == _norm_cc_col())
        .filter(Institution.is_published == True)
    )
    if accepts_first_year is not None:
        qry = qry.filter(Institution.accepts_first_year == accepts_first_year)
    if accepts_transfer is not None:
        qry = qry.filter(Institution.accepts_transfer == accepts_transfer)
    if accepts_international is not None:
        qry = qry.filter(Institution.accepts_international == accepts_international)

    rows = (
        qry.group_by(_norm_cc_col(), Country.name, Country.name_local, Country.region)
        .order_by(func.count(Institution.id).desc(), Country.name.asc())
        .all()
    )

    q_norm = strip_accents_lower(q) if q and q.strip() else ""
    q_upper = q.strip().upper() if q and q.strip() else ""

    options: List[CatalogCountryOptionSchema] = []
    for cc, nm, nm_local, reg, cnt in rows:
        code = (cc or "").strip().upper()
        if not code:
            continue
        iso3 = ISO2_TO_ISO3.get(code)
        aliases = list(COUNTRY_DISPLAY_ALIASES.get(code, []))
        if iso3 and iso3 not in aliases:
            aliases.insert(0, iso3)
        name_str = (nm or code).strip()

        if q_norm:
            haystack_tokens = [
                code.lower(),
                (iso3 or "").lower(),
                strip_accents_lower(name_str),
                strip_accents_lower(nm_local or ""),
                strip_accents_lower(reg or ""),
                *[strip_accents_lower(a) for a in aliases],
            ]
            exact_code_hit = q_upper in (code, iso3) or q_upper in [a.upper() for a in aliases]
            substr_hit = any(q_norm in h for h in haystack_tokens if h)
            if not (exact_code_hit or substr_hit):
                continue

        options.append(
            CatalogCountryOptionSchema(
                code=code,
                iso3=iso3,
                name=name_str,
                name_local=nm_local,
                region=reg,
                aliases=aliases,
                count=int(cnt or 0),
            )
        )

    if q_upper:
        options.sort(
            key=lambda item: (
                0 if item.code == q_upper or item.iso3 == q_upper else (1 if q_upper in [a.upper() for a in item.aliases] else 2),
                -item.count,
                item.name,
            )
        )
    return options


@router.get("/institutions/stats", tags=["Institutions"])
def get_institution_catalog_statistics(db: Session = Depends(get_db)):
    """
    Actual database catalog audit telemetry (Section 7).
    Never inflates catalog totals and separates published vs. unpublished vs. verified counts.
    """
    total_all = db.query(func.count(Institution.id)).scalar() or 0
    published = db.query(func.count(Institution.id)).filter(Institution.is_published == True).scalar() or 0
    unpublished = total_all - published
    verified = (
        db.query(func.count(Institution.id))
        .filter(Institution.is_published == True, Institution.is_verified == True)
        .scalar()
        or 0
    )
    needs_verif = published - verified
    missing_country = (
        db.query(func.count(Institution.id))
        .filter(or_(Institution.country_code.is_(None), func.trim(Institution.country_code) == ""))
        .scalar()
        or 0
    )
    missing_website = (
        db.query(func.count(Institution.id))
        .filter(
            Institution.is_published == True,
            or_(Institution.official_website.is_(None), Institution.official_website == ""),
        )
        .scalar()
        or 0
    )
    missing_ids = (
        db.query(func.count(Institution.id))
        .filter(
            Institution.is_published == True,
            Institution.ipeds_unit_id.is_(None),
            Institution.ror_id.is_(None),
            Institution.openalex_id.is_(None),
            Institution.ucas_code.is_(None),
        )
        .scalar()
        or 0
    )
    code_format_rows = (
        db.execute(
            text(
                """
                SELECT length(trim(country_code)) AS trimmed_len,
                       (country_code = upper(trim(country_code))) AS is_canonical_iso2,
                       COUNT(*) AS cnt
                FROM institutions
                GROUP BY length(trim(country_code)), (country_code = upper(trim(country_code)))
                ORDER BY cnt DESC
                """
            )
        ).fetchall()
    )
    undifferentiated_dups = (
        db.execute(
            text(
                """
                SELECT COUNT(*) FROM (
                    SELECT 1
                    FROM institutions
                    GROUP BY lower(official_name),
                             coalesce(lower(city), ''),
                             coalesce(lower(state_province), ''),
                             upper(trim(country_code)),
                             coalesce(lower(campus_name), '')
                    HAVING COUNT(*) > 1
                ) dup_groups
                """
            )
        ).scalar()
        or 0
    )
    by_country = (
        db.query(_norm_cc_col(), Country.name, func.count(Institution.id))
        .outerjoin(Country, func.upper(func.trim(Country.code)) == _norm_cc_col())
        .filter(Institution.is_published == True)
        .group_by(_norm_cc_col(), Country.name)
        .order_by(func.count(Institution.id).desc())
        .all()
    )
    by_region = (
        db.query(Country.region, func.count(Institution.id))
        .join(Institution, _norm_cc_col() == func.upper(func.trim(Country.code)))
        .filter(Institution.is_published == True, Country.region.isnot(None))
        .group_by(Country.region)
        .order_by(func.count(Institution.id).desc())
        .all()
    )
    by_type = (
        db.query(Institution.institution_type, func.count(Institution.id))
        .filter(Institution.is_published == True)
        .group_by(Institution.institution_type)
        .order_by(func.count(Institution.id).desc())
        .all()
    )
    return {
        "total_institutions": total_all,
        "published_institutions": published,
        "searchable_institutions": published,
        "unpublished_institutions": unpublished,
        "verified_institutions": verified,
        "needs_verification_institutions": needs_verif,
        "missing_country_codes": missing_country,
        "country_code_format_distribution": [
            {
                "trimmed_length": int(r[0] or 0),
                "is_canonical_iso2": bool(r[1]),
                "count": int(r[2] or 0),
            }
            for r in code_format_rows
        ],
        "missing_official_websites": missing_website,
        "missing_external_identifiers": missing_ids,
        "undifferentiated_duplicate_groups": undifferentiated_dups,
        "countries_covered": len(by_country),
        "by_country": [
            {
                "code": (c or "").strip(),
                "iso3": ISO2_TO_ISO3.get((c or "").strip()),
                "name": n or (c or "").strip(),
                "count": cnt,
            }
            for c, n, cnt in by_country
        ],
        "by_region": [{"region": r, "count": cnt} for r, cnt in by_region],
        "by_institution_type": [{"type": t, "count": cnt} for t, cnt in by_type],
    }


@router.get("/institutions/filters", tags=["Institutions"])
def get_institution_filter_options(db: Session = Depends(get_db)):
    """Returns distinct available filter values from published database records."""
    total_count = db.query(func.count(Institution.id)).filter(Institution.is_published == True).scalar() or 0
    us_count = (
        db.query(func.count(Institution.id))
        .filter(Institution.is_published == True, _norm_cc_col() == "US")
        .scalar()
        or 0
    )
    verified_count = (
        db.query(func.count(Institution.id))
        .filter(Institution.is_published == True, Institution.is_verified == True)
        .scalar()
        or 0
    )
    countries = (
        db.query(_norm_cc_col(), Country.name, Country.name_local, Country.region, func.count(Institution.id))
        .outerjoin(Country, func.upper(func.trim(Country.code)) == _norm_cc_col())
        .filter(Institution.is_published == True)
        .group_by(_norm_cc_col(), Country.name, Country.name_local, Country.region)
        .order_by(func.count(Institution.id).desc())
        .all()
    )
    states = (
        db.query(Institution.state_province)
        .filter(
            Institution.is_published == True,
            _norm_cc_col() == "US",
            Institution.state_province.isnot(None),
        )
        .distinct()
        .order_by(Institution.state_province.asc())
        .all()
    )
    provinces = (
        db.query(_norm_cc_col(), Institution.state_province)
        .filter(
            Institution.is_published == True,
            Institution.state_province.isnot(None),
        )
        .distinct()
        .order_by(_norm_cc_col().asc(), Institution.state_province.asc())
        .limit(400)
        .all()
    )
    types = (
        db.query(Institution.institution_type, func.count(Institution.id))
        .filter(Institution.is_published == True)
        .group_by(Institution.institution_type)
        .order_by(func.count(Institution.id).desc())
        .all()
    )
    controls = (
        db.query(Institution.control_type, func.count(Institution.id))
        .filter(Institution.is_published == True, Institution.control_type.isnot(None))
        .group_by(Institution.control_type)
        .order_by(func.count(Institution.id).desc())
        .all()
    )
    currencies = (
        db.query(Institution.currency, func.count(Institution.id))
        .filter(Institution.is_published == True, Institution.currency.isnot(None))
        .group_by(Institution.currency)
        .order_by(func.count(Institution.id).desc())
        .all()
    )
    regions = (
        db.query(Country.region, func.count(Institution.id))
        .join(Institution, _norm_cc_col() == func.upper(func.trim(Country.code)))
        .filter(Institution.is_published == True, Country.region.isnot(None))
        .group_by(Country.region)
        .order_by(func.count(Institution.id).desc())
        .all()
    )
    return {
        "total_institutions": total_count,
        "published_institutions": total_count,
        "verified_institutions": verified_count,
        "needs_verification_institutions": total_count - verified_count,
        "us_institutions": us_count,
        "international_institutions": total_count - us_count,
        "countries": [
            {
                "code": c.strip(),
                "iso3": ISO2_TO_ISO3.get(c.strip()),
                "name": nm or c.strip(),
                "name_local": nm_loc,
                "region": reg,
                "aliases": COUNTRY_DISPLAY_ALIASES.get(c.strip(), []),
                "count": n,
            }
            for c, nm, nm_loc, reg, n in countries
        ],
        "regions": [{"region": r, "count": n} for r, n in regions],
        "us_states": [s[0] for s in states if s[0] and len(s[0]) <= 10],
        "states_provinces": [{"country_code": cc.strip(), "state_province": sp} for cc, sp in provinces if sp],
        "institution_types": [{"type": t, "count": n} for t, n in types],
        "control_types": [{"control": ct, "count": n} for ct, n in controls if ct],
        "currencies": [{"currency": (cur or "USD").strip(), "count": n} for cur, n in currencies if cur],
        "degree_levels": [
            "undergraduate",
            "bachelors",
            "associate",
            "graduate",
            "masters",
            "doctoral",
            "professional",
        ],
        "languages": ["en", "fr", "ht", "es", "de", "nl", "it", "sv", "no", "fi", "da", "ja", "ko", "zh", "ar", "pt", "hi", "he"],
    }


@router.get("/institutions/autocomplete", response_model=InstitutionAutocompleteResponse, tags=["Institutions"])
def autocomplete_institutions(
    q: Optional[str] = Query(None, description="Debounced university search query (name, acronym, alias, city, country, code)"),
    country: Optional[str] = Query(None, description="Optional ISO-2 / ISO-3 / country-name filter (single or comma-separated)"),
    country_codes: Optional[str] = Query(None, description="Canonical multi-country filter (ISO-2, ISO-3, or country names)"),
    institution_ids: Optional[str] = Query(None, description="Optional comma-separated institution UUIDs"),
    accepts_first_year: Optional[bool] = Query(None),
    accepts_transfer: Optional[bool] = Query(None),
    accepts_international: Optional[bool] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(15, ge=1, le=50),
    page_size: Optional[int] = Query(None, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """
    Lightweight, fast global searchable university autocomplete across all published institutions.
    Supports composable `country_codes` (`country`) + `q` + `institution_ids` server-side filtering.
    """
    eff_limit = page_size if page_size is not None else limit
    valid_iso2, extra_name_map, _ = _load_db_country_maps(db)

    query = (
        db.query(Institution, Country.name.label("country_name"))
        .outerjoin(Country, func.upper(func.trim(Country.code)) == _norm_cc_col())
        .filter(Institution.is_published == True)
    )
    joined_country = True

    resolved_countries = parse_country_filter_tokens([country_codes, country], extra_name_map=extra_name_map)
    if len(resolved_countries) == 1:
        query = query.filter(_norm_cc_col() == resolved_countries[0])
    elif len(resolved_countries) > 1:
        query = query.filter(_norm_cc_col().in_(resolved_countries))

    parsed_inst_ids = _parse_institution_uuid_list(institution_ids)
    if len(parsed_inst_ids) == 1:
        query = query.filter(Institution.id == parsed_inst_ids[0])
    elif len(parsed_inst_ids) > 1:
        query = query.filter(Institution.id.in_(parsed_inst_ids))

    if accepts_first_year is not None:
        query = query.filter(Institution.accepts_first_year == accepts_first_year)
    if accepts_transfer is not None:
        query = query.filter(Institution.accepts_transfer == accepts_transfer)
    if accepts_international is not None:
        query = query.filter(Institution.accepts_international == accepts_international)

    query, rank_expr, _ = _build_search_filter_and_rank(
        query,
        q,
        joined_country,
        valid_iso2_codes=valid_iso2,
        extra_name_map=extra_name_map,
    )

    if rank_expr is not None:
        query = query.order_by(
            rank_expr.desc(),
            Institution.is_verified.desc(),
            Institution.data_completeness_score.desc(),
            Institution.total_enrollment.desc().nullslast(),
            Institution.official_name.asc(),
            Institution.id.asc(),
        )
    else:
        non_us_diversity = case((_norm_cc_col() != "US", 1), else_=0)
        query = query.order_by(
            Institution.is_verified.desc(),
            non_us_diversity.desc(),
            Institution.data_completeness_score.desc(),
            Institution.total_enrollment.desc().nullslast(),
            Institution.official_name.asc(),
            Institution.id.asc(),
        )

    total = query.count()
    rows = query.offset((page - 1) * eff_limit).limit(eff_limit).all()

    inst_ids = [inst.id for inst, _ in rows]
    verified_req_inst_ids = set()
    if inst_ids:
        verified_req_inst_ids = {
            r[0]
            for r in db.query(InstitutionRequirement.institution_id)
            .filter(
                InstitutionRequirement.institution_id.in_(inst_ids),
                InstitutionRequirement.is_current == True,
            )
            .distinct()
            .all()
        }

    items: List[InstitutionAutocompleteItemSchema] = []
    for inst, country_name in rows:
        score = float(inst.data_completeness_score or 0.0)
        if inst.id in verified_req_inst_ids:
            cat_status = "verified_admissions"
        elif not inst.is_verified:
            cat_status = "needs_verification"
        elif score < 0.5:
            cat_status = "incomplete"
        else:
            cat_status = "verified_catalog"

        items.append(
            InstitutionAutocompleteItemSchema(
                id=inst.id,
                official_name=inst.official_name,
                local_name=inst.local_name,
                abbreviation=inst.abbreviation,
                campus_name=inst.campus_name,
                country_code=(inst.country_code or "").strip().upper(),
                country_name=country_name,
                state_province=inst.state_province,
                city=inst.city,
                institution_type=inst.institution_type,
                control_type=inst.control_type,
                accepts_first_year=bool(inst.accepts_first_year),
                accepts_transfer=bool(inst.accepts_transfer),
                accepts_international=bool(inst.accepts_international),
                is_verified=bool(inst.is_verified),
                catalog_status=cat_status,
                has_portal_or_admissions_url=bool(inst.application_portal_url or inst.admissions_website),
            )
        )

    return InstitutionAutocompleteResponse(
        items=items,
        total=total,
        page=page,
        limit=eff_limit,
        has_more=(page * eff_limit) < total,
    )


@router.get("/institutions/search", response_model=InstitutionSearchResponse, tags=["Institutions"])
def search_institutions(
    q: Optional[str] = Query(None, description="Full-text, accent-insensitive, ISO-code, and fuzzy search query"),
    country: Optional[str] = Query(None, description="Country filter (ISO-2, ISO-3, or country names, comma-separated)"),
    country_codes: Optional[str] = Query(None, description="Canonical multi-country filter (ISO-2, ISO-3, or country names)"),
    institution_ids: Optional[str] = Query(None, description="Selected university UUIDs (single or comma-separated)"),
    region: Optional[str] = Query(None, description="Geographic region / continent filter (single or comma-separated)"),
    language: Optional[str] = Query(None, description="Instruction/country language ISO 639-1 code (single or comma-separated)"),
    degree_level: Optional[str] = Query(
        None,
        description="undergraduate, bachelors, associate, graduate, masters, doctoral, phd, professional",
    ),
    state: Optional[str] = Query(None, description="State or province"),
    city: Optional[str] = Query(None, description="City name filter"),
    type: Optional[str] = Query(None, description="Institution type (single or comma-separated)"),
    control: Optional[str] = Query(None, description="Control type: public, private_nonprofit, private_forprofit"),
    program: Optional[str] = Query(None, description="Major, field of study, or academic program keyword"),
    cip_code: Optional[str] = Query(None, description="Filter by AcademicProgram CIP code prefix"),
    delivery_mode: Optional[str] = Query(None, description="in_person, online, hybrid"),
    accepts_transfer: Optional[bool] = Query(None),
    accepts_first_year: Optional[bool] = Query(None),
    accepts_international: Optional[bool] = Query(None),
    has_verified_portal: Optional[bool] = Query(None, description="Filter for institutions with verified application portal"),
    has_deadlines: Optional[bool] = Query(None, description="Filter for institutions with verified deadlines"),
    open_admissions: Optional[bool] = Query(None),
    test_policy: Optional[str] = Query(None, description="sat_act_reported | no_test_reported"),
    accreditation_status: Optional[str] = Query(None, description="accredited | not_reported"),
    tuition_min: Optional[float] = Query(None, ge=0),
    tuition_max: Optional[float] = Query(None, ge=0),
    include_unreported_tuition: bool = Query(
        False,
        description="When true, keeps institutions whose tuition is 'Not reported' instead of treating NULL as out-of-range",
    ),
    currency: Optional[str] = Query(None, description="ISO 4217 currency filter (e.g., USD, EUR, CAD, GBP, CHF)"),
    has_financial_aid: Optional[bool] = Query(None),
    has_scholarships: Optional[bool] = Query(None),
    enrollment_min: Optional[int] = Query(None, ge=0),
    enrollment_max: Optional[int] = Query(None, ge=0),
    size_bucket: Optional[str] = Query(None, description="small (<3000) | medium (3000-15000) | large (>15000)"),
    sort: str = Query(
        "relevance",
        description="relevance, enrollment_desc, tuition_asc, tuition_desc, name_asc, name_desc, acceptance_asc",
    ),
    page: int = Query(1, ge=1),
    limit: int = Query(24, ge=1, le=100),
    page_size: Optional[int] = Query(None, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """
    Unified faceted global institutional discovery engine supporting composable `country_codes`,
    `institution_ids`, `q`, `page`, `page_size`, `sort`, and explicit filter-conflict reporting.
    All combined filters are applied server-side BEFORE counting and pagination.
    """
    eff_page_size = page_size if page_size is not None else limit
    valid_iso2, extra_name_map, code_to_name = _load_db_country_maps(db)

    query = db.query(Institution).filter(Institution.is_published == True)
    joined_country = False

    resolved_countries = parse_country_filter_tokens([country_codes, country], extra_name_map=extra_name_map)
    if len(resolved_countries) == 1:
        query = query.filter(_norm_cc_col() == resolved_countries[0])
    elif len(resolved_countries) > 1:
        query = query.filter(_norm_cc_col().in_(resolved_countries))

    parsed_inst_ids = _parse_institution_uuid_list(institution_ids)
    if len(parsed_inst_ids) == 1:
        query = query.filter(Institution.id == parsed_inst_ids[0])
    elif len(parsed_inst_ids) > 1:
        query = query.filter(Institution.id.in_(parsed_inst_ids))

    regions = _split_csv(region)
    if regions:
        if not joined_country:
            query = query.join(Country, func.upper(func.trim(Country.code)) == _norm_cc_col())
            joined_country = True
        query = query.filter(or_(*[Country.region.ilike(f"%{r}%") for r in regions]))

    langs = [l.lower()[:5] for l in _split_csv(language)]
    if langs:
        if not joined_country:
            query = query.join(Country, func.upper(func.trim(Country.code)) == _norm_cc_col())
            joined_country = True
        lang_clauses = [Country.primary_languages.contains([lc]) for lc in langs]
        lang_clauses.append(
            exists().where(
                and_(
                    AcademicProgram.institution_id == Institution.id,
                    AcademicProgram.language_of_instruction.in_(langs),
                )
            )
        )
        query = query.filter(or_(*lang_clauses))

    if degree_level:
        lvl = degree_level.strip().lower()
        if lvl == "associate":
            query = query.filter(
                or_(
                    Institution.institution_type.in_(["community_college", "technical_college"]),
                    exists().where(
                        and_(
                            AcademicProgram.institution_id == Institution.id,
                            AcademicProgram.degree_level == "associate",
                        )
                    ),
                )
            )
        elif lvl in ("undergraduate", "bachelors", "first_year"):
            query = query.filter(Institution.accepts_first_year == True)
            if lvl == "bachelors":
                query = query.filter(Institution.institution_type != "vocational")
        elif lvl in ("masters", "graduate"):
            query = query.filter(
                or_(
                    Institution.graduate_enrollment > 0,
                    Institution.institution_type.in_(["university", "specialized"]),
                    exists().where(
                        and_(
                            AcademicProgram.institution_id == Institution.id,
                            AcademicProgram.degree_level.in_(["masters", "doctoral", "professional"]),
                        )
                    ),
                )
            )
        elif lvl in ("doctoral", "phd"):
            query = query.filter(
                or_(
                    Institution.carnegie_classification.ilike("%Doctoral%"),
                    Institution.graduate_enrollment > 0,
                    Institution.institution_type == "university",
                    exists().where(
                        and_(
                            AcademicProgram.institution_id == Institution.id,
                            AcademicProgram.degree_level == "doctoral",
                        )
                    ),
                )
            )
        elif lvl == "professional":
            query = query.filter(
                or_(
                    Institution.carnegie_classification.ilike("%Professional%"),
                    Institution.institution_type.in_(["university", "specialized"]),
                    exists().where(
                        and_(
                            AcademicProgram.institution_id == Institution.id,
                            AcademicProgram.degree_level == "professional",
                        )
                    ),
                )
            )

    if state:
        st_clean = state.strip()
        if len(st_clean) == 2:
            query = query.filter(func.upper(Institution.state_province) == st_clean.upper())
        else:
            query = query.filter(
                _unaccent_lower(Institution.state_province).like(
                    func.concat("%", func.uniglobe_unaccent(st_clean.lower()), "%")
                )
            )

    if city and city.strip():
        city_pat = func.concat("%", func.uniglobe_unaccent(city.strip().lower()), "%")
        query = query.filter(_unaccent_lower(Institution.city).like(city_pat))

    types = _split_csv(type)
    if len(types) == 1:
        if types[0] == "online":
            query = query.filter(
                or_(
                    Institution.institution_type == "online",
                    exists().where(
                        and_(
                            AcademicProgram.institution_id == Institution.id,
                            AcademicProgram.delivery_mode == "online",
                        )
                    ),
                )
            )
        else:
            query = query.filter(Institution.institution_type == types[0])
    elif len(types) > 1:
        query = query.filter(Institution.institution_type.in_(types))

    controls = _split_csv(control)
    if len(controls) == 1:
        query = query.filter(Institution.control_type == controls[0])
    elif len(controls) > 1:
        query = query.filter(Institution.control_type.in_(controls))

    if program and program.strip():
        prog_pat = f"%{program.strip()}%"
        query = query.filter(
            or_(
                exists().where(
                    and_(
                        AcademicProgram.institution_id == Institution.id,
                        or_(
                            AcademicProgram.program_name.ilike(prog_pat),
                            AcademicProgram.department.ilike(prog_pat),
                            AcademicProgram.cip_code.ilike(f"{program.strip()}%"),
                        ),
                    )
                ),
                Institution.official_name.ilike(prog_pat),
                Institution.carnegie_classification.ilike(prog_pat),
            )
        )

    if cip_code and cip_code.strip():
        query = query.filter(
            exists().where(
                and_(
                    AcademicProgram.institution_id == Institution.id,
                    AcademicProgram.cip_code.ilike(f"{cip_code.strip()}%"),
                )
            )
        )

    if delivery_mode and delivery_mode.strip():
        dm = delivery_mode.strip().lower()
        if dm == "online":
            query = query.filter(
                or_(
                    Institution.institution_type == "online",
                    exists().where(
                        and_(
                            AcademicProgram.institution_id == Institution.id,
                            AcademicProgram.delivery_mode.in_(["online", "hybrid"]),
                        )
                    ),
                )
            )
        elif dm == "in_person":
            query = query.filter(Institution.institution_type != "online")

    if accepts_transfer is not None:
        query = query.filter(Institution.accepts_transfer == accepts_transfer)
    if accepts_first_year is not None:
        query = query.filter(Institution.accepts_first_year == accepts_first_year)
    if accepts_international is not None:
        query = query.filter(Institution.accepts_international == accepts_international)

    if has_verified_portal is True:
        query = query.filter(
            exists().where(
                and_(
                    ApplicationRoute.institution_id == Institution.id,
                    ApplicationRoute.verification_status == "verified",
                    ApplicationRoute.is_active == True,
                )
            )
        )
    elif has_verified_portal is False:
        query = query.filter(
            ~exists().where(
                and_(
                    ApplicationRoute.institution_id == Institution.id,
                    ApplicationRoute.verification_status == "verified",
                    ApplicationRoute.is_active == True,
                )
            )
        )

    if has_deadlines is True:
        query = query.filter(
            exists().where(
                and_(
                    Deadline.institution_id == Institution.id,
                    Deadline.is_current == True,
                )
            )
        )

    if open_admissions is not None:
        query = query.filter(Institution.open_admissions == open_admissions)

    if test_policy == "sat_act_reported":
        query = query.filter(or_(Institution.sat_math_25.isnot(None), Institution.act_composite_25.isnot(None)))
    elif test_policy == "no_test_reported":
        query = query.filter(Institution.sat_math_25.is_(None), Institution.act_composite_25.is_(None))

    if accreditation_status == "accredited":
        query = query.filter(
            or_(Institution.accreditation_status == "accredited", Institution.accrediting_body.isnot(None))
        )
    elif accreditation_status == "not_reported":
        query = query.filter(Institution.accreditation_status.is_(None), Institution.accrediting_body.is_(None))

    if currency and currency.strip():
        query = query.filter(func.upper(func.trim(Institution.currency)) == currency.strip().upper()[:3])

    effective_tuition = func.coalesce(Institution.tuition_in_state, Institution.tuition_out_of_state)
    if tuition_min is not None:
        if include_unreported_tuition:
            query = query.filter(or_(effective_tuition >= tuition_min, effective_tuition.is_(None)))
        else:
            query = query.filter(effective_tuition >= tuition_min)

    if tuition_max is not None:
        in_range = or_(
            Institution.tuition_in_state <= tuition_max,
            Institution.tuition_out_of_state <= tuition_max,
        )
        if include_unreported_tuition:
            query = query.filter(
                or_(
                    in_range,
                    and_(Institution.tuition_in_state.is_(None), Institution.tuition_out_of_state.is_(None)),
                )
            )
        else:
            query = query.filter(in_range)

    if has_financial_aid is True:
        query = query.filter(
            or_(
                Institution.financial_aid_website.isnot(None),
                Institution.avg_net_price.isnot(None),
                Institution.pct_pell.isnot(None),
            )
        )

    if has_scholarships is True:
        query = query.filter(
            or_(
                exists().where(ScholarshipProgram.institution_id == Institution.id),
                exists().where(func.upper(func.trim(ScholarshipProgram.country_code)) == _norm_cc_col()),
            )
        )

    if size_bucket == "small":
        query = query.filter(Institution.total_enrollment < 3000)
    elif size_bucket == "medium":
        query = query.filter(Institution.total_enrollment >= 3000, Institution.total_enrollment <= 15000)
    elif size_bucket == "large":
        query = query.filter(Institution.total_enrollment > 15000)

    if enrollment_min is not None:
        query = query.filter(Institution.total_enrollment >= enrollment_min)
    if enrollment_max is not None:
        query = query.filter(Institution.total_enrollment <= enrollment_max)

    query, rank_expr, joined_country = _build_search_filter_and_rank(
        query,
        q,
        joined_country,
        valid_iso2_codes=valid_iso2,
        extra_name_map=extra_name_map,
    )

    if sort == "enrollment_desc":
        query = query.order_by(
            Institution.total_enrollment.desc().nullslast(),
            Institution.official_name.asc(),
            Institution.id.asc(),
        )
    elif sort == "tuition_asc":
        query = query.order_by(effective_tuition.asc().nullslast(), Institution.official_name.asc(), Institution.id.asc())
    elif sort == "tuition_desc":
        query = query.order_by(
            effective_tuition.desc().nullslast(),
            Institution.official_name.asc(),
            Institution.id.asc(),
        )
    elif sort == "acceptance_asc":
        query = query.order_by(
            Institution.acceptance_rate.asc().nullslast(),
            Institution.official_name.asc(),
            Institution.id.asc(),
        )
    elif sort == "name_asc":
        query = query.order_by(Institution.official_name.asc(), Institution.id.asc())
    elif sort == "name_desc":
        query = query.order_by(Institution.official_name.desc(), Institution.id.asc())
    elif rank_expr is not None:
        query = query.order_by(
            rank_expr.desc(),
            Institution.data_completeness_score.desc(),
            Institution.total_enrollment.desc().nullslast(),
            Institution.official_name.asc(),
            Institution.id.asc(),
        )
    else:
        query = query.order_by(
            Institution.data_completeness_score.desc(),
            Institution.total_enrollment.desc().nullslast(),
            Institution.official_name.asc(),
            Institution.id.asc(),
        )

    total = query.count()
    items = query.offset((page - 1) * eff_page_size).limit(eff_page_size).all()
    total_pages = math.ceil(total / eff_page_size) if total > 0 else 0

    conflict_detected, conflict_msg = (False, None)
    if total == 0 and resolved_countries and parsed_inst_ids:
        conflict_detected, conflict_msg = _detect_country_institution_conflict(
            db,
            country_codes=resolved_countries,
            institution_ids=parsed_inst_ids,
            code_to_name=code_to_name,
        )

    applied_filters: Dict[str, Any] = {
        "q": q.strip() if q and q.strip() else None,
        "country_codes": resolved_countries,
        "institution_ids": [str(uid) for uid in parsed_inst_ids],
        "region": regions,
        "language": langs,
        "degree_level": degree_level,
        "accepts_first_year": accepts_first_year,
        "accepts_transfer": accepts_transfer,
        "accepts_international": accepts_international,
        "sort": sort,
    }

    return InstitutionSearchResponse(
        items=items,
        total=total,
        page=page,
        limit=eff_page_size,
        page_size=eff_page_size,
        total_pages=total_pages,
        applied_filters=applied_filters,
        conflict_detected=conflict_detected,
        conflict_message=conflict_msg,
    )


@router.get("/institutions/{institution_id}", response_model=InstitutionDetailSchema, tags=["Institutions"])
def get_institution_detail(
    institution_id: UUID,
    db: Session = Depends(get_db),
):
    inst = (
        db.query(Institution)
        .filter(
            Institution.id == institution_id,
            Institution.is_published == True,
        )
        .first()
    )
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")

    provenance = (
        db.query(DataProvenance)
        .filter(
            DataProvenance.entity_type == "institution",
            DataProvenance.entity_id == inst.id,
            DataProvenance.is_current == True,
        )
        .order_by(DataProvenance.retrieved_at.desc())
        .all()
    )

    campuses = (
        db.query(Institution)
        .filter(Institution.parent_institution_id == inst.id, Institution.is_published == True)
        .all()
    )

    detail = InstitutionDetailSchema.model_validate(inst)
    detail.country_code = (detail.country_code or "").strip().upper()
    detail.campuses = [InstitutionSummaryV3Schema.model_validate(c) for c in campuses]
    detail.provenance_summary = [DataProvenanceSchema.model_validate(p) for p in provenance]
    return detail


@router.get(
    "/institutions/{institution_id}/provenance",
    response_model=List[DataProvenanceSchema],
    tags=["Provenance & Data Quality"],
)
def get_institution_provenance_history(
    institution_id: UUID,
    db: Session = Depends(get_db),
):
    inst = db.query(Institution).filter(Institution.id == institution_id).first()
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")

    return (
        db.query(DataProvenance)
        .filter(
            DataProvenance.entity_type == "institution",
            DataProvenance.entity_id == institution_id,
        )
        .order_by(DataProvenance.created_at.desc())
        .all()
    )


@router.get(
    "/admin/quality-flags",
    response_model=List[DataQualityFlagSchema],
    tags=["Provenance & Data Quality"],
)
def list_data_quality_flags(
    resolved: bool = Query(False),
    limit: int = Query(50, ge=1, le=200),
    _: UserClaims = Depends(require_admin_claims),
    db: Session = Depends(get_db),
):
    return (
        db.query(DataQualityFlag)
        .filter(DataQualityFlag.resolved == resolved)
        .order_by(DataQualityFlag.created_at.desc())
        .limit(limit)
        .all()
    )


@router.get(
    "/admin/ingestion-runs",
    response_model=List[IngestionRunSchema],
    tags=["Provenance & Data Quality"],
)
def list_ingestion_runs(
    limit: int = Query(25, ge=1, le=100),
    _: UserClaims = Depends(require_admin_claims),
    db: Session = Depends(get_db),
):
    return (
        db.query(IngestionRun)
        .order_by(IngestionRun.started_at.desc())
        .limit(limit)
        .all()
    )
