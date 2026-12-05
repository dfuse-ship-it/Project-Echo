import json
from datetime import date
from typing import Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import get_current_user, log_activity, require_roles
from app.db.models import Department, Document, DocumentChunk, Project, User
from app.db.session import get_db
from app.schemas.api import DocumentAccessUpdateRequest
from app.services.extractor import ExtractionError, extract_text_from_file
from app.services.permissions import check_document_access, get_authorized_document_ids
from app.services.pipeline import process_document_background, process_document_sync
from app.services.storage import get_storage_backend

router = APIRouter(prefix="/documents", tags=["Documents"])


def _serialize_doc(doc: Document, dept_map: dict, proj_map: dict, user_map: dict) -> dict:
    topics = []
    if doc.topics_json:
        try:
            topics = json.loads(doc.topics_json)
        except Exception:
            topics = []
    return {
        "id": doc.id,
        "title": doc.title,
        "original_filename": doc.original_filename,
        "file_type": doc.file_type,
        "mime_type": doc.mime_type,
        "file_size_bytes": doc.file_size_bytes,
        "document_date": doc.document_date.isoformat() if doc.document_date else None,
        "processing_status": doc.processing_status,
        "error_message": doc.error_message,
        "access_level": doc.access_level,
        "chunk_count": doc.chunk_count,
        "summary": doc.summary,
        "topics": topics,
        "department_id": doc.department_id,
        "department_name": dept_map.get(doc.department_id) if doc.department_id else None,
        "project_id": doc.project_id,
        "project_name": proj_map.get(doc.project_id) if doc.project_id else None,
        "uploaded_by_id": doc.uploaded_by_id,
        "uploaded_by_name": user_map.get(doc.uploaded_by_id) if doc.uploaded_by_id else None,
        "created_at": doc.created_at,
        "updated_at": doc.updated_at,
    }


