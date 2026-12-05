from datetime import date, datetime
from typing import Any, List, Optional
from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4)


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    organization_name: Optional[str] = Field(default=None, max_length=160)
    organization_slug: Optional[str] = Field(default=None, max_length=120)
    job_title: Optional[str] = Field(default=None, max_length=120)


class UserSummary(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    job_title: Optional[str] = None
    organization_id: str
    organization_name: str
    department_id: Optional[str] = None
    department_name: Optional[str] = None
    is_active: bool
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserSummary


class UserCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    role: str = Field(pattern="^(ADMINISTRATOR|MANAGER|EMPLOYEE)$")
    department_id: Optional[str] = None
    job_title: Optional[str] = None


class UserUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    role: Optional[str] = Field(default=None, pattern="^(ADMINISTRATOR|MANAGER|EMPLOYEE)$")
    department_id: Optional[str] = None
    job_title: Optional[str] = None
    is_active: Optional[bool] = None


class DepartmentCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: Optional[str] = None


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    code: Optional[str] = Field(default=None, max_length=40)
    description: Optional[str] = None
    department_id: Optional[str] = None
    status: str = Field(default="ACTIVE", pattern="^(ACTIVE|AT_RISK|COMPLETED|ON_HOLD)$")
    budget: Optional[str] = None


class ProjectUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    department_id: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(ACTIVE|AT_RISK|COMPLETED|ON_HOLD)$")
    budget: Optional[str] = None


class PermissionCreateRequest(BaseModel):
    document_id: Optional[str] = None
    project_id: Optional[str] = None
    department_id: Optional[str] = None
    user_id: Optional[str] = None
    role: Optional[str] = Field(default=None, pattern="^(ADMINISTRATOR|MANAGER|EMPLOYEE)$")
    can_view: bool = True
    can_edit: bool = False
    can_delete: bool = False


class DocumentAccessUpdateRequest(BaseModel):
    access_level: str = Field(pattern="^(ORG_WIDE|DEPARTMENT|PROJECT|RESTRICTED)$")
    department_id: Optional[str] = None
    project_id: Optional[str] = None


class ChatQueryRequest(BaseModel):
    question: str = Field(min_length=2, max_length=4000)
    conversation_id: Optional[str] = None
    project_id: Optional[str] = None
    was_voice: bool = False


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    project_id: Optional[str] = None
    top_k: int = Field(default=10, ge=1, le=30)


class OrganizationUpdateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    domain: Optional[str] = None
