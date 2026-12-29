from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import case
from sqlalchemy.orm import Session

from app.api.deps import (
    VALID_STUDENT_PATHWAYS,
    get_current_user,
    get_effective_student_pathway,
    require_admin_claims,
)
from app.core.auth_provider import UserClaims
from app.database import get_db
from app.ingestion.countries_seed import ensure_country_exists
from app.ingestion.routing_seed import validate_routing_url
from app.models.application import Application, ApplicationRequirementStatus
from app.models.document import ApplicationVaultDocument, Document, DocumentExtraction, DocumentVersion
from app.models.institution import Institution
from app.models.profile import StudentProfile
from app.models.routing import ApplicationRoute, ApplicationSubmissionEvidence
from app.models.user import User
from app.core.security_logging import log_security_event
from app.schemas.application import (
    ApplicationCreate,
    ApplicationResponse,
    InstitutionSummarySchema,
)
from app.schemas.profile import (
    ApplicationProfileSnapshotResponse,
    ApproveApplicationProfileSnapshotRequest,
)
from app.schemas.routing import (
    AdminReopenErroneousSelfReportRequest,
    ApplicationRedirectRequest,
    ApplicationReportSubmissionRequest,
    ApplicationRouteSchema,
    ApplicationStatusUpdateRequest,
    EvidenceReviewRequest,
    RejectionReasonOptionSchema,
    SubmissionEvidenceSchema,
)
from app.services.destination_verification_service import resolve_student_destination_action
from app.services.document_vault import DocumentVaultService
from app.services.evidence_ops import (
    EVIDENCE_REJECTION_REASONS,
    execute_evidence_review,
    record_evidence_audit,
    serialize_evidence,
)
from app.services.profile_completion_engine import (
    PERMANENT_INSTITUTIONAL_LOCK_STATUSES,
    UNVERIFIED_SELF_REPORTED_STATUSES,
    apply_approved_draft_profile_snapshot,
    assert_application_mutable,
    build_master_profile_snapshot,
    freeze_application_snapshot_on_submit,
    is_application_snapshot_locked,
)
from app.services.requirements_engine import evaluate_dynamic_checklist
from app.services.routing_engine import (
    STUDENT_PREP_STATES,
    compute_deadline_countdowns,
    normalize_legacy_status,
    record_status_transition,
    resolve_institution_routing,
)

router = APIRouter()


def seed_sample_institutions_if_empty(db: Session):
    count = db.query(Institution).count()
    if count == 0:
        ensure_country_exists(db, "US", "United States")
        samples = [
            Institution(
                official_name="University of California, Berkeley",
                alternative_names=["UC Berkeley", "Cal"],
                abbreviation="UCB",
                country_code="US",
                state_province="CA",
                city="Berkeley",
                institution_type="university",
                control_type="public",
                official_website="https://www.berkeley.edu",
                admissions_website="https://admissions.berkeley.edu",
                tuition_in_state=14226.0,
                tuition_out_of_state=44008.0,
                accepts_transfer=True,
                accepts_first_year=True,
            ),
            Institution(
                official_name="University of California, Los Angeles",
                alternative_names=["UCLA"],
                abbreviation="UCLA",
                country_code="US",
                state_province="CA",
                city="Los Angeles",
                institution_type="university",
                control_type="public",
                official_website="https://www.ucla.edu",
                admissions_website="https://admission.ucla.edu",
                tuition_in_state=13746.0,
                tuition_out_of_state=43528.0,
                accepts_transfer=True,
                accepts_first_year=True,
            ),
            Institution(
                official_name="San Francisco State University",
                alternative_names=["SFSU", "San Francisco State"],
                abbreviation="SFSU",
                country_code="US",
                state_province="CA",
                city="San Francisco",
                institution_type="university",
                control_type="public",
                official_website="https://www.sfsu.edu",
                admissions_website="https://future.sfsu.edu",
                tuition_in_state=7484.0,
                tuition_out_of_state=19364.0,
                accepts_transfer=True,
                accepts_first_year=True,
            ),
            Institution(
                official_name="De Anza College",
                alternative_names=["De Anza"],
                abbreviation="DAC",
                country_code="US",
                state_province="CA",
                city="Cupertino",
                institution_type="community_college",
                control_type="public",
                official_website="https://www.deanza.edu",
                tuition_in_state=1560.0,
                tuition_out_of_state=9120.0,
                accepts_transfer=False,
                accepts_first_year=True,
            ),
        ]
        db.add_all(samples)
        db.commit()


def _serialize_application(db: Session, app: Application) -> ApplicationResponse:
    inst = app.institution
    resolved = resolve_institution_routing(db, inst, applicant_type=app.applicant_type) if inst else None

    def _to_route_schema(items: List[ApplicationRoute]) -> List[ApplicationRouteSchema]:
        res = []
        for r in items:
            s = ApplicationRouteSchema.model_validate(r)
            s.institution_name = inst.official_name if inst else None
            res.append(s)
        return res

    ev_items: List[SubmissionEvidenceSchema] = [
        serialize_evidence(ev, include_actor_email=False)
        for ev in (app.submission_evidence or [])
    ]

    deadlines = compute_deadline_countdowns(db, app.institution_id, app.applicant_type) if app.institution_id else []
    dest_action = resolve_student_destination_action(db, inst, applicant_type=app.applicant_type) if inst else None

    return ApplicationResponse(
        id=app.id,
        profile_id=app.profile_id,
        institution_id=app.institution_id,
        applicant_type=app.applicant_type,
        status=normalize_legacy_status(app.status),
        intended_major=app.intended_major,
        intended_term=app.intended_term,
        academic_year=app.academic_year,
        readiness_pct=app.readiness_pct,
        notes=app.notes,
        selected_route_id=app.selected_route_id,
        external_portal_url=app.external_portal_url,
        external_platform_name=app.external_platform_name,
        redirected_at=app.redirected_at,
        student_reported_submitted_at=app.student_reported_submitted_at,
        submission_confirmed_at=app.submission_confirmed_at,
        external_confirmation_number=app.external_confirmation_number,
        submitted_via=app.submitted_via,
        created_at=app.created_at,
        updated_at=app.updated_at,
        institution=app.institution,
        requirements_status=app.requirements_status or [],
        status_history=app.status_history or [],
        submission_evidence=ev_items,
        verified_routes=_to_route_schema(resolved["verified_routes"]) if resolved else [],
        needs_verification_routes=_to_route_schema(resolved["needs_verification_routes"]) if resolved else [],
        routing_notice=resolved["notice"] if resolved else None,
        destination_action=dest_action,
        deadlines=deadlines,
    )