@router.get("")
def list_documents(
    project_id: Optional[str] = None,
    department_id: Optional[str] = None,
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    allowed_ids = get_authorized_document_ids(db, current_user)
    if not allowed_ids:
        return []

    q = db.query(Document).filter(
        Document.organization_id == current_user.organization_id,
        Document.id.in_(allowed_ids),
    )
    if project_id:
        q = q.filter(Document.project_id == project_id)
    if department_id:
        q = q.filter(Document.department_id == department_id)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (Document.title.ilike(like))
            | (Document.original_filename.ilike(like))
            | (Document.extracted_text.ilike(like))
        )

    docs = q.order_by(Document.created_at.desc()).all()
    dept_map = {
        d.id: d.name
        for d in db.query(Department).filter(Department.organization_id == current_user.organization_id).all()
    }
    proj_map = {
        p.id: p.name
        for p in db.query(Project).filter(Project.organization_id == current_user.organization_id).all()
    }
    user_map = {
        u.id: u.full_name
        for u in db.query(User).filter(User.organization_id == current_user.organization_id).all()
    }
    return [_serialize_doc(d, dept_map, proj_map, user_map) for d in docs]


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    title: Optional[str] = Form(default=None),
    department_id: Optional[str] = Form(default=None),
    project_id: Optional[str] = Form(default=None),
    document_date: Optional[str] = Form(default=None),
    access_level: str = Form(default="ORG_WIDE"),
    process_async: Optional[bool] = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if access_level not in ("ORG_WIDE", "DEPARTMENT", "PROJECT", "RESTRICTED"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid access_level")

    # Employees cannot mark a document RESTRICTED away from org governance without admin/manager,
    # and can only upload to their own department unless admin
    if current_user.role == "EMPLOYEE" and access_level == "RESTRICTED":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only managers or administrators can create RESTRICTED policy documents",
        )

    raw_bytes = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB} MB",
        )

    filename = file.filename or "untitled.txt"
    try:
        cleaned_text, file_type, inferred_date = extract_text_from_file(filename, raw_bytes)
    except ExtractionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    # Validate org-scoped department & project
    resolved_dept_id = department_id or current_user.department_id
    if resolved_dept_id:
        dept = (
            db.query(Department)
            .filter(Department.id == resolved_dept_id, Department.organization_id == current_user.organization_id)
            .first()
        )
        if not dept:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")

    if project_id:
        proj = (
            db.query(Project)
            .filter(Project.id == project_id, Project.organization_id == current_user.organization_id)
            .first()
        )
        if not proj:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    parsed_date: Optional[date] = None
    if document_date and document_date.strip():
        try:
            parsed_date = date.fromisoformat(document_date.strip()[:10])
        except ValueError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid document_date (use YYYY-MM-DD)")
    else:
        parsed_date = inferred_date

    storage = get_storage_backend()
    storage_key, sha256 = storage.save_file(current_user.organization_id, filename, raw_bytes)

    # Duplicate handling within organization
    existing_dup = (
        db.query(Document)
        .filter(
            Document.organization_id == current_user.organization_id,
            Document.sha256_hash == sha256,
        )
        .first()
    )
    if existing_dup:
        storage.delete_file(storage_key)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Duplicate document detected: identical content already exists as '{existing_dup.title}'",
        )

    doc = Document(
        organization_id=current_user.organization_id,
        department_id=resolved_dept_id,
        project_id=project_id or None,
        uploaded_by_id=current_user.id,
        title=(title.strip() if title and title.strip() else filename),
        original_filename=filename,
        file_type=file_type,
        mime_type=file.content_type or "application/octet-stream",
        file_size_bytes=len(raw_bytes),
        sha256_hash=sha256,
        storage_path=storage_key,
        extracted_text=cleaned_text,
        document_date=parsed_date,
        processing_status="PENDING",
        access_level=access_level,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    log_activity(
        db,
        current_user.organization_id,
        current_user.id,
        "DOCUMENT_UPLOADED",
        "document",
        doc.id,
        {"filename": filename, "file_type": file_type, "access_level": access_level},
    )

    # Asynchronous background processing for larger files (>250KB) or explicit async flag
    should_async = process_async if process_async is not None else (len(raw_bytes) > 250 * 1024)
    if should_async:
        background_tasks.add_task(process_document_background, doc.id)
    else:
        doc = process_document_sync(db, doc)

    dept_map = {
        d.id: d.name
        for d in db.query(Department).filter(Department.organization_id == current_user.organization_id).all()
    }
    proj_map = {
        p.id: p.name
        for p in db.query(Project).filter(Project.organization_id == current_user.organization_id).all()
    }
    user_map = {current_user.id: current_user.full_name}
    return _serialize_doc(doc, dept_map, proj_map, user_map)


@router.get("/{document_id}")
def get_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc or not check_document_access(db, current_user, doc):
        if doc:
            log_activity(
                db,
                current_user.organization_id,
                current_user.id,
                "DOCUMENT_ACCESS_DENIED",
                "document",
                document_id,
                status_str="DENIED",
            )
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found or access denied")

    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == doc.id)
        .order_by(DocumentChunk.chunk_index.asc())
        .all()
    )
    dept_map = {
        d.id: d.name
        for d in db.query(Department).filter(Department.organization_id == current_user.organization_id).all()
    }
    proj_map = {
        p.id: p.name
        for p in db.query(Project).filter(Project.organization_id == current_user.organization_id).all()
    }
    user_map = {
        u.id: u.full_name
        for u in db.query(User).filter(User.organization_id == current_user.organization_id).all()
    }
    data = _serialize_doc(doc, dept_map, proj_map, user_map)
    data["extracted_text"] = doc.extracted_text
    data["chunks"] = [
        {
            "id": c.id,
            "chunk_index": c.chunk_index,
            "heading": c.heading,
            "content": c.content,
            "token_count": c.token_count,
        }
        for c in chunks
    ]
    return data


@router.get("/{document_id}/download")
def download_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc or not check_document_access(db, current_user, doc):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found or access denied")

    storage = get_storage_backend()
    try:
        content = storage.read_file(doc.storage_path)
    except FileNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original file not found in storage")

    return Response(
        content=content,
        media_type=doc.mime_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{doc.original_filename}"'},
    )


@router.post("/{document_id}/process")
def reprocess_document(
    document_id: str,
    current_user: User = Depends(require_roles("ADMINISTRATOR", "MANAGER")),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.organization_id == current_user.organization_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    doc = process_document_sync(db, doc)
    return {"id": doc.id, "processing_status": doc.processing_status, "chunk_count": doc.chunk_count}


@router.patch("/{document_id}/access")
def update_document_access(
    document_id: str,
    payload: DocumentAccessUpdateRequest,
    current_user: User = Depends(require_roles("ADMINISTRATOR", "MANAGER")),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.organization_id == current_user.organization_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    doc.access_level = payload.access_level
    if payload.department_id is not None:
        doc.department_id = payload.department_id or None
    if payload.project_id is not None:
        doc.project_id = payload.project_id or None
    db.commit()
    log_activity(
        db,
        current_user.organization_id,
        current_user.id,
        "DOCUMENT_ACCESS_UPDATED",
        "document",
        doc.id,
        {"access_level": doc.access_level},
    )
    return {"id": doc.id, "access_level": doc.access_level}


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.organization_id == current_user.organization_id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    if current_user.role != "ADMINISTRATOR" and doc.uploaded_by_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not permitted to delete this document")

    storage = get_storage_backend()
    storage.delete_file(doc.storage_path)
    db.delete(doc)
    db.commit()
    log_activity(db, current_user.organization_id, current_user.id, "DOCUMENT_DELETED", "document", document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
