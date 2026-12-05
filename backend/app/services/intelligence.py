import json
import re
from collections import Counter
from datetime import date
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Decision, Department, Document, Meeting, Project, User


_TOPIC_STOPWORDS = {
    "about", "after", "again", "against", "because", "before", "being", "between",
    "could", "during", "every", "first", "found", "great", "however", "important",
    "including", "meeting", "notes", "other", "project", "report", "shall", "should",
    "since", "still", "their", "there", "these", "thing", "think", "those", "through",
    "under", "using", "where", "which", "while", "would", "document", "section", "based",
    "team", "teams", "update", "updated", "status", "summary", "review", "action",
}


def _extract_topics_local(text: str, max_topics: int = 6) -> List[str]:
    words = re.findall(r"\b[a-zA-Z][a-zA-Z0-9-]{3,}\b", text.lower())
    filtered = [w for w in words if w not in _TOPIC_STOPWORDS]
    counts = Counter(filtered)
    return [word.replace("-", " ").title() for word, _ in counts.most_common(max_topics)]


def _classify_sentence_event(sentence: str) -> Optional[str]:
    s = sentence.lower()
    if any(k in s for k in ("budget", "cost", "funding", "approved $", "allocated", "spend", "expense", "$")):
        if any(k in s for k in ("budget", "cost", "funding", "allocation", "increase", "revised", "approved")):
            return "BUDGET_UPDATE"
    if any(k in s for k in ("requirement", "scope", "specification", "added feature", "change request", "must support", "expanded")):
        return "REQUIREMENT_CHANGE"
    if any(k in s for k in ("risk", "delay", "blocked", "blocker", "bottleneck", "concern", "challenge", "unresolved", "issue")):
        return "RISK"
    if any(k in s for k in ("action item", "assigned to", "responsible for", "owner:", "will deliver", "next step", "follow-up")):
        return "ACTION_ITEM"
    if any(k in s for k in ("milestone", "phase", "launch", "completed", "kickoff", "target date", "deliverable")):
        return "MILESTONE"
    if any(k in s for k in ("decided", "decision", "approved", "agreed", "resolved", "confirmed", "selected")):
        return "DECISION"
    return None


def _extract_owner(sentence: str) -> Optional[str]:
    m = re.search(r"(?:assigned to|owner[:\s]+|led by|lead[:\s]+)([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)", sentence)
    if m:
        return m.group(1).strip()
    return None


def _extract_local_intelligence(
    title: str, text: str, doc_date: Optional[date]
) -> Dict[str, Any]:
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    non_heading_lines = [ln for ln in lines if not ln.startswith("#")]
    summary = " ".join(non_heading_lines[:3])[:480] if non_heading_lines else title
    topics = _extract_topics_local(text)

    is_meeting = any(
        k in (title + " " + text[:800]).lower()
        for k in ("meeting", "minutes", "attendees", "participants", "agenda", "standup", "sync")
    )
    participants: List[str] = []
    for ln in lines[:25]:
        if re.match(r"^(attendees|participants)\s*:", ln, re.IGNORECASE):
            raw_part = ln.split(":", 1)[1]
            participants = [p.strip() for p in re.split(r"[,;]", raw_part) if p.strip()][:12]
            break

    events: List[Dict[str, Any]] = []
    seen_titles = set()
    # Split into candidate sentences/bullet lines
    candidates: List[str] = []
    for ln in non_heading_lines:
        clean_ln = re.sub(r"^[-*•\d.)]+\s*", "", ln).strip()
        if len(clean_ln) < 18:
            continue
        for sent in re.split(r"(?<=[.!?])\s+", clean_ln):
            s = sent.strip()
            if len(s) >= 20:
                candidates.append(s)

    for sent in candidates:
        etype = _classify_sentence_event(sent)
        if not etype:
            continue
        short_title = sent[:96].rstrip(" .")
        if len(sent) > 96:
            short_title += "..."
        key = short_title.lower()[:50]
        if key in seen_titles:
            continue
        seen_titles.add(key)
        events.append(
            {
                "title": short_title,
                "description": sent,
                "event_type": etype,
                "event_date": doc_date.isoformat() if doc_date else None,
                "owner": _extract_owner(sent),
                "source_excerpt": sent[:320],
            }
        )
        if len(events) >= 10:
            break

    return {
        "summary": summary,
        "topics": topics,
        "is_meeting": is_meeting,
        "meeting_title": title if is_meeting else None,
        "meeting_date": doc_date.isoformat() if (is_meeting and doc_date) else None,
        "participants": participants,
        "events": events,
    }