def _get_owned_application(db: Session, current_user: User, application_id: UUID) -> tuple[StudentProfile, Application]:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student profile not found.")
    app = (
        db.query(Application)
        .filter(Application.id == application_id, Application.profile_id == profile.id)
        .first()
    )
    if not app:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application workspace not found.")
    return profile, app


@router.get("/institutions", response_model=List[InstitutionSummarySchema], tags=["Institutions"])
def list_institutions(
    q: Optional[str] = None,
    country: Optional[str] = None,
    type: Optional[str] = None,
    accepts_transfer: Optional[bool] = None,
    accepts_first_year: Optional[bool] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    seed_sample_institutions_if_empty(db)
    query = db.query(Institution).filter(Institution.is_published == True)
    if country:
        query = query.filter(Institution.country_code == country.strip().upper()[:2])
    if type:
        query = query.filter(Institution.institution_type == type)
    if accepts_transfer is not None:
        query = query.filter(Institution.accepts_transfer == accepts_transfer)
    if accepts_first_year is not None:
        query = query.filter(Institution.accepts_first_year == accepts_first_year)
    if q and q.strip():
        from sqlalchemy import func, literal
        pat = func.concat("%", func.uniglobe_unaccent(func.lower(literal(q.strip()))), "%")
        query = query.filter(
            func.uniglobe_unaccent(func.lower(Institution.official_name)).like(pat)
        )
    priority_order = case(
        (Institution.ipeds_unit_id.in_(["110635", "110662", "122597", "170976", "166683", "113333"]), 0),
        else_=1,
    )
    return (
        query.order_by(
            priority_order.asc(),
            Institution.total_enrollment.desc().nullslast(),
            Institution.official_name.asc(),
            Institution.id.asc(),
        )
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )


@router.get("/applications", response_model=List[ApplicationResponse], tags=["Applications"])
def list_applications(
    applicant_type: Optional[str] = Query(None, description="Filter by 'first_year' or 'transfer'"),
    include_historical: bool = Query(False, description="Include preserved historical workspaces after an explicit pathway change"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        return []

    account_pathway = (
        get_effective_student_pathway(db, current_user)
        if current_user.role == "student"
        else None
    )
    requested_type = applicant_type.strip().lower() if applicant_type else None
    if (
        current_user.role == "student"
        and account_pathway in VALID_STUDENT_PATHWAYS
        and requested_type in VALID_STUDENT_PATHWAYS
        and requested_type != account_pathway
        and not include_historical
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Cross-pathway workspace access denied: a {account_pathway} account cannot query "
                f"{requested_type} workspaces."
            ),
        )

    query = db.query(Application).filter(Application.profile_id == profile.id)
    if requested_type:
        query = query.filter(Application.applicant_type == requested_type)
    elif account_pathway in VALID_STUDENT_PATHWAYS and not include_historical:
        query = query.filter(Application.applicant_type == account_pathway)
    apps = query.order_by(Application.updated_at.desc(), Application.created_at.desc()).all()
    return [_serialize_application(db, a) for a in apps]


@router.post("/applications", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED, tags=["Applications"])
def create_application_workspace(
    app_in: ApplicationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    requested_pathway = (app_in.applicant_type or "").strip().lower()
    if requested_pathway and requested_pathway not in ("first_year", "transfer", "graduate"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid applicant_type. Must be 'first_year' or 'transfer'.",
        )

    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Student profile required to create an application workspace. "
                "Please complete your Universal Student Profile (personal details, citizenship/residency, "
                "and academic background) at /profile first."
            ),
        )

    if current_user.role == "student":
        account_pathway = get_effective_student_pathway(db, current_user)
        if account_pathway not in VALID_STUDENT_PATHWAYS:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "Account applicant pathway selection is required before creating an application workspace. "
                    "Please select First-Year or Transfer first."
                ),
            )
        if requested_pathway and requested_pathway != account_pathway:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Cross-pathway workspace creation denied: your account is registered as '{account_pathway}' "
                    f"and cannot create a '{requested_pathway}' application workspace."
                ),
            )
        pathway = account_pathway
    else:
        pathway = requested_pathway or "first_year"

    institution = (
        db.query(Institution)
        .filter(Institution.id == app_in.institution_id, Institution.is_published == True)
        .first()
    )
    if not institution:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Target institution not found.",
        )

    if pathway == "transfer" and not institution.accepts_transfer:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{institution.official_name} does not currently accept transfer applications.",
        )
    if pathway == "first_year" and not institution.accepts_first_year:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{institution.official_name} does not accept first-year applications.",
        )

    # Prevent duplicate active workspaces for the same (profile, institution, pathway)
    existing_app = (
        db.query(Application)
        .filter(
            Application.profile_id == profile.id,
            Application.institution_id == institution.id,
            Application.applicant_type == pathway,
            Application.status != "withdrawn",
        )
        .order_by(Application.updated_at.desc(), Application.created_at.desc())
        .first()
    )
    if existing_app:
        wants_major_change = bool(
            app_in.intended_major and app_in.intended_major.strip() and existing_app.intended_major != app_in.intended_major.strip()
        )
        wants_term_change = bool(
            app_in.intended_term and app_in.intended_term.strip() and existing_app.intended_term != app_in.intended_term.strip()
        )
        if wants_major_change or wants_term_change:
            assert_application_mutable(existing_app, "modify intended major or term on a submitted application")
            if wants_major_change:
                existing_app.intended_major = app_in.intended_major.strip()
            if wants_term_change:
                existing_app.intended_term = app_in.intended_term.strip()
            db.commit()
            db.refresh(existing_app)
        return _serialize_application(db, existing_app)

    try:
        resolved = resolve_institution_routing(db, institution, applicant_type=pathway)
        chosen_route: Optional[ApplicationRoute] = None
        if app_in.route_id:
            chosen_route = (
                db.query(ApplicationRoute)
                .filter(ApplicationRoute.id == app_in.route_id, ApplicationRoute.is_active == True)
                .first()
            )
        if not chosen_route and resolved["verified_routes"]:
            chosen_route = resolved["verified_routes"][0]

        application = Application(
            profile_id=profile.id,
            institution_id=institution.id,
            applicant_type=pathway,
            status="not_started",
            intended_major=(app_in.intended_major.strip() if app_in.intended_major else None) or profile.intended_major,
            intended_term=(app_in.intended_term.strip() if app_in.intended_term else None) or profile.intended_enrollment_term or "Fall 2027",
            academic_year=app_in.academic_year or "2026-2027",
            readiness_pct=0,
            selected_route_id=chosen_route.id if chosen_route else None,
            external_portal_url=chosen_route.official_url if chosen_route else None,
            external_platform_name=chosen_route.platform_name if chosen_route else None,
        )
        db.add(application)
        db.flush()

        checklist = evaluate_dynamic_checklist(
            db=db,
            institution=institution,
            profile=profile,
            applicant_type=pathway,
            intended_major=application.intended_major,
        )

        checklist_items = []
        if checklist.has_verified_requirements:
            all_evals = (
                checklist.completed_requirements
                + checklist.missing_documents
                + checklist.outstanding_prerequisites
                + checklist.other_requirements
                + checklist.not_applicable_requirements
            )
            for ev in all_evals:
                checklist_items.append(
                    ApplicationRequirementStatus(
                        application_id=application.id,
                        institution_requirement_id=ev.requirement_id,
                        title=ev.title,
                        category=ev.category,
                        importance=ev.effective_importance,
                        status=ev.status,
                        notes=ev.explanation,
                        satisfied_by_document_id=ev.satisfied_by_document_id,
                        satisfied_by_profile_field=ev.satisfied_by_profile_field,
                        auto_matched=ev.auto_matched,
                        verification_status="verified" if ev.verification_status in ("verified", "verified_official") else ev.verification_status,
                        source_url=ev.source_url,
                    )
                )
            application.readiness_pct = checklist.readiness_pct
            if checklist.readiness_pct > 0:
                application.status = "preparing"
        elif pathway == "transfer":
            is_intl = bool(
                (profile.country_code and profile.country_code.strip().upper() != (institution.country_code or "").strip().upper())
                or (profile.country_of_residence and profile.country_of_residence.strip().upper() != (institution.country_code or "").strip().upper())
            )
            checklist_items = [
                ApplicationRequirementStatus(application_id=application.id, title="Official College Transcript(s) & Course Syllabi", category="document", importance="required", status="pending", verification_status="general_guideline"),
                ApplicationRequirementStatus(application_id=application.id, title="Transfer Personal Statement / Statement of Purpose", category="document", importance="required", status="pending", verification_status="general_guideline"),
                ApplicationRequirementStatus(
                    application_id=application.id,
                    title="Major Prerequisites & Transfer Credit Audit (60 transferable units benchmark for US upper-division)"
                    if (institution.country_code or "").strip() == "US"
                    else f"Transfer Credit & Prior University Coursework Evaluation ({(institution.country_code or '').strip()})",
                    category="academic",
                    importance="required",
                    status="pending",
                    verification_status="general_guideline",
                ),
                ApplicationRequirementStatus(application_id=application.id, title="Academic Professor Recommendation Letter", category="document", importance="recommended", status="pending", verification_status="general_guideline"),
                ApplicationRequirementStatus(application_id=application.id, title="Application Fee or Approved Fee Waiver", category="administrative", importance="required", status="pending", verification_status="general_guideline"),
            ]
            if is_intl:
                checklist_items.extend([
                    ApplicationRequirementStatus(
                        application_id=application.id,
                        title=f"Language Proficiency Proof for {(institution.country_code or '').strip()} Instruction (TOEFL/IELTS or TFI/DELF/DALF)",
                        category="exam",
                        importance="conditional",
                        status="pending",
                        verification_status="general_guideline",
                    ),
                    ApplicationRequirementStatus(
                        application_id=application.id,
                        title="Certified Transcript Translation & International Credential Evaluation (if foreign language/system)",
                        category="document",
                        importance="conditional",
                        status="pending",
                        verification_status="general_guideline",
                    ),
                    ApplicationRequirementStatus(
                        application_id=application.id,
                        title="Passport Copy & Study Permit Financial Documentation",
                        category="financial",
                        importance="required",
                        status="pending",
                        verification_status="general_guideline",
                    ),
                ])
        elif pathway == "graduate":
            checklist_items = [
                ApplicationRequirementStatus(application_id=application.id, title="Official Bachelor's / University Transcripts & Degree Diploma", category="document", importance="required", status="pending", verification_status="general_guideline"),
                ApplicationRequirementStatus(application_id=application.id, title="Graduate Statement of Purpose / Research Proposal", category="document", importance="required", status="pending", verification_status="general_guideline"),
                ApplicationRequirementStatus(application_id=application.id, title="Academic / Research Letters of Recommendation (2–3)", category="document", importance="required", status="pending", verification_status="general_guideline"),
                ApplicationRequirementStatus(application_id=application.id, title="Academic CV / Résumé", category="document", importance="required", status="pending", verification_status="general_guideline"),
                ApplicationRequirementStatus(application_id=application.id, title="Language Proficiency & Graduate Entrance Exam Verification", category="exam", importance="conditional", status="pending", verification_status="general_guideline"),
            ]
        else:
            tgt_cc = (institution.country_code or "US").strip().upper()
            is_intl = bool(
                (profile.country_code and profile.country_code.strip().upper() != tgt_cc)
                or (profile.country_of_residence and profile.country_of_residence.strip().upper() != tgt_cc)
            )
            diploma_label = (
                "Official High School Secondary Transcript & Baccalauréat / NS4 / Secondary Diploma"
                if tgt_cc in ("FR", "CA", "BE", "CH", "HT")
                else "Official High School Secondary Transcript & Graduation Diploma"
            )
            checklist_items = [
                ApplicationRequirementStatus(application_id=application.id, title=diploma_label, category="document", importance="required", status="pending", verification_status="general_guideline"),
                ApplicationRequirementStatus(application_id=application.id, title="Personal Essay / Motivation Statement", category="document", importance="required", status="pending", verification_status="general_guideline"),
                ApplicationRequirementStatus(
                    application_id=application.id,
                    title="Standardized Exam Scores (SAT/ACT, Baccalauréat, A-Levels, or IB — check institutional policy)",
                    category="academic",
                    importance="recommended",
                    status="pending",
                    verification_status="general_guideline",
                ),
                ApplicationRequirementStatus(application_id=application.id, title="High School Counselor / Teacher Recommendation", category="document", importance="required", status="pending", verification_status="general_guideline"),
                ApplicationRequirementStatus(application_id=application.id, title="Application Fee or Fee Waiver Request", category="administrative", importance="required", status="pending", verification_status="general_guideline"),
            ]
            if is_intl:
                lang_title = (
                    "French Language Proficiency (DELF B2 / DALF C1 / TCF) or French-Medium Baccalauréat Exemption"
                    if tgt_cc in ("FR", "BE")
                    else (
                        "English or French Proficiency Verification (TOEFL/IELTS or TFI/DELF depending on Canadian university track)"
                        if tgt_cc == "CA"
                        else "Language Proficiency Proof (TOEFL / IELTS / Duolingo or Host-Country Language)"
                    )
                )
                checklist_items.extend([
                    ApplicationRequirementStatus(application_id=application.id, title=lang_title, category="exam", importance="conditional", status="pending", verification_status="general_guideline"),
                    ApplicationRequirementStatus(
                        application_id=application.id,
                        title="Passport Identification & International Financial / Study Permit Proof",
                        category="financial",
                        importance="required",
                        status="pending",
                        verification_status="general_guideline",
                    ),
                ])

        db.add_all(checklist_items)
        record_status_transition(
            db=db,
            app=application,
            to_status=application.status,
            actor_user_id=current_user.id,
            actor_role="student",
            reason="Application workspace initialized.",
        )
        db.commit()
        db.refresh(application)
        return _serialize_application(db, application)
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal error while initializing application workspace.",
        )


