from datetime import datetime, timezone
from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import (
    VALID_STUDENT_PATHWAYS,
    ensure_pathway_subprofile,
    get_current_user,
    get_effective_student_pathway,
)
from app.database import get_db
from app.models.application import ExtracurricularActivity, StandardizedTest
from app.models.course import Course
from app.models.enrollment import EnrollmentRecord
from app.models.institution import Institution
from app.models.profile import CitizenshipRecord, StudentProfile
from app.models.user import User
from app.schemas.profile import (
    CourseSchema,
    EnrollmentSchema,
    ExtracurricularActivitySchema,
    ExtracurricularActivityUpdateSchema,
    StandardizedTestSchema,
    StudentProfileCreate,
    StudentProfileResponse,
    StudentProfileUpdate,
)

router = APIRouter()


def calculate_profile_completion(profile: StudentProfile) -> int:
    score = 0
    if profile.first_name and profile.last_name:
        score += 15
    if profile.country_code:
        score += 10
    if profile.date_of_birth or profile.phone_number or profile.city:
        score += 10
    if profile.applicant_type and profile.applicant_type != "undecided":
        score += 15
    if profile.intended_major:
        score += 10
    if profile.enrollments and len(profile.enrollments) > 0:
        score += 20
        if any(len(e.courses) > 0 for e in profile.enrollments):
            score += 10
    if profile.country_of_residence:
        score += 10
    return min(100, score)


def _sync_primary_citizenship(db: Session, profile: StudentProfile) -> None:
    cc = (profile.country_code or "").strip().upper()[:2]
    if not cc:
        return
    primary = (
        db.query(CitizenshipRecord)
        .filter(CitizenshipRecord.profile_id == profile.id, CitizenshipRecord.is_primary == "Y")
        .first()
    )
    if primary:
        primary.country_code = cc
    else:
        db.add(
            CitizenshipRecord(
                profile_id=profile.id,
                country_code=cc,
                citizenship_type="citizen",
                is_primary="Y",
            )
        )


def _require_owned_profile(db: Session, current_user: User) -> StudentProfile:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Student profile not found. Please initialize your profile.",
        )
    return profile


@router.get("/profile", response_model=StudentProfileResponse, tags=["Profile"])
def get_student_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _require_owned_profile(db, current_user)


@router.post("/profile", response_model=StudentProfileResponse, status_code=status.HTTP_201_CREATED, tags=["Profile"])
def create_student_profile(
    profile_in: StudentProfileCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student profile already exists for this user.",
        )

    data = profile_in.model_dump()
    if data.get("country_code"):
        data["country_code"] = data["country_code"].strip().upper()[:2]
    if data.get("country_of_residence"):
        data["country_of_residence"] = data["country_of_residence"].strip().upper()[:2]
    if data.get("annual_budget_currency"):
        data["annual_budget_currency"] = data["annual_budget_currency"].strip().upper()[:3]

    existing_pathway = get_effective_student_pathway(db, current_user, persist_if_deterministic=False)
    req_pathway = (data.get("applicant_type") or "").strip().lower()
    if existing_pathway in VALID_STUDENT_PATHWAYS:
        if req_pathway in VALID_STUDENT_PATHWAYS and req_pathway != existing_pathway:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Account pathway is permanently set to '{existing_pathway}'. "
                    "Use Account Settings with explicit confirmation to request a pathway change."
                ),
            )
        data["applicant_type"] = existing_pathway
    elif req_pathway in VALID_STUDENT_PATHWAYS:
        current_user.applicant_type = req_pathway
        current_user.pathway_confirmed_at = datetime.now(timezone.utc)
        data["applicant_type"] = req_pathway

    profile = StudentProfile(user_id=current_user.id, **data)
    profile.profile_completion_pct = calculate_profile_completion(profile)

    db.add(profile)
    db.flush()
    _sync_primary_citizenship(db, profile)
    if profile.applicant_type in VALID_STUDENT_PATHWAYS:
        ensure_pathway_subprofile(db, profile, profile.applicant_type)
    db.commit()
    db.refresh(profile)
    return profile


