import hashlib
import math
import re
from typing import Dict, List, Optional, Tuple

import numpy as np
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import Document, DocumentChunk, Embedding

_STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of", "with",
    "by", "from", "as", "is", "was", "were", "are", "be", "been", "being", "have",
    "has", "had", "do", "does", "did", "will", "would", "could", "should", "may",
    "might", "can", "this", "that", "these", "those", "it", "its", "we", "our",
    "they", "their", "you", "your", "what", "which", "who", "whom", "when", "where",
    "why", "how", "about", "into", "through", "during", "before", "after", "all",
}

# Lightweight organizational concept groups to strengthen local semantic projection
_CONCEPT_ANCHORS: Dict[str, str] = {
    "budget": "__concept_finance__",
    "cost": "__concept_finance__",
    "costs": "__concept_finance__",
    "funding": "__concept_finance__",
    "expense": "__concept_finance__",
    "expenses": "__concept_finance__",
    "spend": "__concept_finance__",
    "spending": "__concept_finance__",
    "financial": "__concept_finance__",
    "price": "__concept_finance__",
    "allocation": "__concept_finance__",
    "requirement": "__concept_scope__",
    "requirements": "__concept_scope__",
    "scope": "__concept_scope__",
    "feature": "__concept_scope__",
    "features": "__concept_scope__",
    "specification": "__concept_scope__",
    "deliverable": "__concept_scope__",
    "deliverables": "__concept_scope__",
    "change": "__concept_change__",
    "changed": "__concept_change__",
    "revision": "__concept_change__",
    "revised": "__concept_change__",
    "updated": "__concept_change__",
    "increase": "__concept_increase__",
    "increased": "__concept_increase__",
    "expanded": "__concept_increase__",
    "expansion": "__concept_increase__",
    "additional": "__concept_increase__",
    "decision": "__concept_decision__",
    "decisions": "__concept_decision__",
    "decided": "__concept_decision__",
    "approved": "__concept_decision__",
    "approval": "__concept_decision__",
    "agreed": "__concept_decision__",
    "resolution": "__concept_decision__",
    "risk": "__concept_risk__",
    "risks": "__concept_risk__",
    "issue": "__concept_risk__",
    "issues": "__concept_risk__",
    "problem": "__concept_risk__",
    "problems": "__concept_risk__",
    "challenge": "__concept_risk__",
    "challenges": "__concept_risk__",
    "blocker": "__concept_risk__",
    "delay": "__concept_schedule__",
    "delayed": "__concept_schedule__",
    "delays": "__concept_schedule__",
    "timeline": "__concept_schedule__",
    "schedule": "__concept_schedule__",
    "deadline": "__concept_schedule__",
    "milestone": "__concept_schedule__",
    "milestones": "__concept_schedule__",
    "responsibility": "__concept_owner__",
    "responsibilities": "__concept_owner__",
    "assigned": "__concept_owner__",
    "owner": "__concept_owner__",
    "owner_lead": "__concept_owner__",
    "lead": "__concept_owner__",
    "action": "__concept_owner__",
    "meeting": "__concept_meeting__",
    "meetings": "__concept_meeting__",
    "minutes": "__concept_meeting__",
    "discussed": "__concept_meeting__",
    "discussion": "__concept_meeting__",
}


def _simple_stem(token: str) -> str:
    for suffix in ("ation", "ments", "ment", "ings", "ing", "ies", "ied", "ed", "es", "s"):
        if len(token) > len(suffix) + 3 and token.endswith(suffix):
            return token[: -len(suffix)]
    return token


def _hash_feature(feature: str, dim: int) -> Tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    val = int.from_bytes(digest[:4], "little")
    sign = 1.0 if (digest[4] & 1) == 0 else -1.0
    return val % dim, sign


def _local_semantic_embedding(text: str, dim: int = 768) -> List[float]:
    vec = np.zeros(dim, dtype=np.float32)
    tokens = re.findall(r"[a-z0-9]{2,}", text.lower())
    filtered = [t for t in tokens if t not in _STOPWORDS]
    if not filtered:
        filtered = tokens or ["empty"]

    # Token unigrams + stemmed roots + concept anchors
    for tok in filtered:
        idx, sign = _hash_feature(f"w:{tok}", dim)
        vec[idx] += sign * 1.4

        stem = _simple_stem(tok)
        idx_s, sign_s = _hash_feature(f"s:{stem}", dim)
        vec[idx_s] += sign_s * 1.0

        concept = _CONCEPT_ANCHORS.get(tok)
        if concept:
            idx_c, sign_c = _hash_feature(f"c:{concept}", dim)
            vec[idx_c] += sign_c * 1.6

        # Character trigrams for morphological matching
        if len(tok) >= 4:
            padded = f"^{tok}$"
            for i in range(len(padded) - 2):
                tri = padded[i : i + 3]
                idx_t, sign_t = _hash_feature(f"g:{tri}", dim)
                vec[idx_t] += sign_t * 0.25

    # Bigrams capture multi-word entities like "project alpha", "revised budget"
    for i in range(len(filtered) - 1):
        bg = f"{filtered[i]}_{filtered[i + 1]}"
        idx_b, sign_b = _hash_feature(f"b:{bg}", dim)
        vec[idx_b] += sign_b * 1.8

    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return [float(x) for x in vec]


