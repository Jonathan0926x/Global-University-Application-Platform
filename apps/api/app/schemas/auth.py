from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from typing import Optional
from uuid import UUID


class UserResponse(BaseModel):
    id: UUID
    external_auth_id: str
    email: EmailStr
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    account_status: str
    role: str = "student"
    applicant_type: Optional[str] = None
    pathway_confirmed_at: Optional[datetime] = None
    terms_accepted_at: Optional[datetime] = None
    pathway_change_count: int = 0
    preferred_language: str

    model_config = ConfigDict(from_attributes=True)


class AuthSessionResponse(BaseModel):
    authenticated: bool
    user: Optional[UserResponse] = None
    has_profile: bool = False
    applicant_type: Optional[str] = None
    requires_pathway_selection: bool = False
    portal_route: str = "/select-pathway"


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    authenticated: bool = True
    user: UserResponse
    has_profile: bool = False
    applicant_type: Optional[str] = None
    requires_pathway_selection: bool = False
    portal_route: str = "/select-pathway"


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: Optional[str] = Field(None, max_length=128)
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    preferred_first_name: Optional[str] = Field(None, max_length=100)
    date_of_birth: Optional[date] = None
    phone_number: Optional[str] = Field(None, max_length=20)
    preferred_language: str = Field("fr-FR", max_length=10)
    citizenship_country: Optional[str] = Field(None, max_length=3)
    country_of_residence: Optional[str] = Field(None, max_length=3)
    address_line_1: Optional[str] = Field(None, max_length=200)
    city: Optional[str] = Field(None, max_length=100)
    applicant_type: Optional[str] = Field(None, max_length=20)
    accept_terms: bool = True


class PathwaySelectRequest(BaseModel):
    applicant_type: str = Field(..., max_length=20)


class PathwayChangeRequest(BaseModel):
    target_pathway: str = Field(..., max_length=20)
    confirm_impact: bool = False
    reason: str = Field(..., min_length=5, max_length=500)


class PathwayChangeResponse(BaseModel):
    user: UserResponse
    previous_pathway: Optional[str] = None
    active_pathway: str
    portal_route: str
    preserved_applications_count: int
    message: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    message: str
    dev_reset_token: Optional[str] = None


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., min_length=8, max_length=128)
