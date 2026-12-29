from datetime import date, datetime, timedelta, timezone
import hashlib
import math
import secrets
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_effective_student_pathway
from app.config import settings
from app.core.security_logging import log_security_event
from app.database import SessionLocal, get_db
from app.models.application import Application, ApplicationRequirementStatus
from app.models.document import (
    ApplicationVaultDocument,
    Document,
    DocumentExtraction,
    DocumentScanResult,
    DocumentTranslation,
    DocumentUploadSession,
    DocumentVersion,
)
from app.models.institution import Institution
from app.models.profile import StudentProfile
from app.models.requirements import InstitutionRequirement
from app.models.user import User
from app.schemas.document import (
    ApplicationDocumentChecklistItemSchema,
    ApplicationDocumentChecklistResponse,
    ApplicationVaultAttachmentSchema,
    ApplicationVaultAttachRequest,
    AttachedApplicationUsageSchema,
    DocumentDetailSchema,
    DocumentPresignedUrlResponse,
    DocumentRenameUpdateRequest,
    DocumentScanResultSchema,
    DocumentScanStatusResponse,
    DocumentSummarySchema,
    DocumentTranslateRequest,
    DocumentTranslationSchema,
    DocumentVersionSchema,
    PaginatedDocumentsResponse,
    UploadAuthorizationRequest,
    UploadAuthorizationResponse,
    VaultCategoryDescriptorSchema,
    VaultStatusResponseSchema,
)
from app.services.document_vault import (
    ALLOWED_EXTENSIONS,
    ALLOWED_MIMES_BY_EXT,
    BLOCKED_EXECUTABLE_EXTENSIONS,
    DOCUMENT_CATEGORY_CATALOG,
    DocumentVaultService,
    LocalVaultStorageProvider,
    UploadValidationError,
    get_vault_storage_provider,
    inspect_vault_infrastructure_status,
    is_production_document_vault_ready,
    is_valid_document_category,
    resolve_category_group,
    sanitize_filename,
)
from app.services.profile_completion_engine import is_application_snapshot_locked

router = APIRouter()

INLINE_PREVIEW_SAFE_MIMES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/jpg",
    "text/plain",
    "text/markdown",
    "text/csv",
}


def _hash_upload_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _require_student_profile(db: Session, current_user: User) -> StudentProfile:
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Student profile must be created before using the Document Vault.",
        )
    return profile


def _get_owned_document(db: Session, profile: StudentProfile, document_id: UUID) -> Document:
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc or doc.is_archived:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Academic document not found")
    if doc.profile_id != profile.id:
        log_security_event(
            "vault_cross_user_access_blocked",
            "blocked",
            actor_user_id=str(profile.user_id),
            resource_type="document",
            resource_id=str(document_id),
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Academic document not found",
        )
    return doc


def _cleanup_expired_upload_sessions(db: Session, profile_id: Optional[UUID] = None) -> int:
    now = datetime.now(timezone.utc)
    q = db.query(DocumentUploadSession).filter(
        DocumentUploadSession.status == "authorized",
        DocumentUploadSession.expires_at < now,
    )
    if profile_id is not None:
        q = q.filter(DocumentUploadSession.profile_id == profile_id)
    expired_rows = q.all()
    for row in expired_rows:
        row.status = "expired"
    if expired_rows:
        db.flush()
    return len(expired_rows)


def _populate_extraction_and_translation(db: Session, doc: Document, raw_bytes: bytes) -> None:
    if doc.scan_status != "scan_clean":
        return
    extraction_data = DocumentVaultService.extract_document_intelligence(
        doc.original_filename,
        raw_bytes,
        doc.file_type,
    )
    doc.detected_language = extraction_data["detected_language"]
    existing_ext = db.query(DocumentExtraction).filter(DocumentExtraction.document_id == doc.id).first()
    if existing_ext:
        existing_ext.extracted_text = extraction_data["extracted_text"]
        existing_ext.detected_institution = extraction_data["detected_institution"]
        existing_ext.detected_qualification = extraction_data["detected_qualification"]
        existing_ext.detected_grading_scale = extraction_data["detected_grading_scale"]
        existing_ext.extracted_data_json = extraction_data["extracted_data"]
        existing_ext.extraction_confidence = extraction_data["extraction_confidence"]
        existing_ext.extraction_warnings = extraction_data["extraction_warnings"]
        existing_ext.extracted_at = datetime.now(timezone.utc)
    else:
        db.add(
            DocumentExtraction(
                document_id=doc.id,
                extracted_text=extraction_data["extracted_text"],
                detected_institution=extraction_data["detected_institution"],
                detected_qualification=extraction_data["detected_qualification"],
                detected_grading_scale=extraction_data["detected_grading_scale"],
                extracted_data_json=extraction_data["extracted_data"],
                extraction_confidence=extraction_data["extraction_confidence"],
                extraction_warnings=extraction_data["extraction_warnings"],
            )
        )

    if len(doc.translations) == 0:
        translation_data = DocumentVaultService.generate_academic_translation(extraction_data, "en-US")
        db.add(
            DocumentTranslation(
                document_id=doc.id,
                target_language=translation_data["target_language"],
                translated_text=translation_data["translated_text"],
                translated_data_json=translation_data["translated_data"],
                translation_engine=translation_data["translation_engine"],
                translation_confidence=translation_data["translation_confidence"],
                translation_disclaimer=translation_data["translation_disclaimer"],
                is_human_reviewed=False,
            )
        )


def _background_scan_document_task(document_id_str: str) -> None:
    """Asynchronous background malware scan job for non-blocking uploads."""
    db = SessionLocal()
    try:
        doc = db.query(Document).filter(Document.id == UUID(document_id_str)).first()
        if not doc or doc.scan_status not in ("pending_scan", "uploaded"):
            return
        raw_bytes = DocumentVaultService.rescan_document(doc)
        ver = (
            db.query(DocumentVersion)
            .filter(
                DocumentVersion.document_id == doc.id,
                DocumentVersion.version_number == doc.current_version_number,
            )
            .first()
        )
        if ver:
            ver.scan_status = doc.scan_status
            ver.scan_engine = doc.scan_engine
            ver.scan_details = doc.scan_details
            ver.scanned_at = doc.scanned_at
            ver.storage_key = doc.storage_key
            ver.storage_path = doc.storage_path
        db.add(
            DocumentScanResult(
                document_id=doc.id,
                version_number=doc.current_version_number or 1,
                scan_status=doc.scan_status,
                scan_engine=doc.scan_engine,
                scan_details=doc.scan_details,
                file_sha256=doc.file_sha256,
                scanned_at=doc.scanned_at or datetime.now(timezone.utc),
            )
        )
        if doc.scan_status == "scan_clean" and raw_bytes is not None:
            _populate_extraction_and_translation(db, doc, raw_bytes)
        db.commit()
    except Exception as exc:
        db.rollback()
        log_security_event(
            "vault_async_scan_error",
            "error",
            resource_type="document",
            resource_id=document_id_str,
            details={"error": exc.__class__.__name__},
        )
    finally:
        db.close()


