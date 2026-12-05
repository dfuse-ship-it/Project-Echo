from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user, log_activity, require_roles
from app.db.models import Decision, Department, Document, Meeting, Project, User
from app.db.session import get_db
from app.schemas.api import ProjectCreateRequest, ProjectUpdateRequest
from app.services.permissions import get_authorized_document_ids

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.get("")
def list_projects(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    projects = (
        db.query(Project)
        .filter(Project.organization_id == current_user.organization_id)
        .order_by(Project.created_at.desc())
        .all()
    )
    dept_map = {
        d.id: d.name
        for d in db.query(Department).filter(Department.organization_id == current_user.organization_id).all()
    }
    allowed_doc_ids = set(get_authorized_document_ids(db, current_user))
    docs = (
        db.query(Document)
        .filter(
            Document.organization_id == current_user.organization_id,
            Document.id.in_(allowed_doc_ids) if allowed_doc_ids else False,
        )
        .all()
        if allowed_doc_ids
        else []
    )
    decisions = (
        db.query(Decision)
        .filter(
            Decision.organization_id == current_user.organization_id,
            Decision.document_id.in_(allowed_doc_ids) if allowed_doc_ids else False,
        )
        .all()
        if allowed_doc_ids
        else []
    )

    out = []
    for p in projects:
        p_docs = [d for d in docs if d.project_id == p.id]
        p_decs = [dec for dec in decisions if dec.project_id == p.id]
        out.append(
            {
                "id": p.id,
                "name": p.name,
                "code": p.code,
                "description": p.description,
                "status": p.status,
                "budget": p.budget,
                "department_id": p.department_id,
                "department_name": dept_map.get(p.department_id) if p.department_id else None,
                "document_count": len(p_docs),
                "decision_count": len(p_decs),
                "created_at": p.created_at,
                "updated_at": p.updated_at,
            }
        )
    return out


@router.post("", status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreateRequest,
    current_user: User = Depends(require_roles("ADMINISTRATOR", "MANAGER")),
    db: Session = Depends(get_db),
):
    dup = (
        db.query(Project)
        .filter(
            Project.organization_id == current_user.organization_id,
            Project.name == payload.name.strip(),
        )
        .first()
    )
    if dup:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Project with this name already exists")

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

    proj = Project(
        organization_id=current_user.organization_id,
        department_id=payload.department_id,
        name=payload.name.strip(),
        code=payload.code,
        description=payload.description,
        status=payload.status,
        budget=payload.budget,
        created_by_id=current_user.id,
    )
    db.add(proj)
    db.commit()
    db.refresh(proj)
    log_activity(db, current_user.organization_id, current_user.id, "PROJECT_CREATED", "project", proj.id, {"name": proj.name})
    return {
        "id": proj.id,
        "name": proj.name,
        "code": proj.code,
        "description": proj.description,
        "status": proj.status,
        "budget": proj.budget,
        "department_id": proj.department_id,
        "created_at": proj.created_at,
    }


@router.patch("/{project_id}")
def update_project(
    project_id: str,
    payload: ProjectUpdateRequest,
    current_user: User = Depends(require_roles("ADMINISTRATOR", "MANAGER")),
    db: Session = Depends(get_db),
):
    proj = (
        db.query(Project)
        .filter(Project.id == project_id, Project.organization_id == current_user.organization_id)
        .first()
    )
    if not proj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    if payload.name is not None:
        proj.name = payload.name.strip()
    if payload.description is not None:
        proj.description = payload.description
    if payload.department_id is not None:
        proj.department_id = payload.department_id or None
    if payload.status is not None:
        proj.status = payload.status
    if payload.budget is not None:
        proj.budget = payload.budget
    db.commit()
    db.refresh(proj)
    return proj


@router.get("/{project_id}/memory")
def get_project_memory(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = (
        db.query(Project)
        .filter(Project.id == project_id, Project.organization_id == current_user.organization_id)
        .first()
    )
    if not proj:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    allowed_doc_ids = get_authorized_document_ids(db, current_user)
    docs = (
        db.query(Document)
        .filter(
            Document.organization_id == current_user.organization_id,
            Document.project_id == project_id,
            Document.id.in_(allowed_doc_ids) if allowed_doc_ids else False,
        )
        .order_by(Document.document_date.asc().nullslast(), Document.created_at.asc())
        .all()
        if allowed_doc_ids
        else []
    )
    doc_ids = [d.id for d in docs]
    decisions = (
        db.query(Decision)
        .filter(Decision.document_id.in_(doc_ids))
        .order_by(Decision.event_date.asc().nullslast())
        .all()
        if doc_ids
        else []
    )
    meetings = (
        db.query(Meeting)
        .filter(Meeting.document_id.in_(doc_ids))
        .order_by(Meeting.meeting_date.asc().nullslast())
        .all()
        if doc_ids
        else []
    )

    return {
        "project": {
            "id": proj.id,
            "name": proj.name,
            "code": proj.code,
            "description": proj.description,
            "status": proj.status,
            "budget": proj.budget,
        },
        "documents": [
            {
                "id": d.id,
                "title": d.title,
                "file_type": d.file_type,
                "document_date": d.document_date.isoformat() if d.document_date else None,
                "processing_status": d.processing_status,
                "access_level": d.access_level,
                "summary": d.summary,
                "chunk_count": d.chunk_count,
            }
            for d in docs
        ],
        "decisions": [
            {
                "id": dec.id,
                "document_id": dec.document_id,
                "title": dec.title,
                "description": dec.description,
                "event_type": dec.event_type,
                "event_date": dec.event_date.isoformat() if dec.event_date else None,
                "owner": dec.owner,
                "source_excerpt": dec.source_excerpt,
            }
            for dec in decisions
        ],
        "meetings": [
            {
                "id": m.id,
                "document_id": m.document_id,
                "title": m.title,
                "meeting_date": m.meeting_date.isoformat() if m.meeting_date else None,
                "summary": m.summary,
            }
            for m in meetings
        ],
    }