@router.patch("/profile", response_model=StudentProfileResponse, tags=["Profile"])
def update_student_profile(
    profile_update: StudentProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    update_data = profile_update.model_dump(exclude_unset=True, exclude={"profile_completion_pct"})

    existing_pathway = get_effective_student_pathway(db, current_user)
    if "applicant_type" in update_data and update_data["applicant_type"] is not None:
        attempted = update_data["applicant_type"].strip().lower()
        if existing_pathway in VALID_STUDENT_PATHWAYS and attempted != existing_pathway:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "Applicant pathway cannot be changed through ordinary profile edits. "
                    "Use Account Settings pathway migration with explicit confirmation."
                ),
            )
        if existing_pathway in VALID_STUDENT_PATHWAYS:
            update_data["applicant_type"] = existing_pathway

    for code_field in ("country_code", "country_of_residence"):
        if update_data.get(code_field):
            update_data[code_field] = update_data[code_field].strip().upper()[:2]
    if update_data.get("annual_budget_currency"):
        update_data["annual_budget_currency"] = update_data["annual_budget_currency"].strip().upper()[:3]

    for field, value in update_data.items():
        setattr(profile, field, value)

    _sync_primary_citizenship(db, profile)
    profile.profile_completion_pct = calculate_profile_completion(profile)
    db.commit()
    db.refresh(profile)
    return profile


@router.post("/profile/enrollments", response_model=EnrollmentSchema, status_code=status.HTTP_201_CREATED, tags=["Profile"])
def add_enrollment_record(
    enrollment_in: EnrollmentSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)

    manual_name = enrollment_in.institution_name_manual
    inst_country = enrollment_in.institution_country
    inst_city = enrollment_in.institution_city
    if enrollment_in.institution_id:
        linked_inst = db.query(Institution).filter(Institution.id == enrollment_in.institution_id).first()
        if linked_inst:
            manual_name = manual_name or linked_inst.official_name
            inst_country = inst_country or linked_inst.country_code
            inst_city = inst_city or linked_inst.city

    enrollment = EnrollmentRecord(
        profile_id=profile.id,
        institution_id=enrollment_in.institution_id,
        institution_name_manual=manual_name,
        institution_country=(inst_country or "US").strip().upper()[:2],
        institution_city=inst_city,
        enrollment_type=enrollment_in.enrollment_type,
        enrollment_status=enrollment_in.enrollment_status,
        start_date=enrollment_in.start_date,
        end_date=enrollment_in.end_date,
        expected_graduation=enrollment_in.expected_graduation,
        degree_type=enrollment_in.degree_type,
        major=enrollment_in.major,
        cumulative_gpa=enrollment_in.cumulative_gpa,
        gpa_scale=enrollment_in.gpa_scale,
        total_credits_earned=enrollment_in.total_credits_earned,
        is_current_institution=enrollment_in.is_current_institution,
    )
    db.add(enrollment)
    db.commit()
    db.refresh(enrollment)

    profile.profile_completion_pct = calculate_profile_completion(profile)
    db.commit()
    return enrollment