def extract_document_intelligence(
    title: str,
    text: str,
    doc_date: Optional[date],
) -> Dict[str, Any]:
    """
    Extract structured organizational metadata (summary, topics, meeting, decisions/changes)
    grounded strictly in the document text. Uses Gemini when configured, with deterministic fallback.
    """
    settings = get_settings()
    if settings.gemini_configured:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.GEMINI_API_KEY)
            prompt = (
                "Analyze this organizational document and extract strictly factual structured metadata.\n"
                "Do NOT invent any dates, names, budgets, or decisions not explicitly stated in the text.\n"
                "Return valid JSON matching this schema:\n"
                "{\n"
                '  "summary": "2-3 sentence factual summary",\n'
                '  "topics": ["up to 6 concise topic tags"],\n'
                '  "is_meeting": true/false,\n'
                '  "meeting_title": "string or null",\n'
                '  "meeting_date": "YYYY-MM-DD or null",\n'
                '  "participants": ["names if explicitly listed"],\n'
                '  "events": [\n'
                "    {\n"
                '      "title": "short event title",\n'
                '      "description": "factual description",\n'
                '      "event_type": "DECISION|BUDGET_UPDATE|REQUIREMENT_CHANGE|MILESTONE|ACTION_ITEM|RISK",\n'
                '      "event_date": "YYYY-MM-DD or null",\n'
                '      "owner": "person/team if named or null",\n'
                '      "source_excerpt": "exact short quote from text"\n'
                "    }\n"
                "  ]\n"
                "}\n\n"
                f"Document Title: {title}\n"
                f"Document Date Hint: {doc_date.isoformat() if doc_date else 'Unknown'}\n\n"
                f"Document Text:\n{text[:18000]}"
            )
            resp = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.1,
                ),
            )
            data = json.loads(resp.text)
            if isinstance(data, dict):
                return data
        except Exception:
            pass

    return _extract_local_intelligence(title, text, doc_date)


def _parse_iso_date(val: Optional[str], fallback: Optional[date]) -> Optional[date]:
    if not val:
        return fallback
    try:
        return date.fromisoformat(str(val)[:10])
    except Exception:
        return fallback


def persist_document_intelligence(
    db: Session,
    doc: Document,
    intel: Dict[str, Any],
) -> None:
    # Clear old extracted records for this doc on reprocess
    db.query(Meeting).filter(Meeting.document_id == doc.id).delete()
    db.query(Decision).filter(Decision.document_id == doc.id).delete()

    doc.summary = (intel.get("summary") or doc.title)[:2000]
    topics = intel.get("topics") or []
    doc.topics_json = json.dumps([str(t) for t in topics[:8]])

    if intel.get("is_meeting"):
        m_date = _parse_iso_date(intel.get("meeting_date"), doc.document_date)
        meeting = Meeting(
            organization_id=doc.organization_id,
            project_id=doc.project_id,
            department_id=doc.department_id,
            document_id=doc.id,
            title=(intel.get("meeting_title") or doc.title)[:255],
            meeting_date=m_date,
            participants_json=json.dumps(intel.get("participants") or []),
            summary=doc.summary,
        )
        db.add(meeting)

    allowed_types = {
        "DECISION",
        "BUDGET_UPDATE",
        "REQUIREMENT_CHANGE",
        "MILESTONE",
        "ACTION_ITEM",
        "RISK",
    }
    for ev in intel.get("events") or []:
        etype = str(ev.get("event_type") or "DECISION").upper()
        if etype not in allowed_types:
            etype = "DECISION"
        ev_date = _parse_iso_date(ev.get("event_date"), doc.document_date)
        dec = Decision(
            organization_id=doc.organization_id,
            project_id=doc.project_id,
            department_id=doc.department_id,
            document_id=doc.id,
            title=str(ev.get("title") or "Organizational Event")[:255],
            description=str(ev.get("description") or ""),
            event_type=etype,
            event_date=ev_date,
            owner=(str(ev["owner"])[:120] if ev.get("owner") else None),
            source_excerpt=(str(ev.get("source_excerpt") or "")[:600] or None),
            is_ai_inferred=False,
        )
        db.add(dec)


