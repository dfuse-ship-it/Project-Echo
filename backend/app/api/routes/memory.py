import json
from collections import Counter, defaultdict
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import get_current_user, log_activity, require_roles
from app.db.models import (
    ActivityLog,
    Conversation,
    Decision,
    Department,
    Document,
    DocumentChunk,
    Meeting,
    Permission,
    Project,
    User,
)
from app.db.session import get_db
from app.schemas.api import PermissionCreateRequest
from app.services.embeddings import embedding_service
from app.services.graph import build_knowledge_graph
from app.services.intelligence import build_organizational_insights
from app.services.permissions import get_authorized_document_ids
from app.services.voice import transcribe_audio_bytes

router = APIRouter(tags=["Memory Intelligence, Dashboard & Governance"])


@router.get("/dashboard")
def get_dashboard(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    allowed_doc_ids = get_authorized_document_ids(db, current_user)
    docs = (
        db.query(Document)
        .filter(
            Document.organization_id == current_user.organization_id,
            Document.id.in_(allowed_doc_ids),
        )
        .order_by(Document.created_at.desc())
        .all()
        if allowed_doc_ids
        else []
    )

    processed_docs = [d for d in docs if d.processing_status == "PROCESSED"]
    total_chunks = (
        db.query(DocumentChunk)
        .filter(
            DocumentChunk.organization_id == current_user.organization_id,
            DocumentChunk.document_id.in_(allowed_doc_ids),
        )
        .count()
        if allowed_doc_ids
        else 0
    )

    projects = (
        db.query(Project)
        .filter(Project.organization_id == current_user.organization_id)
        .all()
    )
    active_projects = [p for p in projects if p.status == "ACTIVE"]

    dept_map = {
        d.id: d.name
        for d in db.query(Department).filter(Department.organization_id == current_user.organization_id).all()
    }
    proj_map = {p.id: p.name for p in projects}

    decisions = (
        db.query(Decision)
        .filter(
            Decision.organization_id == current_user.organization_id,
            Decision.document_id.in_(allowed_doc_ids),
        )
        .order_by(Decision.event_date.desc().nullslast(), Decision.created_at.desc())
        .limit(8)
        .all()
        if allowed_doc_ids
        else []
    )

    recent_searches = (
        db.query(Conversation)
        .filter(
            Conversation.organization_id == current_user.organization_id,
            Conversation.user_id == current_user.id,
        )
        .order_by(Conversation.updated_at.desc())
        .limit(6)
        .all()
    )

    # Topic frequencies
    topic_counts: Counter = Counter()
    dept_dist: Counter = Counter()
    activity_by_month: defaultdict = defaultdict(lambda: {"uploads": 0, "chunks": 0})

    for d in docs:
        dname = dept_map.get(d.department_id, "Unassigned") if d.department_id else "Unassigned"
        dept_dist[dname] += 1
        if d.topics_json:
            try:
                for t in json.loads(d.topics_json):
                    topic_counts[str(t)] += 1
            except Exception:
                pass
        key_date = (d.document_date.isoformat()[:7] if d.document_date else d.created_at.strftime("%Y-%m"))
        activity_by_month[key_date]["uploads"] += 1
        activity_by_month[key_date]["chunks"] += d.chunk_count

    activity_chart = [
        {"period": period, "uploads": vals["uploads"], "chunks": vals["chunks"]}
        for period, vals in sorted(activity_by_month.items())
    ]

    recent_logs = (
        db.query(ActivityLog)
        .filter(ActivityLog.organization_id == current_user.organization_id)
        .order_by(ActivityLog.created_at.desc())
        .limit(10)
        .all()
    )
    user_map = {
        u.id: u.full_name
        for u in db.query(User).filter(User.organization_id == current_user.organization_id).all()
    }

    return {
        "metrics": {
            "total_documents": len(docs),
            "processed_documents": len(processed_docs),
            "total_chunks": total_chunks,
            "active_projects": len(active_projects),
        },
        "recent_uploads": [
            {
                "id": d.id,
                "title": d.title,
                "file_type": d.file_type,
                "processing_status": d.processing_status,
                "document_date": d.document_date.isoformat() if d.document_date else None,
                "project_name": proj_map.get(d.project_id) if d.project_id else None,
                "department_name": dept_map.get(d.department_id) if d.department_id else None,
                "created_at": d.created_at,
            }
            for d in docs[:6]
        ],
        "recent_decisions": [
            {
                "id": dec.id,
                "document_id": dec.document_id,
                "title": dec.title,
                "event_type": dec.event_type,
                "event_date": dec.event_date.isoformat() if dec.event_date else None,
                "project_name": proj_map.get(dec.project_id) if dec.project_id else None,
            }
            for dec in decisions
        ],
        "recent_searches": [
            {
                "id": c.id,
                "title": c.title,
                "updated_at": c.updated_at,
            }
            for c in recent_searches
        ],
        "frequent_topics": [{"topic": k, "count": v} for k, v in topic_counts.most_common(8)],
        "department_distribution": [{"department": k, "count": v} for k, v in dept_dist.items()],
        "document_activity_chart": activity_chart,
        "recent_activity": [
            {
                "id": log.id,
                "action": log.action,
                "resource_type": log.resource_type,
                "user_name": user_map.get(log.user_id, "System"),
                "status": log.status,
                "created_at": log.created_at,
            }
            for log in recent_logs
        ],
    }


@router.get("/timeline")
def get_timeline(
    project_id: Optional[str] = None,
    department_id: Optional[str] = None,
    event_type: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    allowed_doc_ids = get_authorized_document_ids(db, current_user)
    if not allowed_doc_ids:
        return {"events": []}

    docs = {
        d.id: d
        for d in db.query(Document)
        .filter(
            Document.organization_id == current_user.organization_id,
            Document.id.in_(allowed_doc_ids),
        )
        .all()
    }
    dept_map = {
        d.id: d.name
        for d in db.query(Department).filter(Department.organization_id == current_user.organization_id).all()
    }
    proj_map = {
        p.id: p.name
        for p in db.query(Project).filter(Project.organization_id == current_user.organization_id).all()
    }

    dec_q = db.query(Decision).filter(
        Decision.organization_id == current_user.organization_id,
        Decision.document_id.in_(allowed_doc_ids),
    )
    if project_id:
        dec_q = dec_q.filter(Decision.project_id == project_id)
    if department_id:
        dec_q = dec_q.filter(Decision.department_id == department_id)
    if event_type:
        dec_q = dec_q.filter(Decision.event_type == event_type)

    decisions = dec_q.all()

    mtg_q = db.query(Meeting).filter(
        Meeting.organization_id == current_user.organization_id,
        Meeting.document_id.in_(allowed_doc_ids),
    )
    if project_id:
        mtg_q = mtg_q.filter(Meeting.project_id == project_id)
    if department_id:
        mtg_q = mtg_q.filter(Meeting.department_id == department_id)
    meetings = mtg_q.all() if (not event_type or event_type == "MEETING") else []

    events = []
    for m in meetings:
        doc = docs.get(m.document_id)
        events.append(
            {
                "id": f"mtg-{m.id}",
                "kind": "MEETING",
                "event_type": "MEETING",
                "title": m.title,
                "description": m.summary or "",
                "event_date": m.meeting_date.isoformat() if m.meeting_date else None,
                "project_id": m.project_id,
                "project_name": proj_map.get(m.project_id) if m.project_id else None,
                "department_id": m.department_id,
                "department_name": dept_map.get(m.department_id) if m.department_id else None,
                "document_id": m.document_id,
                "document_title": doc.title if doc else "Document",
                "owner": None,
                "source_excerpt": m.summary,
            }
        )

    for dec in decisions:
        doc = docs.get(dec.document_id)
        events.append(
            {
                "id": dec.id,
                "kind": "DECISION",
                "event_type": dec.event_type,
                "title": dec.title,
                "description": dec.description,
                "event_date": dec.event_date.isoformat() if dec.event_date else None,
                "project_id": dec.project_id,
                "project_name": proj_map.get(dec.project_id) if dec.project_id else None,
                "department_id": dec.department_id,
                "department_name": dept_map.get(dec.department_id) if dec.department_id else None,
                "document_id": dec.document_id,
                "document_title": doc.title if doc else "Document",
                "owner": dec.owner,
                "source_excerpt": dec.source_excerpt,
            }
        )

    # Also include documents that didn't emit explicit Meeting/Decision rows so every timeline is grounded
    covered_docs = {e["document_id"] for e in events}
    for doc_id, doc in docs.items():
        if project_id and doc.project_id != project_id:
            continue
        if department_id and doc.department_id != department_id:
            continue
        if event_type and event_type != "DOCUMENT":
            continue
        if doc_id not in covered_docs:
            events.append(
                {
                    "id": f"doc-{doc.id}",
                    "kind": "DOCUMENT",
                    "event_type": "DOCUMENT",
                    "title": doc.title,
                    "description": doc.summary or f"Uploaded {doc.file_type} document",
                    "event_date": doc.document_date.isoformat() if doc.document_date else None,
                    "project_id": doc.project_id,
                    "project_name": proj_map.get(doc.project_id) if doc.project_id else None,
                    "department_id": doc.department_id,
                    "department_name": dept_map.get(doc.department_id) if doc.department_id else None,
                    "document_id": doc.id,
                    "document_title": doc.title,
                    "owner": None,
                    "source_excerpt": doc.summary,
                }
            )

    events.sort(key=lambda e: (e["event_date"] or "9999-99-99", e["title"]))
    return {"events": events}


@router.get("/graph")
def get_knowledge_graph(
    project_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return build_knowledge_graph(db, current_user, project_id=project_id)


@router.get("/insights")
def get_insights(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    allowed_doc_ids = get_authorized_document_ids(db, current_user)
    return build_organizational_insights(db, current_user, allowed_doc_ids)


@router.get("/permissions")
def list_permissions(
    current_user: User = Depends(require_roles("ADMINISTRATOR", "MANAGER")),
    db: Session = Depends(get_db),
):
    perms = (
        db.query(Permission)
        .filter(Permission.organization_id == current_user.organization_id)
        .order_by(Permission.created_at.desc())
        .all()
    )
    doc_map = {
        d.id: d.title
        for d in db.query(Document).filter(Document.organization_id == current_user.organization_id).all()
    }
    proj_map = {
        p.id: p.name
        for p in db.query(Project).filter(Project.organization_id == current_user.organization_id).all()
    }
    dept_map = {
        d.id: d.name
        for d in db.query(Department).filter(Department.organization_id == current_user.organization_id).all()
    }
    user_map = {
        u.id: u.full_name
        for u in db.query(User).filter(User.organization_id == current_user.organization_id).all()
    }
    return [
        {
            "id": p.id,
            "document_id": p.document_id,
            "document_title": doc_map.get(p.document_id) if p.document_id else None,
            "project_id": p.project_id,
            "project_name": proj_map.get(p.project_id) if p.project_id else None,
            "department_id": p.department_id,
            "department_name": dept_map.get(p.department_id) if p.department_id else None,
            "user_id": p.user_id,
            "user_name": user_map.get(p.user_id) if p.user_id else None,
            "role": p.role,
            "can_view": p.can_view,
            "can_edit": p.can_edit,
            "can_delete": p.can_delete,
            "created_at": p.created_at,
        }
        for p in perms
    ]


@router.post("/permissions", status_code=status.HTTP_201_CREATED)
def create_permission(
    payload: PermissionCreateRequest,
    current_user: User = Depends(require_roles("ADMINISTRATOR")),
    db: Session = Depends(get_db),
):
    if not payload.document_id and not payload.project_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Specify document_id or project_id")
    if not payload.user_id and not payload.role and not payload.department_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Specify user_id, role, or department_id")

    perm = Permission(
        organization_id=current_user.organization_id,
        document_id=payload.document_id or None,
        project_id=payload.project_id or None,
        department_id=payload.department_id or None,
        user_id=payload.user_id or None,
        role=payload.role or None,
        can_view=payload.can_view,
        can_edit=payload.can_edit,
        can_delete=payload.can_delete,
        granted_by_id=current_user.id,
    )
    db.add(perm)
    db.commit()
    db.refresh(perm)
    log_activity(
        db,
        current_user.organization_id,
        current_user.id,
        "PERMISSION_CREATED",
        "permission",
        perm.id,
        {"document_id": perm.document_id, "project_id": perm.project_id, "can_view": perm.can_view},
    )
    return {"id": perm.id, "status": "created"}


@router.delete("/permissions/{permission_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_permission(
    permission_id: str,
    current_user: User = Depends(require_roles("ADMINISTRATOR")),
    db: Session = Depends(get_db),
):
    perm = (
        db.query(Permission)
        .filter(
            Permission.id == permission_id,
            Permission.organization_id == current_user.organization_id,
        )
        .first()
    )
    if not perm:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Permission rule not found")
    db.delete(perm)
    db.commit()


@router.post("/voice/transcribe")
async def transcribe_voice(
    audio: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    raw = await audio.read()
    try:
        result = transcribe_audio_bytes(raw, audio.content_type or "audio/webm", audio.filename or "voice.webm")
        log_activity(
            db,
            current_user.organization_id,
            current_user.id,
            "VOICE_TRANSCRIBED",
            "voice",
            None,
            {"provider": result["provider"]},
        )
        return result
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail=str(exc))


@router.get("/activity-logs")
def get_activity_logs(
    current_user: User = Depends(require_roles("ADMINISTRATOR", "MANAGER")),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(ActivityLog)
        .filter(ActivityLog.organization_id == current_user.organization_id)
        .order_by(ActivityLog.created_at.desc())
        .limit(100)
        .all()
    )
    user_map = {
        u.id: u.full_name
        for u in db.query(User).filter(User.organization_id == current_user.organization_id).all()
    }
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "user_name": user_map.get(l.user_id, "System"),
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "details": json.loads(l.details_json) if l.details_json else None,
            "status": l.status,
            "created_at": l.created_at,
        }
        for l in logs
    ]


@router.get("/settings/system")
def get_system_settings(current_user: User = Depends(get_current_user)):
    settings = get_settings()
    return {
        "app_name": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
        "database_backend": "PostgreSQL + pgvector" if settings.is_postgres else "SQLite + Persistent Local Vector Store",
        "gemini_configured": settings.gemini_configured,
        "gemini_model": settings.GEMINI_MODEL,
        "embedding_model": embedding_service.active_model_name,
        "embedding_dimensions": settings.EMBEDDING_DIMENSIONS,
        "chunk_size_tokens": settings.CHUNK_SIZE_TOKENS,
        "chunk_overlap_tokens": settings.CHUNK_OVERLAP_TOKENS,
        "max_upload_size_mb": settings.MAX_UPLOAD_SIZE_MB,
        "voice_server_provider": settings.VOICE_SERVER_PROVIDER,
        "user_role": current_user.role,
    }
