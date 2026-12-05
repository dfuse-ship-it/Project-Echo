from typing import Iterable, List

from sqlalchemy.orm import Session

from app.db.models import Document, Permission, User


def _user_permissions_for_org(db: Session, user: User) -> list[Permission]:
    return (
        db.query(Permission)
        .filter(Permission.organization_id == user.organization_id)
        .all()
    )


def can_user_access_document(user: User, doc: Document, org_permissions: Iterable[Permission]) -> bool:
    """Backend source of truth for document RBAC and organization isolation."""
    # Strict organization-level isolation
    if doc.organization_id != user.organization_id:
        return False

    if user.role == "ADMINISTRATOR":
        return True

    matching_perms = [
        p
        for p in org_permissions
        if (
            (p.document_id is not None and p.document_id == doc.id)
            or (p.project_id is not None and doc.project_id is not None and p.project_id == doc.project_id)
        )
        and (
            (p.user_id is not None and p.user_id == user.id)
            or (p.role is not None and p.role == user.role)
            or (p.department_id is not None and user.department_id is not None and p.department_id == user.department_id)
        )
    ]

    # Explicit user-level deny takes precedence
    for p in matching_perms:
        if p.user_id == user.id and not p.can_view:
            return False

    # Explicit grant allows viewing even on PROJECT or RESTRICTED documents
    if any(p.can_view for p in matching_perms):
        return True

    if doc.access_level == "ORG_WIDE":
        return True

    if doc.access_level == "DEPARTMENT":
        return user.department_id is not None and doc.department_id == user.department_id

    if doc.access_level == "PROJECT":
        if doc.uploaded_by_id == user.id:
            return True
        if user.role == "MANAGER" and user.department_id is not None and doc.department_id == user.department_id:
            return True
        return False

    # RESTRICTED requires ADMINISTRATOR or explicit Permission grant
    return False


def get_authorized_document_ids(db: Session, user: User) -> List[str]:
    """Return list of document IDs in the user's organization that the user is permitted to read."""
    docs = (
        db.query(Document)
        .filter(Document.organization_id == user.organization_id)
        .all()
    )
    if user.role == "ADMINISTRATOR":
        return [d.id for d in docs]

    org_perms = _user_permissions_for_org(db, user)
    return [d.id for d in docs if can_user_access_document(user, d, org_perms)]


def check_document_access(db: Session, user: User, doc: Document) -> bool:
    if doc.organization_id != user.organization_id:
        return False
    if user.role == "ADMINISTRATOR":
        return True
    org_perms = _user_permissions_for_org(db, user)
    return can_user_access_document(user, doc, org_perms)