def _serialize_attached_usages(
    doc: Document,
    attachments: List[ApplicationVaultDocument],
) -> List[AttachedApplicationUsageSchema]:
    out: List[AttachedApplicationUsageSchema] = []
    cur_v = int(doc.current_version_number or 1)
    for att in attachments:
        if att.document_id != doc.id:
            continue
        app = att.application
        inst = app.institution if app else None
        locked = bool(att.is_locked_on_submit or (app and is_application_snapshot_locked(app)))
        out.append(
            AttachedApplicationUsageSchema(
                attachment_id=att.id,
                application_id=att.application_id,
                institution_id=app.institution_id if app else None,
                institution_name=inst.official_name if inst else "University",
                applicant_type=app.applicant_type if app else "first_year",
                approved_version_number=int(att.approved_version_number or 1),
                approved_filename=att.approved_filename,
                is_locked_on_submit=locked,
                has_newer_master_version=(not locked and int(att.approved_version_number or 1) < cur_v),
                status=att.status,
                student_confirmed_at=att.student_confirmed_at,
            )
        )
    return out


def _serialize_document_summary(
    doc: Document,
    attachments: List[ApplicationVaultDocument],
) -> DocumentSummarySchema:
    return DocumentSummarySchema(
        id=doc.id,
        profile_id=doc.profile_id,
        owner_user_id=doc.owner_user_id,
        original_filename=doc.original_filename,
        display_name=doc.display_name or doc.original_filename,
        file_type=doc.file_type,
        mime_type=doc.mime_type or "application/octet-stream",
        file_size_bytes=doc.file_size_bytes,
        file_sha256=doc.file_sha256,
        storage_backend=doc.storage_backend or "local",
        is_encrypted=bool(doc.is_encrypted),
        scan_status=doc.scan_status or "uploaded",
        scan_engine=doc.scan_engine,
        scan_details=doc.scan_details,
        scanned_at=doc.scanned_at,
        quarantined_at=doc.quarantined_at,
        detected_language=doc.detected_language or "en-US",
        document_category=doc.document_category,
        category_group=resolve_category_group(doc.document_category),
        verification_status=doc.verification_status or "self_uploaded",
        expires_at=doc.expires_at,
        institution_id=doc.institution_id,
        institution_name=doc.institution.official_name if doc.institution else None,
        current_version_number=int(doc.current_version_number or 1),
        uploaded_at=doc.uploaded_at,
        updated_at=doc.updated_at or doc.uploaded_at,
        has_extraction=doc.extraction is not None,
        has_translation=len(doc.translations) > 0,
        is_usable_in_applications=(doc.scan_status == "scan_clean"),
        attached_applications=_serialize_attached_usages(doc, attachments),
    )


def _serialize_document_detail(
    doc: Document,
    attachments: List[ApplicationVaultDocument],
) -> DocumentDetailSchema:
    summary = _serialize_document_summary(doc, attachments)
    return DocumentDetailSchema(
        **summary.model_dump(),
        storage_path=doc.storage_path,
        storage_key=doc.storage_key,
        extraction=doc.extraction,
        translations=list(doc.translations or []),
        versions=[DocumentVersionSchema.model_validate(v) for v in (doc.versions or [])],
        scan_results=[DocumentScanResultSchema.model_validate(sr) for sr in (doc.scan_results or [])],
    )


@router.get("/documents/vault-status", response_model=VaultStatusResponseSchema, tags=["Document Vault"])
def get_document_vault_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    diag = inspect_vault_infrastructure_status()
    pathway = get_effective_student_pathway(db, current_user, persist_if_deterministic=False) or "first_year"
    ordered_cats = sorted(
        DOCUMENT_CATEGORY_CATALOG,
        key=lambda c: (0 if pathway in c["priority_for"] else 1),
    )
    cats = [
        VaultCategoryDescriptorSchema(
            id=c["id"],
            group=c["group"],
            label_key=c["label_key"],
            default_label=c["default_label"],
            pathways=c["pathways"],
            is_pathway_priority=(pathway in c["priority_for"]),
        )
        for c in ordered_cats
    ]
    return VaultStatusResponseSchema(
        uploads_enabled=bool(diag["uploads_enabled"]),
        environment=diag["environment"],
        storage_provider=diag["storage_provider"],
        scanner_backend=diag["scanner_backend"],
        max_upload_size_bytes=diag["max_upload_size_bytes"],
        allowed_extensions=sorted(ALLOWED_EXTENSIONS),
        missing_configuration=diag["missing_configuration"],
        reason=diag["reason"],
        applicant_pathway=pathway,
        categories=cats,
    )


@router.post(
    "/documents/upload-authorization",
    response_model=UploadAuthorizationResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Document Vault"],
)
def create_document_upload_authorization(
    payload: UploadAuthorizationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    vault_ready, vault_reason = is_production_document_vault_ready()
    if not vault_ready:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=vault_reason,
        )
    profile = _require_student_profile(db, current_user)
    _cleanup_expired_upload_sessions(db, profile.id)

    cat = (payload.document_category or "other_supporting_document").strip().lower()
    if not is_valid_document_category(cat):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported document category '{cat}'.",
        )

    safe_name = sanitize_filename(payload.filename)
    limit = int(settings.VAULT_MAX_UPLOAD_SIZE_BYTES)
    if payload.size_bytes > limit:
        raise UploadValidationError(
            f"Uploaded file exceeds maximum allowed size ({limit} bytes).",
            code=status.HTTP_413_CONTENT_TOO_LARGE,
        )

    parts = [p.lower() for p in safe_name.split(".") if p]
    if len(parts) < 2:
        raise UploadValidationError("File must include a supported extension.")
    for ext_candidate in parts[1:]:
        if ext_candidate in BLOCKED_EXECUTABLE_EXTENSIONS:
            raise UploadValidationError(
                f"Executable or active script extension '.{ext_candidate}' is strictly forbidden.",
                code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            )
    file_ext = parts[-1]
    if file_ext not in ALLOWED_EXTENSIONS:
        raise UploadValidationError(
            f"Unsupported file extension '.{file_ext}'.",
            code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        )
    norm_mime = (payload.content_type or "application/octet-stream").split(";", 1)[0].strip().lower()
    if norm_mime not in ALLOWED_MIMES_BY_EXT[file_ext]:
        raise UploadValidationError(
            f"MIME type '{norm_mime}' does not match extension '.{file_ext}'.",
            code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        )

    if payload.institution_id:
        inst = db.query(Institution).filter(Institution.id == payload.institution_id).first()
        if not inst:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated institution not found.")

    raw_token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
    sess = DocumentUploadSession(
        profile_id=profile.id,
        owner_user_id=current_user.id,
        expected_filename=safe_name,
        display_name=(payload.display_name or "").strip()[:300] or safe_name,
        document_category=cat,
        expected_mime_type=norm_mime,
        expected_size_bytes=payload.size_bytes,
        institution_id=payload.institution_id,
        upload_token_hash=_hash_upload_token(raw_token),
        status="authorized",
        expires_at=expires_at,
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)

    log_security_event(
        "vault_upload_authorized",
        "authorized",
        actor_user_id=str(current_user.id),
        resource_type="document_upload_session",
        resource_id=str(sess.id),
        details={"category": cat, "size_bytes": payload.size_bytes},
    )
    return UploadAuthorizationResponse(
        upload_session_id=sess.id,
        upload_token=raw_token,
        complete_url=f"{settings.API_V1_STR}/documents/upload-complete/{sess.id}",
        expires_at=expires_at,
        max_size_bytes=limit,
        safe_filename=safe_name,
        document_category=cat,
    )


