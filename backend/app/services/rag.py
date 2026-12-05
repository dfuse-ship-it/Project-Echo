import json
import re
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import log_activity
from app.db.models import (
    Conversation,
    ConversationMessage,
    Decision,
    Document,
    DocumentChunk,
    Project,
    User,
)
from app.services.embeddings import embedding_service, vector_search_chunks
from app.services.permissions import get_authorized_document_ids


_QUERY_STOPWORDS = {
    "what", "why", "when", "where", "who", "which", "how", "were", "was", "are", "is",
    "the", "a", "an", "and", "or", "for", "of", "to", "in", "on", "with", "about",
    "this", "that", "these", "those", "made", "happened", "explain", "complete",
    "tell", "me", "give", "show", "based", "from", "have", "has", "been", "did",
}


def _lexical_overlap_score(query: str, text: str) -> float:
    q_terms = {t for t in re.findall(r"[a-z0-9]{3,}", query.lower()) if t not in _QUERY_STOPWORDS}
    if not q_terms:
        return 0.0
    t_lower = text.lower()
    hits = sum(1 for term in q_terms if term in t_lower)
    return hits / len(q_terms)


def _select_diverse_chronological(
    candidates: List[Tuple[DocumentChunk, Document, float, float]],
    max_chunks: int = 9,
    max_per_doc: int = 3,
) -> List[Tuple[DocumentChunk, Document, float, float]]:
    """
    Pick top relevant chunks while ensuring multi-document coverage across dates,
    then sort selected chunks chronologically so cross-document evolution is crystal clear.
    """
    selected: List[Tuple[DocumentChunk, Document, float, float]] = []
    per_doc: Dict[str, int] = {}

    # Pass 1: pick best chunk from each distinct document first
    seen_docs = set()
    for item in candidates:
        doc_id = item[1].id
        if doc_id not in seen_docs:
            selected.append(item)
            seen_docs.add(doc_id)
            per_doc[doc_id] = 1
            if len(selected) >= max_chunks:
                break

    # Pass 2: fill remaining slots up to max_per_doc
    if len(selected) < max_chunks:
        selected_ids = {c[0].id for c in selected}
        for item in candidates:
            chunk, doc = item[0], item[1]
            if chunk.id in selected_ids:
                continue
            if per_doc.get(doc.id, 0) >= max_per_doc:
                continue
            selected.append(item)
            selected_ids.add(chunk.id)
            per_doc[doc.id] = per_doc.get(doc.id, 0) + 1
            if len(selected) >= max_chunks:
                break

    # Sort chronologically by document_date then created_at then chunk_index
    selected.sort(
        key=lambda item: (
            item[1].document_date.isoformat() if item[1].document_date else "9999-99-99",
            item[1].created_at.isoformat() if item[1].created_at else "",
            item[0].chunk_index,
        )
    )
    return selected


def _build_cross_document_links(
    db: Session,
    selected: List[Tuple[DocumentChunk, Document, float, float]],
    project_map: Dict[str, Project],
) -> List[Dict[str, Any]]:
    doc_ids = list(dict.fromkeys(doc.id for _, doc, _, _ in selected))
    if len(doc_ids) < 2:
        return []

    docs_in_order = []
    seen = set()
    for _, doc, _, _ in selected:
        if doc.id not in seen:
            seen.add(doc.id)
            docs_in_order.append(doc)

    decisions = (
        db.query(Decision)
        .filter(Decision.document_id.in_(doc_ids))
        .order_by(Decision.event_date.asc().nullslast())
        .all()
    )
    dec_by_doc: Dict[str, List[Decision]] = {}
    for dec in decisions:
        dec_by_doc.setdefault(dec.document_id, []).append(dec)

    links: List[Dict[str, Any]] = []
    for i in range(len(docs_in_order) - 1):
        d1 = docs_in_order[i]
        d2 = docs_in_order[i + 1]
        shared_proj = (
            project_map[d1.project_id].name
            if (d1.project_id and d1.project_id == d2.project_id and d1.project_id in project_map)
            else None
        )
        d1_events = [e.event_type for e in dec_by_doc.get(d1.id, [])]
        d2_events = [e.event_type for e in dec_by_doc.get(d2.id, [])]
        rel = "Chronological Progression"
        if "BUDGET_UPDATE" in d2_events and ("REQUIREMENT_CHANGE" in d1_events or "BUDGET_UPDATE" in d1_events):
            rel = "Scope/Baseline -> Revised Budget"
        elif "REQUIREMENT_CHANGE" in d2_events:
            rel = "Initial Plan -> Requirement Expansion"
        elif shared_proj:
            rel = f"Connected under {shared_proj}"

        links.append(
            {
                "from_document_id": d1.id,
                "from_title": d1.title,
                "from_date": d1.document_date.isoformat() if d1.document_date else None,
                "to_document_id": d2.id,
                "to_title": d2.title,
                "to_date": d2.document_date.isoformat() if d2.document_date else None,
                "relationship": rel,
                "project_name": shared_proj,
            }
        )
    return links


