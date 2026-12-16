import re
from pydantic import BaseModel, Field, field_validator
from typing import List, Optional
from enum import Enum
from datetime import datetime

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")

class UserRole(str, Enum):
    ADMIN = "Admin"
    COMPLIANCE_OFFICER = "Compliance Officer"

class UserRegister(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=5, max_length=150)
    password: str = Field(..., min_length=6, max_length=100)
    organization_name: str = Field(..., min_length=2, max_length=100)

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not EMAIL_REGEX.match(cleaned):
            raise ValueError("Please enter a valid work email address (e.g. name@company.com).")
        return cleaned

    @field_validator("name")
    @classmethod
    def validate_name_not_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Full Name must contain at least 2 characters.")
        return cleaned

    @field_validator("organization_name")
    @classmethod
    def validate_org_not_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Organization / Company Name must contain at least 2 characters.")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password_min_len(cls, v: str) -> str:
        if len(v) < 6:
            raise ValueError("Password is too short — minimum 6 characters required for account security.")
        return v

class UserLogin(BaseModel):
    email: str
    password: str

class RefreshTokenRequest(BaseModel):
    refresh_token: str

class UserResponse(BaseModel):
    user_id: str
    name: str
    email: str
    role: UserRole
    org_id: str
    org_name: str
    created_at: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse

class PromoteUserRequest(BaseModel):
    user_id: str
    new_role: UserRole

class CreateUserByAdminRequest(BaseModel):
    name: str
    email: str
    password: str
    role: UserRole
    org_id: Optional[str] = None
    organization_name: Optional[str] = None

class AdminBootstrapRequest(BaseModel):
    secret_key: str
    name: str
    email: str
    password: str
    organization_name: str = "Primary Admin Org"

class OrgSummary(BaseModel):
    org_id: str
    org_name: str
    user_count: int
    package_count: int

class AdminStatsResponse(BaseModel):
    total_users: int
    total_organizations: int
    total_packages: int
    organizations: List[OrgSummary]