@router.post("/applications/{application_id}/refresh-checklist", response_model=ApplicationResponse, tags=["Applications"])
def refresh_application_checklist(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile, app = _get_owned_application(db, current_user, application_id)
    assert_application_mutable(app, "refresh requirements checklist")
    institution = db.query(Institution).filter(Institution.id == app.institution_id).first()
    checklist = evaluate_dynamic_checklist(
        db=db,
        institution=institution,
        profile=profile,
        applicant_type=app.applicant_type,
        intended_major=app.intended_major,
    )
    if checklist.has_verified_requirements:
        db.query(ApplicationRequirementStatus).filter(
            ApplicationRequirementStatus.application_id == app.id
        ).delete()
        all_evals = (
            checklist.completed_requirements
            + checklist.missing_documents
            + checklist.outstanding_prerequisites
            + checklist.other_requirements
            + checklist.not_applicable_requirements
        )
        for ev in all_evals:
            db.add(
                ApplicationRequirementStatus(
                    application_id=app.id,
                    institution_requirement_id=ev.requirement_id,
                    title=ev.title,
                    category=ev.category,
                    importance=ev.effective_importance,
                    status=ev.status,
                    notes=ev.explanation,
                    satisfied_by_document_id=ev.satisfied_by_document_id,
                    satisfied_by_profile_field=ev.satisfied_by_profile_field,
                    auto_matched=ev.auto_matched,
                    verification_status="verified" if ev.verification_status in ("verified", "verified_official") else ev.verification_status,
                    source_url=ev.source_url,
                )
            )
        app.readiness_pct = checklist.readiness_pct
        if normalize_legacy_status(app.status) == "not_started" and checklist.readiness_pct > 0:
            record_status_transition(db, app, "preparing", current_user.id, "student", "Checklist refreshed with completed items.")
        db.commit()
        db.refresh(app)
    return _serialize_application(db, app)


@router.post("/applications/{application_id}/requirements/{requirement_status_id}", response_model=ApplicationResponse, tags=["Applications"])
def update_requirement_item_status(
    application_id: UUID,
    requirement_status_id: UUID,
    item_status: str = Query(..., description="pending | in_progress | completed"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if item_status not in ("pending", "in_progress", "completed"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid requirement status.")
    _, app = _get_owned_application(db, current_user, application_id)
    assert_application_mutable(app, "update requirement checklist items")
    req_row = (
        db.query(ApplicationRequirementStatus)
        .filter(
            ApplicationRequirementStatus.id == requirement_status_id,
            ApplicationRequirementStatus.application_id == app.id,
        )
        .first()
    )
    if not req_row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Checklist item not found.")

    req_row.status = item_status
    req_row.updated_at = datetime.now(timezone.utc)
    db.flush()

    all_items = db.query(ApplicationRequirementStatus).filter(ApplicationRequirementStatus.application_id == app.id).all()
    if all_items:
        done = sum(1 for r in all_items if r.status == "completed")
        app.readiness_pct = round((done / len(all_items)) * 100)
    if normalize_legacy_status(app.status) == "not_started" and item_status in ("in_progress", "completed"):
        record_status_transition(db, app, "preparing", current_user.id, "student", f"Updated checklist item '{req_row.title}' to {item_status}.")
    db.commit()
    db.refresh(app)
    return _serialize_application(db, app)


@router.post("/applications/{application_id}/status", response_model=ApplicationResponse, tags=["Applications"])
def update_application_preparation_status(
    application_id: UUID,
    payload: ApplicationStatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, app = _get_owned_application(db, current_user, application_id)
    target = (payload.status or "").strip().lower()

    if target == "submission_confirmed":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Submission confirmation cannot be self-certified; upload evidence for verifier approval.",
        )
    if target not in STUDENT_PREP_STATES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Direct status endpoint supports preparation states {STUDENT_PREP_STATES}. Use /redirect or /report-submission for external steps.",
        )
    pre_submit_prep_states = {
        "not_started",
        "draft",
        "interested",
        "researching",
        "preparing",
        "in_progress",
        "ready_to_apply",
        "ready_to_submit",
    }
    if is_application_snapshot_locked(app) and target in pre_submit_prep_states:
        assert_application_mutable(app, f"move a submitted application backward to '{target}'")
    if is_application_snapshot_locked(app):
        # Preserve snapshot lock permanently even when recording post-submission decision status (accepted/rejected/withdrawn)
        app.profile_snapshot_locked = True
    record_status_transition(
        db=db,
        app=app,
        to_status=target,
        actor_user_id=current_user.id,
        actor_role="student",
        reason=payload.reason or f"Student moved workspace status to {target}.",
    )
    db.commit()
    db.refresh(app)
    return _serialize_application(db, app)


@router.post("/applications/{application_id}/redirect", tags=["Applications"])
def record_external_portal_redirect(
    application_id: UUID,
    payload: ApplicationRedirectRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Records an external portal redirect honestly.
    IMPORTANT: Clicking an external link ONLY transitions to `redirected_to_external_portal`
    and NEVER marks an application as submitted.
    """
    _, app = _get_owned_application(db, current_user, application_id)
    inst = app.institution
    resolved = resolve_institution_routing(db, inst, applicant_type=app.applicant_type)
    dest_action = resolve_student_destination_action(db, inst, applicant_type=app.applicant_type) if inst else None

    chosen_url: Optional[str] = None
    chosen_platform: Optional[str] = None
    chosen_route_id: Optional[UUID] = None
    is_verified = False

    if payload.route_id:
        r = db.query(ApplicationRoute).filter(ApplicationRoute.id == payload.route_id, ApplicationRoute.is_active == True).first()
        if not r:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Selected application route not found.")
        chosen_url = r.official_url
        chosen_platform = r.platform_name
        chosen_route_id = r.id
        is_verified = r.verification_status == "verified"
    elif payload.target_url:
        chk = validate_routing_url(payload.target_url)
        if not chk["valid"]:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Invalid destination URL: {chk['reason']}")
        match_v = next((r for r in resolved["verified_routes"] if r.official_url == chk["normalized_url"]), None)
        if match_v:
            chosen_url, chosen_platform, chosen_route_id, is_verified = match_v.official_url, match_v.platform_name, match_v.id, True
        elif (
            dest_action
            and dest_action.action_kind == "verified_external_portal"
            and dest_action.target_url == chk["normalized_url"]
        ):
            chosen_url, chosen_platform, is_verified = dest_action.target_url, f"{inst.official_name} Application Portal", True
        else:
            if not payload.acknowledge_unverified:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Target URL is not a verified destination route; pass acknowledge_unverified=true only after manual verification.",
                )
            chosen_url, chosen_platform = chk["normalized_url"], "External Unverified Link"
    elif dest_action and dest_action.action_kind == "verified_external_portal" and dest_action.target_url:
        chosen_url = dest_action.target_url
        chosen_route_id = dest_action.route_id
        chosen_platform = (
            resolved["verified_routes"][0].platform_name
            if resolved["verified_routes"]
            else f"{inst.official_name} Application Portal"
        )
        is_verified = True
    elif resolved["verified_routes"]:
        r0 = resolved["verified_routes"][0]
        chosen_url, chosen_platform, chosen_route_id, is_verified = r0.official_url, r0.platform_name, r0.id, True
    elif resolved["needs_verification_routes"] and payload.acknowledge_unverified:
        r0 = resolved["needs_verification_routes"][0]
        chosen_url, chosen_platform = r0.official_url, r0.platform_name
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No verified application portal URL exists for this institution; acknowledge unverified registry link or check university admissions.",
        )

    url_chk = validate_routing_url(chosen_url)
    if not url_chk["valid"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=url_chk["reason"])

    app.selected_route_id = chosen_route_id
    app.external_portal_url = url_chk["normalized_url"]
    app.external_platform_name = chosen_platform
    app.redirected_at = datetime.now(timezone.utc)

    if app.status not in (
        "submitted_through_uniglobe",
        "submission_confirmed",
        "student_reported_submitted",
        "submitted_externally_self_reported",
    ):
        record_status_transition(
            db=db,
            app=app,
            to_status="redirected_to_external_portal",
            actor_user_id=current_user.id,
            actor_role="student",
            reason=f"Redirected to external portal ({chosen_platform}); submission not confirmed.",
            metadata={"redirect_url": app.external_portal_url, "verified_route": is_verified},
        )
    db.commit()
    db.refresh(app)
    return {
        "application": _serialize_application(db, app),
        "redirect_url": app.external_portal_url,
        "verified_route": is_verified,
        "notice": "External redirect recorded. UniGlobe never submits on external portals and has NOT marked your application submitted.",
    }


@router.post("/applications/{application_id}/report-submission", response_model=ApplicationResponse, tags=["Applications"])
def student_report_external_submission(
    application_id: UUID,
    payload: ApplicationReportSubmissionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Allows the student to record self-reported external submission + optional confirmation reference.
    Moves strictly to `student_reported_submitted` (unverified) — NOT `submission_confirmed`.
    Freezes the application's profile snapshot so subsequent master-profile edits never rewrite it.
    """
    profile, app = _get_owned_application(db, current_user, application_id)
    cur_status = (app.status or "").strip().lower()

    if cur_status in PERMANENT_INSTITUTIONAL_LOCK_STATUSES or cur_status == "withdrawn":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot record external self-report because this application is already in status '{app.status}'."
            ),
        )

    if payload.confirm_snapshot_lock is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit confirmation (`confirm_snapshot_lock=true`) is required before locking your application snapshot as externally submitted.",
        )

    has_any_detail = bool(
        (payload.external_confirmation_number or "").strip()
        or (payload.submitted_via or "").strip()
        or (payload.note or "").strip()
    )
    if payload.confirm_snapshot_lock is not True and not has_any_detail:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Reporting an external submission freezes your application snapshot. "
                "Confirm snapshot locking (`confirm_snapshot_lock=true`) or provide your external portal name, confirmation reference, or submission note."
            ),
        )

    # Idempotent handling if already self-reported: preserve existing locked snapshot & timestamp
    if cur_status in UNVERIFIED_SELF_REPORTED_STATUSES and is_application_snapshot_locked(app):
        return _serialize_application(db, app)

    now = datetime.now(timezone.utc)
    app.student_reported_submitted_at = now
    if payload.external_confirmation_number:
        app.external_confirmation_number = payload.external_confirmation_number.strip()[:120]
    if payload.submitted_via:
        app.submitted_via = payload.submitted_via.strip()[:100]

    freeze_application_snapshot_on_submit(db, app, profile, user=current_user)

    record_status_transition(
        db=db,
        app=app,
        to_status="student_reported_submitted",
        actor_user_id=current_user.id,
        actor_role="student",
        reason=payload.note or "Student reported external submission (awaiting confirmation evidence review).",
        metadata={
            "external_confirmation_number": app.external_confirmation_number,
            "confirm_snapshot_lock": bool(payload.confirm_snapshot_lock),
            "verified_by_institution": False,
        },
    )
    db.commit()
    db.refresh(app)
    return _serialize_application(db, app)