def _normalize_dim(values: List[float], target_dim: int) -> List[float]:
    arr = np.array(values, dtype=np.float32)
    if len(arr) > target_dim:
        arr = arr[:target_dim]
    elif len(arr) < target_dim:
        arr = np.pad(arr, (0, target_dim - len(arr)))
    norm = float(np.linalg.norm(arr))
    if norm > 0:
        arr /= norm
    return [float(x) for x in arr]


class EmbeddingService:
    def __init__(self):
        self.settings = get_settings()
        self._client = None

    def _get_gemini_client(self):
        if not self.settings.gemini_configured:
            return None
        if self._client is None:
            from google import genai

            self._client = genai.Client(api_key=self.settings.GEMINI_API_KEY)
        return self._client

    @property
    def active_model_name(self) -> str:
        if self.settings.gemini_configured:
            return f"gemini:{self.settings.GEMINI_EMBEDDING_MODEL}"
        return "local-semantic-projection-768d"

    def embed_texts(self, texts: List[str]) -> Tuple[List[List[float]], str]:
        if not texts:
            return [], self.active_model_name

        client = self._get_gemini_client()
        dim = self.settings.EMBEDDING_DIMENSIONS
        if client is not None:
            try:
                vectors: List[List[float]] = []
                # Batch cleanly in groups of 20
                for i in range(0, len(texts), 20):
                    batch = texts[i : i + 20]
                    res = client.models.embed_content(
                        model=self.settings.GEMINI_EMBEDDING_MODEL,
                        contents=batch,
                    )
                    for emb in res.embeddings:
                        vectors.append(_normalize_dim(list(emb.values), dim))
                return vectors, self.active_model_name
            except Exception:
                # Fall back gracefully to local semantic vectors if API fails
                pass

        return [_local_semantic_embedding(t, dim) for t in texts], "local-semantic-projection-768d"

    def embed_query(self, query: str) -> Tuple[List[float], str]:
        vecs, model = self.embed_texts([query])
        return vecs[0], model


embedding_service = EmbeddingService()


def vector_search_chunks(
    db: Session,
    organization_id: str,
    allowed_doc_ids: List[str],
    query_vector: List[float],
    top_k: int = 12,
    project_id: Optional[str] = None,
) -> List[Tuple[DocumentChunk, Document, float]]:
    """
    Permission-filtered vector similarity search.
    Uses native pgvector cosine_distance on PostgreSQL and NumPy cosine similarity on SQLite.
    Only searches chunks whose document_id is in allowed_doc_ids.
    """
    if not allowed_doc_ids:
        return []

    settings = get_settings()

    if settings.is_postgres:
        distance_expr = Embedding.vector.cosine_distance(query_vector)
        q = (
            db.query(DocumentChunk, Document, (1.0 - distance_expr).label("similarity"))
            .join(Embedding, Embedding.chunk_id == DocumentChunk.id)
            .join(Document, Document.id == DocumentChunk.document_id)
            .filter(
                Embedding.organization_id == organization_id,
                Embedding.document_id.in_(allowed_doc_ids),
                Document.processing_status == "PROCESSED",
            )
        )
        if project_id:
            q = q.filter(Document.project_id == project_id)
        rows = q.order_by(distance_expr.asc()).limit(top_k).all()
        return [(chunk, doc, float(sim)) for chunk, doc, sim in rows]

    # SQLite portable vector search over persisted Embedding rows
    q = (
        db.query(Embedding, DocumentChunk, Document)
        .join(DocumentChunk, Embedding.chunk_id == DocumentChunk.id)
        .join(Document, Document.id == DocumentChunk.document_id)
        .filter(
            Embedding.organization_id == organization_id,
            Embedding.document_id.in_(allowed_doc_ids),
            Document.processing_status == "PROCESSED",
        )
    )
    if project_id:
        q = q.filter(Document.project_id == project_id)

    rows = q.all()
    if not rows:
        return []

    q_arr = np.array(query_vector, dtype=np.float32)
    q_norm = float(np.linalg.norm(q_arr))
    if q_norm > 0:
        q_arr /= q_norm

    scored: List[Tuple[DocumentChunk, Document, float]] = []
    for emb, chunk, doc in rows:
        vec = np.array(emb.vector, dtype=np.float32)
        v_norm = float(np.linalg.norm(vec))
        sim = float(np.dot(q_arr, vec / v_norm)) if v_norm > 0 else 0.0
        if math.isnan(sim):
            sim = 0.0
        scored.append((chunk, doc, sim))

    scored.sort(key=lambda item: item[2], reverse=True)
    return scored[:top_k]
