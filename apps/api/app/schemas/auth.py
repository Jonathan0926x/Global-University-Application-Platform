from datetime import date
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from typing import Optional
from uuid import UUID


class UserResponse(BaseModel):
    id: UUID
    external_auth_id: str
    email: EmailStr
    account_status: str
    role: str = "student"
    preferred_language: str

    model_config = ConfigDict(from_attributes=True)


class AuthSessionResponse(BaseModel):
    authenticated: bool
    user: Optional[UserResponse] = None
    has_profile: bool = False
    applicant_type: Optional[str] = None


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    authenticated: bool = True
    user: UserResponse
    has_profile: bool = False
    applicant_type: Optional[str] = None


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    first_name: Optional[str] = Field(None, max_length=100)
    last_name: Optional[str] = Field(None, max_length=100)
    preferred_first_name: Optional[str] = Field(None, max_length=100)
    date_of_birth: Optional[date] = None
    phone_number: Optional[str] = Field(None, max_length=20)
    preferred_language: str = Field("fr-FR", max_length=10)
    citizenship_country: Optional[str] = Field(None, max_length=2)
    country_of_residence: Optional[str] = Field(None, max_length=2)
    address_line_1: Optional[str] = Field(None, max_length=200)
    city: Optional[str] = Field(None, max_length=100)
    applicant_type: Optional[str] = Field(None, max_length=20)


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
