"""
Models for Catalog-Wide University Application Destination Verification & Audit Trail
(Sections 3, 5, 6, 7).

Design Guarantees:
1. Covers every institution in the UniGlobe catalog without fabricating URLs or
   falsely marking unverified or homepage links as verified portals.
2. Preserves separate `first_year_application_destination` and `transfer_application_destination`
   where pathways differ, alongside `first_year_verified` and `transfer_verified`.
3. Keeps all verification metadata internal for administrative governance while exposing
   a single clean student-facing destination action.
4. Logs every administrative verification, reverification, or availability update to an
   append-only audit table (`institution_destination_audits`).
"""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


VALID_DESTINATION_VERIFICATION_STATUSES = (
    "verified",
    "pending_verification",
    "temporarily_unavailable",
)

VALID_DESTINATION_SUBMISSION_METHODS = (
    "direct_uniglobe",
    "official_university_portal",
    "official_application_network",
    "official_national_system",
    "pending_verification",
)

VALID_DESTINATION_SOURCE_TIERS = (
    "official_admissions_website",
    "official_application_instructions",
    "official_linked_platform",
    "official_national_system",
)


class InstitutionApplicationDestination(Base):
    """
    Canonical per-institution application destination record across all 7,411+ catalog institutions.
    """
    __tablename__ = "institution_application_destinations"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    official_institution_name = Column(String(500), nullable=False)
    country_code = Column(String(2), nullable=False, index=True)

    official_admissions_website = Column(Text, nullable=True)
    admissions_website_verified = Column(Boolean, default=False, nullable=False)

    actual_application_destination = Column(Text, nullable=True)
    first_year_application_destination = Column(Text, nullable=True)
    transfer_application_destination = Column(Text, nullable=True)

    supported_applicant_pathways = Column(
        JSONB,
        default=lambda: ["first_year", "transfer"],
        nullable=False,
    )
    submission_method = Column(
        String(60),
        default="pending_verification",
        nullable=False,
        index=True,
    )
    platform_name = Column(String(200), nullable=True)

    verification_status = Column(
        String(40),
        default="pending_verification",
        nullable=False,
        index=True,
    )
    # verified | pending_verification | temporarily_unavailable
    first_year_verified = Column(Boolean, default=False, nullable=False, index=True)
    transfer_verified = Column(Boolean, default=False, nullable=False, index=True)

    source_tier = Column(String(60), nullable=True)
    # official_admissions_website | official_application_instructions | official_linked_platform | official_national_system
    verification_source_name = Column(String(240), nullable=True)
    verification_source_url = Column(Text, nullable=True)
    last_verified_at = Column(DateTime(timezone=True), nullable=True)
    verified_by_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verification_notes = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    institution = relationship("Institution")
    audits = relationship(
        "InstitutionDestinationAudit",
        back_populates="destination",
        passive_deletes="all",
        order_by="InstitutionDestinationAudit.created_at.desc()",
    )


class InstitutionDestinationAudit(Base):
    """
    Append-only audit trail for administrative destination verification updates.
    """
    __tablename__ = "institution_destination_audits"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    destination_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institution_application_destinations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    institution_id = Column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_status = Column(String(40), nullable=True)
    to_status = Column(String(40), nullable=False, index=True)
    action = Column(String(60), nullable=False)
    # systematic_seed_verified | admin_verified | marked_temporarily_unavailable | reverified | reset_pending_verification | homepage_collision_demoted

    actor_user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    actor_role = Column(String(40), default="system", nullable=False)
    actor_email = Column(String(255), nullable=True)

    previous_destinations_json = Column(JSONB, default=dict, nullable=False)
    updated_destinations_json = Column(JSONB, default=dict, nullable=False)
    verification_source_name = Column(String(240), nullable=True)
    verification_source_url = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    destination = relationship("InstitutionApplicationDestination", back_populates="audits")
