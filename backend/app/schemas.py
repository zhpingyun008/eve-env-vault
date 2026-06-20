"""Pydantic schemas for Env Vault."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr


# --- Auth ---
class RegisterRequest(BaseModel):
    email: str
    password: str
    name: str


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str


class UserResponse(BaseModel):
    id: str
    email: str
    name: str
    created_at: datetime
    is_admin: bool

    class Config:
        from_attributes = True


# --- Projects ---
class ProjectCreate(BaseModel):
    name: str
    description: str = ""


class ProjectResponse(BaseModel):
    id: str
    name: str
    description: str
    owner_id: str
    created_at: datetime
    member_count: int = 0

    class Config:
        from_attributes = True


class ProjectDetailResponse(ProjectResponse):
    members: list[UserResponse] = []


# --- Environments ---
class EnvironmentCreate(BaseModel):
    name: str  # dev / staging / prod


class EnvironmentResponse(BaseModel):
    id: str
    name: str
    project_id: str
    created_at: datetime

    class Config:
        from_attributes = True


# --- Variables (client-encrypted) ---
class VarsUpdateRequest(BaseModel):
    encrypted_data: str
    nonce: str
    tag: str
    key_id: str


class VarsResponse(BaseModel):
    encrypted_data: str
    nonce: str
    tag: str
    key_id: str
    updated_at: Optional[datetime] = None
    updated_by: Optional[str] = None


# --- Version History ---
class HistoryEntry(BaseModel):
    id: str
    environment_id: str
    encrypted_data: str
    nonce: str
    tag: str
    key_id: str
    message: str
    created_at: datetime
    created_by: Optional[str] = None

    class Config:
        from_attributes = True


# --- Team ---
class AddMemberRequest(BaseModel):
    email: str
    role: str = "member"


class MemberResponse(BaseModel):
    id: str
    email: str
    name: str
    role: str

    class Config:
        from_attributes = True
