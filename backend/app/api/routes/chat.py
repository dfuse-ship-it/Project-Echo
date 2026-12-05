import json
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user, log_activity
from app.db.models import Conversation, ConversationMessage, Project, User
from app.db.session import get_db
from app.schemas.api import ChatQueryRequest, SearchRequest
from app.services.embeddings import embedding_service, vector_search_chunks
from app.services.permissions import get_authorized_document_ids
from app.services.rag import answer_organizational_query

router = APIRouter(tags=["AI Memory & Semantic Search"])


@router.post("/chat/query")
def query_memory(
    payload: ChatQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return answer_organizational_query(
        db=db,
        user=current_user,
        question=payload.question.strip(),
        conversation_id=payload.conversation_id,
        project_id=payload.project_id,
        was_voice=payload.was_voice,
    )


@router.get("/chat/conversations")
def list_conversations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    convs = (
        db.query(Conversation)
        .filter(
            Conversation.organization_id == current_user.organization_id,
            Conversation.user_id == current_user.id,
        )
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    return [
        {
            "id": c.id,
            "title": c.title,
            "project_id": c.project_id,
            "created_at": c.created_at,
            "updated_at": c.updated_at,
        }
        for c in convs
    ]


@router.get("/chat/conversations/{conversation_id}")
def get_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.organization_id == current_user.organization_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    msgs = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.conversation_id == conv.id)
        .order_by(ConversationMessage.created_at.asc())
        .all()
    )
    return {
        "id": conv.id,
        "title": conv.title,
        "project_id": conv.project_id,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "citations": json.loads(m.citations_json) if m.citations_json else [],
                "cross_document_links": json.loads(m.cross_links_json) if m.cross_links_json else [],
                "was_voice": m.was_voice,
                "created_at": m.created_at,
            }
            for m in msgs
        ],
    }


@router.delete("/chat/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conv = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.organization_id == current_user.organization_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    db.delete(conv)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/search")
def semantic_search(
    payload: SearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    allowed_ids = get_authorized_document_ids(db, current_user)
    if not allowed_ids:
        return {"query": payload.query, "results": []}

    q_vec, model_name = embedding_service.embed_query(payload.query)
    hits = vector_search_chunks(
        db=db,
        organization_id=current_user.organization_id,
        allowed_doc_ids=allowed_ids,
        query_vector=q_vec,
        top_k=payload.top_k,
        project_id=payload.project_id,
    )
    proj_map = {
        p.id: p.name
        for p in db.query(Project).filter(Project.organization_id == current_user.organization_id).all()
    }
    log_activity(
        db,
        current_user.organization_id,
        current_user.id,
        "SEMANTIC_SEARCH",
        "search",
        None,
        {"query": payload.query[:120], "hits": len(hits)},
    )
    return {
        "query": payload.query,
        "embedding_model": model_name,
        "results": [
            {
                "chunk_id": chunk.id,
                "document_id": doc.id,
                "document_title": doc.title,
                "file_type": doc.file_type,
                "document_date": doc.document_date.isoformat() if doc.document_date else None,
                "project_id": doc.project_id,
                "project_name": proj_map.get(doc.project_id) if doc.project_id else None,
                "heading": chunk.heading,
                "similarity_score": round(float(score), 4),
                "excerpt": chunk.content[:360] + ("..." if len(chunk.content) > 360 else ""),
            }
            for chunk, doc, score in hits
        ],
    }