async def _execute_document_upload(
    *,
    db: Session,
    current_user: User,
    profile: StudentProfile,
    file: UploadFile,
    document_category: str,
    display_name: Optional[str],
    institution_id: Optional[UUID],
    expires_at_date: Optional[date],
    prevent_duplicate: bool,
    async_scan: Optional[bool],
    background_tasks: BackgroundTasks,
) -> DocumentDetailSchema:
    cat = (document_category or "transcript").strip().lower()
    if not is_valid_document_category(cat):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported document category '{cat}'.",
        )
    if institution_id:
        inst = db.query(Institution).filter(Institution.id == institution_id).first()
        if not inst:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated institution not found.")

    # Pre-check exact duplicate active document (same owner + SHA-256 + category) when requested
    raw_peek = await file.read()
    await file.seek(0)
    if raw_peek and prevent_duplicate:
        peek_sha = hashlib.sha256(raw_peek).hexdigest()
        dup = (
            db.query(Document)
            .filter(
                Document.profile_id == profile.id,
                Document.file_sha256 == peek_sha,
                Document.document_category == cat,
                Document.is_archived == False,  # noqa: E712
            )
            .first()
        )
        if dup is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Duplicate upload prevented: '{dup.display_name or dup.original_filename}' "
                    "is already in your Document Vault and can be reused across applications."
                ),
            )

    use_async = settings.DOCUMENT_ASYNC_SCAN if async_scan is None else bool(async_scan)
    ingested = await DocumentVaultService.validate_and_ingest_file(
        str(profile.id),
        file,
        async_scan=use_async,
    )

    clean_display = (display_name or "").strip()[:300] or ingested["safe_filename"]
    now = datetime.now(timezone.utc)
    doc = Document(
        profile_id=profile.id,
        owner_user_id=current_user.id,
        original_filename=ingested["safe_filename"],
        display_name=clean_display,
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
        detected_language="en-US",
        document_category=cat,
        verification_status="self_uploaded",
        expires_at=expires_at_date,
        institution_id=institution_id,
        current_version_number=1,
        updated_at=now,
    )
    db.add(doc)
    db.flush()

    db.add(
        DocumentVersion(
            document_id=doc.id,
            version_number=1,
            original_filename=doc.original_filename,
            file_type=doc.file_type,
            mime_type=doc.mime_type,
            file_size_bytes=doc.file_size_bytes,
            file_sha256=doc.file_sha256,
            storage_backend=doc.storage_backend,
            storage_key=doc.storage_key,
            storage_path=doc.storage_path,
            is_encrypted=doc.is_encrypted,
            scan_status=doc.scan_status,
            scan_engine=doc.scan_engine,
            scan_details=doc.scan_details,
            scanned_at=doc.scanned_at,
            uploaded_by_user_id=current_user.id,
            change_notes="Initial upload",
        )
    )

    if doc.scan_status != "pending_scan":
        db.add(
            DocumentScanResult(
                document_id=doc.id,
                version_number=1,
                scan_status=doc.scan_status,
                scan_engine=doc.scan_engine,
                scan_details=doc.scan_details,
                file_sha256=doc.file_sha256,
                scanned_at=doc.scanned_at or now,
            )
        )

    if doc.scan_status == "scan_clean":
        _populate_extraction_and_translation(db, doc, ingested["content_bytes"])

    db.commit()
    db.refresh(doc)

    if async_scan is True and doc.scan_status == "pending_scan":
        background_tasks.add_task(_background_scan_document_task, str(doc.id))

    log_security_event(
        "vault_upload",
        doc.scan_status,
        actor_user_id=str(current_user.id),
        resource_type="document",
        resource_id=str(doc.id),
        details={
            "scan_status": doc.scan_status,
            "backend": doc.storage_backend,
            "size": doc.file_size_bytes,
            "category": cat,
        },
    )
    return _serialize_document_detail(doc, [])


@router.post(
    "/documents/upload-complete/{session_id}",
    response_model=DocumentDetailSchema,
    status_code=status.HTTP_201_CREATED,
    tags=["Document Vault"],
)
async def complete_authorized_document_upload(
    session_id: UUID,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    upload_token: str = Form(...),
    prevent_duplicate: bool = Form(True),
    expires_at: Optional[date] = Form(None),
    async_scan: Optional[bool] = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    vault_ready, vault_reason = is_production_document_vault_ready()
    if not vault_ready:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=vault_reason)

    profile = _require_student_profile(db, current_user)
    _cleanup_expired_upload_sessions(db, profile.id)

    sess = db.query(DocumentUploadSession).filter(DocumentUploadSession.id == session_id).first()
    if not sess:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Upload session not found.")
    if sess.owner_user_id != current_user.id or sess.profile_id != profile.id:
        log_security_event(
            "vault_upload_session_cross_user_blocked",
            "blocked",
            actor_user_id=str(current_user.id),
            resource_type="document_upload_session",
            resource_id=str(session_id),
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Upload session belongs to another user.")

    if sess.status == "completed":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Upload session has already been completed.")
    if sess.status == "expired" or sess.expires_at < datetime.now(timezone.utc):
        sess.status = "expired"
        db.commit()
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Upload authorization session has expired.")
    if sess.upload_token_hash != _hash_upload_token((upload_token or "").strip()):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid upload session authorization token.")

    try:
        detail = await _execute_document_upload(
            db=db,
            current_user=current_user,
            profile=profile,
            file=file,
            document_category=sess.document_category,
            display_name=sess.display_name,
            institution_id=sess.institution_id,
            expires_at_date=expires_at,
            prevent_duplicate=prevent_duplicate,
            async_scan=async_scan,
            background_tasks=background_tasks,
        )
        sess.status = "completed"
        sess.completed_document_id = detail.id
        sess.completed_at = datetime.now(timezone.utc)
        db.commit()
        return detail
    except HTTPException as exc:
        sess.status = "failed"
        sess.failure_reason = str(exc.detail)[:500]
        db.commit()
        raise


@router.post(
    "/documents/upload",
    response_model=DocumentDetailSchema,
    status_code=status.HTTP_201_CREATED,
    tags=["Document Vault"],
)
async def upload_academic_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    document_category: str = Form("transcript"),
    display_name: Optional[str] = Form(None),
    institution_id: Optional[UUID] = Form(None),
    expires_at: Optional[date] = Form(None),
    prevent_duplicate: bool = Form(False),
    async_scan: Optional[bool] = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    vault_ready, vault_reason = is_production_document_vault_ready()
    if not vault_ready:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=vault_reason,
        )
    profile = _require_student_profile(db, current_user)
    return await _execute_document_upload(
        db=db,
        current_user=current_user,
        profile=profile,
        file=file,
        document_category=document_category,
        display_name=display_name,
        institution_id=institution_id,
        expires_at_date=expires_at,
        prevent_duplicate=prevent_duplicate,
        async_scan=async_scan,
        background_tasks=background_tasks,
    )


