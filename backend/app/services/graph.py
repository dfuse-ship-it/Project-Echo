import json
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.db.models import Decision, Department, Document, Meeting, Project, User
from app.services.permissions import get_authorized_document_ids


def build_knowledge_graph(
    db: Session,
    user: User,
    project_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Build an interactive Knowledge Graph of authorized Documents, Projects, Departments,
    Meetings, and Decisions with explicit relationship edges.
    """
    allowed_doc_ids = get_authorized_document_ids(db, user)
    if not allowed_doc_ids:
        return {"nodes": [], "edges": [], "stats": {"nodes": 0, "edges": 0}}

    doc_q = db.query(Document).filter(
        Document.organization_id == user.organization_id,
        Document.id.in_(allowed_doc_ids),
    )
    if project_id:
        doc_q = doc_q.filter(Document.project_id == project_id)
    docs = doc_q.order_by(Document.document_date.asc().nullslast()).all()
    doc_ids = [d.id for d in docs]

    if not doc_ids:
        return {"nodes": [], "edges": [], "stats": {"nodes": 0, "edges": 0}}

    proj_ids = {d.project_id for d in docs if d.project_id}
    dept_ids = {d.department_id for d in docs if d.department_id}

    projects = (
        db.query(Project).filter(Project.id.in_(proj_ids)).all() if proj_ids else []
    )
    departments = (
        db.query(Department).filter(Department.id.in_(dept_ids)).all() if dept_ids else []
    )
    meetings = db.query(Meeting).filter(Meeting.document_id.in_(doc_ids)).all()
    decisions = (
        db.query(Decision)
        .filter(Decision.document_id.in_(doc_ids))
        .order_by(Decision.event_date.asc().nullslast())
        .limit(40)
        .all()
    )

    nodes: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []

    for dept in departments:
        nodes.append(
            {
                "id": f"dept:{dept.id}",
                "entity_id": dept.id,
                "node_type": "DEPARTMENT",
                "label": dept.name,
                "subtitle": "Department",
                "metadata": {"description": dept.description},
            }
        )

    for proj in projects:
        nodes.append(
            {
                "id": f"proj:{proj.id}",
                "entity_id": proj.id,
                "node_type": "PROJECT",
                "label": proj.name,
                "subtitle": f"Project · {proj.status}",
                "metadata": {
                    "code": proj.code,
                    "status": proj.status,
                    "budget": proj.budget,
                    "description": proj.description,
                },
            }
        )
        if proj.department_id and proj.department_id in dept_ids:
            edges.append(
                {
                    "id": f"e-proj-dept-{proj.id}",
                    "source": f"proj:{proj.id}",
                    "target": f"dept:{proj.department_id}",
                    "relationship": "OWNED_BY_DEPT",
                    "label": "Department",
                }
            )

    docs_by_project: Dict[str, List[Document]] = {}
    for doc in docs:
        topics = []
        if doc.topics_json:
            try:
                topics = json.loads(doc.topics_json)
            except Exception:
                topics = []
        nodes.append(
            {
                "id": f"doc:{doc.id}",
                "entity_id": doc.id,
                "node_type": "DOCUMENT",
                "label": doc.title,
                "subtitle": f"{doc.file_type} · {doc.document_date.isoformat() if doc.document_date else 'Undated'}",
                "metadata": {
                    "file_type": doc.file_type,
                    "document_date": doc.document_date.isoformat() if doc.document_date else None,
                    "access_level": doc.access_level,
                    "summary": doc.summary,
                    "topics": topics,
                    "chunk_count": doc.chunk_count,
                },
            }
        )
        if doc.project_id:
            docs_by_project.setdefault(doc.project_id, []).append(doc)
            edges.append(
                {
                    "id": f"e-doc-proj-{doc.id}",
                    "source": f"doc:{doc.id}",
                    "target": f"proj:{doc.project_id}",
                    "relationship": "BELONGS_TO_PROJECT",
                    "label": "Project",
                }
            )
        elif doc.department_id:
            edges.append(
                {
                    "id": f"e-doc-dept-{doc.id}",
                    "source": f"doc:{doc.id}",
                    "target": f"dept:{doc.department_id}",
                    "relationship": "IN_DEPARTMENT",
                    "label": "Department",
                }
            )

    # Connect chronological documents within the same project
    for pid, p_docs in docs_by_project.items():
        if len(p_docs) >= 2:
            for i in range(len(p_docs) - 1):
                edges.append(
                    {
                        "id": f"e-seq-{p_docs[i].id}-{p_docs[i + 1].id}",
                        "source": f"doc:{p_docs[i].id}",
                        "target": f"doc:{p_docs[i + 1].id}",
                        "relationship": "CHRONOLOGICAL_FOLLOWUP",
                        "label": "Follow-up",
                    }
                )

    for mtg in meetings:
        nodes.append(
            {
                "id": f"mtg:{mtg.id}",
                "entity_id": mtg.id,
                "node_type": "MEETING",
                "label": mtg.title,
                "subtitle": f"Meeting · {mtg.meeting_date.isoformat() if mtg.meeting_date else 'Undated'}",
                "metadata": {"summary": mtg.summary, "meeting_date": mtg.meeting_date.isoformat() if mtg.meeting_date else None},
            }
        )
        edges.append(
            {
                "id": f"e-mtg-doc-{mtg.id}",
                "source": f"mtg:{mtg.id}",
                "target": f"doc:{mtg.document_id}",
                "relationship": "RECORDED_IN",
                "label": "Recorded In",
            }
        )

    for dec in decisions:
        nodes.append(
            {
                "id": f"dec:{dec.id}",
                "entity_id": dec.id,
                "node_type": "DECISION",
                "label": dec.title,
                "subtitle": f"{dec.event_type} · {dec.event_date.isoformat() if dec.event_date else 'Undated'}",
                "metadata": {
                    "event_type": dec.event_type,
                    "description": dec.description,
                    "owner": dec.owner,
                    "source_excerpt": dec.source_excerpt,
                    "event_date": dec.event_date.isoformat() if dec.event_date else None,
                },
            }
        )
        edges.append(
            {
                "id": f"e-dec-doc-{dec.id}",
                "source": f"doc:{dec.document_id}",
                "target": f"dec:{dec.id}",
                "relationship": dec.event_type,
                "label": dec.event_type.replace("_", " ").title(),
            }
        )

    return {
        "nodes": nodes,
        "edges": edges,
        "stats": {"nodes": len(nodes), "edges": len(edges)},
    }
