import re
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    log_activity,
    verify_password,
)
from app.db.models import Department, Organization, User
from app.db.session import get_db
from app.schemas.api import AuthResponse, LoginRequest, RegisterRequest, UserSummary

router = APIRouter(prefix="/auth", tags=["Authentication"])


def build_user_summary(db: Session, user: User) -> UserSummary:
    org = db.query(Organization).filter(Organization.id == user.organization_id).first()
    dept = (
        db.query(Department).filter(Department.id == user.department_id).first()
        if user.department_id
        else None
    )
    return UserSummary(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        job_title=user.job_title,
        organization_id=user.organization_id,
        organization_name=org.name if org else "Organization",
        department_id=user.department_id,
        department_name=dept.name if dept else None,
        is_active=user.is_active,
        created_at=user.created_at,
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        if user:
            log_activity(
                db, user.organization_id, user.id, "LOGIN_FAILED", "user", user.id, status_str="DENIED"
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated",
        )

    token = create_access_token(user)
    log_activity(db, user.organization_id, user.id, "USER_LOGIN", "user", user.id)
    return AuthResponse(access_token=token, user=build_user_summary(db, user))


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")

    org = None
    assigned_role = "EMPLOYEE"
    if payload.organization_slug:
        slug = re.sub(r"[^a-z0-9-]", "-", payload.organization_slug.lower()).strip("-")
        org = db.query(Organization).filter(Organization.slug == slug).first()
        if not org:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization workspace not found")
    else:
        org_name = (payload.organization_name or f"{payload.full_name}'s Workspace").strip()
        base_slug = re.sub(r"[^a-z0-9]+", "-", org_name.lower()).strip("-") or "workspace"
        slug = base_slug
        idx = 1
        while db.query(Organization).filter(Organization.slug == slug).first():
            idx += 1
            slug = f"{base_slug}-{idx}"
        org = Organization(name=org_name, slug=slug)
        db.add(org)
        db.flush()
        assigned_role = "ADMINISTRATOR"

    dept = db.query(Department).filter(Department.organization_id == org.id).first()
    if dept is None:
        dept = Department(organization_id=org.id, name="General", description="Default department")
        db.add(dept)
        db.flush()

    user = User(
        organization_id=org.id,
        department_id=dept.id,
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=assigned_role,
        job_title=payload.job_title,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    log_activity(db, org.id, user.id, "USER_REGISTERED", "user", user.id, {"role": assigned_role})
    return AuthResponse(access_token=create_access_token(user), user=build_user_summary(db, user))


@router.get("/me", response_model=UserSummary)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_user_summary(db, current_user)