def _synthesize_grounded_fallback(
    question: str,
    citations: List[Dict[str, Any]],
    cross_links: List[Dict[str, Any]],
    decisions: List[Decision],
    doc_map: Dict[str, Document],
) -> str:
    """
    Deterministic multi-document grounded synthesizer used when GEMINI_API_KEY is not set.
    Never invents facts; groups retrieved evidence chronologically with clickable [n] citations.
    """
    cite_by_doc: Dict[str, int] = {}
    for c in citations:
        if c["document_id"] not in cite_by_doc:
            cite_by_doc[c["document_id"]] = c["citation_index"]

    lines: List[str] = []
    lines.append("### Organizational Memory Synthesis")
    lines.append(
        f"Based on **{len({c['document_id'] for c in citations})} authorized document(s)** "
        f"and **{len(citations)} retrieved passage(s)** relevant to your query:"
    )
    lines.append("")

    # Chronological Narrative across retrieved documents
    lines.append("### Chronological Context & Evidence")
    seen_docs = set()
    for c in citations:
        did = c["document_id"]
        if did in seen_docs:
            continue
        seen_docs.add(did)
        date_label = c["document_date"] or "Undated"
        proj_label = f" · {c['project_name']}" if c.get("project_name") else ""
        doc_cites = [f"[{x['citation_index']}]" for x in citations if x["document_id"] == did]
        cite_str = " ".join(doc_cites)
        lines.append(f"**{date_label} — {c['document_title']}{proj_label}** {cite_str}")

        # Pick most informative sentences from chunks of this doc
        doc_chunks_text = "\n".join(x["excerpt"] for x in citations if x["document_id"] == did)
        sentences = [
            s.strip()
            for s in re.split(r"(?<=[.!?])\s+|\n+", doc_chunks_text)
            if len(s.strip()) > 25 and not s.strip().startswith("#")
        ]
        q_terms = {t for t in re.findall(r"[a-z0-9]{3,}", question.lower()) if t not in _QUERY_STOPWORDS}
        ranked_sents = sorted(
            sentences,
            key=lambda s: sum(1 for t in q_terms if t in s.lower()),
            reverse=True,
        )
        picked = ranked_sents[:4] if ranked_sents else sentences[:3]
        for p in picked:
            lines.append(f"- {p}")
        lines.append("")

    if decisions:
        lines.append("### Key Decisions, Changes & Action Items")
        for dec in decisions[:8]:
            c_idx = cite_by_doc.get(dec.document_id, 1)
            d_date = dec.event_date.isoformat() if dec.event_date else "Date N/A"
            lines.append(f"- **[{dec.event_type}] ({d_date})**: {dec.description} [{c_idx}]")
        lines.append("")

    if cross_links:
        lines.append("### Cross-Document Connections")
        for link in cross_links:
            f_date = link["from_date"] or "Undated"
            t_date = link["to_date"] or "Undated"
            lines.append(
                f"- **{link['from_title']}** ({f_date}) → **{link['to_title']}** ({t_date}): "
                f"*{link['relationship']}*"
            )
        lines.append("")

    lines.append(
        "> *Note: Generated in local grounded extractive mode (no `GEMINI_API_KEY` configured). "
        "Every statement above is taken directly from your authorized documents.*"
    )
    return "\n".join(lines)