def build_organizational_insights(
    db: Session,
    user: User,
    allowed_doc_ids: List[str],
) -> Dict[str, Any]:
    """
    Generate grounded AI Insights strictly from authorized documents & extracted decisions.
    Explicitly distinguishes CONFIRMED_FACT from AI_SUGGESTION.
    """
    if not allowed_doc_ids:
        return {
            "confirmed_facts": [],
            "ai_suggestions": [],
            "frequent_topics": [],
            "project_summaries": [],
            "evidence_summary": {
                "documents_analyzed": 0,
                "decisions_tracked": 0,
                "risks_identified": 0,
                "requirement_changes": 0,
            },
        }

    docs = (
        db.query(Document)
        .filter(
            Document.organization_id == user.organization_id,
            Document.id.in_(allowed_doc_ids),
            Document.processing_status == "PROCESSED",
        )
        .order_by(Document.document_date.asc().nullslast(), Document.created_at.asc())
        .all()
    )
    doc_map = {d.id: d for d in docs}

    decisions = (
        db.query(Decision)
        .filter(
            Decision.organization_id == user.organization_id,
            Decision.document_id.in_(allowed_doc_ids),
        )
        .order_by(Decision.event_date.asc().nullslast(), Decision.created_at.asc())
        .all()
    )

    projects = (
        db.query(Project)
        .filter(Project.organization_id == user.organization_id)
        .all()
    )
    project_map = {p.id: p for p in projects}

    dept_map = {
        d.id: d.name
        for d in db.query(Department).filter(Department.organization_id == user.organization_id).all()
    }

    # Topic frequencies across authorized docs
    topic_counter: Counter = Counter()
    for d in docs:
        if d.topics_json:
            try:
                for t in json.loads(d.topics_json):
                    topic_counter[str(t)] += 1
            except Exception:
                pass
    frequent_topics = [{"topic": t, "count": c} for t, c in topic_counter.most_common(10)]

    def _source_ref(doc_id: str, excerpt: Optional[str] = None) -> Dict[str, Any]:
        d = doc_map.get(doc_id)
        return {
            "document_id": doc_id,
            "document_title": d.title if d else "Document",
            "document_date": d.document_date.isoformat() if (d and d.document_date) else None,
            "project_name": project_map[d.project_id].name if (d and d.project_id and d.project_id in project_map) else None,
            "excerpt": excerpt,
        }

    confirmed_facts: List[Dict[str, Any]] = []
    for dec in decisions:
        category_label = {
            "DECISION": "Confirmed Decision",
            "BUDGET_UPDATE": "Budget Change",
            "REQUIREMENT_CHANGE": "Requirement Change",
            "RISK": "Documented Challenge / Risk",
            "ACTION_ITEM": "Assigned Action / Unresolved Item",
            "MILESTONE": "Project Milestone",
        }.get(dec.event_type, "Confirmed Event")

        confirmed_facts.append(
            {
                "id": dec.id,
                "classification": "CONFIRMED_FACT",
                "category": dec.event_type,
                "category_label": category_label,
                "title": dec.title,
                "detail": dec.description,
                "date": dec.event_date.isoformat() if dec.event_date else None,
                "owner": dec.owner,
                "sources": [_source_ref(dec.document_id, dec.source_excerpt)],
            }
        )

    # Analytical AI suggestions & cross-document pattern detection
    ai_suggestions: List[Dict[str, Any]] = []

    # Group events by project to detect budget/scope drift, repeated challenges, and delay signals
    by_project: Dict[str, List[Decision]] = {}
    for dec in decisions:
        pid = dec.project_id or "__unassigned__"
        by_project.setdefault(pid, []).append(dec)

    for pid, p_decs in by_project.items():
        proj = project_map.get(pid)
        pname = proj.name if proj else "Cross-Department Initiatives"
        req_changes = [d for d in p_decs if d.event_type == "REQUIREMENT_CHANGE"]
        budget_updates = [d for d in p_decs if d.event_type == "BUDGET_UPDATE"]
        risks = [d for d in p_decs if d.event_type == "RISK"]
        actions = [d for d in p_decs if d.event_type == "ACTION_ITEM"]

        if req_changes and budget_updates:
            ai_suggestions.append(
                {
                    "id": f"insight-scope-budget-{pid}",
                    "classification": "AI_SUGGESTION",
                    "category": "SCOPE_BUDGET_CORRELATION",
                    "category_label": "AI Pattern: Scope & Budget Coupling",
                    "title": f"{pname}: Requirement expansions correlate with budget revisions",
                    "detail": (
                        f"Across {len({d.document_id for d in req_changes + budget_updates})} authorized documents, "
                        f"{len(req_changes)} requirement change(s) and {len(budget_updates)} budget update(s) were recorded. "
                        "Consider formal change-control sign-off before adding further scope."
                    ),
                    "sources": [
                        _source_ref(d.document_id, d.source_excerpt)
                        for d in (req_changes + budget_updates)[:4]
                    ],
                }
            )

        if len(risks) >= 2 or (risks and any("delay" in r.description.lower() for r in risks)):
            ai_suggestions.append(
                {
                    "id": f"insight-delay-{pid}",
                    "classification": "AI_SUGGESTION",
                    "category": "DELAY_SIGNAL",
                    "category_label": "AI Observation: Potential Schedule Pressure",
                    "title": f"{pname}: Recurring risks or schedule pressure detected",
                    "detail": (
                        f"Found {len(risks)} documented risk/challenge item(s) across project records. "
                        "Review mitigation owners to prevent cascading timeline slippage."
                    ),
                    "sources": [_source_ref(r.document_id, r.source_excerpt) for r in risks[:4]],
                }
            )

        if actions:
            ai_suggestions.append(
                {
                    "id": f"insight-actions-{pid}",
                    "classification": "AI_SUGGESTION",
                    "category": "UNRESOLVED_ACTIONS",
                    "category_label": "AI Reminder: Tracked Action Items",
                    "title": f"{pname}: {len(actions)} action item(s) captured in meeting history",
                    "detail": (
                        "Verify completion status for documented responsibilities and follow-up deliverables."
                    ),
                    "sources": [_source_ref(a.document_id, a.source_excerpt) for a in actions[:4]],
                }
            )

    # Project progress summaries
    project_summaries: List[Dict[str, Any]] = []
    for proj in projects:
        p_docs = [d for d in docs if d.project_id == proj.id]
        p_decs = [d for d in decisions if d.project_id == proj.id]
        if not p_docs:
            continue
        project_summaries.append(
            {
                "project_id": proj.id,
                "project_name": proj.name,
                "department_name": dept_map.get(proj.department_id) if proj.department_id else None,
                "status": proj.status,
                "budget": proj.budget,
                "document_count": len(p_docs),
                "decision_count": len(p_decs),
                "latest_document_date": max(
                    (d.document_date.isoformat() for d in p_docs if d.document_date),
                    default=None,
                ),
                "latest_summary": p_docs[-1].summary,
                "sources": [_source_ref(d.id) for d in p_docs[-3:]],
            }
        )

    return {
        "confirmed_facts": confirmed_facts,
        "ai_suggestions": ai_suggestions,
        "frequent_topics": frequent_topics,
        "project_summaries": project_summaries,
        "evidence_summary": {
            "documents_analyzed": len(docs),
            "decisions_tracked": len(decisions),
            "risks_identified": len([d for d in decisions if d.event_type == "RISK"]),
            "requirement_changes": len([d for d in decisions if d.event_type == "REQUIREMENT_CHANGE"]),
        },
    }
