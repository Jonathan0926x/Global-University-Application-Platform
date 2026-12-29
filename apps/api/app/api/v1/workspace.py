"""
Common App-Inspired Unified International Application Workspace API (Stages 3, 6, 7, 8, 9, 10, 11 & Section 7).

Security & Honesty Guarantees:
1. Strict student data isolation: every query and mutation derives `profile_id` from `current_user.id`
   and rejects cross-student IDs with HTTP 404.
2. Never auto-submits applications or AI text; students retain full authoring control.
3. Never pretends to dispatch recommendation emails when `EMAIL_PROVIDER == 'none'`.
4. Never fabricates deadlines; unverified deadlines are explicitly surfaced as `Not verified`.
5. Preserves fail-closed binary upload guard (`ENABLE_DOCUMENT_UPLOADS=false` -> HTTP 503).
"""

from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.config import settings
from app.database import get_db
from app.ingestion.question_prompts_seed import seed_application_question_prompts
from app.models.application import Application, ApplicationRequirementStatus
from app.models.institution import Institution
from app.models.profile import StudentProfile
from app.models.rag import ScholarshipProgram
from app.models.requirements import Deadline
from app.models.user import User
from app.models.workspace import (
    ApplicationDocumentLink,
    ApplicationQuestionPrompt,
    ApplicationRecommendation,
    SavedInstitution,
    StudentDocumentRecord,
    StudentEssay,
    StudentQuestionResponse,
    StudentRecommender,
)
from app.schemas.workspace import (
    ApplicationReadinessReviewSchema,
    ApplicationRecommendationCreateRequest,
    ApplicationRecommendationResponseSchema,
    ApplicationRecommendationUpdateRequest,
    DocumentLinkCreateRequest,
    DocumentRecordCreateRequest,
    DocumentRecordResponseSchema,
    DocumentRecordUpdateRequest,
    EssayCreateRequest,
    EssayDuplicateRequest,
    EssayResponseSchema,
    EssayUpdateRequest,
    QuestionPromptWithResponseSchema,
    RecommenderCreateRequest,
    RecommenderResponseSchema,
    RecommenderUpdateRequest,
    SavedInstitutionCreate,
    SavedInstitutionResponse,
    SaveQuestionResponseRequest,
    UnifiedDeadlineEventSchema,
)
from app.services.document_vault import is_production_document_vault_ready
from app.services.routing_engine import (
    compute_deadline_countdowns,
    normalize_legacy_status,
    resolve_institution_routing,
)

router = APIRouter()


def _count_words(text_body: str) -> int:
    cleaned = (text_body or "").strip()
    if not cleaned:
        return 0
    return len(re.findall(r"\S+", cleaned))


def _get_or_init_profile(db: Session, current_user: User) -> StudentProfile:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        profile = StudentProfile(
            user_id=current_user.id,
            applicant_type="undecided",
            profile_completion_pct=0,
        )
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def _get_owned_app(db: Session, profile: StudentProfile, application_id: UUID) -> Application:
    app = (
        db.query(Application)
        .filter(Application.id == application_id, Application.profile_id == profile.id)
        .first()
    )
    if not app:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application workspace not found.")
    return app


def _ensure_prompts_seeded(db: Session) -> None:
    if db.query(ApplicationQuestionPrompt.id).limit(1).first() is None:
        seed_application_question_prompts(db)


# ============================================================================
# STAGE 3 — SAVED UNIVERSITIES SHORTLIST
# ============================================================================

@router.get("/workspace/saved-institutions", response_model=List[SavedInstitutionResponse], tags=["Unified Workspace"])
def list_saved_institutions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    rows = (
        db.query(SavedInstitution)
        .filter(SavedInstitution.profile_id == profile.id)
        .order_by(SavedInstitution.created_at.desc())
        .all()
    )
    out: List[SavedInstitutionResponse] = []
    for row in rows:
        inst = row.institution
        if not inst:
            continue
        out.append(
            SavedInstitutionResponse(
                id=row.id,
                institution_id=inst.id,
                official_name=inst.official_name,
                country_code=(inst.country_code or "").strip(),
                city=inst.city,
                state_province=inst.state_province,
                institution_type=inst.institution_type,
                is_verified=bool(inst.is_verified),
                priority_tier=row.priority_tier,
                notes=row.notes,
                created_at=row.created_at,
            )
        )
    return out


