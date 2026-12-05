from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.routes.auth import build_user_summary
from app.core.security import get_current_user, hash_password, log_activity, require_roles
from app.db.models import Department, Organization, User
from app.db.session import get_db
from app.schemas.api import (
    DepartmentCreateRequest,
    OrganizationUpdateRequest,
    UserCreateRequest,
    UserSummary,
    UserUpdateRequest,
)

router = APIRouter(tags=["Users & Organization"])


@router.get("/users", response_model=List[UserSummary])
def list_users(
    current_user: User = Depends(require_roles("ADMINISTRATOR", "MANAGER")),
    db: Session = Depends(get_db),
):
    users = (
        db.query(User)
        .filter(User.organization_id == current_user.organization_id)
        .order_by(User.created_at.asc())
        .all()
    )
    return [build_user_summary(db, u) for u in users]


@router.post("/users", response_model=UserSummary, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    current_user: User = Depends(require_roles("ADMINISTRATOR")),
    db: Session = Depends(get_db),
):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already exists")

    if payload.department_id:
        dept = (
            db.query(Department)
            .filter(
                Department.id == payload.department_id,
                Department.organization_id == current_user.organization_id,
            )
            .first()
        )
        if not dept:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")

    user = User(
        organization_id=current_user.organization_id,
        department_id=payload.department_id,
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        job_title=payload.job_title,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    log_activity(
        db,
        current_user.organization_id,
        current_user.id,
        "USER_CREATED",
        "user",
        user.id,
        {"role": user.role, "email": user.email},
    )
    return build_user_summary(db, user)


@router.patch("/users/{user_id}", response_model=UserSummary)
def update_user(
    user_id: str,
    payload: UserUpdateRequest,
    current_user: User = Depends(require_roles("ADMINISTRATOR")),
    db: Session = Depends(get_db),
):
    target = (
        db.query(User)
        .filter(User.id == user_id, User.organization_id == current_user.organization_id)
        .first()
    )
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    if payload.department_id is not None and payload.department_id != "":
        dept = (
            db.query(Department)
            .filter(
                Department.id == payload.department_id,
                Department.organization_id == current_user.organization_id,
            )
            .first()
        )
        if not dept:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
        target.department_id = payload.department_id
    elif payload.department_id == "":
        target.department_id = None

    if payload.full_name is not None:
        target.full_name = payload.full_name.strip()
    if payload.role is not None:
        target.role = payload.role
    if payload.job_title is not None:
        target.job_title = payload.job_title
    if payload.is_active is not None:
        target.is_active = payload.is_active

    db.commit()
    db.refresh(target)
    log_activity(
        db,
        current_user.organization_id,
        current_user.id,
        "USER_UPDATED",
        "user",
        target.id,
        {"role": target.role, "is_active": target.is_active},
    )
    return build_user_summary(db, target)


@router.get("/departments")
def list_departments(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    depts = (
        db.query(Department)
        .filter(Department.organization_id == current_user.organization_id)
        .order_by(Department.name.asc())
        .all()
    )
    return [
        {
            "id": d.id,
            "name": d.name,
            "description": d.description,
            "created_at": d.created_at,
        }
        for d in depts
    ]


@router.post("/departments", status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreateRequest,
    current_user: User = Depends(require_roles("ADMINISTRATOR")),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(Department)
        .filter(
            Department.organization_id == current_user.organization_id,
            Department.name == payload.name.strip(),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Department already exists")

    dept = Department(
        organization_id=current_user.organization_id,
        name=payload.name.strip(),
        description=payload.description,
    )
    db.add(dept)
    db.commit()
    db.refresh(dept)
    log_activity(
        db,
        current_user.organization_id,
        current_user.id,
        "DEPARTMENT_CREATED",
        "department",
        dept.id,
        {"name": dept.name},
    )
    return {"id": dept.id, "name": dept.name, "description": dept.description, "created_at": dept.created_at}


@router.get("/organization")
def get_organization(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    return {
        "id": org.id,
        "name": org.name,
        "slug": org.slug,
        "domain": org.domain,
        "created_at": org.created_at,
    }


@router.patch("/organization")
def update_organization(
    payload: OrganizationUpdateRequest,
    current_user: User = Depends(require_roles("ADMINISTRATOR")),
    db: Session = Depends(get_db),
):
    org = db.query(Organization).filter(Organization.id == current_user.organization_id).first()
    org.name = payload.name.strip()
    if payload.domain is not None:
        org.domain = payload.domain.strip() or None
    db.commit()
    db.refresh(org)
    return {"id": org.id, "name": org.name, "slug": org.slug, "domain": org.domain, "created_at": org.created_at}