def _generate_with_gemini(
    question: str,
    citations: List[Dict[str, Any]],
    cross_links: List[Dict[str, Any]],
    history_messages: List[ConversationMessage],
) -> Optional[str]:
    settings = get_settings()
    if not settings.gemini_configured:
        return None

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        context_blocks = []
        for c in citations:
            context_blocks.append(
                f"[{c['citation_index']}] Document: {c['document_title']} | "
                f"Date: {c['document_date'] or 'Unknown'} | "
                f"Project: {c.get('project_name') or 'N/A'} | "
                f"Section: {c.get('heading') or 'Body'}\n"
                f"{c['full_content']}"
            )

        links_text = ""
        if cross_links:
            links_text = "\n\nDetected Chronological Document Links:\n" + "\n".join(
                f"- {l['from_title']} ({l['from_date']}) -> {l['to_title']} ({l['to_date']}): {l['relationship']}"
                for l in cross_links
            )

        history_text = ""
        if history_messages:
            recent = history_messages[-4:]
            history_text = "\n\nRecent Conversation Context:\n" + "\n".join(
                f"{m.role.upper()}: {m.content[:400]}" for m in recent
            )

        system_instruction = (
            "You are PROJECT ECHO, an enterprise AI Organizational Memory assistant.\n"
            "Rules:\n"
            "1. Answer ONLY using the authorized context passages provided below.\n"
            "2. NEVER invent facts, dates, budgets, decisions, or names.\n"
            "3. Connect information across multiple documents chronologically when relevant (e.g., explain how earlier decisions or requirements led to later updates).\n"
            "4. Cite sources inline using [1], [2], etc. matching the passage numbers.\n"
            "5. Format the response with clear markdown sections (e.g., ### Summary, ### Chronological Timeline & Decisions, ### Cross-Document Connections).\n"
            "6. If the provided passages do not answer the question, explicitly state that the authorized organizational memory does not contain that information."
        )

        prompt = (
            f"{history_text}\n\n"
            f"User Question: {question}\n\n"
            f"Authorized Context Passages:\n\n" + "\n\n---\n\n".join(context_blocks) + links_text
        )

        resp = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.15,
            ),
        )
        if resp.text and resp.text.strip():
            return resp.text.strip()
    except Exception:
        return None
    return None