@router.post("/applications/{application_id}/evidence", response_model=SubmissionEvidenceSchema, status_code=status.HTTP_201_CREATED, tags=["Applications"])
async def upload_or_attach_submission_evidence(
    application_id: UUID,
    evidence_type: str = Form("portal_screenshot"),
    external_confirmation_number: Optional[str] = Form(None),
    submitted_note: Optional[str] = Form(None),
    document_id: Optional[UUID] = Form(None),
    file: Optional[UploadFile] = File(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Uploads confirmation screenshots/emails to the private Document Vault (or attaches an existing
    owned document) and creates a `pending` `ApplicationSubmissionEvidence` record for verification.
    """
    profile, app = _get_owned_application(db, current_user, application_id)
    attached_doc: Optional[Document] = None

    if file is not None:
        from app.services.document_vault import is_production_document_vault_ready

        vault_ready, vault_reason = is_production_document_vault_ready()
        if not vault_ready:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=vault_reason,
            )
        ingested = await DocumentVaultService.validate_and_ingest_file(str(profile.id), file)
        if ingested["scan_status"] != "scan_clean":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Submission evidence rejected/quarantined (scan_status='{ingested['scan_status']}').",
            )
        extraction_data = DocumentVaultService.extract_document_intelligence(
            ingested["safe_filename"],
            ingested["content_bytes"],
            ingested["file_ext"],
        )
        attached_doc = Document(
            profile_id=profile.id,
            owner_user_id=current_user.id,
            original_filename=ingested["safe_filename"],
            display_name=ingested["safe_filename"],
            file_type=ingested["file_ext"],
            mime_type=ingested["mime_type"],
            file_size_bytes=ingested["file_size_bytes"],
            file_sha256=ingested["file_sha256"],
            storage_path=ingested["storage_path"],
            storage_backend=ingested["storage_backend"],
            storage_key=ingested["storage_key"],
            is_encrypted=ingested["is_encrypted"],
            scan_status=ingested["scan_status"],
            scan_engine=ingested["scan_engine"],
            scan_details=ingested["scan_details"],
            scanned_at=ingested["scanned_at"],
            quarantined_at=ingested["quarantined_at"],
            detected_language=extraction_data["detected_language"],
            document_category="submission_confirmation",
            verification_status="self_uploaded",
            current_version_number=1,
        )
        db.add(attached_doc)
        db.flush()
        db.add(
            DocumentVersion(
                document_id=attached_doc.id,
                uploaded_by_user_id=current_user.id,
                version_number=1,
                original_filename=ingested["safe_filename"],
                file_type=ingested["file_ext"],
                mime_type=ingested["mime_type"],
                file_size_bytes=ingested["file_size_bytes"],
                file_sha256=ingested["file_sha256"],
                storage_path=ingested["storage_path"],
                storage_backend=ingested["storage_backend"],
                storage_key=ingested["storage_key"],
                is_encrypted=ingested["is_encrypted"],
                scan_status=ingested["scan_status"],
                scan_engine=ingested["scan_engine"],
                scan_details=ingested["scan_details"],
                scanned_at=ingested["scanned_at"],
            )
        )
        db.add(
            DocumentExtraction(
                document_id=attached_doc.id,
                extracted_text=extraction_data["extracted_text"],
                detected_institution=extraction_data.get("detected_institution") or (app.institution.official_name if app.institution else None),
                detected_qualification="Submission Confirmation Evidence",
                detected_grading_scale=None,
                extracted_data_json=extraction_data.get("extracted_data") or {},
                extraction_confidence=extraction_data["extraction_confidence"],
                extraction_warnings=extraction_data["extraction_warnings"],
            )
        )
    elif document_id is not None:
        attached_doc = (
            db.query(Document)
            .filter(Document.id == document_id, Document.profile_id == profile.id)
            .first()
        )
        if not attached_doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referenced Document Vault file not found.")
        DocumentVaultService.assert_document_accessible(attached_doc)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Must provide either an uploaded confirmation file or an owned document_id.",
        )

    ev = ApplicationSubmissionEvidence(
        application_id=app.id,
        profile_id=profile.id,
        document_id=attached_doc.id,
        evidence_type=evidence_type,
        external_confirmation_number=external_confirmation_number.strip()[:120] if external_confirmation_number else app.external_confirmation_number,
        submitted_note=submitted_note,
        review_status="pending",
    )
    db.add(ev)
    db.flush()
    record_evidence_audit(
        db=db,
        ev=ev,
        action="uploaded",
        from_review_status=None,
        to_review_status="pending",
        actor_user_id=current_user.id,
        actor_role="student",
        actor_email=current_user.email,
        notes=submitted_note or "Uploaded submission confirmation proof to Document Vault.",
    )

    if external_confirmation_number and not is_application_snapshot_locked(app):
        app.external_confirmation_number = external_confirmation_number.strip()[:120]
    if normalize_legacy_status(app.status) in ("not_started", "preparing", "ready_to_apply", "redirected_to_external_portal"):
        app.student_reported_submitted_at = datetime.now(timezone.utc)
        freeze_application_snapshot_on_submit(db, app, profile, user=current_user)
        record_status_transition(
            db=db,
            app=app,
            to_status="student_reported_submitted",
            actor_user_id=current_user.id,
            actor_role="student",
            reason="Uploaded submission confirmation evidence for verification review.",
            metadata={"evidence_type": evidence_type, "document_id": str(attached_doc.id)},
        )

    db.commit()
    db.refresh(ev)
    return serialize_evidence(ev, include_actor_email=False)


@router.get("/applications/evidence/rejection-reasons", response_model=List[RejectionReasonOptionSchema], tags=["Applications"])
def list_evidence_rejection_reasons():
    return [RejectionReasonOptionSchema(**r) for r in EVIDENCE_REJECTION_REASONS]


@router.get("/applications/{application_id}/evidence", response_model=List[SubmissionEvidenceSchema], tags=["Applications"])
def list_application_evidence(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, app = _get_owned_application(db, current_user, application_id)
    return [serialize_evidence(ev, include_actor_email=False) for ev in (app.submission_evidence or [])]


@router.post("/applications/evidence/{evidence_id}/review", response_model=SubmissionEvidenceSchema, tags=["Applications"])
def review_submission_evidence(
    evidence_id: UUID,
    payload: EvidenceReviewRequest,
    claims: UserClaims = Depends(require_admin_claims),
    db: Session = Depends(get_db),
):
    """
    RBAC-restricted verifier/admin decision on student confirmation evidence.
    Only `accepted` review with linked supporting evidence promotes the application
    to `submission_confirmed`. Rejections require a valid taxonomy code + notes.
    """
    ev = db.query(ApplicationSubmissionEvidence).filter(ApplicationSubmissionEvidence.id == evidence_id).first()
    if not ev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission evidence not found.")

    updated = execute_evidence_review(
        db=db,
        ev=ev,
        decision=payload.decision,
        claims=claims,
        rejection_reason_code=payload.rejection_reason_code,
        reviewer_notes=payload.reviewer_notes,
    )
    return serialize_evidence(updated, include_actor_email=True)


@router.get("/applications/{application_id}", response_model=ApplicationResponse, tags=["Applications"])
def get_application(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, app = _get_owned_application(db, current_user, application_id)
    return _serialize_application(db, app)


@router.get(
    "/applications/{application_id}/profile-snapshot",
    response_model=ApplicationProfileSnapshotResponse,
    tags=["Applications"],
)
def get_application_profile_snapshot(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile, app = _get_owned_application(db, current_user, application_id)
    master_preview = build_master_profile_snapshot(db, profile, user=current_user)
    locked = is_application_snapshot_locked(app)
    approved = app.profile_snapshot if isinstance(app.profile_snapshot, dict) else None
    hist = list(app.profile_snapshot_history or [])
    master_ver = int(profile.profile_version or 1)
    snap_ver = app.profile_snapshot_version
    return ApplicationProfileSnapshotResponse(
        application_id=app.id,
        applicant_type=app.applicant_type,
        has_approved_snapshot=approved is not None,
        is_locked=locked,
        profile_snapshot_version=snap_ver,
        profile_snapshot_approved_at=app.profile_snapshot_approved_at,
        current_master_profile_version=master_ver,
        has_unapproved_master_changes=(not locked) and (approved is None or int(snap_ver or 0) < master_ver),
        approved_snapshot=approved,
        snapshot_history_count=len(hist),
        snapshot_history=hist,
        master_preview=master_preview,
    )


@router.post(
    "/applications/{application_id}/approve-profile-snapshot",
    response_model=ApplicationProfileSnapshotResponse,
    tags=["Applications"],
)
def approve_application_profile_snapshot(
    application_id: UUID,
    payload: ApproveApplicationProfileSnapshotRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Copies student-reviewed and approved master profile sections into this application's
    controlled `profile_snapshot` with deep-copied JSON and auditable draft snapshot history.
    Submitted applications are immutable and reject snapshot overwrites with HTTP 409 Conflict.
    """
    if not payload.confirm_approval:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit confirmation (`confirm_approval=true`) is required to apply profile data to this application.",
        )

    profile, app = _get_owned_application(db, current_user, application_id)
    allowed_keys = {
        "personal_info",
        "first_year_education",
        "transfer_education",
        "academic_interests",
        "testing",
        "activities",
        "awards",
        "additional_information",
    }
    filtered_sections = (
        [s for s in payload.sections if s in allowed_keys]
        if payload.sections
        else None
    )
    master_preview = apply_approved_draft_profile_snapshot(
        db=db,
        application=app,
        profile=profile,
        user=current_user,
        sections=filtered_sections,
    )
    new_snapshot = app.profile_snapshot or {}
    if not app.intended_major and new_snapshot.get("academic_interests", {}).get("intended_major"):
        app.intended_major = new_snapshot["academic_interests"]["intended_major"]
    if not app.intended_term and new_snapshot.get("academic_interests", {}).get("intended_enrollment_term"):
        app.intended_term = new_snapshot["academic_interests"]["intended_enrollment_term"]

    db.commit()
    db.refresh(app)
    hist = list(app.profile_snapshot_history or [])
    return ApplicationProfileSnapshotResponse(
        application_id=app.id,
        applicant_type=app.applicant_type,
        has_approved_snapshot=True,
        is_locked=False,
        profile_snapshot_version=app.profile_snapshot_version,
        profile_snapshot_approved_at=app.profile_snapshot_approved_at,
        current_master_profile_version=int(profile.profile_version or 1),
        has_unapproved_master_changes=False,
        approved_snapshot=app.profile_snapshot,
        snapshot_history_count=len(hist),
        snapshot_history=hist,
        master_preview=master_preview,
    )


@router.post(
    "/admin/applications/{application_id}/reopen-erroneous-self-report",
    response_model=ApplicationResponse,
    tags=["Admin Verification"],
)
def admin_reopen_erroneous_self_reported_submission(
    application_id: UUID,
    payload: AdminReopenErroneousSelfReportRequest,
    claims: UserClaims = Depends(require_admin_claims),
    db: Session = Depends(get_db),
):
    """
    Audited, RBAC-restricted correction mechanism for erroneous student-reported external
    submissions ONLY. Strictly prohibited (`HTTP 409 Conflict`) from unlocking natively
    transmitted (`submitted_through_uniglobe`) or institution-confirmed (`submission_confirmed`)
    applications.
    """
    clean_reason = (payload.reason or "").strip()
    if len(clean_reason) < 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A detailed administrative audit reason (at least 10 characters) is required.",
        )

    app = db.query(Application).filter(Application.id == application_id).first()
    if not app:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")

    cur_status = (app.status or "").strip().lower()
    if cur_status in PERMANENT_INSTITUTIONAL_LOCK_STATUSES:
        log_security_event(
            "admin_reopen_confirmed_submission_blocked",
            "blocked",
            actor_user_id=str(claims.user_id),
            resource_type="application",
            resource_id=str(app.id),
            details={"status": app.status},
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot unlock application in status '{app.status}'. Verified institutional confirmations "
                "and authorized native UniGlobe transmissions are permanently immutable."
            ),
        )
    if cur_status not in UNVERIFIED_SELF_REPORTED_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Only unverified student-reported external submissions can be reopened via this correction workflow "
                f"(current status: '{app.status}')."
            ),
        )

    allowed_targets = {"redirected_to_external_portal", "ready_to_apply", "ready_to_submit", "preparing"}
    if payload.target_status:
        target_st = payload.target_status.strip().lower()
        if target_st not in allowed_targets:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"target_status must be one of {sorted(allowed_targets)}.",
            )
    else:
        target_st = "redirected_to_external_portal" if app.redirected_at else "ready_to_apply"

    now = datetime.now(timezone.utc)
    history = list(app.profile_snapshot_history or [])
    history.append(
        {
            "event": "admin_reopened_erroneous_self_report",
            "reopened_at": now.isoformat(),
            "from_status": app.status,
            "to_status": target_st,
            "admin_actor": claims.email or claims.user_id,
            "reason": clean_reason,
            "previous_snapshot_version": app.profile_snapshot_version,
        }
    )
    app.profile_snapshot_history = history[-25:]
    app.profile_snapshot_locked = False
    app.student_reported_submitted_at = None

    for att in (
        db.query(ApplicationVaultDocument)
        .filter(ApplicationVaultDocument.application_id == app.id)
        .all()
    ):
        att.is_locked_on_submit = False

    admin_user = db.query(User).filter(User.external_auth_id == claims.user_id).first()
    actor_uuid = admin_user.id if admin_user else None

    record_status_transition(
        db=db,
        app=app,
        to_status=target_st,
        actor_user_id=actor_uuid,
        actor_role="admin",
        reason=f"Admin reopened erroneous unverified self-report: {clean_reason}",
        metadata={"admin_email": claims.email, "previous_status": cur_status},
    )
    db.commit()
    db.refresh(app)
    log_security_event(
        "admin_reopened_erroneous_self_report",
        "reopened",
        actor_user_id=str(actor_uuid or claims.user_id),
        resource_type="application",
        resource_id=str(app.id),
        details={"from_status": cur_status, "to_status": target_st, "reason": clean_reason},
    )
    return _serialize_application(db, app)


@router.delete("/applications/{application_id}", tags=["Applications"])
def delete_application(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, app = _get_owned_application(db, current_user, application_id)
    # Note: PostgreSQL append-only triggers on application_status_history and evidence_review_audits
    # automatically retain immutable audit logs with retained_application_id + parent_deleted_at on delete.
    db.delete(app)
    db.commit()
    return {"deleted": True, "application_id": str(application_id)}
