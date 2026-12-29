"""
Provider-Independent Native Application Submission Engine, Dynamic Conditional Question Evaluator,
9-Section Pathway-Separated Application Validator, and Honest University Integration Registry
(Parts B, C, D, E, F, G).

Core Honesty & Security Principles:
1. Only integrations with `integration_status in ('approved', 'active')` AND documented institutional
   authorization (`authorization_status in ('authorized_production', 'authorized_sandbox')` +
   `authorization_reference`) AND configured environment credentials may perform direct native submission.
2. Never scrapes external portals, never bypasses CAPTCHA/auth/anti-automation gates, and never marks
   an external portal handoff as a university-accepted submission.
3. Timeouts on authorized institutional endpoints NEVER assume failure: they record
   `timed_out_pending_verification` (`error_classification='timeout_status_unknown'`) and transition
   the application to `submitting` until reconciled via `get_submission_status()`.
4. Idempotency keys prevent duplicate transmissions across retries and double-clicks.
5. Strictly enforces pathway isolation (`current_user.applicant_type == application.applicant_type`).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import os
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple
from uuid import UUID

import httpx
from sqlalchemy import or_
from sqlalchemy.orm import Session

from urllib.parse import urlparse

from app.config import settings
from app.core.security_logging import log_security_event
from app.ingestion.question_prompts_seed import seed_application_question_prompts
from app.ingestion.routing_seed import validate_routing_url
from app.services.routing_health import _resolve_and_validate_public_ips
from app.models.application import Application
from app.models.document import ApplicationVaultDocument
from app.models.institution import Institution
from app.models.profile import FirstYearProfile, StudentProfile, TransferProfile
from app.models.submission import (
    ApplicationSubmissionAttempt,
    ApplicationSubmissionReceipt,
    UniversitySubmissionIntegration,
    VALID_INTEGRATION_STATUSES,
    VALID_PROVIDER_CATEGORIES,
)
from app.models.user import User
from app.models.workspace import (
    ApplicationDocumentLink,
    ApplicationQuestionPrompt,
    ApplicationRecommendation,
    StudentDocumentRecord,
    StudentEssay,
    StudentQuestionResponse,
)
from app.schemas.submission import (
    BuilderDynamicQuestionSchema,
    BuilderValidationIssue,
    BuilderValidationReport,
    UniversityIntegrationSchema,
)
from app.services.routing_engine import record_status_transition, resolve_institution_routing


LIFECYCLE_STATUS_LABELS: Dict[str, str] = {
    "not_started": "Draft",
    "draft": "Draft",
    "preparing": "In progress",
    "in_progress": "In progress",
    "ready_for_review": "Ready for review",
    "awaiting_student_confirmation": "Awaiting student confirmation",
    "ready_to_apply": "Ready to submit",
    "ready_to_submit": "Ready to submit",
    "submitting": "Submitting — awaiting provider verification",
    "submitted_through_uniglobe": "Submitted through UniGlobe",
    "submission_confirmed": "Submission confirmed by institution",
    "redirected_to_external_portal": "External portal opened — not yet submitted",
    "student_reported_submitted": "Submitted externally — student reported",
    "submitted_externally_self_reported": "Submitted externally — student reported",
    "submission_failed": "Submission failed",
    "withdrawn": "Withdrawn",
}


def get_status_display_label(status_code: str) -> str:
    return LIFECYCLE_STATUS_LABELS.get(status_code or "draft", status_code or "Draft")


# ============================================================================
# DYNAMIC CONDITIONAL QUESTION EVALUATION ENGINE (SECTION 6.8)
# ============================================================================

def evaluate_question_condition(
    rule: Optional[Dict[str, Any]],
    answers_by_key: Dict[str, Any],
) -> bool:
    """Evaluates whether a conditional question is active given current answers."""
    if not rule or not isinstance(rule, dict):
        return True
    dep_key = rule.get("depends_on_key")
    if not dep_key:
        return True
    op = (rule.get("operator") or "equals").strip().lower()
    expected = rule.get("value")
    actual = answers_by_key.get(dep_key)

    if op == "truthy":
        if isinstance(actual, str):
            return actual.strip().lower() in ("yes", "true", "1") or len(actual.strip()) > 0
        return bool(actual)

    actual_norm = actual.strip().lower() if isinstance(actual, str) else actual
    expected_norm = expected.strip().lower() if isinstance(expected, str) else expected

    if op == "equals":
        return actual_norm == expected_norm
    if op == "not_equals":
        return actual_norm != expected_norm
    if op == "in" and isinstance(expected, list):
        norm_set = {e.strip().lower() if isinstance(e, str) else e for e in expected}
        if isinstance(actual, list):
            return any((a.strip().lower() if isinstance(a, str) else a) in norm_set for a in actual)
        return actual_norm in norm_set
    if op == "contains":
        if isinstance(actual, list):
            return expected in actual
        if isinstance(actual, str) and isinstance(expected, str):
            return expected_norm in actual_norm
    return False


def build_dynamic_questions_for_application(
    db: Session,
    profile: StudentProfile,
    application: Application,
) -> List[BuilderDynamicQuestionSchema]:
    if (
        db.query(ApplicationQuestionPrompt.id)
        .filter(ApplicationQuestionPrompt.question_key == "shared_first_gen_family_context")
        .first()
        is None
    ):
        seed_application_question_prompts(db)

    prompts = (
        db.query(ApplicationQuestionPrompt)
        .filter(
            or_(
                ApplicationQuestionPrompt.institution_id.is_(None),
                ApplicationQuestionPrompt.institution_id == application.institution_id,
            ),
            ApplicationQuestionPrompt.applicant_type.in_(["all", application.applicant_type]),
        )
        .order_by(
            ApplicationQuestionPrompt.scope.desc(),
            ApplicationQuestionPrompt.sort_order.asc(),
            ApplicationQuestionPrompt.created_at.asc(),
        )
        .all()
    )

    shared_resps = {
        r.question_key: r
        for r in db.query(StudentQuestionResponse)
        .filter(
            StudentQuestionResponse.profile_id == profile.id,
            StudentQuestionResponse.application_id.is_(None),
        )
        .all()
    }
    app_resps = {
        r.question_key: r
        for r in db.query(StudentQuestionResponse)
        .filter(
            StudentQuestionResponse.profile_id == profile.id,
            StudentQuestionResponse.application_id == application.id,
        )
        .all()
    }

    # First pass: determine effective value per question_key (respecting allow_reuse!)
    effective_values: Dict[str, Any] = {}
    resolved_rows: List[Tuple[ApplicationQuestionPrompt, Optional[str], Optional[Any], Optional[UUID], bool, bool, Optional[str]]] = []

    for p in prompts:
        app_r = app_resps.get(p.question_key)
        sh_r = shared_resps.get(p.question_key)
        can_reuse = bool(p.allow_reuse and p.scope == "shared")

        if app_r is not None:
            eff_txt = app_r.response_text
            eff_json = app_r.response_json
            doc_rec_id = app_r.document_record_id
            is_reused = bool(app_r.is_reused_from_shared)
        elif can_reuse and sh_r is not None:
            eff_txt = sh_r.response_text
            eff_json = sh_r.response_json
            doc_rec_id = sh_r.document_record_id
            is_reused = True
        else:
            # Never auto-reuse when allow_reuse is False or scope is institution_specific
            eff_txt = None
            eff_json = None
            doc_rec_id = None
            is_reused = False

        val_for_cond = eff_json if eff_json is not None else (str(doc_rec_id) if doc_rec_id else eff_txt)
        effective_values[p.question_key] = val_for_cond
        sh_preview = (sh_r.response_text[:140] if (sh_r and sh_r.response_text) else None) if can_reuse else None
        resolved_rows.append((p, eff_txt, eff_json, doc_rec_id, bool(sh_r and can_reuse), is_reused, sh_preview))

    # Second pass: evaluate conditional visibility and completion status
    output: List[BuilderDynamicQuestionSchema] = []
    for p, eff_txt, eff_json, doc_rec_id, has_sh, is_reused, sh_preview in resolved_rows:
        visible = evaluate_question_condition(p.conditional_rule, effective_values)
        has_answer = bool(
            (eff_txt is not None and str(eff_txt).strip() != "")
            or (eff_json is not None and eff_json != [] and eff_json != {})
            or doc_rec_id is not None
        )
        output.append(
            BuilderDynamicQuestionSchema(
                prompt_id=p.id,
                institution_id=p.institution_id,
                question_key=p.question_key,
                scope=p.scope,
                section_key=p.section_key or "university_questions",
                applicant_type=p.applicant_type,
                category=p.category,
                input_type=p.input_type,
                prompt_text=p.prompt_text,
                prompt_translations=p.prompt_translations or {},
                help_text=p.help_text,
                options_json=p.options_json if isinstance(p.options_json, list) else [],
                word_limit=p.word_limit,
                char_limit=p.char_limit,
                is_required=bool(p.is_required),
                allow_reuse=bool(p.allow_reuse and p.scope == "shared"),
                conditional_rule=p.conditional_rule,
                is_currently_visible=visible,
                verification_status=p.verification_status,
                source_url=p.source_url,
                effective_response_text=eff_txt,
                effective_response_json=eff_json,
                document_record_id=doc_rec_id,
                has_shared_saved_answer=has_sh,
                shared_answer_preview=sh_preview,
                is_reused_from_shared=is_reused,
                response_status="completed" if has_answer else "empty",
            )
        )
    return output


# ============================================================================
# 9-SECTION PATHWAY-SEPARATED APPLICATION VALIDATION (SECTIONS 6 & 12)
# ============================================================================

def validate_application_builder_state(
    db: Session,
    profile: StudentProfile,
    application: Application,
) -> BuilderValidationReport:
    from app.services.profile_completion_engine import is_application_snapshot_locked

    pathway = (application.applicant_type or "first_year").strip().lower()
    bdata = application.builder_data if isinstance(application.builder_data, dict) else {}
    snap_locked = is_application_snapshot_locked(application)
    frozen_snap = (
        application.profile_snapshot
        if (snap_locked and isinstance(application.profile_snapshot, dict) and application.profile_snapshot)
        else None
    )
    snap_personal = (frozen_snap.get("personal_info") or {}) if frozen_snap else {}
    snap_fy = (frozen_snap.get("first_year_education") or {}) if frozen_snap else {}
    snap_tr = (frozen_snap.get("transfer_education") or {}) if frozen_snap else {}
    snap_ac = (frozen_snap.get("academic_interests") or {}) if frozen_snap else {}

    personal_override = bdata.get("personal_info") or {}
    academic_override = bdata.get("academic_interests") or {}

    blocking: List[BuilderValidationIssue] = []
    warnings: List[BuilderValidationIssue] = []
    section_status: Dict[str, str] = {}

    # Section 1: Personal Information
    first_name = (
        personal_override.get("first_name")
        or (snap_personal.get("first_name") if frozen_snap else profile.first_name)
        or ""
    ).strip()
    last_name = (
        personal_override.get("last_name")
        or (snap_personal.get("last_name") if frozen_snap else profile.last_name)
        or ""
    ).strip()
    citizenship = (
        personal_override.get("country_code")
        or (snap_personal.get("country_code") if frozen_snap else profile.country_code)
        or ""
    ).strip()
    residence = (
        personal_override.get("country_of_residence")
        or (snap_personal.get("country_of_residence") if frozen_snap else profile.country_of_residence)
        or ""
    ).strip()
    dob = (
        personal_override.get("date_of_birth")
        or (
            snap_personal.get("date_of_birth")
            if frozen_snap
            else (profile.date_of_birth.isoformat() if profile.date_of_birth else "")
        )
        or ""
    )
    city = (
        personal_override.get("city")
        or (snap_personal.get("city") if frozen_snap else profile.city)
        or ""
    ).strip()

    s1_issues = 0
    if not first_name or not last_name:
        blocking.append(BuilderValidationIssue(section="personal_info", field="legal_name", message="Legal first and last name are required."))
        s1_issues += 1
    if not citizenship or not residence:
        blocking.append(BuilderValidationIssue(section="personal_info", field="citizenship_residence", message="Country of citizenship and country of residence are required."))
        s1_issues += 1
    if not dob:
        warnings.append(BuilderValidationIssue(section="personal_info", field="date_of_birth", severity="warning", message="Date of birth is recommended before final submission."))
    if not city:
        warnings.append(BuilderValidationIssue(section="personal_info", field="mailing_address", severity="warning", message="Current city / mailing address has not been added yet."))
    section_status["personal_info"] = "completed" if s1_issues == 0 else "incomplete"

    # Section 2: Pathway-Separated Educational History (First-Year vs Transfer)
    s2_issues = 0
    if pathway == "first_year":
        fy = db.query(FirstYearProfile).filter(FirstYearProfile.profile_id == profile.id).first()
        sec_enrs = [e for e in (profile.enrollments or []) if e.enrollment_type in ("secondary", "high_school")]
        fy_override = bdata.get("first_year_education") or {}
        school_name = (
            fy_override.get("secondary_school_name")
            or (
                snap_fy.get("secondary_school_name")
                if frozen_snap
                else (fy.secondary_school_name if fy else None)
            )
            or (sec_enrs[0].institution_name_manual if (not frozen_snap and sec_enrs) else "")
            or ""
        ).strip()
        curriculum = (
            fy_override.get("high_school_curriculum")
            or (
                snap_fy.get("high_school_curriculum")
                if frozen_snap
                else (fy.high_school_curriculum if fy else None)
            )
            or (sec_enrs[0].degree_type if (not frozen_snap and sec_enrs) else "")
            or ""
        ).strip()
        if not school_name:
            blocking.append(
                BuilderValidationIssue(
                    section="educational_history",
                    field="secondary_school_name",
                    message="First-Year Educational History requires your secondary / high school name.",
                )
            )
            s2_issues += 1
        if not curriculum:
            warnings.append(
                BuilderValidationIssue(
                    section="educational_history",
                    field="high_school_curriculum",
                    severity="warning",
                    message="Specify your secondary curriculum or national examination system (e.g., Baccalauréat, IB, High School Diploma).",
                )
            )
    else:
        tp = db.query(TransferProfile).filter(TransferProfile.profile_id == profile.id).first()
        col_enrs = [e for e in (profile.enrollments or []) if e.enrollment_type in ("community_college", "undergraduate", "technical_college", "university")]
        tr_override = bdata.get("transfer_education") or {}
        snap_tr_insts = (snap_tr.get("institutions") or []) if frozen_snap else []
        college_name = (
            tr_override.get("current_institution_name")
            or (
                (snap_tr.get("current_institution_name") or (snap_tr_insts[0].get("institution_name") if snap_tr_insts else None))
                if frozen_snap
                else (tp.current_institution_name if tp else None)
            )
            or (col_enrs[0].institution_name_manual if (not frozen_snap and col_enrs) else "")
            or ""
        ).strip()
        credits_val = (
            tr_override.get("earned_credits")
            if tr_override.get("earned_credits") is not None
            else (
                snap_tr.get("earned_credits")
                if frozen_snap
                else (float(tp.earned_credits) if (tp and tp.earned_credits is not None) else None)
            )
        )
        if not college_name:
            blocking.append(
                BuilderValidationIssue(
                    section="educational_history",
                    field="current_institution_name",
                    message="Transfer Educational History requires your current or previous college/university.",
                )
            )
            s2_issues += 1
        if credits_val is None:
            warnings.append(
                BuilderValidationIssue(
                    section="educational_history",
                    field="earned_credits",
                    severity="warning",
                    message="Enter your earned college credits for transfer eligibility verification.",
                )
            )
        from app.services.profile_completion_engine import resolve_transfer_coursework_status

        total_tr_courses = (
            sum(len(e.get("courses") or []) for e in (snap_tr.get("college_enrollments") or []))
            if frozen_snap
            else sum(len(e.courses or []) for e in col_enrs)
        )
        cw_state = (
            (snap_tr.get("coursework_entry_status") or "not_entered")
            if frozen_snap
            else resolve_transfer_coursework_status(tp, total_tr_courses)
        )
        if cw_state in ("not_entered", "intentionally_deferred", "unavailable") and total_tr_courses == 0:
            warnings.append(
                BuilderValidationIssue(
                    section="educational_history",
                    field="coursework_entry_status",
                    severity="warning",
                    message=(
                        "Coursework entry is deferred/unavailable: transfer credit evaluation and course-dependent "
                        "transfer requirements remain pending until your college courses or official transcript are provided."
                    ),
                )
            )
    section_status["educational_history"] = "completed" if s2_issues == 0 else "incomplete"

    # Section 3: Academic Interests
    major = (
        academic_override.get("intended_major")
        or application.intended_major
        or (snap_ac.get("intended_major") if frozen_snap else profile.intended_major)
        or ""
    ).strip()
    term = (
        academic_override.get("intended_term")
        or application.intended_term
        or (snap_ac.get("intended_enrollment_term") if frozen_snap else profile.intended_enrollment_term)
        or ""
    ).strip()
    s3_issues = 0
    if not major:
        blocking.append(BuilderValidationIssue(section="academic_interests", field="intended_major", message="Intended major / academic program is required."))
        s3_issues += 1
    if not term:
        blocking.append(BuilderValidationIssue(section="academic_interests", field="intended_term", message="Intended entry term is required."))
        s3_issues += 1
    section_status["academic_interests"] = "completed" if s3_issues == 0 else "incomplete"

    # Section 4: Activities & Experience
    acts = list((frozen_snap.get("activities") or []) if frozen_snap else (profile.extracurriculars or []))
    if len(acts) == 0:
        warnings.append(
            BuilderValidationIssue(
                section="activities",
                field="extracurriculars",
                severity="warning",
                message="No extracurricular activities, leadership, work, or community experience recorded yet.",
            )
        )
    section_status["activities"] = "completed" if len(acts) > 0 else "attention"

    # Section 5: Essays & Written Responses
    essays = (
        db.query(StudentEssay)
        .filter(
            StudentEssay.profile_id == profile.id,
            or_(StudentEssay.application_id == application.id, StudentEssay.application_id.is_(None)),
        )
        .all()
    )
    valid_essays = [
        e
        for e in essays
        if (e.word_count or 0) > 0
        and not (e.word_limit and e.word_count > e.word_limit)
        and not (e.char_limit and e.char_count > e.char_limit)
    ]
    s5_issues = 0
    if len(valid_essays) == 0:
        blocking.append(
            BuilderValidationIssue(
                section="essays",
                field="primary_essay",
                message="At least one completed essay or personal/transfer statement within word limits is required.",
            )
        )
        s5_issues += 1
    for e in essays:
        if e.word_limit and e.word_count > e.word_limit:
            blocking.append(
                BuilderValidationIssue(
                    section="essays",
                    field=f"essay_{e.id}",
                    message=f"Essay '{e.title}' exceeds its {e.word_limit}-word limit ({e.word_count} words).",
                )
            )
            s5_issues += 1
    section_status["essays"] = "completed" if s5_issues == 0 else "incomplete"

    # Section 6: Recommendations
    app_recs = (
        db.query(ApplicationRecommendation)
        .filter(ApplicationRecommendation.application_id == application.id)
        .all()
    )
    req_rec_items = [
        r for r in (application.requirements_status or [])
        if "recommend" in (r.title or "").lower() and r.importance == "required" and r.status not in ("waived", "not_applicable")
    ]
    if req_rec_items and len(app_recs) == 0:
        warnings.append(
            BuilderValidationIssue(
                section="recommendations",
                field="recommenders",
                severity="warning",
                message="This institution lists recommendations; invite at least one recommender or confirm external submission.",
            )
        )
    section_status["recommendations"] = "completed" if (len(app_recs) > 0 or not req_rec_items) else "attention"

    # Section 7: Documents
    doc_links = (
        db.query(ApplicationDocumentLink)
        .filter(ApplicationDocumentLink.application_id == application.id)
        .all()
    )
    vault_attachments = (
        db.query(ApplicationVaultDocument)
        .filter(ApplicationVaultDocument.application_id == application.id)
        .all()
    )
    doc_records = (
        db.query(StudentDocumentRecord)
        .filter(StudentDocumentRecord.profile_id == profile.id)
        .all()
    )
    if len(doc_links) == 0 and len(vault_attachments) == 0 and len(doc_records) == 0:
        warnings.append(
            BuilderValidationIssue(
                section="documents",
                field="transcripts",
                severity="warning",
                message="Attach your required documents from the Document Vault or add a transcript checklist record.",
            )
        )
    section_status["documents"] = (
        "completed"
        if (len(doc_links) > 0 or len(vault_attachments) > 0 or len(doc_records) > 0)
        else "attention"
    )

    # Section 8: Dynamic University-Specific & Shared Questions (Conditional-Aware)
    questions = build_dynamic_questions_for_application(db, profile, application)
    s8_issues = 0
    for q in questions:
        if not q.is_currently_visible:
            continue
        if q.is_required and q.response_status != "completed":
            blocking.append(
                BuilderValidationIssue(
                    section="university_questions",
                    field=q.question_key,
                    message=f"Required question incomplete: {q.prompt_text[:95]}",
                )
            )
            s8_issues += 1
        elif q.input_type == "number" and q.effective_response_text:
            try:
                float(str(q.effective_response_text).strip())
            except ValueError:
                blocking.append(
                    BuilderValidationIssue(
                        section="university_questions",
                        field=q.question_key,
                        message=f"Question '{q.question_key}' requires a valid numeric value.",
                    )
                )
                s8_issues += 1
        elif q.word_limit and q.effective_response_text:
            wc = len(str(q.effective_response_text).split())
            if wc > q.word_limit:
                blocking.append(
                    BuilderValidationIssue(
                        section="university_questions",
                        field=q.question_key,
                        message=f"Response for '{q.question_key}' exceeds {q.word_limit}-word limit ({wc} words).",
                    )
                )
                s8_issues += 1
    section_status["university_questions"] = "completed" if s8_issues == 0 else "incomplete"

    # Section 9: Review & Explicit Student Attestation
    confirmed_review = application.student_confirmed_review_at is not None
    section_status["review_and_confirm"] = "completed" if (len(blocking) == 0 and confirmed_review) else "incomplete"

    completed_sections = sum(1 for st in section_status.values() if st == "completed")
    completion_pct = int(round((completed_sections / max(1, len(section_status))) * 100))
    is_valid_for_review = len(blocking) == 0
    is_ready_to_submit = is_valid_for_review and confirmed_review

    return BuilderValidationReport(
        application_id=application.id,
        applicant_type=pathway,
        is_valid_for_review=is_valid_for_review,
        is_ready_to_submit=is_ready_to_submit,
        student_confirmed_review=confirmed_review,
        completion_pct=completion_pct,
        section_status=section_status,
        blocking_issues=blocking,
        warnings=warnings,
    )


# ============================================================================
# UNIVERSITY INTEGRATION DIRECTORY & AUTHORIZATION CHECKS (PART D)
# ============================================================================

CURATED_RESEARCH_INTEGRATIONS: List[Dict[str, Any]] = [
    {
        "official_name": "Harvard University",
        "submission_method": "external_portal",
        "integration_provider": "common_app_or_coalition_external",
        "integration_status": "not_integrated",
        "authorization_status": "none",
        "official_source_name": "Harvard College Admissions",
        "official_source_url": "https://college.harvard.edu/admissions/apply",
        "notes": "No direct UniGlobe API agreement is active; students prepare full drafts in UniGlobe and submit via Harvard's official Common App / Coalition portal.",
    },
    {
        "official_name": "University of California-Berkeley",
        "submission_method": "external_portal",
        "integration_provider": "uc_application_external",
        "integration_status": "not_integrated",
        "authorization_status": "none",
        "official_source_name": "UC Berkeley Office of Undergraduate Admissions",
        "official_source_url": "https://apply.universityofcalifornia.edu/",
        "notes": "University of California uses the official UC Application portal; direct API transmission is not enabled without UC Office of the President authorization.",
    },
    {
        "official_name": "McGill University",
        "submission_method": "external_portal",
        "integration_provider": "mcgill_slate_external",
        "integration_status": "researching",
        "authorization_status": "partnership_inquiry",
        "official_source_name": "McGill Undergraduate Admissions",
        "official_source_url": "https://www.mcgill.ca/undergraduate-admissions/apply",
        "notes": "Partnership research entry only — direct native submission disabled pending institutional agreement.",
    },
    {
        "official_name": "University of Oxford",
        "submission_method": "external_portal",
        "integration_provider": "ucas_external",
        "integration_status": "not_integrated",
        "authorization_status": "none",
        "supported_applicant_pathways": ["first_year"],
        "official_source_name": "UCAS / University of Oxford",
        "official_source_url": "https://www.ox.ac.uk/admissions/undergraduate/applying-to-oxford",
        "notes": "UK undergraduate applications are submitted externally via UCAS.",
    },
    {
        "official_name": "Université de Montréal",
        "submission_method": "external_portal",
        "integration_provider": "udem_admission_external",
        "integration_status": "researching",
        "authorization_status": "partnership_inquiry",
        "official_source_name": "Admission Université de Montréal",
        "official_source_url": "https://admission.umontreal.ca/",
        "notes": "Francophone international admission research entry; external official portal handoff active.",
    },
    {
        "official_name": "Sorbonne Université",
        "submission_method": "external_portal",
        "integration_provider": "etudes_en_france_or_parcoursup_external",
        "integration_status": "not_integrated",
        "authorization_status": "none",
        "official_source_name": "Sorbonne Université / Campus France",
        "official_source_url": "https://www.sorbonne-universite.fr/formation/candidature-et-inscription",
        "notes": "Uses Parcoursup / Études en France / eCandidat depending on citizenship and residence.",
    },
]


def ensure_integration_registry_seeded(db: Session) -> None:
    if db.query(UniversitySubmissionIntegration.id).limit(1).first() is not None:
        return
    for spec in CURATED_RESEARCH_INTEGRATIONS:
        inst = (
            db.query(Institution)
            .filter(Institution.official_name.ilike(spec["official_name"]))
            .first()
        )
        if not inst:
            continue
        db.add(
            UniversitySubmissionIntegration(
                institution_id=inst.id,
                official_institution_name=inst.official_name,
                supported_applicant_pathways=spec.get("supported_applicant_pathways", ["first_year", "transfer"]),
                submission_method=spec["submission_method"],
                integration_provider=spec["integration_provider"],
                integration_status=spec["integration_status"],
                official_source_name=spec.get("official_source_name"),
                official_source_url=spec.get("official_source_url"),
                authorization_status=spec["authorization_status"],
                supported_application_fields=["personal_info", "educational_history", "academic_interests", "activities", "essays", "questions"],
                supported_attachments=["transcripts", "syllabi", "recommendations"],
                supports_status_tracking=False,
                supports_cancellation=False,
                last_verified_at=datetime.now(timezone.utc),
                notes=spec.get("notes"),
            )
        )
    db.commit()


def is_direct_native_submission_authorized(
    integration: Optional[UniversitySubmissionIntegration],
    applicant_type: str,
) -> Tuple[bool, Optional[str], Optional[str]]:
    """
    Returns `(authorized, error_classification, reason)`.
    Strictly enforces Section 8, 10, & 13 rules:
    - Only `approved` or `active` integrations may submit natively.
    - `temporarily_unavailable` fails with `provider_unavailable`.
    - Requires documented `authorization_reference`, valid `authorization_status`,
      pathway support, and configured environment variable credential.
    """
    if integration is None:
        return (
            False,
            "missing_authorization",
            "Institution is not registered for direct native submission; use External Portal Handoff.",
        )

    if integration.submission_method == "external_portal":
        return (
            False,
            "missing_authorization",
            "Institution accepts applications via its official external portal only.",
        )

    if integration.integration_status == "temporarily_unavailable":
        return (
            False,
            "provider_unavailable",
            f"Direct integration for {integration.official_institution_name} is temporarily unavailable. Your draft is safe; retry later or use the official external portal.",
        )

    if integration.integration_status not in ("approved", "active"):
        return (
            False,
            "missing_authorization",
            f"Integration status is '{integration.integration_status}'. Only 'approved' or 'active' institutional integrations may transmit applications.",
        )

    supported_pws = integration.supported_applicant_pathways or []
    if applicant_type not in supported_pws:
        return (
            False,
            "missing_authorization",
            f"Institutional integration does not authorize the '{applicant_type}' pathway.",
        )

    env_name = (settings.ENVIRONMENT or "development").strip().lower()
    allowed_auth_states = (
        {"authorized_production"}
        if env_name in ("production", "prod", "staging")
        else {"authorized_production", "authorized_sandbox"}
    )
    if integration.authorization_status not in allowed_auth_states or not (integration.authorization_reference or "").strip():
        return (
            False,
            "missing_authorization",
            "Documented institutional authorization reference is missing or not approved for this environment.",
        )

    cred_key = (integration.credential_env_key or "").strip()
    if not cred_key or not os.environ.get(cred_key):
        return (
            False,
            "missing_authorization",
            "Provider API credential is not configured in secure environment storage.",
        )

    if not (integration.endpoint_url or "").strip():
        return (
            False,
            "provider_unavailable",
            "Authorized provider endpoint URL is not configured.",
        )

    return True, None, None


def serialize_integration_record(
    inst: Institution,
    integration: Optional[UniversitySubmissionIntegration],
) -> UniversityIntegrationSchema:
    if integration is None:
        pws = []
        if inst.accepts_first_year:
            pws.append("first_year")
        if inst.accepts_transfer:
            pws.append("transfer")
        return UniversityIntegrationSchema(
            id=None,
            institution_id=inst.id,
            official_institution_name=inst.official_name,
            country_code=(inst.country_code or "").strip(),
            supported_applicant_pathways=pws or ["first_year", "transfer"],
            submission_method="external_portal",
            integration_provider="external_portal",
            integration_status="not_integrated",
            official_source_name=inst.primary_source or "Official Institution Record",
            official_source_url=inst.admissions_website or inst.official_website,
            authorization_status="none",
            authorization_reference=None,
            has_configured_credentials=False,
            direct_native_submission_enabled=False,
            last_verified_at=inst.last_verified_at,
            supported_application_fields=[],
            supported_attachments=[],
            supports_status_tracking=False,
            supports_cancellation=False,
            notes="No direct native submission agreement is active. Complete your full draft in UniGlobe and use Official External Portal Handoff.",
        )

    cred_present = bool(integration.credential_env_key and os.environ.get(integration.credential_env_key))
    ok_fy, _, _ = is_direct_native_submission_authorized(integration, "first_year")
    ok_tr, _, _ = is_direct_native_submission_authorized(integration, "transfer")
    return UniversityIntegrationSchema(
        id=integration.id,
        institution_id=inst.id,
        official_institution_name=integration.official_institution_name or inst.official_name,
        country_code=(inst.country_code or "").strip(),
        supported_applicant_pathways=integration.supported_applicant_pathways or [],
        submission_method=integration.submission_method,
        integration_provider=integration.integration_provider,
        integration_status=integration.integration_status,
        official_source_name=integration.official_source_name,
        official_source_url=integration.official_source_url,
        authorization_status=integration.authorization_status,
        authorization_reference=integration.authorization_reference,
        has_configured_credentials=cred_present,
        direct_native_submission_enabled=bool(ok_fy or ok_tr),
        last_verified_at=integration.last_verified_at,
        supported_application_fields=integration.supported_application_fields or [],
        supported_attachments=integration.supported_attachments or [],
        supports_status_tracking=bool(integration.supports_status_tracking),
        supports_cancellation=bool(integration.supports_cancellation),
        notes=integration.notes,
    )


# ============================================================================
# PROVIDER-INDEPENDENT SUBMISSION ENGINE & ADAPTERS (PART C)
# ============================================================================

# Pluggable transport hook for deterministic integration testing (never enabled for real catalog schools without explicit authorization)
ProviderTransportFn = Callable[[str, Dict[str, Any], Dict[str, str]], Tuple[int, Dict[str, Any]]]
_CUSTOM_PROVIDER_TRANSPORT: Optional[ProviderTransportFn] = None


def set_provider_transport_for_testing(fn: Optional[ProviderTransportFn]) -> None:
    global _CUSTOM_PROVIDER_TRANSPORT
    _CUSTOM_PROVIDER_TRANSPORT = fn


@dataclass
class SubmissionContext:
    db: Session
    user: User
    profile: StudentProfile
    application: Application
    institution: Institution
    integration: Optional[UniversitySubmissionIntegration]
    idempotency_key: str
    consent_confirmed: bool


@dataclass
class PreparedSubmissionPackage:
    payload: Dict[str, Any]
    payload_sha256: str
    sections_summary: Dict[str, Any]
    reentry_fields_required: List[str] = field(default_factory=list)
    external_portal_url: Optional[str] = None


@dataclass
class ProviderSubmissionOutcome:
    submitted_natively: bool
    external_handoff_only: bool
    result_status: str  # succeeded | external_handoff_ready | timed_out_pending_verification | failed
    application_status: str
    provider_reference: Optional[str] = None
    error_classification: Optional[str] = None
    error_message: Optional[str] = None
    confirmation_details: Dict[str, Any] = field(default_factory=dict)


class ApplicationSubmissionProvider(ABC):
    """Documented provider-independent submission adapter contract (Section 7)."""

    provider_category: str = "external_portal"

    def validate_application(self, ctx: SubmissionContext) -> BuilderValidationReport:
        return validate_application_builder_state(ctx.db, ctx.profile, ctx.application)

    def prepare_submission(self, ctx: SubmissionContext) -> PreparedSubmissionPackage:
        questions = build_dynamic_questions_for_application(ctx.db, ctx.profile, ctx.application)
        visible_questions = [
            {
                "question_key": q.question_key,
                "prompt_text": q.prompt_text,
                "response_text": q.effective_response_text,
                "response_json": q.effective_response_json,
                "document_record_id": str(q.document_record_id) if q.document_record_id else None,
            }
            for q in questions
            if q.is_currently_visible
        ]
        essays = (
            ctx.db.query(StudentEssay)
            .filter(
                StudentEssay.profile_id == ctx.profile.id,
                or_(StudentEssay.application_id == ctx.application.id, StudentEssay.application_id.is_(None)),
            )
            .all()
        )
        recs = (
            ctx.db.query(ApplicationRecommendation)
            .filter(ApplicationRecommendation.application_id == ctx.application.id)
            .all()
        )
        docs = (
            ctx.db.query(ApplicationDocumentLink)
            .filter(ApplicationDocumentLink.application_id == ctx.application.id)
            .all()
        )

        bdata = ctx.application.builder_data if isinstance(ctx.application.builder_data, dict) else {}
        pathway = ctx.application.applicant_type

        if pathway == "first_year":
            fy = ctx.db.query(FirstYearProfile).filter(FirstYearProfile.profile_id == ctx.profile.id).first()
            edu_block = {
                "pathway": "first_year",
                "secondary_school_name": (bdata.get("first_year_education") or {}).get("secondary_school_name")
                or (fy.secondary_school_name if fy else None),
                "secondary_school_country": (fy.secondary_school_country if fy else None),
                "high_school_curriculum": (fy.high_school_curriculum if fy else None),
                "examination_system": (fy.examination_system if fy else None),
                "secondary_gpa": float(fy.secondary_gpa) if (fy and fy.secondary_gpa is not None) else None,
                "secondary_gpa_scale": float(fy.secondary_gpa_scale) if (fy and fy.secondary_gpa_scale is not None) else None,
            }
        else:
            tp = ctx.db.query(TransferProfile).filter(TransferProfile.profile_id == ctx.profile.id).first()
            edu_block = {
                "pathway": "transfer",
                "current_institution_name": (bdata.get("transfer_education") or {}).get("current_institution_name")
                or (tp.current_institution_name if tp else None),
                "current_institution_country": (tp.current_institution_country if tp else None),
                "cumulative_college_gpa": float(tp.cumulative_college_gpa) if (tp and tp.cumulative_college_gpa is not None) else None,
                "gpa_scale": float(tp.gpa_scale) if (tp and tp.gpa_scale is not None) else None,
                "earned_credits": float(tp.earned_credits) if (tp and tp.earned_credits is not None) else None,
                "credit_system": tp.credit_system if tp else "semester_hours",
            }

        # Sanitized submission payload snapshot (never includes passwords, tokens, or raw confidential letters)
        payload = {
            "application_id": str(ctx.application.id),
            "institution_id": str(ctx.institution.id),
            "institution_name": ctx.institution.official_name,
            "applicant_type": pathway,
            "personal_info": {
                "first_name": ctx.profile.first_name,
                "last_name": ctx.profile.last_name,
                "preferred_first_name": ctx.profile.preferred_first_name,
                "citizenship_country": (ctx.profile.country_code or "").strip(),
                "country_of_residence": (ctx.profile.country_of_residence or "").strip(),
                "city": ctx.profile.city,
            },
            "educational_history": edu_block,
            "academic_interests": {
                "intended_major": ctx.application.intended_major or ctx.profile.intended_major,
                "intended_term": ctx.application.intended_term or ctx.profile.intended_enrollment_term,
                "degree_level": ctx.profile.intended_degree_level or "bachelors",
            },
            "activities_count": len(ctx.profile.extracurriculars or []),
            "essays": [
                {"id": str(e.id), "title": e.title, "essay_type": e.essay_type, "word_count": e.word_count}
                for e in essays
                if (e.word_count or 0) > 0
            ],
            "recommendations": [
                {
                    "id": str(r.id),
                    "role": r.requirement_role,
                    "status": r.status,
                    "is_confidential": bool(r.is_confidential),
                    "submitted_via_uniglobe": bool(r.submitted_via_uniglobe),
                }
                for r in recs
            ],
            "linked_documents_count": len(docs),
            "dynamic_questions": visible_questions,
        }
        canonical = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
        digest = hashlib.sha256(canonical).hexdigest()

        sections_summary = {
            "applicant_pathway": pathway,
            "intended_major": payload["academic_interests"]["intended_major"],
            "intended_term": payload["academic_interests"]["intended_term"],
            "essays_included": len(payload["essays"]),
            "questions_answered": len(visible_questions),
            "recommendations_tracked": len(recs),
            "documents_linked": len(docs),
        }

        routing = resolve_institution_routing(ctx.db, ctx.institution, pathway)
        ext_url = (
            routing["verified_routes"][0].official_url
            if routing.get("verified_routes")
            else (routing.get("admissions_website") or routing.get("official_website"))
        )
        reentry = [
            "Personal & demographic details on the university's official application account",
            (
                "Secondary school transcript & examination records"
                if pathway == "first_year"
                else "Official college transcripts & course descriptions/syllabi for credit evaluation"
            ),
            f"Prepared essays ({len(payload['essays'])}) and university-specific responses ({len(visible_questions)})",
            "Official test scores & confidential recommender submissions per institutional instructions",
        ]
        return PreparedSubmissionPackage(
            payload=payload,
            payload_sha256=digest,
            sections_summary=sections_summary,
            reentry_fields_required=reentry,
            external_portal_url=ext_url,
        )

    @abstractmethod
    def submit_application(
        self,
        ctx: SubmissionContext,
        prepared: PreparedSubmissionPackage,
    ) -> ProviderSubmissionOutcome:
        raise NotImplementedError

    def get_submission_status(
        self,
        db: Session,
        application: Application,
        latest_attempt: Optional[ApplicationSubmissionAttempt],
    ) -> Dict[str, Any]:
        return {
            "application_id": str(application.id),
            "application_status": application.status,
            "status_display_label": get_status_display_label(application.status),
            "provider_category": self.provider_category,
            "submission_reference_id": application.submission_reference_id,
            "latest_attempt_status": latest_attempt.result_status if latest_attempt else None,
            "error_classification": latest_attempt.error_classification if latest_attempt else None,
        }

    def get_submission_receipt(
        self,
        db: Session,
        application: Application,
    ) -> Optional[ApplicationSubmissionReceipt]:
        return (
            db.query(ApplicationSubmissionReceipt)
            .filter(ApplicationSubmissionReceipt.application_id == application.id)
            .order_by(ApplicationSubmissionReceipt.issued_at.desc())
            .first()
        )

    def cancel_submission(
        self,
        db: Session,
        application: Application,
        actor_user: User,
        reason: Optional[str] = None,
    ) -> Dict[str, Any]:
        record_status_transition(
            db=db,
            app=application,
            to_status="withdrawn",
            actor_user_id=actor_user.id,
            actor_role=actor_user.role or "student",
            reason=reason or "Application withdrawn by student",
            metadata={"provider_category": self.provider_category},
        )
        db.commit()
        return {
            "application_id": str(application.id),
            "status": application.status,
            "status_display_label": get_status_display_label(application.status),
        }


class _AuthorizedDirectBaseProvider(ApplicationSubmissionProvider):
    """
    Shared HTTPS + SSRF-guarded + Idempotent transmission logic for authorized providers:
    - `native_api`
    - `authorized_institution_integration`
    - `approved_application_network`
    - `institution_approved_secure_handoff`
    """

    def submit_application(
        self,
        ctx: SubmissionContext,
        prepared: PreparedSubmissionPackage,
    ) -> ProviderSubmissionOutcome:
        ok, err_code, reason = is_direct_native_submission_authorized(
            ctx.integration,
            ctx.application.applicant_type,
        )
        if not ok or ctx.integration is None:
            return ProviderSubmissionOutcome(
                submitted_natively=False,
                external_handoff_only=False,
                result_status="failed",
                application_status="submission_failed",
                error_classification=err_code or "missing_authorization",
                error_message=reason or "Direct submission authorization missing.",
            )

        endpoint = (ctx.integration.endpoint_url or "").strip()
        url_check = validate_routing_url(endpoint)
        parsed_ep = urlparse(endpoint)
        if not url_check.get("valid") or not url_check.get("scheme_secure") or not parsed_ep.hostname:
            return ProviderSubmissionOutcome(
                submitted_natively=False,
                external_handoff_only=False,
                result_status="failed",
                application_status="submission_failed",
                error_classification="provider_unavailable",
                error_message=f"Endpoint failed outbound HTTPS security policy: {url_check.get('reason') or 'HTTPS required'}",
            )
        if _CUSTOM_PROVIDER_TRANSPORT is None:
            try:
                _resolve_and_validate_public_ips(parsed_ep.hostname, parsed_ep.port or 443)
            except (OSError, ValueError) as exc:
                return ProviderSubmissionOutcome(
                    submitted_natively=False,
                    external_handoff_only=False,
                    result_status="failed",
                    application_status="submission_failed",
                    error_classification="provider_unavailable",
                    error_message=f"Endpoint failed outbound public-IP SSRF policy: {exc}",
                )

        api_secret = os.environ.get(ctx.integration.credential_env_key or "", "")
        headers = {
            "Authorization": f"Bearer {api_secret}",
            "Content-Type": "application/json",
            "Idempotency-Key": ctx.idempotency_key,
            "X-UniGlobe-Application-ID": str(ctx.application.id),
            "X-UniGlobe-Pathway": ctx.application.applicant_type,
            "X-UniGlobe-Payload-SHA256": prepared.payload_sha256,
        }

        try:
            if _CUSTOM_PROVIDER_TRANSPORT is not None:
                http_status, resp_body = _CUSTOM_PROVIDER_TRANSPORT(endpoint, prepared.payload, headers)
            else:
                with httpx.Client(timeout=12.0, follow_redirects=False) as client:
                    resp = client.post(endpoint, json=prepared.payload, headers=headers)
                    http_status = resp.status_code
                    resp_body = resp.json() if resp.content else {}
        except (httpx.TimeoutException, TimeoutError):
            # Section 8 critical rule: NEVER assume a timed-out request failed without checking receiving system!
            return ProviderSubmissionOutcome(
                submitted_natively=False,
                external_handoff_only=False,
                result_status="timed_out_pending_verification",
                application_status="submitting",
                error_classification="timeout_status_unknown",
                error_message=(
                    "Transmission to the authorized institutional endpoint timed out before confirmation was received. "
                    "UniGlobe has locked duplicate submission while awaiting status reconciliation from the receiving system."
                ),
                confirmation_details={"reconciliation_required": True},
            )
        except Exception:
            return ProviderSubmissionOutcome(
                submitted_natively=False,
                external_handoff_only=False,
                result_status="failed",
                application_status="submission_failed",
                error_classification="provider_unavailable",
                error_message="Authorized institutional endpoint could not be reached safely.",
            )

        if 200 <= http_status < 300:
            ext_ref = str(
                resp_body.get("submission_reference")
                or resp_body.get("confirmation_id")
                or f"UG-{ctx.institution.country_code.strip()}-{uuid.uuid4().hex[:10].upper()}"
            )
            confirmed_by_inst = bool(resp_body.get("institution_confirmed") is True)
            next_app_status = "submission_confirmed" if confirmed_by_inst else "submitted_through_uniglobe"
            return ProviderSubmissionOutcome(
                submitted_natively=True,
                external_handoff_only=False,
                result_status="succeeded",
                application_status=next_app_status,
                provider_reference=ext_ref,
                confirmation_details={
                    "http_status": http_status,
                    "provider": ctx.integration.integration_provider,
                    "authorization_reference": ctx.integration.authorization_reference,
                    "institution_confirmed": confirmed_by_inst,
                    "received_at": resp_body.get("received_at") or datetime.now(timezone.utc).isoformat(),
                },
            )

        if http_status in (502, 503, 504):
            return ProviderSubmissionOutcome(
                submitted_natively=False,
                external_handoff_only=False,
                result_status="failed",
                application_status="submission_failed",
                error_classification="provider_unavailable",
                error_message=f"Institutional submission service returned HTTP {http_status} (temporarily unavailable).",
            )

        return ProviderSubmissionOutcome(
            submitted_natively=False,
            external_handoff_only=False,
            result_status="failed",
            application_status="submission_failed",
            error_classification="upstream_error",
            error_message=str(resp_body.get("detail") or f"Institutional endpoint rejected submission (HTTP {http_status}).")[:300],
        )


class NativeApiSubmissionProvider(_AuthorizedDirectBaseProvider):
    provider_category = "native_api"


class AuthorizedInstitutionIntegrationProvider(_AuthorizedDirectBaseProvider):
    provider_category = "authorized_institution_integration"


class ApprovedApplicationNetworkProvider(_AuthorizedDirectBaseProvider):
    provider_category = "approved_application_network"


class InstitutionApprovedSecureHandoffProvider(_AuthorizedDirectBaseProvider):
    provider_category = "institution_approved_secure_handoff"


class ExternalPortalFallbackProvider(ApplicationSubmissionProvider):
    """
    Section 9 — Honest External Portal Fallback Provider.
    Preserves the completed UniGlobe application, prepares an itemized external handoff receipt
    listing fields to re-enter, and NEVER labels an external portal handoff as a university submission.
    """

    provider_category = "external_portal"

    def submit_application(
        self,
        ctx: SubmissionContext,
        prepared: PreparedSubmissionPackage,
    ) -> ProviderSubmissionOutcome:
        return ProviderSubmissionOutcome(
            submitted_natively=False,
            external_handoff_only=True,
            result_status="external_handoff_ready",
            application_status="ready_to_submit",
            provider_reference=None,
            confirmation_details={
                "handoff_mode": "external_official_portal",
                "external_portal_url": prepared.external_portal_url,
                "honesty_notice": (
                    "This university does not yet have an active direct UniGlobe submission integration. "
                    "Your complete application package is saved in UniGlobe and ready for official external portal handoff."
                ),
            },
        )


_PROVIDERS_BY_CATEGORY: Dict[str, ApplicationSubmissionProvider] = {
    "native_api": NativeApiSubmissionProvider(),
    "authorized_institution_integration": AuthorizedInstitutionIntegrationProvider(),
    "approved_application_network": ApprovedApplicationNetworkProvider(),
    "institution_approved_secure_handoff": InstitutionApprovedSecureHandoffProvider(),
    "external_portal": ExternalPortalFallbackProvider(),
}


def get_submission_provider(category: Optional[str]) -> ApplicationSubmissionProvider:
    cat = (category or "external_portal").strip().lower()
    return _PROVIDERS_BY_CATEGORY.get(cat, _PROVIDERS_BY_CATEGORY["external_portal"])