def answer_organizational_query(
    db: Session,
    user: User,
    question: str,
    conversation_id: Optional[str] = None,
    project_id: Optional[str] = None,
    was_voice: bool = False,
) -> Dict[str, Any]:
    # 1. Load or create conversation (verify ownership + org isolation)
    conv: Optional[Conversation] = None
    if conversation_id:
        conv = (
            db.query(Conversation)
            .filter(
                Conversation.id == conversation_id,
                Conversation.organization_id == user.organization_id,
                Conversation.user_id == user.id,
            )
            .first()
        )
    if conv is None:
        title = question.strip()[:80] + ("..." if len(question.strip()) > 80 else "")
        conv = Conversation(
            organization_id=user.organization_id,
            user_id=user.id,
            project_id=project_id,
            title=title or "Organizational Memory Query",
        )
        db.add(conv)
        db.flush()

    history = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.conversation_id == conv.id)
        .order_by(ConversationMessage.created_at.asc())
        .all()
    )

    user_msg = ConversationMessage(
        conversation_id=conv.id,
        role="user",
        content=question,
        was_voice=was_voice,
    )
    db.add(user_msg)
    db.flush()

    # 2. Enforce RBAC permissions BEFORE vector retrieval
    allowed_doc_ids = get_authorized_document_ids(db, user)
    if not allowed_doc_ids:
        no_access_answer = (
            "No authorized documents were found in your organizational memory for your current permissions. "
            "Upload documents or request access from your administrator."
        )
        asst_msg = ConversationMessage(
            conversation_id=conv.id,
            role="assistant",
            content=no_access_answer,
            citations_json="[]",
            cross_links_json="[]",
            retrieved_chunk_ids_json="[]",
        )
        db.add(asst_msg)
        db.commit()
        return {
            "conversation_id": conv.id,
            "message_id": asst_msg.id,
            "answer": no_access_answer,
            "citations": [],
            "cross_document_links": [],
            "model_used": "grounded-guard",
            "found_relevant_info": False,
        }

    # 3. Embed question and run permission-filtered vector search
    query_vec, emb_model = embedding_service.embed_query(question)
    raw_hits = vector_search_chunks(
        db=db,
        organization_id=user.organization_id,
        allowed_doc_ids=allowed_doc_ids,
        query_vector=query_vec,
        top_k=30,
        project_id=project_id,
    )

    project_map = {
        p.id: p
        for p in db.query(Project).filter(Project.organization_id == user.organization_id).all()
    }

    # 4. Hybrid semantic + lexical re-ranking
    reranked: List[Tuple[DocumentChunk, Document, float, float]] = []
    for chunk, doc, vec_sim in raw_hits:
        proj_name = project_map[doc.project_id].name if (doc.project_id and doc.project_id in project_map) else ""
        search_blob = f"{doc.title} {proj_name} {chunk.heading or ''} {chunk.content}"
        lex = _lexical_overlap_score(question, search_blob)
        combined = (0.72 * vec_sim) + (0.28 * lex)
        reranked.append((chunk, doc, vec_sim, combined))

    reranked.sort(key=lambda item: item[3], reverse=True)

    # Check if we actually found relevant evidence
    if not reranked or (reranked[0][2] < 0.08 and _lexical_overlap_score(question, reranked[0][0].content + " " + reranked[0][1].title) < 0.05):
        not_found_answer = (
            "I searched your authorized organizational memory, but could not find sufficiently relevant information "
            "to answer this question without guessing. Try rephrasing, removing a project filter, or uploading relevant documents."
        )
        asst_msg = ConversationMessage(
            conversation_id=conv.id,
            role="assistant",
            content=not_found_answer,
            citations_json="[]",
            cross_links_json="[]",
            retrieved_chunk_ids_json="[]",
        )
        db.add(asst_msg)
        db.commit()
        return {
            "conversation_id": conv.id,
            "message_id": asst_msg.id,
            "answer": not_found_answer,
            "citations": [],
            "cross_document_links": [],
            "model_used": emb_model,
            "found_relevant_info": False,
        }

    # Filter weak tail items unless they share project/lexical relevance
    best_score = reranked[0][3]
    filtered_candidates = [
        item
        for item in reranked
        if item[3] >= max(0.10, best_score * 0.42)
    ] or reranked[:4]

    selected = _select_diverse_chronological(filtered_candidates, max_chunks=9, max_per_doc=3)

    citations: List[Dict[str, Any]] = []
    for idx, (chunk, doc, vec_sim, combined) in enumerate(selected, start=1):
        proj_name = project_map[doc.project_id].name if (doc.project_id and doc.project_id in project_map) else None
        citations.append(
            {
                "citation_index": idx,
                "chunk_id": chunk.id,
                "document_id": doc.id,
                "document_title": doc.title,
                "file_type": doc.file_type,
                "document_date": doc.document_date.isoformat() if doc.document_date else None,
                "project_id": doc.project_id,
                "project_name": proj_name,
                "heading": chunk.heading,
                "chunk_index": chunk.chunk_index,
                "similarity_score": round(float(vec_sim), 4),
                "relevance_score": round(float(combined), 4),
                "excerpt": chunk.content[:360] + ("..." if len(chunk.content) > 360 else ""),
                "full_content": chunk.content,
            }
        )

    cross_links = _build_cross_document_links(db, selected, project_map)

    selected_doc_ids = list({doc.id for _, doc, _, _ in selected})
    related_decisions = (
        db.query(Decision)
        .filter(Decision.document_id.in_(selected_doc_ids))
        .order_by(Decision.event_date.asc().nullslast())
        .all()
    )
    doc_map = {doc.id: doc for _, doc, _, _ in selected}

    # 5. Generate answer via Gemini or grounded local synthesizer
    settings = get_settings()
    answer = _generate_with_gemini(question, citations, cross_links, history)
    if answer:
        model_used = settings.GEMINI_MODEL
    else:
        answer = _synthesize_grounded_fallback(question, citations, cross_links, related_decisions, doc_map)
        model_used = "local-grounded-synthesizer"

    # Strip full_content before persisting citations JSON to keep DB lean
    compact_citations = [{k: v for k, v in c.items() if k != "full_content"} for c in citations]

    asst_msg = ConversationMessage(
        conversation_id=conv.id,
        role="assistant",
        content=answer,
        citations_json=json.dumps(compact_citations),
        cross_links_json=json.dumps(cross_links),
        retrieved_chunk_ids_json=json.dumps([c["chunk_id"] for c in citations]),
    )
    db.add(asst_msg)
    db.commit()

    log_activity(
        db=db,
        organization_id=user.organization_id,
        user_id=user.id,
        action="RAG_QUERY",
        resource_type="conversation",
        resource_id=conv.id,
        details={"query": question[:200], "citations_count": len(citations), "was_voice": was_voice},
    )

    return {
        "conversation_id": conv.id,
        "message_id": asst_msg.id,
        "answer": answer,
        "citations": compact_citations,
        "cross_document_links": cross_links,
        "model_used": model_used,
        "found_relevant_info": True,
    }
