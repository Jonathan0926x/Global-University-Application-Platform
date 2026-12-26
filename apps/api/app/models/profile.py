import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, SmallInteger, Date, DateTime, ForeignKey, CHAR, Numeric, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship
from app.database import Base


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)

    # Legal Name
    first_name = Column(String(100), nullable=True)
    middle_name = Column(String(100), nullable=True)
    last_name = Column(String(100), nullable=True)
    suffix = Column(String(20), nullable=True)

    # International and preferred name handling
    preferred_first_name = Column(String(100), nullable=True)
    preferred_last_name = Column(String(100), nullable=True)
    name_format = Column(String(20), default="western") # western, eastern, single_name
    full_name_native_script = Column(String(200), nullable=True)

    # Demographics
    date_of_birth = Column(Date, nullable=True)
    gender = Column(String(30), nullable=True)
    pronouns = Column(String(50), nullable=True)

    # Contact & Address
    phone_country_code = Column(String(5), nullable=True)
    phone_number = Column(String(20), nullable=True)
    address_line_1 = Column(String(200), nullable=True)
    address_line_2 = Column(String(200), nullable=True)
    city = Column(String(100), nullable=True)
    state_province = Column(String(100), nullable=True)
    postal_code = Column(String(20), nullable=True)
    country_code = Column(CHAR(2), nullable=True)
    country_of_residence = Column(CHAR(2), nullable=True)
    residency_status = Column(String(50), nullable=True)

    # Pathway context (First-Year, Transfer, or Both)
    applicant_type = Column(String(20), default="undecided", nullable=False, index=True)
    intended_enrollment_term = Column(String(20), nullable=True)
    intended_enrollment_year = Column(Integer, nullable=True)
    intended_major = Column(String(200), nullable=True)
    intended_degree_level = Column(String(30), default="bachelors")
    secondary_interests = Column(JSONB, default=list)
    preferred_countries = Column(JSONB, default=list)
    languages_spoken = Column(JSONB, default=list)
    personal_background = Column(Text, nullable=True)
    financial_aid_interest = Column(String(40), nullable=True)
    annual_budget_amount = Column(Numeric(10, 2), nullable=True)
    annual_budget_currency = Column(CHAR(3), default="USD", nullable=True)

    # Progress & Completion
    profile_completion_pct = Column(SmallInteger, default=0)

    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="profile")
    first_year_profile = relationship("FirstYearProfile", back_populates="profile", uselist=False, cascade="all, delete-orphan")
    transfer_profile = relationship("TransferProfile", back_populates="profile", uselist=False, cascade="all, delete-orphan")
    citizenships = relationship("CitizenshipRecord", back_populates="profile", cascade="all, delete-orphan")
    enrollments = relationship("EnrollmentRecord", back_populates="profile", cascade="all, delete-orphan", order_by="EnrollmentRecord.display_order")
    standardized_tests = relationship("StandardizedTest", back_populates="profile", cascade="all, delete-orphan")
    extracurriculars = relationship("ExtracurricularActivity", back_populates="profile", cascade="all, delete-orphan", order_by="ExtracurricularActivity.display_order")
    applications = relationship("Application", back_populates="profile", cascade="all, delete-orphan")
    documents = relationship("Document", back_populates="profile", cascade="all, delete-orphan")


class FirstYearProfile(Base):
    """First-year-specific secondary school, curriculum, examination, and academic profile."""
    __tablename__ = "first_year_profiles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id = Column(UUID(as_uuid=True), ForeignKey("student_profiles.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)

    secondary_school_name = Column(String(300), nullable=True)
    secondary_school_country = Column(CHAR(2), nullable=True)
    secondary_school_city = Column(String(100), nullable=True)
    graduation_date = Column(Date, nullable=True)
    high_school_curriculum = Column(String(120), nullable=True)  # Haitian NS4, French Bac, IB, US High School, A-Levels
    examination_system = Column(String(120), nullable=True)      # MENFP Bac, French Bac, IB, SAT/AP, Cambridge
    predicted_or_final_results = Column(Text, nullable=True)
    secondary_gpa = Column(Numeric(5, 2), nullable=True)
    secondary_gpa_scale = Column(Numeric(5, 2), default=20.0, nullable=True)
    counselor_name = Column(String(200), nullable=True)
    counselor_email = Column(String(255), nullable=True)

    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    profile = relationship("StudentProfile", back_populates="first_year_profile")


class TransferProfile(Base):
    """Transfer-specific current/previous college, GPA, credits, and transcript readiness profile."""
    __tablename__ = "transfer_profiles"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id = Column(UUID(as_uuid=True), ForeignKey("student_profiles.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)

    current_institution_id = Column(UUID(as_uuid=True), ForeignKey("institutions.id", ondelete="SET NULL"), nullable=True)
    current_institution_name = Column(String(300), nullable=True)
    current_institution_country = Column(CHAR(2), nullable=True)
    previous_institutions = Column(JSONB, default=list)
    academic_standing = Column(String(50), default="good_standing", nullable=True)  # good_standing, honors, probation, leave
    cumulative_college_gpa = Column(Numeric(4, 2), nullable=True)
    gpa_scale = Column(Numeric(4, 2), default=4.0, nullable=True)
    earned_credits = Column(Numeric(6, 1), default=0, nullable=True)
    credit_system = Column(String(40), default="semester_hours", nullable=True)  # semester_hours, quarter_hours, ects, local_units
    intended_transfer_major = Column(String(200), nullable=True)
    transcript_status = Column(String(40), default="pending", nullable=True)  # pending, unofficial_ready, official_ready, evaluation_needed
    syllabus_status = Column(String(40), default="not_started", nullable=True)  # not_started, partial, complete

    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)

    profile = relationship("StudentProfile", back_populates="transfer_profile")
    current_institution = relationship("Institution")


class CitizenshipRecord(Base):
    __tablename__ = "citizenship_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id = Column(UUID(as_uuid=True), ForeignKey("student_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    country_code = Column(CHAR(2), nullable=False)
    citizenship_type = Column(String(30), default="citizen") # citizen, dual_citizen, permanent_resident
    is_primary = Column(CHAR(1), default="Y")
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    profile = relationship("StudentProfile", back_populates="citizenships")