def _build_documents_query(
    db: Session,
    profile_id: UUID,
    q: Optional[str],
    category: Optional[str],
    category_group: Optional[str],
    scan_status: Optional[str],
    sort: str,
):
    qry = db.query(Document).filter(
        Document.profile_id == profile_id,
        Document.is_archived == False,  # noqa: E712
    )
    if q and q.strip():
        term = f"%{q.strip()}%"
        qry = qry.filter(
            or_(
                Document.display_name.ilike(term),
                Document.original_filename.ilike(term),
                Document.document_category.ilike(term),
            )
        )
    if category and category.strip() and category.strip().lower() != "all":
        qry = qry.filter(Document.document_category == category.strip().lower())
    if category_group and category_group.strip() and category_group.strip().lower() != "all":
        grp = category_group.strip().lower()
        matching_cats = [c["id"] for c in DOCUMENT_CATEGORY_CATALOG if c["group"] == grp] + [
            k for k, v in (
                ("transcript", "academic"),
                ("transcripts", "academic"),
                ("diplomas", "academic"),
                ("syllabus", "academic"),
                ("test_score", "testing"),
                ("test_scores", "testing"),
                ("language_certificates", "testing"),
                ("essays", "application"),
                ("recommendation_letters", "application"),
                ("financial_documents", "financial"),
                ("identification", "financial"),
            )
            if v == grp
        ]
        qry = qry.filter(Document.document_category.in_(matching_cats))
    if scan_status and scan_status.strip() and scan_status.strip().lower() != "all":
        qry = qry.filter(Document.scan_status == scan_status.strip().lower())

    sort_key = (sort or "newest").strip().lower()
    if sort_key == "oldest":
        qry = qry.order_by(Document.uploaded_at.asc())
    elif sort_key == "name":
        qry = qry.order_by(Document.display_name.asc().nullslast(), Document.original_filename.asc())
    else:
        qry = qry.order_by(Document.uploaded_at.desc())
    return qry