@router.post("/workspace/saved-institutions", response_model=SavedInstitutionResponse, status_code=status.HTTP_201_CREATED, tags=["Unified Workspace"])
def save_institution_to_shortlist(
    payload: SavedInstitutionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    inst = db.query(Institution).filter(Institution.id == payload.institution_id, Institution.is_published == True).first()
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found.")

    row = (
        db.query(SavedInstitution)
        .filter(
            SavedInstitution.profile_id == profile.id,
            SavedInstitution.institution_id == inst.id,
        )
        .first()
    )
    if row:
        row.priority_tier = payload.priority_tier
        if payload.notes is not None:
            row.notes = payload.notes
    else:
        row = SavedInstitution(
            profile_id=profile.id,
            institution_id=inst.id,
            priority_tier=payload.priority_tier,
            notes=payload.notes,
        )
        db.add(row)
    db.commit()
    db.refresh(row)

    return SavedInstitutionResponse(
        id=row.id,
        institution_id=inst.id,
        official_name=inst.official_name,
        country_code=(inst.country_code or "").strip(),
        city=inst.city,
        state_province=inst.state_province,
        institution_type=inst.institution_type,
        is_verified=bool(inst.is_verified),
        priority_tier=row.priority_tier,
        notes=row.notes,
        created_at=row.created_at,
    )


@router.delete("/workspace/saved-institutions/{institution_id}", tags=["Unified Workspace"])
def remove_saved_institution(
    institution_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    row = (
        db.query(SavedInstitution)
        .filter(
            SavedInstitution.profile_id == profile.id,
            SavedInstitution.institution_id == institution_id,
        )
        .first()
    )
    if row:
        db.delete(row)
        db.commit()
    return {"deleted": True, "institution_id": str(institution_id)}


# ============================================================================
# STAGE 6 — REUSABLE & UNIVERSITY-SPECIFIC APPLICATION QUESTIONS
# ============================================================================

@router.get("/workspace/questions", response_model=List[QuestionPromptWithResponseSchema], tags=["Unified Workspace"])
def list_application_questions(
    application_id: Optional[UUID] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _ensure_prompts_seeded(db)
    profile = _get_or_init_profile(db, current_user)

    target_app: Optional[Application] = None
    if application_id:
        target_app = _get_owned_app(db, profile, application_id)

    qry = db.query(ApplicationQuestionPrompt)
    if target_app:
        qry = qry.filter(
            or_(
                ApplicationQuestionPrompt.institution_id.is_(None),
                ApplicationQuestionPrompt.institution_id == target_app.institution_id,
            ),
            ApplicationQuestionPrompt.applicant_type.in_(["all", target_app.applicant_type]),
        )
    else:
        qry = qry.filter(ApplicationQuestionPrompt.institution_id.is_(None))

    prompts = qry.order_by(
        ApplicationQuestionPrompt.scope.desc(),  # shared first, then institution_specific
        ApplicationQuestionPrompt.created_at.asc(),
    ).all()

    shared_resps = {
        r.question_key: r
        for r in db.query(StudentQuestionResponse)
        .filter(
            StudentQuestionResponse.profile_id == profile.id,
            StudentQuestionResponse.application_id.is_(None),
        )
        .all()
    }
    app_resps: Dict[str, StudentQuestionResponse] = {}
    if target_app:
        app_resps = {
            r.question_key: r
            for r in db.query(StudentQuestionResponse)
            .filter(
                StudentQuestionResponse.profile_id == profile.id,
                StudentQuestionResponse.application_id == target_app.id,
            )
            .all()
        }

    out: List[QuestionPromptWithResponseSchema] = []
    for p in prompts:
        sh = shared_resps.get(p.question_key) if p.scope == "shared" else None
        ap = app_resps.get(p.question_key)

        if ap is not None:
            eff_text = ap.response_text
            eff_json = ap.response_json
            reused = False
            has_override = True
            st = ap.status
        elif sh is not None:
            eff_text = sh.response_text
            eff_json = sh.response_json
            reused = True
            has_override = False
            st = sh.status
        else:
            eff_text = None
            eff_json = None
            reused = False
            has_override = False
            st = "pending"

        out.append(
            QuestionPromptWithResponseSchema(
                prompt_id=p.id,
                institution_id=p.institution_id,
                institution_name=p.institution.official_name if p.institution else None,
                question_key=p.question_key,
                scope=p.scope,
                applicant_type=p.applicant_type,
                category=p.category,
                input_type=p.input_type,
                prompt_text=p.prompt_text,
                prompt_translations=p.prompt_translations or {},
                options_json=p.options_json or [],
                word_limit=p.word_limit,
                char_limit=p.char_limit,
                is_required=bool(p.is_required),
                verification_status=p.verification_status,
                shared_response_text=sh.response_text if sh else None,
                shared_response_json=sh.response_json if sh else None,
                application_response_text=ap.response_text if ap else None,
                application_response_json=ap.response_json if ap else None,
                effective_response_text=eff_text,
                effective_response_json=eff_json,
                is_reused_from_shared=reused,
                has_application_override=has_override,
                status=st,
            )
        )
    return out


@router.put("/workspace/questions/respond", tags=["Unified Workspace"])
def save_question_response(
    payload: SaveQuestionResponseRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _ensure_prompts_seeded(db)
    profile = _get_or_init_profile(db, current_user)

    prompt: Optional[ApplicationQuestionPrompt] = None
    if payload.prompt_id:
        prompt = db.query(ApplicationQuestionPrompt).filter(ApplicationQuestionPrompt.id == payload.prompt_id).first()

    # University-specific prompts can NEVER overwrite shared answers across schools
    force_app_only = bool(prompt and prompt.scope == "institution_specific")
    target_app_id: Optional[UUID] = None

    if not payload.save_as_shared or force_app_only:
        if not payload.application_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="application_id is required when saving a university-specific response.",
            )
        owned_app = _get_owned_app(db, profile, payload.application_id)
        from app.services.profile_completion_engine import assert_application_mutable

        assert_application_mutable(owned_app, "modify question responses on a submitted application")
        target_app_id = owned_app.id

    existing = (
        db.query(StudentQuestionResponse)
        .filter(
            StudentQuestionResponse.profile_id == profile.id,
            StudentQuestionResponse.application_id == target_app_id
            if target_app_id
            else StudentQuestionResponse.application_id.is_(None),
            StudentQuestionResponse.question_key == payload.question_key,
        )
        .first()
    )
    has_content = bool((payload.response_text and payload.response_text.strip()) or payload.response_json is not None)
    eff_status = payload.status if has_content else "draft"

    if existing:
        existing.response_text = payload.response_text
        existing.response_json = payload.response_json
        existing.prompt_id = payload.prompt_id or existing.prompt_id
        existing.status = eff_status
        existing.updated_at = datetime.now(timezone.utc)
        row = existing
    else:
        row = StudentQuestionResponse(
            profile_id=profile.id,
            application_id=target_app_id,
            prompt_id=payload.prompt_id,
            question_key=payload.question_key,
            response_text=payload.response_text,
            response_json=payload.response_json,
            is_reused_from_shared=False,
            status=eff_status,
        )
        db.add(row)

    db.commit()
    db.refresh(row)
    return {
        "id": str(row.id),
        "question_key": row.question_key,
        "application_id": str(row.application_id) if row.application_id else None,
        "saved_scope": "shared" if row.application_id is None else "application_specific",
        "status": row.status,
    }


# ============================================================================
# STAGE 7 — DEDICATED ESSAY MANAGEMENT WORKSPACE
# ============================================================================

def _serialize_essay(essay: StudentEssay, all_apps: List[Application]) -> EssayResponseSchema:
    req_apps = []
    for a in all_apps:
        has_essay_req = any(
            "essay" in (r.title or "").lower() or "statement" in (r.title or "").lower()
            for r in (a.requirements_status or [])
        )
        if essay.application_id == a.id or (essay.application_id is None and has_essay_req):
            req_apps.append(
                {
                    "application_id": str(a.id),
                    "institution_name": a.institution.official_name if a.institution else "Institution",
                    "applicant_type": a.applicant_type,
                }
            )
    return EssayResponseSchema(
        id=essay.id,
        profile_id=essay.profile_id,
        application_id=essay.application_id,
        institution_name=essay.application.institution.official_name if (essay.application and essay.application.institution) else None,
        parent_essay_id=essay.parent_essay_id,
        essay_type=essay.essay_type,
        title=essay.title,
        prompt_text=essay.prompt_text,
        body_text=essay.body_text,
        word_count=essay.word_count,
        char_count=essay.char_count,
        word_limit=essay.word_limit,
        char_limit=essay.char_limit,
        over_word_limit=bool(essay.word_limit and essay.word_count > essay.word_limit),
        over_char_limit=bool(essay.char_limit and essay.char_count > essay.char_limit),
        status=essay.status,
        required_by_applications=req_apps,
        created_at=essay.created_at,
        updated_at=essay.updated_at,
    )


@router.get("/workspace/essays", response_model=List[EssayResponseSchema], tags=["Unified Workspace"])
def list_student_essays(
    application_id: Optional[UUID] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    qry = db.query(StudentEssay).filter(StudentEssay.profile_id == profile.id)
    if application_id:
        _get_owned_app(db, profile, application_id)
        qry = qry.filter(or_(StudentEssay.application_id == application_id, StudentEssay.application_id.is_(None)))
    essays = qry.order_by(StudentEssay.updated_at.desc()).all()
    all_apps = db.query(Application).filter(Application.profile_id == profile.id).all()
    return [_serialize_essay(e, all_apps) for e in essays]


@router.post("/workspace/essays", response_model=EssayResponseSchema, status_code=status.HTTP_201_CREATED, tags=["Unified Workspace"])
def create_student_essay(
    payload: EssayCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    if payload.application_id:
        owned_app = _get_owned_app(db, profile, payload.application_id)
        from app.services.profile_completion_engine import assert_application_mutable

        assert_application_mutable(owned_app, "add an essay to a submitted application")

    body = payload.body_text or ""
    essay = StudentEssay(
        profile_id=profile.id,
        application_id=payload.application_id,
        essay_type=payload.essay_type,
        title=payload.title.strip(),
        prompt_text=payload.prompt_text,
        body_text=body,
        word_count=_count_words(body),
        char_count=len(body),
        word_limit=payload.word_limit,
        char_limit=payload.char_limit,
        status=payload.status,
    )
    db.add(essay)
    db.commit()
    db.refresh(essay)
    all_apps = db.query(Application).filter(Application.profile_id == profile.id).all()
    return _serialize_essay(essay, all_apps)


@router.patch("/workspace/essays/{essay_id}", response_model=EssayResponseSchema, tags=["Unified Workspace"])
def update_student_essay(
    essay_id: UUID,
    payload: EssayUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    essay = (
        db.query(StudentEssay)
        .filter(StudentEssay.id == essay_id, StudentEssay.profile_id == profile.id)
        .first()
    )
    if not essay:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Essay draft not found.")

    from app.services.profile_completion_engine import assert_application_mutable

    if essay.application_id is not None:
        bound_app = _get_owned_app(db, profile, essay.application_id)
        assert_application_mutable(bound_app, "edit an essay bound to a submitted application")

    data = payload.model_dump(exclude_unset=True)
    if "application_id" in data and data["application_id"] is not None:
        target_bound = _get_owned_app(db, profile, data["application_id"])
        assert_application_mutable(target_bound, "bind an essay to a submitted application")

    for k, v in data.items():
        setattr(essay, k, v)
    if "body_text" in data:
        body = essay.body_text or ""
        essay.word_count = _count_words(body)
        essay.char_count = len(body)
    essay.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(essay)
    all_apps = db.query(Application).filter(Application.profile_id == profile.id).all()
    return _serialize_essay(essay, all_apps)


@router.post("/workspace/essays/{essay_id}/duplicate", response_model=EssayResponseSchema, status_code=status.HTTP_201_CREATED, tags=["Unified Workspace"])
def duplicate_student_essay(
    essay_id: UUID,
    payload: EssayDuplicateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    src = (
        db.query(StudentEssay)
        .filter(StudentEssay.id == essay_id, StudentEssay.profile_id == profile.id)
        .first()
    )
    if not src:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source essay not found.")

    target_app: Optional[Application] = None
    if payload.target_application_id:
        target_app = _get_owned_app(db, profile, payload.target_application_id)
        from app.services.profile_completion_engine import assert_application_mutable

        assert_application_mutable(target_app, "duplicate an essay into a submitted application")

    suffix = f" ({target_app.institution.official_name})" if (target_app and target_app.institution) else " (Copy)"
    copy_essay = StudentEssay(
        profile_id=profile.id,
        application_id=target_app.id if target_app else None,
        parent_essay_id=src.id,
        essay_type=src.essay_type,
        title=(payload.new_title or f"{src.title}{suffix}")[:300],
        prompt_text=src.prompt_text,
        body_text=src.body_text,
        word_count=src.word_count,
        char_count=src.char_count,
        word_limit=src.word_limit,
        char_limit=src.char_limit,
        status="draft",
    )
    db.add(copy_essay)
    db.commit()
    db.refresh(copy_essay)
    all_apps = db.query(Application).filter(Application.profile_id == profile.id).all()
    return _serialize_essay(copy_essay, all_apps)


@router.delete("/workspace/essays/{essay_id}", tags=["Unified Workspace"])
def delete_student_essay(
    essay_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    essay = (
        db.query(StudentEssay)
        .filter(StudentEssay.id == essay_id, StudentEssay.profile_id == profile.id)
        .first()
    )
    if not essay:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Essay draft not found.")
    if essay.application_id is not None:
        from app.services.profile_completion_engine import assert_application_mutable

        bound_app = _get_owned_app(db, profile, essay.application_id)
        assert_application_mutable(bound_app, "delete an essay bound to a submitted application")
    db.delete(essay)
    db.commit()
    return {"deleted": True, "essay_id": str(essay_id)}


# ============================================================================
# STAGE 8 — HONEST RECOMMENDATION MANAGEMENT
# ============================================================================

@router.get("/workspace/recommenders", tags=["Unified Workspace"])
def list_recommenders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    rows = (
        db.query(StudentRecommender)
        .filter(StudentRecommender.profile_id == profile.id)
        .order_by(StudentRecommender.created_at.desc())
        .all()
    )
    email_active = (settings.EMAIL_PROVIDER or "none").strip().lower() in ("resend", "smtp")
    return {
        "email_delivery_configured": email_active,
        "delivery_notice": (
            "Recommender tracking is active. UniGlobe does not automatically email recommenders or receive letters directly; "
            "invite your recommenders inside each university's official application portal."
            if not email_active
            else "Recommender directory active. Official recommendation uploads still occur in each university's official portal."
        ),
        "items": [RecommenderResponseSchema.model_validate(r) for r in rows],
    }


@router.post("/workspace/recommenders", response_model=RecommenderResponseSchema, status_code=status.HTTP_201_CREATED, tags=["Unified Workspace"])
def create_recommender(
    payload: RecommenderCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    rec = StudentRecommender(profile_id=profile.id, **payload.model_dump())
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


@router.patch("/workspace/recommenders/{recommender_id}", response_model=RecommenderResponseSchema, tags=["Unified Workspace"])
def update_recommender(
    recommender_id: UUID,
    payload: RecommenderUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    rec = (
        db.query(StudentRecommender)
        .filter(StudentRecommender.id == recommender_id, StudentRecommender.profile_id == profile.id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recommender not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rec, k, v)
    rec.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rec)
    return rec


@router.delete("/workspace/recommenders/{recommender_id}", tags=["Unified Workspace"])
def delete_recommender(
    recommender_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    rec = (
        db.query(StudentRecommender)
        .filter(StudentRecommender.id == recommender_id, StudentRecommender.profile_id == profile.id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recommender not found.")
    db.delete(rec)
    db.commit()
    return {"deleted": True, "recommender_id": str(recommender_id)}


def _serialize_app_rec(ar: ApplicationRecommendation) -> ApplicationRecommendationResponseSchema:
    return ApplicationRecommendationResponseSchema(
        id=ar.id,
        application_id=ar.application_id,
        institution_name=ar.application.institution.official_name if (ar.application and ar.application.institution) else None,
        recommender_id=ar.recommender_id,
        recommender_name=ar.recommender.full_name if ar.recommender else "Recommender",
        recommender_type=ar.recommender.recommender_type if ar.recommender else "teacher",
        recommender_email=ar.recommender.email if ar.recommender else None,
        requirement_role=ar.requirement_role,
        status=ar.status,
        delivery_mode=ar.delivery_mode,
        submission_instructions=ar.submission_instructions,
        notes=ar.notes,
        updated_at=ar.updated_at,
    )


@router.get("/workspace/recommendations", response_model=List[ApplicationRecommendationResponseSchema], tags=["Unified Workspace"])
def list_application_recommendations(
    application_id: Optional[UUID] = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    qry = db.query(ApplicationRecommendation).filter(ApplicationRecommendation.profile_id == profile.id)
    if application_id:
        _get_owned_app(db, profile, application_id)
        qry = qry.filter(ApplicationRecommendation.application_id == application_id)
    rows = qry.order_by(ApplicationRecommendation.updated_at.desc()).all()
    return [_serialize_app_rec(r) for r in rows]


@router.post("/workspace/recommendations", response_model=ApplicationRecommendationResponseSchema, status_code=status.HTTP_201_CREATED, tags=["Unified Workspace"])
def link_recommender_to_application(
    payload: ApplicationRecommendationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    app = _get_owned_app(db, profile, payload.application_id)
    from app.services.profile_completion_engine import assert_application_mutable

    assert_application_mutable(app, "link a recommender to a submitted application")
    rec = (
        db.query(StudentRecommender)
        .filter(StudentRecommender.id == payload.recommender_id, StudentRecommender.profile_id == profile.id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recommender not found.")

    existing = (
        db.query(ApplicationRecommendation)
        .filter(
            ApplicationRecommendation.application_id == app.id,
            ApplicationRecommendation.recommender_id == rec.id,
        )
        .first()
    )
    if existing:
        existing.requirement_role = payload.requirement_role
        existing.status = payload.status
        existing.submission_instructions = payload.submission_instructions
        existing.notes = payload.notes
        existing.updated_at = datetime.now(timezone.utc)
        row = existing
    else:
        row = ApplicationRecommendation(
            profile_id=profile.id,
            application_id=app.id,
            recommender_id=rec.id,
            requirement_role=payload.requirement_role,
            status=payload.status,
            delivery_mode="manual_external_portal",
            submission_instructions=payload.submission_instructions,
            notes=payload.notes,
        )
        db.add(row)
    db.commit()
    db.refresh(row)
    return _serialize_app_rec(row)


@router.patch("/workspace/recommendations/{recommendation_id}", response_model=ApplicationRecommendationResponseSchema, tags=["Unified Workspace"])
def update_application_recommendation(
    recommendation_id: UUID,
    payload: ApplicationRecommendationUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    row = (
        db.query(ApplicationRecommendation)
        .filter(
            ApplicationRecommendation.id == recommendation_id,
            ApplicationRecommendation.profile_id == profile.id,
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recommendation assignment not found.")
    if row.application_id is not None:
        from app.services.profile_completion_engine import assert_application_mutable

        bound_app = _get_owned_app(db, profile, row.application_id)
        assert_application_mutable(bound_app, "update a recommendation on a submitted application")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(row, k, v)
    if payload.status == "submitted_to_portal" and row.completed_at is None:
        row.completed_at = datetime.now(timezone.utc)
    row.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    return _serialize_app_rec(row)


@router.delete("/workspace/recommendations/{recommendation_id}", tags=["Unified Workspace"])
def delete_application_recommendation(
    recommendation_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    row = (
        db.query(ApplicationRecommendation)
        .filter(
            ApplicationRecommendation.id == recommendation_id,
            ApplicationRecommendation.profile_id == profile.id,
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recommendation assignment not found.")
    if row.application_id is not None:
        from app.services.profile_completion_engine import assert_application_mutable

        bound_app = _get_owned_app(db, profile, row.application_id)
        assert_application_mutable(bound_app, "update a recommendation on a submitted application")
    db.delete(row)
    db.commit()
    return {"deleted": True, "recommendation_id": str(recommendation_id)}


# ============================================================================
# STAGE 9 — CROSS-APPLICATION DOCUMENT METADATA CHECKLIST
# ============================================================================

def _serialize_doc_record(rec: StudentDocumentRecord, links: List[ApplicationDocumentLink]) -> DocumentRecordResponseSchema:
    linked_apps = [
        {
            "link_id": str(lk.id),
            "application_id": str(lk.application_id),
            "institution_name": lk.application.institution.official_name if (lk.application and lk.application.institution) else "Institution",
            "portal_submission_status": lk.portal_submission_status,
        }
        for lk in links
        if lk.document_record_id == rec.id
    ]
    return DocumentRecordResponseSchema(
        id=rec.id,
        document_category=rec.document_category,
        title=rec.title,
        issuing_institution=rec.issuing_institution,
        country_code=(rec.country_code or "").strip() or None,
        document_language=rec.document_language,
        needs_certified_translation=bool(rec.needs_certified_translation),
        needs_credential_evaluation=bool(rec.needs_credential_evaluation),
        readiness_status=rec.readiness_status,
        expiration_or_due_date=rec.expiration_or_due_date,
        notes=rec.notes,
        linked_applications=linked_apps,
        updated_at=rec.updated_at,
    )


@router.get("/workspace/document-records", tags=["Unified Workspace"])
def list_document_records(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    records = (
        db.query(StudentDocumentRecord)
        .filter(StudentDocumentRecord.profile_id == profile.id)
        .order_by(StudentDocumentRecord.updated_at.desc())
        .all()
    )
    links = (
        db.query(ApplicationDocumentLink)
        .filter(ApplicationDocumentLink.profile_id == profile.id)
        .all()
    )
    vault_ready, vault_reason = is_production_document_vault_ready()
    return {
        "uploads_enabled": vault_ready,
        "upload_guard_notice": None if vault_ready else vault_reason,
        "items": [_serialize_doc_record(r, links) for r in records],
    }


@router.post("/workspace/document-records", response_model=DocumentRecordResponseSchema, status_code=status.HTTP_201_CREATED, tags=["Unified Workspace"])
def create_document_record(
    payload: DocumentRecordCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    rec = StudentDocumentRecord(
        profile_id=profile.id,
        document_category=payload.document_category,
        title=payload.title.strip(),
        issuing_institution=payload.issuing_institution,
        country_code=payload.country_code.strip().upper()[:2] if payload.country_code else None,
        document_language=payload.document_language,
        needs_certified_translation=payload.needs_certified_translation,
        needs_credential_evaluation=payload.needs_credential_evaluation,
        readiness_status=payload.readiness_status,
        expiration_or_due_date=payload.expiration_or_due_date,
        notes=payload.notes,
    )
    db.add(rec)
    db.flush()

    created_links: List[ApplicationDocumentLink] = []
    from app.services.profile_completion_engine import assert_application_mutable

    for app_id in payload.link_application_ids:
        owned_app = _get_owned_app(db, profile, app_id)
        assert_application_mutable(owned_app, "link document records to a submitted application")
        lk = ApplicationDocumentLink(
            profile_id=profile.id,
            application_id=owned_app.id,
            document_record_id=rec.id,
            portal_submission_status="ready_for_portal" if payload.readiness_status in ("ready_offline", "uploaded_to_portal") else "pending",
        )
        db.add(lk)
        created_links.append(lk)

    db.commit()
    db.refresh(rec)
    all_links = db.query(ApplicationDocumentLink).filter(ApplicationDocumentLink.profile_id == profile.id).all()
    return _serialize_doc_record(rec, all_links)


@router.patch("/workspace/document-records/{record_id}", response_model=DocumentRecordResponseSchema, tags=["Unified Workspace"])
def update_document_record(
    record_id: UUID,
    payload: DocumentRecordUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    rec = (
        db.query(StudentDocumentRecord)
        .filter(StudentDocumentRecord.id == record_id, StudentDocumentRecord.profile_id == profile.id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document checklist record not found.")

    data = payload.model_dump(exclude_unset=True)
    if "country_code" in data and data["country_code"]:
        data["country_code"] = data["country_code"].strip().upper()[:2]
    for k, v in data.items():
        setattr(rec, k, v)
    rec.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rec)
    links = db.query(ApplicationDocumentLink).filter(ApplicationDocumentLink.profile_id == profile.id).all()
    return _serialize_doc_record(rec, links)


@router.post("/workspace/document-links", tags=["Unified Workspace"])
def link_document_record_to_application(
    payload: DocumentLinkCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    rec = (
        db.query(StudentDocumentRecord)
        .filter(
            StudentDocumentRecord.id == payload.document_record_id,
            StudentDocumentRecord.profile_id == profile.id,
        )
        .first()
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document record not found.")
    app = _get_owned_app(db, profile, payload.application_id)
    from app.services.profile_completion_engine import assert_application_mutable

    assert_application_mutable(app, "link document records to a submitted application")

    existing = (
        db.query(ApplicationDocumentLink)
        .filter(
            ApplicationDocumentLink.application_id == app.id,
            ApplicationDocumentLink.document_record_id == rec.id,
        )
        .first()
    )
    if existing:
        existing.portal_submission_status = payload.portal_submission_status
        existing.requirement_status_id = payload.requirement_status_id or existing.requirement_status_id
        lk = existing
    else:
        lk = ApplicationDocumentLink(
            profile_id=profile.id,
            application_id=app.id,
            document_record_id=rec.id,
            requirement_status_id=payload.requirement_status_id,
            portal_submission_status=payload.portal_submission_status,
        )
        db.add(lk)
    db.commit()
    db.refresh(lk)
    return {"link_id": str(lk.id), "application_id": str(app.id), "document_record_id": str(rec.id)}


@router.delete("/workspace/document-records/{record_id}", tags=["Unified Workspace"])
def delete_document_record(
    record_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _get_or_init_profile(db, current_user)
    rec = (
        db.query(StudentDocumentRecord)
        .filter(StudentDocumentRecord.id == record_id, StudentDocumentRecord.profile_id == profile.id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document checklist record not found.")
    db.delete(rec)
    db.commit()
    return {"deleted": True, "record_id": str(record_id)}


# ============================================================================
# STAGE 10 — CENTRALIZED APPLICATION DEADLINES CALENDAR & LIST
# ============================================================================

@router.get("/workspace/deadlines", response_model=List[UnifiedDeadlineEventSchema], tags=["Unified Workspace"])
def list_unified_deadlines(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Aggregates verified university, program, scholarship, and student-tracked document deadlines.
    Never fabricates unknown deadlines; applications without verified deadlines explicitly show 'not_verified'.
    """
    profile = _get_or_init_profile(db, current_user)
    today = datetime.now(timezone.utc).date()
    apps = db.query(Application).filter(Application.profile_id == profile.id).all()
    saved = db.query(SavedInstitution).filter(SavedInstitution.profile_id == profile.id).all()

    events: List[UnifiedDeadlineEventSchema] = []
    seen_inst_ids = set()

    for app in apps:
        inst = app.institution
        if not inst:
            continue
        seen_inst_ids.add(inst.id)
        dls = (
            db.query(Deadline)
            .filter(
                Deadline.institution_id == inst.id,
                Deadline.is_current == True,
                Deadline.applicant_type.in_([app.applicant_type, "all", f"international_{app.applicant_type}"]),
            )
            .order_by(Deadline.deadline_date.asc().nullslast())
            .all()
        )
        if not dls:
            events.append(
                UnifiedDeadlineEventSchema(
                    id=f"unverif-{app.id}",
                    source_kind="unverified_placeholder",
                    application_id=str(app.id),
                    institution_id=str(inst.id),
                    institution_name=inst.official_name,
                    country_code=(inst.country_code or "").strip(),
                    title=f"{inst.official_name} ({app.applicant_type.replace('_', ' ').title()})",
                    deadline_type="application_deadline",
                    intake_term=app.intended_term,
                    deadline_date=None,
                    timezone=None,
                    days_remaining=None,
                    status_bucket="not_verified",
                    verification_status="not_verified",
                    source_name="Not verified",
                    source_url=inst.admissions_website or inst.official_website,
                    notes="Official deadline not yet verified in UniGlobe. Check the university's official admissions portal.",
                )
            )
        else:
            for d in dls:
                days = (d.deadline_date - today).days if d.deadline_date else None
                if d.deadline_date is None:
                    bucket = "rolling"
                elif days < 0:
                    bucket = "overdue"
                elif days <= 14:
                    bucket = "urgent"
                else:
                    bucket = "upcoming"
                events.append(
                    UnifiedDeadlineEventSchema(
                        id=str(d.id),
                        source_kind="university_deadline",
                        application_id=str(app.id),
                        institution_id=str(inst.id),
                        institution_name=inst.official_name,
                        country_code=(inst.country_code or "").strip(),
                        title=f"{inst.official_name} — {d.deadline_type.replace('_', ' ').title()}",
                        deadline_type=d.deadline_type,
                        intake_term=d.intake_term,
                        deadline_date=d.deadline_date.isoformat() if d.deadline_date else None,
                        timezone=d.timezone or "UTC",
                        days_remaining=days,
                        status_bucket=bucket,
                        verification_status=d.verification_status,
                        source_name=d.source_name,
                        source_url=d.source_url,
                        notes=d.notes,
                    )
                )

    for s in saved:
        if s.institution_id in seen_inst_ids or not s.institution:
            continue
        inst = s.institution
        dls = (
            db.query(Deadline)
            .filter(Deadline.institution_id == inst.id, Deadline.is_current == True)
            .order_by(Deadline.deadline_date.asc().nullslast())
            .all()
        )
        for d in dls:
            days = (d.deadline_date - today).days if d.deadline_date else None
            bucket = "rolling" if d.deadline_date is None else ("overdue" if days < 0 else ("urgent" if days <= 14 else "upcoming"))
            events.append(
                UnifiedDeadlineEventSchema(
                    id=f"saved-{d.id}",
                    source_kind="university_deadline",
                    application_id=None,
                    institution_id=str(inst.id),
                    institution_name=inst.official_name,
                    country_code=(inst.country_code or "").strip(),
                    title=f"[Saved] {inst.official_name} — {d.deadline_type.replace('_', ' ').title()}",
                    deadline_type=d.deadline_type,
                    intake_term=d.intake_term,
                    deadline_date=d.deadline_date.isoformat() if d.deadline_date else None,
                    timezone=d.timezone or "UTC",
                    days_remaining=days,
                    status_bucket=bucket,
                    verification_status=d.verification_status,
                    source_name=d.source_name,
                    source_url=d.source_url,
                    notes=d.notes,
                )
            )

    # Student-tracked document & recommendation deadlines
    doc_records = (
        db.query(StudentDocumentRecord)
        .filter(
            StudentDocumentRecord.profile_id == profile.id,
            StudentDocumentRecord.expiration_or_due_date.isnot(None),
        )
        .all()
    )
    for dr in doc_records:
        days = (dr.expiration_or_due_date - today).days
        bucket = "overdue" if days < 0 else ("urgent" if days <= 14 else "upcoming")
        events.append(
            UnifiedDeadlineEventSchema(
                id=f"doc-{dr.id}",
                source_kind="document_deadline",
                application_id=None,
                institution_id=None,
                institution_name=dr.issuing_institution or "Student Document Checklist",
                country_code=(dr.country_code or "").strip() or None,
                title=f"Document: {dr.title}",
                deadline_type=dr.document_category,
                intake_term=None,
                deadline_date=dr.expiration_or_due_date.isoformat(),
                timezone="UTC",
                days_remaining=days,
                status_bucket=bucket,
                verification_status="student_tracked",
                source_name="Student Document Checklist",
                source_url=None,
                notes=dr.notes,
            )
        )

    # Verified scholarship deadlines for target countries
    target_countries = {
        (a.institution.country_code or "").strip()
        for a in apps
        if a.institution and a.institution.country_code
    }
    if target_countries:
        schols = (
            db.query(ScholarshipProgram)
            .filter(
                ScholarshipProgram.country_code.in_(list(target_countries)),
                ScholarshipProgram.application_deadline_date.isnot(None),
            )
            .limit(15)
            .all()
        )
        for sp in schols:
            days = (sp.application_deadline_date - today).days
            bucket = "overdue" if days < 0 else ("urgent" if days <= 14 else "upcoming")
            events.append(
                UnifiedDeadlineEventSchema(
                    id=f"schol-{sp.id}",
                    source_kind="scholarship_deadline",
                    application_id=None,
                    institution_id=str(sp.institution_id) if sp.institution_id else None,
                    institution_name=sp.title,
                    country_code=(sp.country_code or "").strip(),
                    title=f"Scholarship: {sp.title}",
                    deadline_type="scholarship",
                    intake_term=sp.academic_year,
                    deadline_date=sp.application_deadline_date.isoformat(),
                    timezone="UTC",
                    days_remaining=days,
                    status_bucket=bucket,
                    verification_status="verified",
                    source_name=sp.source_name,
                    source_url=sp.source_url,
                    notes=sp.max_award_info,
                )
            )

    events.sort(key=lambda e: (e.deadline_date is None, e.deadline_date or "9999-12-31", e.institution_name))
    return events


# ============================================================================
# STAGE 11 — APPLICATION READINESS REVIEW & SECTION 7 DASHBOARD SUMMARY
# ============================================================================

@router.get(
    "/workspace/applications/{application_id}/readiness-review",
    response_model=ApplicationReadinessReviewSchema,
    tags=["Unified Workspace"],
)
def get_application_readiness_review(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _ensure_prompts_seeded(db)
    profile = _get_or_init_profile(db, current_user)
    app = _get_owned_app(db, profile, application_id)
    inst = app.institution
    if not inst:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target institution not found.")

    reqs = list(app.requirements_status or [])
    completed_reqs = [
        {"id": str(r.id), "title": r.title, "category": r.category, "verification_status": r.verification_status}
        for r in reqs
        if r.status in ("completed", "waived", "not_applicable")
    ]
    missing_reqs = [
        {"id": str(r.id), "title": r.title, "category": r.category, "importance": r.importance, "status": r.status}
        for r in reqs
        if r.status not in ("completed", "waived", "not_applicable")
    ]

    # Questions
    questions = list_application_questions(application_id=app.id, current_user=current_user, db=db)
    req_questions = [q for q in questions if q.is_required]
    done_questions = [q for q in req_questions if q.effective_response_text or q.effective_response_json is not None]
    incomplete_q_titles = [q.prompt_text[:110] for q in req_questions if not (q.effective_response_text or q.effective_response_json is not None)]

    # Essays
    essays = (
        db.query(StudentEssay)
        .filter(
            StudentEssay.profile_id == profile.id,
            or_(StudentEssay.application_id == app.id, StudentEssay.application_id.is_(None)),
        )
        .all()
    )
    incomplete_essays = []
    for e in essays:
        over_w = bool(e.word_limit and e.word_count > e.word_limit)
        over_c = bool(e.char_limit and e.char_count > e.char_limit)
        if e.status != "final" or e.word_count == 0 or over_w or over_c:
            incomplete_essays.append(
                {
                    "id": str(e.id),
                    "title": e.title,
                    "status": e.status,
                    "word_count": e.word_count,
                    "word_limit": e.word_limit,
                    "over_limit": over_w or over_c,
                }
            )

    # Documents
    doc_links = (
        db.query(ApplicationDocumentLink)
        .filter(ApplicationDocumentLink.application_id == app.id, ApplicationDocumentLink.profile_id == profile.id)
        .all()
    )
    missing_doc_titles = [
        r.title
        for r in reqs
        if r.category in ("document", "financial") and r.status not in ("completed", "waived", "not_applicable")
    ]

    # Recommendations
    recs = (
        db.query(ApplicationRecommendation)
        .filter(ApplicationRecommendation.application_id == app.id, ApplicationRecommendation.profile_id == profile.id)
        .all()
    )
    rec_summary = [
        {
            "id": str(r.id),
            "recommender_name": r.recommender.full_name if r.recommender else "Recommender",
            "role": r.requirement_role,
            "status": r.status,
        }
        for r in recs
    ]

    deadlines = compute_deadline_countdowns(db, inst.id, app.applicant_type)
    routing = resolve_institution_routing(db, inst, applicant_type=app.applicant_type)

    portal_url = None
    if routing["verified_routes"]:
        portal_url = routing["verified_routes"][0].official_url
    elif routing["needs_verification_routes"]:
        portal_url = routing["needs_verification_routes"][0].official_url

    warnings: List[str] = []
    if profile.profile_completion_pct < 60:
        warnings.append("Your Universal Student Profile is under 60% complete; finish personal & academic history before portal handoff.")
    if missing_reqs:
        warnings.append(f"{len(missing_reqs)} requirement item(s) remain incomplete in your checklist.")
    if incomplete_q_titles:
        warnings.append(f"{len(incomplete_q_titles)} required application question(s) have not been answered yet.")
    if not essays:
        warnings.append("No essay draft is saved yet in your Essay Workspace.")
    elif any(ie["over_limit"] for ie in incomplete_essays):
        warnings.append("One or more essay drafts exceed the configured word or character limit.")
    if not deadlines:
        warnings.append("Application deadline is Not verified in UniGlobe — verify official filing cutoff on the university's admissions page.")
    elif any(dl.get("is_passed") for dl in deadlines):
        warnings.append("One or more recorded deadlines for this institution have already passed.")
    if routing["portal_status"] != "verified":
        warnings.append(routing["fallback_message"] or "Official portal URL has not yet been independently verified.")

    total_components = len(reqs) + len(req_questions)
    completed_components = len(completed_reqs) + len(done_questions)
    overall_pct = round((completed_components / total_components) * 100) if total_components > 0 else int(app.readiness_pct or 0)
    ready_for_handoff = len(missing_reqs) == 0 and len(incomplete_q_titles) == 0

    return ApplicationReadinessReviewSchema(
        application_id=app.id,
        institution_id=inst.id,
        institution_name=inst.official_name,
        country_code=(inst.country_code or "").strip(),
        applicant_type=app.applicant_type,
        intended_major=app.intended_major,
        intended_term=app.intended_term,
        status=normalize_legacy_status(app.status),
        overall_readiness_pct=overall_pct,
        is_ready_for_portal_handoff=ready_for_handoff,
        completed_requirements=completed_reqs,
        missing_requirements=missing_reqs,
        questions_completed=len(done_questions),
        questions_total=len(req_questions),
        incomplete_questions=incomplete_q_titles,
        essays_linked=len(essays),
        incomplete_essays=incomplete_essays,
        documents_linked=len(doc_links),
        missing_documents=missing_doc_titles,
        recommendations_summary=rec_summary,
        deadlines=deadlines,
        portal_status=routing["portal_status"],
        destination_domain=routing["destination_domain"],
        portal_url=portal_url,
        admissions_website=routing["admissions_website"],
        fallback_message=routing["fallback_message"],
        warnings=warnings,
    )


@router.get("/workspace/dashboard-summary", tags=["Unified Workspace"])
def get_unified_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Computes all 7 Section 7 Unified Application Dashboard counters + enriched per-university cards.
    """
    profile = _get_or_init_profile(db, current_user)
    apps = (
        db.query(Application)
        .filter(Application.profile_id == profile.id)
        .order_by(Application.updated_at.desc())
        .all()
    )
    saved_count = db.query(SavedInstitution).filter(SavedInstitution.profile_id == profile.id).count()

    total_selected = len(apps)
    in_progress = 0
    awaiting_documents = 0
    ready_for_submission = 0
    with_upcoming_deadlines = 0
    reported_submitted = 0
    requiring_attention = 0

    cards = []
    for app in apps:
        inst = app.institution
        norm_status = normalize_legacy_status(app.status)
        reqs = list(app.requirements_status or [])
        req_total = len(reqs)
        req_done = sum(1 for r in reqs if r.status in ("completed", "waived", "not_applicable"))
        missing_docs = sum(
            1
            for r in reqs
            if r.category in ("document", "financial") and r.status not in ("completed", "waived", "not_applicable")
        )

        deadlines = compute_deadline_countdowns(db, app.institution_id, app.applicant_type) if app.institution_id else []
        upcoming = [d for d in deadlines if not d.get("is_passed") and d.get("deadline_date")]
        urgent_or_passed = [d for d in deadlines if d.get("is_urgent") or d.get("is_passed")]
        next_dl = upcoming[0] if upcoming else None

        routing = resolve_institution_routing(db, inst, applicant_type=app.applicant_type) if inst else None
        portal_status = routing["portal_status"] if routing else "no_verified_destination"

        if norm_status in ("preparing", "interested", "researching", "redirected_to_external_portal"):
            in_progress += 1
        if missing_docs > 0 and norm_status not in ("student_reported_submitted", "submission_confirmed", "accepted", "withdrawn"):
            awaiting_documents += 1
        if norm_status == "ready_to_apply" or (req_total > 0 and req_done == req_total and norm_status in ("not_started", "preparing")):
            ready_for_submission += 1
        if upcoming:
            with_upcoming_deadlines += 1
        if norm_status in ("student_reported_submitted", "submission_confirmed", "under_review", "accepted"):
            reported_submitted += 1
        if (
            urgent_or_passed
            or portal_status != "verified"
            or (norm_status == "not_started" and req_done == 0)
        ) and norm_status not in ("student_reported_submitted", "submission_confirmed", "accepted", "withdrawn"):
            requiring_attention += 1

        cards.append(
            {
                "application_id": str(app.id),
                "institution_id": str(app.institution_id),
                "institution_name": inst.official_name if inst else "Institution",
                "country_code": (inst.country_code or "").strip() if inst else "—",
                "city": inst.city if inst else None,
                "degree_level": profile.intended_degree_level or "bachelors",
                "applicant_type": app.applicant_type,
                "intended_major": app.intended_major,
                "intended_term": app.intended_term,
                "status": norm_status,
                "readiness_pct": int(app.readiness_pct or 0),
                "requirements_completed": req_done,
                "requirements_total": req_total,
                "missing_documents_count": missing_docs,
                "next_deadline_date": next_dl["deadline_date"] if next_dl else None,
                "next_deadline_days": next_dl["days_remaining"] if next_dl else None,
                "deadline_verified": len(deadlines) > 0,
                "portal_status": portal_status,
                "destination_domain": routing["destination_domain"] if routing else None,
                "portal_url": (
                    routing["verified_routes"][0].official_url
                    if (routing and routing["verified_routes"])
                    else (
                        routing["needs_verification_routes"][0].official_url
                        if (routing and routing["needs_verification_routes"])
                        else None
                    )
                ),
                "admissions_website": routing["admissions_website"] if routing else None,
            }
        )

    return {
        "counters": {
            "total_selected": total_selected,
            "saved_shortlist": saved_count,
            "in_progress": in_progress,
            "awaiting_documents": awaiting_documents,
            "ready_for_submission": ready_for_submission,
            "upcoming_deadlines": with_upcoming_deadlines,
            "reported_submitted": reported_submitted,
            "requiring_attention": requiring_attention,
        },
        "applications": cards,
    }
