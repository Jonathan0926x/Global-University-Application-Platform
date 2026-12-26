from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_db
from app.ingestion.routing_seed import validate_routing_url
from app.models.institution import Institution
from app.models.routing import ApplicationRoute
from app.schemas.destination_verification import StudentDestinationActionSchema
from app.schemas.routing import (
    ApplicationRouteSchema,
    InstitutionRoutingResolutionSchema,
    UrlValidationRequest,
    UrlValidationResponse,
)
from app.services.destination_verification_service import (
    get_admin_destination_summary,
    resolve_student_destination_action,
)
from app.services.routing_engine import (
    ensure_routes_seeded,
    extract_destination_domain,
    resolve_institution_routing,
)

router = APIRouter()


def _serialize_route(r: ApplicationRoute, fallback_inst_name: Optional[str] = None) -> ApplicationRouteSchema:
    s = ApplicationRouteSchema.model_validate(r)
    s.institution_name = r.institution.official_name if getattr(r, "institution", None) else fallback_inst_name
    s.destination_domain = extract_destination_domain(r.official_url)
    return s


@router.get("/routing/directory", response_model=List[ApplicationRouteSchema], tags=["Application Routing"])
def list_application_routing_directory(
    q: Optional[str] = Query(None),
    country: Optional[str] = Query(None),
    applicant_type: Optional[str] = Query(None),
    platform_type: Optional[str] = Query(None),
    verification_status: Optional[str] = Query(None),
    verified_only: bool = Query(False),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    ensure_routes_seeded(db)
    qry = (
        db.query(ApplicationRoute)
        .options(joinedload(ApplicationRoute.institution))
        .filter(ApplicationRoute.is_active == True)
    )

    if country:
        qry = qry.filter(ApplicationRoute.country_code == country.upper()[:2])
    if applicant_type and applicant_type != "all":
        qry = qry.filter(ApplicationRoute.applicant_type.in_([applicant_type, "all", f"international_{applicant_type}"]))
    if platform_type:
        qry = qry.filter(ApplicationRoute.platform_type == platform_type)
    if verified_only:
        qry = qry.filter(ApplicationRoute.verification_status == "verified")
    elif verification_status:
        qry = qry.filter(ApplicationRoute.verification_status == verification_status)
    if q:
        pat = f"%{q.strip()}%"
        qry = qry.outerjoin(ApplicationRoute.institution).filter(
            or_(
                ApplicationRoute.platform_name.ilike(pat),
                ApplicationRoute.official_url.ilike(pat),
                ApplicationRoute.international_instructions.ilike(pat),
                Institution.official_name.ilike(pat),
            )
        )

    rows = (
        qry.order_by(
            (ApplicationRoute.verification_status == "verified").desc(),
            ApplicationRoute.institution_id.is_(None).desc(),
            ApplicationRoute.verified_at.desc().nullslast(),
            ApplicationRoute.id.asc(),
        )
        .limit(limit)
        .all()
    )

    return [_serialize_route(r, "Centralized Platform") for r in rows]


@router.get("/routing/coverage", tags=["Application Routing"])
def get_portal_coverage_statistics(db: Session = Depends(get_db)):
    """Exposes real portal & admissions-URL coverage statistics across the published catalog."""
    ensure_routes_seeded(db)
    total_published = db.query(func.count(Institution.id)).filter(Institution.is_published == True).scalar() or 0
    with_official_website = (
        db.query(func.count(Institution.id))
        .filter(Institution.is_published == True, Institution.official_website.isnot(None), Institution.official_website != "")
        .scalar()
        or 0
    )
    with_admissions_website = (
        db.query(func.count(Institution.id))
        .filter(Institution.is_published == True, Institution.admissions_website.isnot(None), Institution.admissions_website != "")
        .scalar()
        or 0
    )
    with_registry_portal_url = (
        db.query(func.count(Institution.id))
        .filter(
            Institution.is_published == True,
            Institution.application_portal_url.isnot(None),
            Institution.application_portal_url != "",
        )
        .scalar()
        or 0
    )
    route_counts = dict(
        db.query(ApplicationRoute.verification_status, func.count(ApplicationRoute.id))
        .filter(ApplicationRoute.is_active == True)
        .group_by(ApplicationRoute.verification_status)
        .all()
    )
    centralized_verified = (
        db.query(func.count(ApplicationRoute.id))
        .filter(
            ApplicationRoute.is_active == True,
            ApplicationRoute.institution_id.is_(None),
            ApplicationRoute.verification_status == "verified",
        )
        .scalar()
        or 0
    )
    distinct_inst_with_verified_route = (
        db.query(func.count(func.distinct(ApplicationRoute.institution_id)))
        .filter(
            ApplicationRoute.is_active == True,
            ApplicationRoute.institution_id.isnot(None),
            ApplicationRoute.verification_status == "verified",
        )
        .scalar()
        or 0
    )
    dest_summary = get_admin_destination_summary(db)
    return {
        "total_published_institutions": total_published,
        "with_official_website": with_official_website,
        "with_admissions_website": with_admissions_website,
        "with_registry_portal_url": with_registry_portal_url,
        "active_routes_by_status": route_counts,
        "centralized_national_platforms_verified": centralized_verified,
        "institutions_with_curated_verified_route": distinct_inst_with_verified_route,
        "destination_verification": dest_summary.model_dump(mode="json"),
    }


@router.get(
    "/routing/institutions/{institution_id}/destination-action",
    response_model=StudentDestinationActionSchema,
    tags=["Application Routing"],
)
def get_student_destination_action(
    institution_id: UUID,
    applicant_type: str = Query("first_year"),
    db: Session = Depends(get_db),
):
    inst = db.query(Institution).filter(Institution.id == institution_id).first()
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")
    return resolve_student_destination_action(db, inst, applicant_type=applicant_type)


@router.get(
    "/routing/institutions/{institution_id}",
    response_model=InstitutionRoutingResolutionSchema,
    tags=["Application Routing"],
)
def resolve_routes_for_institution(
    institution_id: UUID,
    applicant_type: str = Query("first_year"),
    db: Session = Depends(get_db),
):
    inst = db.query(Institution).filter(Institution.id == institution_id).first()
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")

    resolved = resolve_institution_routing(db, inst, applicant_type=applicant_type)

    return InstitutionRoutingResolutionSchema(
        institution_id=inst.id,
        institution_name=inst.official_name,
        applicant_type=resolved["applicant_type"],
        routing_status=resolved["routing_status"],
        portal_status=resolved["portal_status"],
        has_verified_destination=resolved["has_verified_destination"],
        destination_domain=resolved["destination_domain"],
        official_website=resolved["official_website"],
        admissions_website=resolved["admissions_website"],
        undergraduate_admissions_website=resolved["undergraduate_admissions_website"],
        graduate_admissions_website=resolved["graduate_admissions_website"],
        transfer_admissions_website=resolved["transfer_admissions_website"],
        international_admissions_website=resolved["international_admissions_website"],
        fallback_message=resolved["fallback_message"],
        verified_routes=[_serialize_route(r, inst.official_name) for r in resolved["verified_routes"]],
        needs_verification_routes=[_serialize_route(r, inst.official_name) for r in resolved["needs_verification_routes"]],
        country_system_routes=[_serialize_route(r, "Centralized National Platform") for r in resolved["country_system_routes"]],
        excluded_unverified=resolved["excluded_unverified"],
        notice=resolved["notice"],
    )


@router.post("/routing/validate-url", response_model=UrlValidationResponse, tags=["Application Routing"])
def validate_portal_url(payload: UrlValidationRequest):
    return UrlValidationResponse(**validate_routing_url(payload.url))