@router.get("/documents/library", response_model=PaginatedDocumentsResponse, tags=["Document Vault"])
def list_paginated_student_documents(
    q: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    category_group: Optional[str] = Query(None),
    scan_status: Optional[str] = Query(None),
    sort: str = Query("newest"),
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        return PaginatedDocumentsResponse(items=[], total=0, page=page, page_size=page_size, total_pages=1)

    qry = _build_documents_query(db, profile.id, q, category, category_group, scan_status, sort)
    total = qry.count()
    total_pages = max(1, math.ceil(total / page_size))
    rows = qry.offset((page - 1) * page_size).limit(page_size).all()
    attachments = (
        db.query(ApplicationVaultDocument)
        .filter(ApplicationVaultDocument.profile_id == profile.id)
        .all()
    )
    return PaginatedDocumentsResponse(
        items=[_serialize_document_summary(d, attachments) for d in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/documents", response_model=List[DocumentSummarySchema], tags=["Document Vault"])
def list_student_documents(
    q: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    category_group: Optional[str] = Query(None),
    scan_status: Optional[str] = Query(None),
    sort: str = Query("newest"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == current_user.id).first()
    if not profile:
        return []

    qry = _build_documents_query(db, profile.id, q, category, category_group, scan_status, sort)
    docs = qry.offset(offset).limit(limit).all()
    attachments = (
        db.query(ApplicationVaultDocument)
        .filter(ApplicationVaultDocument.profile_id == profile.id)
        .all()
    )
    return [_serialize_document_summary(d, attachments) for d in docs]


@router.get("/documents/{document_id}", response_model=DocumentDetailSchema, tags=["Document Vault"])
def get_document_details(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_student_profile(db, current_user)
    doc = _get_owned_document(db, profile, document_id)
    attachments = (
        db.query(ApplicationVaultDocument)
        .filter(
            ApplicationVaultDocument.profile_id == profile.id,
            ApplicationVaultDocument.document_id == doc.id,
        )
        .all()
    )
    return _serialize_document_detail(doc, attachments)


@router.get("/documents/{document_id}/scan-status", response_model=DocumentScanStatusResponse, tags=["Document Vault"])
def get_document_scan_status(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_student_profile(db, current_user)
    doc = _get_owned_document(db, profile, document_id)
    return DocumentScanStatusResponse(
        document_id=doc.id,
        current_version_number=int(doc.current_version_number or 1),
        scan_status=doc.scan_status,
        scan_engine=doc.scan_engine,
        scan_details=doc.scan_details,
        scanned_at=doc.scanned_at,
        quarantined_at=doc.quarantined_at,
        is_usable_in_applications=(doc.scan_status == "scan_clean"),
        can_retry_scan=doc.scan_status in ("pending_scan", "scan_failed", "uploaded"),
    )


@router.patch("/documents/{document_id}", response_model=DocumentDetailSchema, tags=["Document Vault"])
def rename_or_update_document_metadata(
    document_id: UUID,
    payload: DocumentRenameUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_student_profile(db, current_user)
    doc = _get_owned_document(db, profile, document_id)

    data = payload.model_dump(exclude_unset=True)
    if "display_name" in data and data["display_name"]:
        doc.display_name = data["display_name"].strip()[:300]
    if "document_category" in data and data["document_category"]:
        cat = data["document_category"].strip().lower()
        if not is_valid_document_category(cat):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unsupported category '{cat}'.")
        doc.document_category = cat
    if "expires_at" in data:
        doc.expires_at = data["expires_at"]
    if "institution_id" in data:
        if data["institution_id"] is not None:
            inst = db.query(Institution).filter(Institution.id == data["institution_id"]).first()
            if not inst:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated institution not found.")
        doc.institution_id = data["institution_id"]

    doc.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(doc)
    attachments = (
        db.query(ApplicationVaultDocument)
        .filter(ApplicationVaultDocument.document_id == doc.id)
        .all()
    )
    return _serialize_document_detail(doc, attachments)


@router.post("/documents/{document_id}/replace", response_model=DocumentDetailSchema, tags=["Document Vault"])
async def replace_document_with_new_version(
    document_id: UUID,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    change_notes: Optional[str] = Form(None),
    async_scan: Optional[bool] = Form(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Replaces an outdated document in the student's master Document Vault by appending
    version `N + 1`. Preserves all prior `DocumentVersion` rows and underlying storage
    objects so submitted applications retain their exact approved version and SHA-256!
    """
    vault_ready, vault_reason = is_production_document_vault_ready()
    if not vault_ready:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=vault_reason)

    profile = _require_student_profile(db, current_user)
    doc = _get_owned_document(db, profile, document_id)

    # Ensure version 1 row exists if replacing a pre-migration document
    existing_v1 = (
        db.query(DocumentVersion)
        .filter(DocumentVersion.document_id == doc.id, DocumentVersion.version_number == 1)
        .first()
    )
    if not existing_v1:
        db.add(
            DocumentVersion(
                document_id=doc.id,
                version_number=1,
                original_filename=doc.original_filename,
                file_type=doc.file_type,
                mime_type=doc.mime_type or "application/octet-stream",
                file_size_bytes=doc.file_size_bytes,
                file_sha256=doc.file_sha256,
                storage_backend=doc.storage_backend or "local",
                storage_key=doc.storage_key,
                storage_path=doc.storage_path,
                is_encrypted=bool(doc.is_encrypted),
                scan_status=doc.scan_status,
                scan_engine=doc.scan_engine,
                scan_details=doc.scan_details,
                scanned_at=doc.scanned_at,
                uploaded_by_user_id=doc.owner_user_id or current_user.id,
                change_notes="Initial version",
                created_at=doc.uploaded_at,
            )
        )
        db.flush()

    use_async = settings.DOCUMENT_ASYNC_SCAN if async_scan is None else bool(async_scan)
    ingested = await DocumentVaultService.validate_and_ingest_file(
        str(profile.id),
        file,
        async_scan=use_async,
    )

    next_v = int(doc.current_version_number or 1) + 1
    now = datetime.now(timezone.utc)

    new_ver = DocumentVersion(
        document_id=doc.id,
        version_number=next_v,
        original_filename=ingested["safe_filename"],
        file_type=ingested["file_ext"],
        mime_type=ingested["mime_type"],
        file_size_bytes=ingested["file_size_bytes"],
        file_sha256=ingested["file_sha256"],
        storage_backend=ingested["storage_backend"],
        storage_key=ingested["storage_key"],
        storage_path=ingested["storage_path"],
        is_encrypted=ingested["is_encrypted"],
        scan_status=ingested["scan_status"],
        scan_engine=ingested["scan_engine"],
        scan_details=ingested["scan_details"],
        scanned_at=ingested["scanned_at"],
        uploaded_by_user_id=current_user.id,
        change_notes=(change_notes or "").strip()[:500] or f"Replaced with version {next_v}",
    )
    db.add(new_ver)

    if ingested["scan_status"] != "pending_scan":
        db.add(
            DocumentScanResult(
                document_id=doc.id,
                version_number=next_v,
                scan_status=ingested["scan_status"],
                scan_engine=ingested["scan_engine"],
                scan_details=ingested["scan_details"],
                file_sha256=ingested["file_sha256"],
                scanned_at=ingested["scanned_at"] or now,
            )
        )

    # Update master Document pointers to the new version while keeping ApplicationVaultDocument pins intact!
    doc.current_version_number = next_v
    doc.original_filename = ingested["safe_filename"]
    doc.file_type = ingested["file_ext"]
    doc.mime_type = ingested["mime_type"]
    doc.file_size_bytes = ingested["file_size_bytes"]
    doc.file_sha256 = ingested["file_sha256"]
    doc.storage_backend = ingested["storage_backend"]
    doc.storage_key = ingested["storage_key"]
    doc.storage_path = ingested["storage_path"]
    doc.is_encrypted = ingested["is_encrypted"]
    doc.scan_status = ingested["scan_status"]
    doc.scan_engine = ingested["scan_engine"]
    doc.scan_details = ingested["scan_details"]
    doc.scanned_at = ingested["scanned_at"]
    doc.quarantined_at = ingested["quarantined_at"]
    doc.updated_at = now

    if doc.scan_status == "scan_clean":
        _populate_extraction_and_translation(db, doc, ingested["content_bytes"])

    db.commit()
    db.refresh(doc)

    if async_scan is True and doc.scan_status == "pending_scan":
        background_tasks.add_task(_background_scan_document_task, str(doc.id))

    log_security_event(
        "vault_replace_version",
        doc.scan_status,
        actor_user_id=str(current_user.id),
        resource_type="document",
        resource_id=str(doc.id),
        details={"new_version": next_v, "scan_status": doc.scan_status},
    )
    attachments = (
        db.query(ApplicationVaultDocument)
        .filter(ApplicationVaultDocument.document_id == doc.id)
        .all()
    )
    return _serialize_document_detail(doc, attachments)


def _resolve_target_version_storage(
    db: Session,
    doc: Document,
    version_number: Optional[int],
) -> tuple[int, str, str, Optional[str], str, str, str]:
    """
    Resolves `(ver_num, filename, mime, storage_key, storage_path, sha256, scan_status)`
    for either the current master version or an explicitly requested historical version.
    """
    cur_v = int(doc.current_version_number or 1)
    if version_number is None or int(version_number) == cur_v:
        return (
            cur_v,
            doc.original_filename,
            doc.mime_type or "application/octet-stream",
            doc.storage_key,
            doc.storage_path,
            doc.file_sha256,
            doc.scan_status,
        )
    ver = (
        db.query(DocumentVersion)
        .filter(
            DocumentVersion.document_id == doc.id,
            DocumentVersion.version_number == int(version_number),
        )
        .first()
    )
    if not ver:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Requested document version not found.")
    return (
        int(ver.version_number),
        ver.original_filename,
        ver.mime_type or "application/octet-stream",
        ver.storage_key,
        ver.storage_path,
        ver.file_sha256,
        ver.scan_status,
    )


@router.get(
    "/documents/{document_id}/presigned-url",
    response_model=DocumentPresignedUrlResponse,
    tags=["Document Vault"],
)
def get_document_presigned_download_url(
    document_id: UUID,
    version_number: Optional[int] = Query(None, ge=1),
    disposition: str = Query("attachment"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_student_profile(db, current_user)
    doc = _get_owned_document(db, profile, document_id)

    ver_num, filename, _mime, s_key, s_path, sha, v_scan = _resolve_target_version_storage(
        db, doc, version_number
    )
    if v_scan in ("scan_infected", "quarantined"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Document version is quarantined due to failed security/malware scan and cannot be accessed.",
        )
    if v_scan != "scan_clean":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Document download blocked while scan_status='{v_scan}'. Must complete clean scan first.",
        )

    ttl = max(30, min(900, int(settings.VAULT_PRESIGNED_TTL_SECONDS)))
    provider = get_vault_storage_provider()
    url = provider.generate_presigned_download_url(
        document_id=str(doc.id),
        profile_id=str(profile.id),
        storage_key=s_key or s_path,
        original_filename=filename,
        ttl_seconds=ttl,
    )
    if provider.backend_name == "local":
        disp_clean = "inline" if disposition == "inline" else "attachment"
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}version_number={ver_num}&disposition={disp_clean}"

    log_security_event(
        "vault_presigned_url",
        "issued",
        actor_user_id=str(current_user.id),
        resource_type="document",
        resource_id=str(doc.id),
        details={"ttl": ttl, "backend": provider.backend_name, "version": ver_num},
    )
    return DocumentPresignedUrlResponse(
        document_id=doc.id,
        version_number=ver_num,
        download_url=url,
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=ttl),
        expires_in_seconds=ttl,
        sha256=sha,
        scan_status=v_scan,
    )


@router.get("/documents/{document_id}/download", tags=["Document Vault"])
def download_student_document(
    document_id: UUID,
    expires: Optional[int] = Query(None),
    sig: Optional[str] = Query(None),
    version_number: Optional[int] = Query(None, ge=1),
    disposition: str = Query("attachment"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_student_profile(db, current_user)
    doc = _get_owned_document(db, profile, document_id)

    if expires is not None or sig is not None:
        if expires is None or not sig or not LocalVaultStorageProvider.verify_signed_download(
            str(doc.id), str(profile.id), int(expires), sig
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Pre-signed download link is expired or invalid.",
            )

    ver_num, filename, mime, s_key, s_path, expected_sha, v_scan = _resolve_target_version_storage(
        db, doc, version_number
    )
    if v_scan in ("scan_infected", "quarantined"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Document is quarantined due to failed security/malware scan and cannot be accessed or processed.",
        )
    if v_scan != "scan_clean":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Document processing blocked while scan_status='{v_scan}'. Must complete clean scan first.",
        )

    provider = get_vault_storage_provider()
    raw_bytes = provider.get_bytes(s_key or "", s_path)
    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
    if actual_sha != expected_sha:
        log_security_event(
            "vault_integrity_mismatch",
            "blocked",
            actor_user_id=str(current_user.id),
            resource_type="document",
            resource_id=str(doc.id),
            details={"version": ver_num},
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Document SHA-256 integrity verification failed.",
        )

    use_inline = disposition == "inline" and mime in INLINE_PREVIEW_SAFE_MIMES
    cd_mode = "inline" if use_inline else "attachment"
    headers = {
        "Content-Disposition": f'{cd_mode}; filename="{sanitize_filename(filename)}"',
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
        "X-Document-SHA256": expected_sha,
        "Content-Security-Policy": "default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; sandbox",
    }
    return Response(
        content=raw_bytes,
        media_type=mime,
        headers=headers,
    )


@router.post("/documents/{document_id}/translate", response_model=DocumentTranslationSchema, tags=["Document Vault"])
def translate_document(
    document_id: UUID,
    request: DocumentTranslateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_student_profile(db, current_user)
    doc = _get_owned_document(db, profile, document_id)

    DocumentVaultService.assert_document_accessible(doc)
    if not doc.extraction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document extraction not found")

    extraction_dict = {
        "detected_language": doc.detected_language,
        "detected_institution": doc.extraction.detected_institution,
        "detected_qualification": doc.extraction.detected_qualification,
        "extracted_data": doc.extraction.extracted_data_json,
    }

    translation_data = DocumentVaultService.generate_academic_translation(
        extraction_dict,
        request.target_language,
        allow_external_ai=request.allow_external_ai,
    )

    translation = DocumentTranslation(
        document_id=doc.id,
        target_language=translation_data["target_language"],
        translated_text=translation_data["translated_text"],
        translated_data_json=translation_data["translated_data"],
        translation_engine=translation_data["translation_engine"],
        translation_confidence=translation_data["translation_confidence"],
        translation_disclaimer=translation_data["translation_disclaimer"],
        is_human_reviewed=False,
    )
    db.add(translation)
    db.commit()
    db.refresh(translation)
    return translation


@router.post("/documents/{document_id}/rescan", response_model=DocumentDetailSchema, tags=["Document Vault"])
def rescan_student_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_student_profile(db, current_user)
    doc = _get_owned_document(db, profile, document_id)

    raw_bytes = DocumentVaultService.rescan_document(doc)
    ver = (
        db.query(DocumentVersion)
        .filter(
            DocumentVersion.document_id == doc.id,
            DocumentVersion.version_number == int(doc.current_version_number or 1),
        )
        .first()
    )
    if ver:
        ver.scan_status = doc.scan_status
        ver.scan_engine = doc.scan_engine
        ver.scan_details = doc.scan_details
        ver.scanned_at = doc.scanned_at
        ver.storage_key = doc.storage_key
        ver.storage_path = doc.storage_path

    db.add(
        DocumentScanResult(
            document_id=doc.id,
            version_number=int(doc.current_version_number or 1),
            scan_status=doc.scan_status,
            scan_engine=doc.scan_engine,
            scan_details=doc.scan_details,
            file_sha256=doc.file_sha256,
            scanned_at=doc.scanned_at or datetime.now(timezone.utc),
        )
    )

    if doc.scan_status == "scan_clean" and raw_bytes is not None and not doc.extraction:
        _populate_extraction_and_translation(db, doc, raw_bytes)

    doc.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(doc)
    log_security_event(
        "vault_rescan",
        doc.scan_status,
        actor_user_id=str(current_user.id),
        resource_type="document",
        resource_id=str(doc.id),
    )
    attachments = (
        db.query(ApplicationVaultDocument)
        .filter(ApplicationVaultDocument.document_id == doc.id)
        .all()
    )
    return _serialize_document_detail(doc, attachments)


@router.delete("/documents/{document_id}", tags=["Document Vault"])
def delete_student_document(
    document_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_student_profile(db, current_user)
    doc = _get_owned_document(db, profile, document_id)

    attachments = (
        db.query(ApplicationVaultDocument)
        .filter(ApplicationVaultDocument.document_id == doc.id)
        .all()
    )
    has_submitted_lock = any(
        bool(a.is_locked_on_submit or (a.application and is_application_snapshot_locked(a.application)))
        for a in attachments
    )

    if has_submitted_lock:
        # Preserve underlying storage bytes & immutable version history for submitted applications,
        # while removing the document from the student's active vault library and unsubmitted drafts.
        for a in attachments:
            if not (a.is_locked_on_submit or (a.application and is_application_snapshot_locked(a.application))):
                db.delete(a)
        doc.is_archived = True
        doc.updated_at = datetime.now(timezone.utc)
        db.commit()
        log_security_event(
            "vault_archive_preserving_submitted_snapshot",
            "archived",
            actor_user_id=str(current_user.id),
            resource_type="document",
            resource_id=str(document_id),
        )
        return {
            "deleted": True,
            "archived_for_submitted_applications": True,
            "document_id": str(document_id),
            "message": "Document removed from active Vault while preserving submitted application version snapshots.",
        }

    provider = get_vault_storage_provider()
    deleted_keys = set()
    for v in doc.versions or []:
        key_id = v.storage_key or v.storage_path
        if key_id and key_id not in deleted_keys:
            try:
                provider.delete_bytes(v.storage_key or "", v.storage_path)
            except Exception:
                pass
            deleted_keys.add(key_id)
    primary_id = doc.storage_key or doc.storage_path
    if primary_id and primary_id not in deleted_keys:
        provider.delete_bytes(doc.storage_key or "", doc.storage_path)

    db.delete(doc)
    db.commit()
    log_security_event(
        "vault_delete",
        "deleted",
        actor_user_id=str(current_user.id),
        resource_type="document",
        resource_id=str(document_id),
    )
    return {
        "deleted": True,
        "archived_for_submitted_applications": False,
        "document_id": str(document_id),
        "message": "Document permanently deleted from your Document Vault.",
    }


# ============================================================================
# APPLICATION DOCUMENT REUSE, VERSION PINNING, & APPLICATION DOCUMENT CHECKLIST
# ============================================================================

def _load_owned_application(db: Session, profile: StudentProfile, application_id: UUID) -> Application:
    app = db.query(Application).filter(Application.id == application_id).first()
    if not app:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application workspace not found.")
    if app.profile_id != profile.id:
        log_security_event(
            "app_doc_cross_user_blocked",
            "blocked",
            actor_user_id=str(profile.user_id),
            resource_type="application",
            resource_id=str(application_id),
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to another student's application.")
    return app


def _category_matches_requirement(doc_category: str, req_title: str, req_cat: str) -> bool:
    dc = (doc_category or "").lower()
    rt = (req_title or "").lower()
    rc = (req_cat or "").lower()
    if "transcript" in dc and ("transcript" in rt or "academic record" in rt or "relevé" in rt):
        return True
    if "syllabus" in dc and ("syllabus" in rt or "syllabi" in rt or "course description" in rt):
        return True
    if "course_description" in dc and ("course description" in rt or "syllabus" in rt):
        return True
    if ("toefl" in dc or "ielts" in dc or "duolingo" in dc or "language" in dc) and (
        "english" in rt or "language" in rt or "toefl" in rt or "ielts" in rt or "proficiency" in rt
    ):
        return True
    if ("sat" in dc or "act" in dc or "exam" in dc or "test" in dc) and (
        "sat" in rt or "act" in rt or "test" in rt or rc == "exam"
    ):
        return True
    if ("financial" in dc or "funding" in dc) and ("financial" in rt or "funding" in rt or "bank" in rt or rc == "financial"):
        return True
    if ("diploma" in dc or "certificate" in dc) and ("diploma" in rt or "certificate" in rt or "baccalauréat" in rt):
        return True
    if ("resume" in dc or "curriculum_vitae" in dc) and ("resume" in rt or "cv" in rt or "curriculum" in rt):
        return True
    if ("essay" in dc or "personal_statement" in dc or "writing" in dc) and ("essay" in rt or "statement" in rt or "writing" in rt):
        return True
    return False


def _serialize_app_attachment(att: ApplicationVaultDocument) -> ApplicationVaultAttachmentSchema:
    doc = att.document
    cur_v = int(doc.current_version_number or 1) if doc else int(att.approved_version_number or 1)
    master_scan = (doc.scan_status if doc else "scan_clean") or "scan_clean"
    locked = bool(att.is_locked_on_submit or (att.application and is_application_snapshot_locked(att.application)))
    return ApplicationVaultAttachmentSchema(
        id=att.id,
        application_id=att.application_id,
        document_id=att.document_id,
        approved_version_id=att.approved_version_id,
        approved_version_number=int(att.approved_version_number or 1),
        current_master_version_number=cur_v,
        has_newer_master_version=(not locked and int(att.approved_version_number or 1) < cur_v),
        approved_filename=att.approved_filename,
        approved_display_name=att.approved_display_name or att.approved_filename,
        approved_file_sha256=att.approved_file_sha256,
        document_category=att.document_category,
        requirement_status_id=att.requirement_status_id,
        requirement_label=att.requirement_label,
        is_required=bool(att.is_required),
        status=att.status,
        master_scan_status=master_scan,
        is_locked_on_submit=locked,
        student_confirmed_at=att.student_confirmed_at,
    )


@router.post(
    "/applications/{application_id}/documents/attach",
    response_model=ApplicationVaultAttachmentSchema,
    status_code=status.HTTP_201_CREATED,
    tags=["Document Vault"],
)
def attach_vault_document_to_application(
    application_id: UUID,
    payload: ApplicationVaultAttachRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Attaches a clean-scanned vault document to an application workspace with explicit
    student confirmation and version pinning (`approved_version_number`, `approved_file_sha256`).
    Never allows attaching unscanned/quarantined files or mutating submitted applications.
    """
    if not payload.confirm_attachment:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit student confirmation (`confirm_attachment=true`) is required before attaching a document to an application.",
        )

    profile = _require_student_profile(db, current_user)
    app = _load_owned_application(db, profile, application_id)
    if is_application_snapshot_locked(app):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This application has already been submitted; its attached document package is permanently locked.",
        )

    doc = _get_owned_document(db, profile, payload.document_id)
    ver_num, filename, _mime, s_key, s_path, sha, v_scan = _resolve_target_version_storage(
        db, doc, payload.version_number
    )
    if v_scan in ("scan_infected", "quarantined"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Quarantined or infected documents cannot be attached to university applications.",
        )
    if v_scan != "scan_clean":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Document cannot be attached while scan_status='{v_scan}'. Wait for clean malware scan first.",
        )

    ver_row = (
        db.query(DocumentVersion)
        .filter(DocumentVersion.document_id == doc.id, DocumentVersion.version_number == ver_num)
        .first()
    )

    req_row: Optional[ApplicationRequirementStatus] = None
    if payload.requirement_status_id:
        req_row = (
            db.query(ApplicationRequirementStatus)
            .filter(
                ApplicationRequirementStatus.id == payload.requirement_status_id,
                ApplicationRequirementStatus.application_id == app.id,
            )
            .first()
        )
        if not req_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application requirement item not found.")

    now = datetime.now(timezone.utc)
    existing = (
        db.query(ApplicationVaultDocument)
        .filter(
            ApplicationVaultDocument.application_id == app.id,
            ApplicationVaultDocument.document_id == doc.id,
        )
        .first()
    )
    if existing:
        existing.approved_version_id = ver_row.id if ver_row else None
        existing.approved_version_number = ver_num
        existing.approved_filename = filename
        existing.approved_display_name = doc.display_name or filename
        existing.approved_file_sha256 = sha
        existing.approved_storage_key = s_key
        existing.approved_storage_path = s_path
        existing.document_category = doc.document_category
        existing.requirement_status_id = req_row.id if req_row else payload.requirement_status_id
        existing.requirement_label = payload.requirement_label or (req_row.title if req_row else existing.requirement_label)
        existing.is_required = payload.is_required
        existing.status = "attached"
        existing.student_confirmed_at = now
        existing.updated_at = now
        att = existing
    else:
        att = ApplicationVaultDocument(
            profile_id=profile.id,
            application_id=app.id,
            document_id=doc.id,
            approved_version_id=ver_row.id if ver_row else None,
            approved_version_number=ver_num,
            approved_filename=filename,
            approved_display_name=doc.display_name or filename,
            approved_file_sha256=sha,
            approved_storage_key=s_key,
            approved_storage_path=s_path,
            document_category=doc.document_category,
            requirement_status_id=req_row.id if req_row else None,
            requirement_label=payload.requirement_label or (req_row.title if req_row else None),
            is_required=payload.is_required,
            status="attached",
            is_locked_on_submit=False,
            student_confirmed_at=now,
            updated_at=now,
        )
        db.add(att)

    # Update matching ApplicationRequirementStatus if present
    if req_row:
        req_row.status = "completed"
        req_row.satisfied_by_document_id = doc.id
        req_row.updated_at = now
    else:
        candidate_reqs = (
            db.query(ApplicationRequirementStatus)
            .filter(ApplicationRequirementStatus.application_id == app.id)
            .all()
        )
        for cr in candidate_reqs:
            if cr.status != "completed" and _category_matches_requirement(doc.document_category, cr.title, cr.category):
                cr.status = "completed"
                cr.satisfied_by_document_id = doc.id
                cr.updated_at = now
                att.requirement_status_id = cr.id
                att.requirement_label = att.requirement_label or cr.title
                break

    db.flush()
    all_reqs = db.query(ApplicationRequirementStatus).filter(ApplicationRequirementStatus.application_id == app.id).all()
    if all_reqs:
        done_cnt = sum(1 for r in all_reqs if r.status in ("completed", "waived", "not_applicable"))
        app.readiness_pct = round((done_cnt / len(all_reqs)) * 100)

    db.commit()
    db.refresh(att)
    from app.services.application_requirements_engine import sync_mutable_application_readiness

    sync_mutable_application_readiness(db, app, profile)
    db.refresh(att)
    log_security_event(
        "vault_attached_to_application",
        "attached",
        actor_user_id=str(current_user.id),
        resource_type="application_vault_document",
        resource_id=str(att.id),
        details={
            "application_id": str(app.id),
            "document_id": str(doc.id),
            "approved_version": ver_num,
        },
    )
    return _serialize_app_attachment(att)


@router.delete("/applications/{application_id}/documents/{attachment_id}", tags=["Document Vault"])
def detach_vault_document_from_application(
    application_id: UUID,
    attachment_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = _require_student_profile(db, current_user)
    app = _load_owned_application(db, profile, application_id)
    if is_application_snapshot_locked(app):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Submitted applications are permanently locked; attached documents cannot be removed.",
        )

    att = (
        db.query(ApplicationVaultDocument)
        .filter(
            ApplicationVaultDocument.id == attachment_id,
            ApplicationVaultDocument.application_id == app.id,
            ApplicationVaultDocument.profile_id == profile.id,
        )
        .first()
    )
    if not att:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document attachment not found.")

    if att.requirement_status_id:
        req_row = (
            db.query(ApplicationRequirementStatus)
            .filter(ApplicationRequirementStatus.id == att.requirement_status_id)
            .first()
        )
        if req_row and req_row.satisfied_by_document_id == att.document_id:
            req_row.status = "pending"
            req_row.satisfied_by_document_id = None

    db.delete(att)
    db.commit()
    from app.services.application_requirements_engine import sync_mutable_application_readiness

    sync_mutable_application_readiness(db, app, profile)
    return {"detached": True, "attachment_id": str(attachment_id)}


@router.get(
    "/applications/{application_id}/documents/checklist",
    response_model=ApplicationDocumentChecklistResponse,
    tags=["Document Vault"],
)
def get_application_document_checklist(
    application_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Evaluates the application's document checklist from verified institutional requirements
    and approved vault attachments. NEVER invents unverified institutional requirements.
    """
    profile = _require_student_profile(db, current_user)
    app = _load_owned_application(db, profile, application_id)
    inst = db.query(Institution).filter(Institution.id == app.institution_id).first()
    vault_ready, vault_reason = is_production_document_vault_ready()

    attachments = (
        db.query(ApplicationVaultDocument)
        .filter(ApplicationVaultDocument.application_id == app.id)
        .order_by(ApplicationVaultDocument.student_confirmed_at.desc())
        .all()
    )
    all_vault_docs = (
        db.query(Document)
        .filter(Document.profile_id == profile.id, Document.is_archived == False)  # noqa: E712
        .all()
    )

    verified_inst_reqs = (
        db.query(InstitutionRequirement)
        .filter(
            InstitutionRequirement.institution_id == app.institution_id,
            InstitutionRequirement.is_current == True,  # noqa: E712
            InstitutionRequirement.applicant_type.in_([app.applicant_type, "all"]),
        )
        .all()
    )
    has_verified = len(verified_inst_reqs) > 0

    req_rows = (
        db.query(ApplicationRequirementStatus)
        .filter(
            ApplicationRequirementStatus.application_id == app.id,
            ApplicationRequirementStatus.category.in_(["document", "academic", "exam", "financial"]),
        )
        .all()
    )

    required_items: List[ApplicationDocumentChecklistItemSchema] = []
    optional_items: List[ApplicationDocumentChecklistItemSchema] = []
    missing_cnt = 0
    awaiting_cnt = 0
    rejected_cnt = 0
    replacement_cnt = 0

    today = date.today()
    for r in req_rows:
        # Exclude pure recommendation items (handled by Recommendation Management)
        if "recommend" in (r.title or "").lower():
            continue
        is_req = r.importance in ("required", "strongly_recommended")
        matched_att = next(
            (
                a
                for a in attachments
                if a.requirement_status_id == r.id
                or _category_matches_requirement(a.document_category, r.title, r.category)
            ),
            None,
        )

        state = "missing"
        att_id = None
        doc_id = None
        disp_name = None
        ver_num = None

        if matched_att is not None:
            att_id = matched_att.id
            doc_id = matched_att.document_id
            disp_name = matched_att.approved_display_name or matched_att.approved_filename
            ver_num = matched_att.approved_version_number
            doc_obj = matched_att.document
            if matched_att.status == "needs_replacement" or (
                doc_obj and doc_obj.expires_at and doc_obj.expires_at < today
            ):
                state = "needs_replacement"
                replacement_cnt += 1
            else:
                state = "attached"
        else:
            # Check if student uploaded a matching category doc that is still pending scan or rejected/quarantined
            cand_pending = next(
                (
                    d
                    for d in all_vault_docs
                    if d.scan_status in ("pending_scan", "uploaded")
                    and _category_matches_requirement(d.document_category, r.title, r.category)
                ),
                None,
            )
            cand_rejected = next(
                (
                    d
                    for d in all_vault_docs
                    if d.scan_status in ("quarantined", "scan_infected", "scan_failed")
                    and _category_matches_requirement(d.document_category, r.title, r.category)
                ),
                None,
            )
            if cand_pending is not None:
                state = "awaiting_scan"
                doc_id = cand_pending.id
                disp_name = cand_pending.display_name or cand_pending.original_filename
                awaiting_cnt += 1
            elif cand_rejected is not None:
                state = "rejected"
                doc_id = cand_rejected.id
                disp_name = cand_rejected.display_name or cand_rejected.original_filename
                rejected_cnt += 1
            elif r.status == "completed":
                state = "attached"
            else:
                state = "missing"
                if is_req:
                    missing_cnt += 1

        item_schema = ApplicationDocumentChecklistItemSchema(
            requirement_id=r.institution_requirement_id,
            requirement_status_id=r.id,
            title=r.title,
            category=r.category,
            importance=r.importance,
            is_required=is_req,
            verification_status=r.verification_status or ("verified" if has_verified else "unverified_baseline"),
            source_url=r.source_url,
            checklist_state=state,
            satisfied_by_attachment_id=att_id,
            satisfied_by_document_id=doc_id,
            satisfied_by_display_name=disp_name,
            approved_version_number=ver_num,
        )
        if is_req:
            required_items.append(item_schema)
        else:
            optional_items.append(item_schema)

    # Also count any unscanned / quarantined vault documents not yet mapped to a specific row
    if not req_rows:
        awaiting_cnt = sum(1 for d in all_vault_docs if d.scan_status in ("pending_scan", "uploaded"))
        rejected_cnt = sum(1 for d in all_vault_docs if d.scan_status in ("quarantined", "scan_infected", "scan_failed"))

    if required_items:
        ready_req = sum(1 for item in required_items if item.checklist_state == "attached")
        readiness_pct = round((ready_req / len(required_items)) * 100)
    else:
        readiness_pct = 100 if len(attachments) > 0 else 0

    coverage_notice = None
    if not has_verified:
        coverage_notice = (
            f"Institution-specific document requirements for {inst.official_name if inst else 'this university'} "
            "have not yet been verified in UniGlobe. Any baseline items shown are clearly labeled unverified; "
            "attach reusable documents from your Vault and confirm exact rules on the official admissions page."
        )

    return ApplicationDocumentChecklistResponse(
        application_id=app.id,
        institution_id=app.institution_id,
        institution_name=inst.official_name if inst else "University",
        applicant_type=app.applicant_type,
        is_submitted_locked=is_application_snapshot_locked(app),
        uploads_enabled=vault_ready,
        upload_guard_notice=None if vault_ready else vault_reason,
        has_verified_institution_requirements=has_verified,
        coverage_notice=coverage_notice,
        readiness_pct=readiness_pct,
        required_items=required_items,
        optional_items=optional_items,
        attached_documents=[_serialize_app_attachment(a) for a in attachments],
        missing_count=missing_cnt,
        awaiting_scan_count=awaiting_cnt,
        rejected_count=rejected_cnt,
        needs_replacement_count=replacement_cnt,
    )