@router.delete("/profile/enrollments/{enrollment_id}", tags=["Profile"])
def delete_enrollment_record(
    enrollment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    enrollment = (
        db.query(EnrollmentRecord)
        .filter(EnrollmentRecord.id == enrollment_id, EnrollmentRecord.profile_id == profile.id)
        .first()
    )
    if not enrollment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment record not found.")
    db.delete(enrollment)
    db.flush()
    profile.profile_completion_pct = calculate_profile_completion(profile)
    db.commit()
    return {"deleted": True, "enrollment_id": str(enrollment_id)}


@router.post("/profile/enrollments/{enrollment_id}/courses", response_model=CourseSchema, status_code=status.HTTP_201_CREATED, tags=["Profile"])
def add_course_record(
    enrollment_id: UUID,
    course_in: CourseSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    enrollment = (
        db.query(EnrollmentRecord)
        .filter(
            EnrollmentRecord.id == enrollment_id,
            EnrollmentRecord.profile_id == profile.id,
        )
        .first()
    )
    if not enrollment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment record not found")

    course = Course(
        enrollment_id=enrollment.id,
        course_code=course_in.course_code,
        course_name=course_in.course_name,
        department=course_in.department,
        credit_hours=course_in.credit_hours,
        credit_type=course_in.credit_type,
        grade=course_in.grade,
        grade_points=course_in.grade_points,
        status=course_in.status,
        academic_term=course_in.academic_term,
        academic_year=course_in.academic_year,
        is_transferable=course_in.is_transferable,
    )
    db.add(course)
    db.flush()
    profile.profile_completion_pct = calculate_profile_completion(profile)
    db.commit()
    db.refresh(course)
    return course


@router.delete("/profile/courses/{course_id}", tags=["Profile"])
def delete_course_record(
    course_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    course = (
        db.query(Course)
        .join(EnrollmentRecord, EnrollmentRecord.id == Course.enrollment_id)
        .filter(Course.id == course_id, EnrollmentRecord.profile_id == profile.id)
        .first()
    )
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course record not found.")
    db.delete(course)
    db.commit()
    return {"deleted": True, "course_id": str(course_id)}


@router.get("/profile/activities", response_model=List[ExtracurricularActivitySchema], tags=["Profile"])
def list_extracurricular_activities(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    return profile.extracurriculars


@router.post("/profile/activities", response_model=ExtracurricularActivitySchema, status_code=status.HTTP_201_CREATED, tags=["Profile"])
def add_extracurricular_activity(
    activity_in: ExtracurricularActivitySchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    act = ExtracurricularActivity(
        profile_id=profile.id,
        category=activity_in.category,
        activity_name=activity_in.activity_name,
        organization=activity_in.organization,
        role_title=activity_in.role_title,
        description=activity_in.description,
        hours_per_week=activity_in.hours_per_week,
        weeks_per_year=activity_in.weeks_per_year,
        display_order=activity_in.display_order,
    )
    db.add(act)
    db.commit()
    db.refresh(act)
    return act


@router.patch("/profile/activities/{activity_id}", response_model=ExtracurricularActivitySchema, tags=["Profile"])
def update_extracurricular_activity(
    activity_id: UUID,
    payload: ExtracurricularActivityUpdateSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    act = (
        db.query(ExtracurricularActivity)
        .filter(ExtracurricularActivity.id == activity_id, ExtracurricularActivity.profile_id == profile.id)
        .first()
    )
    if not act:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(act, k, v)
    db.commit()
    db.refresh(act)
    return act


@router.delete("/profile/activities/{activity_id}", tags=["Profile"])
def delete_extracurricular_activity(
    activity_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    act = (
        db.query(ExtracurricularActivity)
        .filter(ExtracurricularActivity.id == activity_id, ExtracurricularActivity.profile_id == profile.id)
        .first()
    )
    if not act:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found.")
    db.delete(act)
    db.commit()
    return {"deleted": True, "activity_id": str(activity_id)}


@router.post("/profile/tests", response_model=StandardizedTestSchema, status_code=status.HTTP_201_CREATED, tags=["Profile"])
def add_standardized_test(
    test_in: StandardizedTestSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    t = StandardizedTest(
        profile_id=profile.id,
        test_type=test_in.test_type,
        test_name=test_in.test_name,
        test_date=test_in.test_date,
        total_score=test_in.total_score,
        section_scores=test_in.section_scores,
        score_reporting_status=test_in.score_reporting_status,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


@router.delete("/profile/tests/{test_id}", tags=["Profile"])
def delete_standardized_test(
    test_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_owned_profile(db, current_user)
    t = (
        db.query(StandardizedTest)
        .filter(StandardizedTest.id == test_id, StandardizedTest.profile_id == profile.id)
        .first()
    )
    if not t:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test record not found.")
    db.delete(t)
    db.commit()
    return {"deleted": True, "test_id": str(test_id)}
