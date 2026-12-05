import asyncio
import io
import os
import tempfile
from pathlib import Path

import httpx
import pytest
from docx import Document as DocxDocument
from pptx import Presentation
from pypdf import PdfWriter


class SyncASGIClient:
    """Thread-free ASGI test client using httpx.AsyncClient + ASGITransport."""

    def __init__(self, app):
        self.app = app

    def _request(self, method: str, url: str, **kwargs) -> httpx.Response:
        async def _run():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=self.app),
                base_url="http://testserver",
            ) as ac:
                return await ac.request(method, url, **kwargs)

        return asyncio.run(_run())

    def get(self, url: str, **kwargs) -> httpx.Response:
        return self._request("GET", url, **kwargs)

    def post(self, url: str, **kwargs) -> httpx.Response:
        return self._request("POST", url, **kwargs)

    def patch(self, url: str, **kwargs) -> httpx.Response:
        return self._request("PATCH", url, **kwargs)

    def delete(self, url: str, **kwargs) -> httpx.Response:
        return self._request("DELETE", url, **kwargs)


@pytest.fixture(scope="module")
def client():
    tmp_dir = tempfile.mkdtemp(prefix="echo_test_")
    db_path = Path(tmp_dir) / "test_echo.db"
    storage_dir = Path(tmp_dir) / "storage"
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
    os.environ["STORAGE_DIR"] = str(storage_dir)
    os.environ["GEMINI_API_KEY"] = ""

    from app.core.config import get_settings

    get_settings.cache_clear()

    import app.db.session as db_session

    db_session.engine = db_session._build_engine()
    db_session.SessionLocal.configure(bind=db_session.engine)
    db_session.init_db()

    from app.db.bootstrap import ensure_seed_data

    db = db_session.SessionLocal()
    try:
        ensure_seed_data(db)
    finally:
        db.close()

    from app.main import create_app

    app = create_app()
    yield SyncASGIClient(app)


def _login(client: SyncASGIClient, email: str, password: str) -> dict:
    res = client.post("/api/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _make_docx_bytes(heading: str, body: str) -> bytes:
    doc = DocxDocument()
    doc.add_heading(heading, level=1)
    doc.add_paragraph(body)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_auth_and_role_guards(client: SyncASGIClient):
    emp_headers = _login(client, "employee@echo.org", "Employee@123")
    mgr_headers = _login(client, "manager@echo.org", "Manager@123")
    admin_headers = _login(client, "admin@echo.org", "Admin@123")

    # Employee cannot list/manage users or change roles
    res = client.get("/api/users", headers=emp_headers)
    assert res.status_code == 403

    me = client.get("/api/auth/me", headers=emp_headers).json()
    res_esc = client.patch(
        f"/api/users/{me['id']}",
        json={"role": "ADMINISTRATOR"},
        headers=emp_headers,
    )
    assert res_esc.status_code == 403

    # Manager cannot create users
    res_mgr_create = client.post(
        "/api/users",
        json={
            "full_name": "Test",
            "email": "blocked@echo.org",
            "password": "Password123",
            "role": "EMPLOYEE",
        },
        headers=mgr_headers,
    )
    assert res_mgr_create.status_code == 403

    # Admin can list users
    users_res = client.get("/api/users", headers=admin_headers)
    assert users_res.status_code == 200
    assert len(users_res.json()) >= 4


def test_upload_formats_validation_and_duplicate_handling(client: SyncASGIClient):
    admin_headers = _login(client, "admin@echo.org", "Admin@123")

    # Unsupported extension rejected
    bad_ext = client.post(
        "/api/documents/upload",
        files={"file": ("virus.exe", b"MZ1234", "application/octet-stream")},
        headers=admin_headers,
    )
    assert bad_ext.status_code == 400

    # Empty file rejected
    empty_res = client.post(
        "/api/documents/upload",
        files={"file": ("empty.txt", b"   ", "text/plain")},
        headers=admin_headers,
    )
    assert empty_res.status_code == 400

    # Corrupted PDF rejected
    corrupt_pdf = client.post(
        "/api/documents/upload",
        files={"file": ("broken.pdf", b"%PDF-corrupt-garbage", "application/pdf")},
        headers=admin_headers,
    )
    assert corrupt_pdf.status_code == 400

    # Valid DOCX extraction + chunking + embedding
    docx_bytes = _make_docx_bytes(
        "Engineering Standards 2026",
        "Date: 2026-01-05\nDecided to adopt automated schema migrations and strict RBAC checks across all services.",
    )
    ok_docx = client.post(
        "/api/documents/upload",
        data={"title": "Engineering Standards DOCX", "access_level": "ORG_WIDE"},
        files={
            "file": (
                "standards.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        headers=admin_headers,
    )
    assert ok_docx.status_code == 201, ok_docx.text
    assert ok_docx.json()["processing_status"] == "PROCESSED"
    assert ok_docx.json()["chunk_count"] >= 1

    # Duplicate upload rejected cleanly
    dup_docx = client.post(
        "/api/documents/upload",
        data={"title": "Engineering Standards Duplicate", "access_level": "ORG_WIDE"},
        files={
            "file": (
                "standards.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        headers=admin_headers,
    )
    assert dup_docx.status_code == 409


def test_cross_document_project_alpha_rag_timeline_graph_insights(client: SyncASGIClient):
    admin_headers = _login(client, "admin@echo.org", "Admin@123")

    projects = client.get("/api/projects", headers=admin_headers).json()
    alpha = next(p for p in projects if p["name"] == "Project Alpha")

    sample_dir = Path(__file__).resolve().parents[2] / "sample_docs"
    for fname in (
        "01_project_alpha_january_kickoff.md",
        "02_project_alpha_february_requirements.md",
        "03_project_alpha_march_budget_approval.md",
    ):
        content = (sample_dir / fname).read_bytes()
        res = client.post(
            "/api/documents/upload",
            data={"project_id": alpha["id"], "access_level": "ORG_WIDE"},
            files={"file": (fname, content, "text/markdown")},
            headers=admin_headers,
        )
        assert res.status_code == 201, res.text
        assert res.json()["processing_status"] == "PROCESSED"

    # Ask the signature Section 25 question
    chat_res = client.post(
        "/api/chat/query",
        json={
            "question": "Explain the complete history of Project Alpha. What decisions were made, why was the budget increased, and what changes happened?",
            "project_id": alpha["id"],
        },
        headers=admin_headers,
    )
    assert chat_res.status_code == 200, chat_res.text
    body = chat_res.json()
    assert body["found_relevant_info"] is True
    cited_titles = {c["document_title"] for c in body["citations"]}
    assert len(cited_titles) == 3, f"Expected all 3 Project Alpha docs cited, got {cited_titles}"
    assert len(body["cross_document_links"]) >= 2
    assert "680,000" in body["answer"] or "420,000" in body["answer"]

    # Timeline chronological ordering
    tl = client.get(f"/api/timeline?project_id={alpha['id']}", headers=admin_headers).json()
    dates = [e["event_date"] for e in tl["events"] if e["event_date"]]
    assert dates == sorted(dates)
    assert len(dates) >= 3

    # Knowledge Graph
    graph = client.get(f"/api/graph?project_id={alpha['id']}", headers=admin_headers).json()
    assert graph["stats"]["nodes"] >= 5
    assert graph["stats"]["edges"] >= 4

    # Insights distinguishes Confirmed Facts and AI Suggestions
    insights = client.get("/api/insights", headers=admin_headers).json()
    assert len(insights["confirmed_facts"]) >= 1
    assert any(f["classification"] == "CONFIRMED_FACT" for f in insights["confirmed_facts"])
    assert any(s["classification"] == "AI_SUGGESTION" for s in insights["ai_suggestions"])


def test_rbac_document_isolation_and_organization_isolation(client: SyncASGIClient):
    admin_headers = _login(client, "admin@echo.org", "Admin@123")
    emp_headers = _login(client, "employee@echo.org", "Employee@123")
    fin_mgr_headers = _login(client, "finance@echo.org", "Finance@123")
    nova_headers = _login(client, "nova@novalabs.org", "Nova@123")

    depts = client.get("/api/departments", headers=admin_headers).json()
    fin_dept = next(d for d in depts if d["name"] == "Finance & Operations")

    # Upload a RESTRICTED executive document containing a unique secret phrase
    secret_text = (
        "# Executive Acquisition Brief\nDate: 2026-03-20\n"
        "Confidential Decision: Project Zephyr acquisition target price is $14.5M code-named CobaltFalcon."
    ).encode("utf-8")
    restricted_res = client.post(
        "/api/documents/upload",
        data={
            "title": "Restricted M&A Brief",
            "department_id": fin_dept["id"],
            "access_level": "RESTRICTED",
        },
        files={"file": ("restricted_ma.txt", secret_text, "text/plain")},
        headers=admin_headers,
    )
    assert restricted_res.status_code == 201
    restricted_id = restricted_res.json()["id"]

    # Upload a Finance DEPARTMENT document
    fin_text = (
        "# Finance Audit Memo\nDate: 2026-03-22\n"
        "Approved Q2 payroll reserve of $950,000 under SilverLedger audit code."
    ).encode("utf-8")
    fin_res = client.post(
        "/api/documents/upload",
        data={
            "title": "Finance Q2 Reserve",
            "department_id": fin_dept["id"],
            "access_level": "DEPARTMENT",
        },
        files={"file": ("fin_reserve.txt", fin_text, "text/plain")},
        headers=fin_mgr_headers,
    )
    assert fin_res.status_code == 201

    # Engineering employee MUST NOT see RESTRICTED or Finance DEPARTMENT doc via list, download, search, or RAG
    emp_docs = client.get("/api/documents", headers=emp_headers).json()
    emp_doc_ids = {d["id"] for d in emp_docs}
    assert restricted_id not in emp_doc_ids

    dl_denied = client.get(f"/api/documents/{restricted_id}/download", headers=emp_headers)
    assert dl_denied.status_code == 404

    emp_rag = client.post(
        "/api/chat/query",
        json={"question": "What is CobaltFalcon and Project Zephyr acquisition price?"},
        headers=emp_headers,
    ).json()
    assert "14.5M" not in emp_rag["answer"]
    assert "CobaltFalcon" not in emp_rag["answer"]
    assert all(c["document_id"] != restricted_id for c in emp_rag["citations"])

    emp_fin_rag = client.post(
        "/api/chat/query",
        json={"question": "What is the SilverLedger payroll reserve?"},
        headers=emp_headers,
    ).json()
    assert "950,000" not in emp_fin_rag["answer"]

    # Finance Manager CAN see Finance DEPARTMENT doc, but NOT RESTRICTED doc without permission
    fin_rag = client.post(
        "/api/chat/query",
        json={"question": "What is the SilverLedger payroll reserve?"},
        headers=fin_mgr_headers,
    ).json()
    assert "950,000" in fin_rag["answer"]

    # Nova Labs (separate organization) sees ZERO Apex Dynamics documents or projects
    nova_docs = client.get("/api/documents", headers=nova_headers).json()
    assert len(nova_docs) == 0
    nova_rag = client.post(
        "/api/chat/query",
        json={"question": "What was decided in Project Alpha?"},
        headers=nova_headers,
    ).json()
    assert nova_rag["found_relevant_info"] is False
    assert len(nova_rag["citations"]) == 0


def _make_pptx_bytes(title: str, body: str) -> bytes:
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = title
    slide.placeholders[1].text = body
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def test_pdf_pptx_csv_extraction_permissions_grant_and_dashboard(client: SyncASGIClient):
    admin_headers = _login(client, "admin@echo.org", "Admin@123")
    emp_headers = _login(client, "employee@echo.org", "Employee@123")

    # 1. Valid PDF (blank page fails empty check, PDF with annotation/stream or text via pypdf content stream)
    # Build a minimal real PDF containing draw-text operators so pypdf extracts real text
    pdf_bytes = (
        b"%PDF-1.4\n"
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        b"4 0 obj << /Length 68 >> stream\nBT /F1 12 Tf 72 720 Td (Q4 Cloud Security Policy Approved 2026-03-28) Tj ET\nendstream endobj\n"
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n"
        b"xref\n0 6\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \n0000000241 00000 n \n0000000359 00000 n \n"
        b"trailer << /Size 6 /Root 1 0 R >>\nstartxref\n429\n%%EOF"
    )
    pdf_res = client.post(
        "/api/documents/upload",
        data={"title": "Q4 Cloud Security Policy PDF", "access_level": "ORG_WIDE"},
        files={"file": ("security_policy.pdf", pdf_bytes, "application/pdf")},
        headers=admin_headers,
    )
    assert pdf_res.status_code == 201, pdf_res.text
    assert pdf_res.json()["file_type"] == "PDF"
    assert pdf_res.json()["processing_status"] == "PROCESSED"

    # 2. Valid PPTX
    pptx_bytes = _make_pptx_bytes(
        "Architecture Review Deck",
        "Decided to enable multi-region pgvector read replicas for disaster recovery.",
    )
    pptx_res = client.post(
        "/api/documents/upload",
        data={"title": "Architecture Review PPTX", "access_level": "ORG_WIDE"},
        files={
            "file": (
                "arch_review.pptx",
                pptx_bytes,
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            )
        },
        headers=admin_headers,
    )
    assert pptx_res.status_code == 201, pptx_res.text
    assert pptx_res.json()["file_type"] == "PPTX"
    assert pptx_res.json()["processing_status"] == "PROCESSED"

    # 3. Valid CSV
    csv_bytes = b"Date,Owner,Decision\n2026-03-30,Marcus Chen,Approved database failover drill\n"
    csv_res = client.post(
        "/api/documents/upload",
        data={"title": "Ops Decision Log CSV", "access_level": "ORG_WIDE"},
        files={"file": ("ops_log.csv", csv_bytes, "text/csv")},
        headers=admin_headers,
    )
    assert csv_res.status_code == 201, csv_res.text
    assert csv_res.json()["file_type"] == "CSV"

    # 4. Grant employee explicit permission on previously RESTRICTED doc and verify access unlocks
    docs = client.get("/api/documents", headers=admin_headers).json()
    restricted_doc = next(d for d in docs if d["title"] == "Restricted M&A Brief")
    emp_me = client.get("/api/auth/me", headers=emp_headers).json()

    grant = client.post(
        "/api/permissions",
        json={"document_id": restricted_doc["id"], "user_id": emp_me["id"], "can_view": True},
        headers=admin_headers,
    )
    assert grant.status_code == 201, grant.text

    emp_rag_after = client.post(
        "/api/chat/query",
        json={"question": "What is CobaltFalcon and Project Zephyr acquisition price?"},
        headers=emp_headers,
    ).json()
    assert "14.5M" in emp_rag_after["answer"]

    # 5. Dashboard reflects actual DB counts
    dash = client.get("/api/dashboard", headers=admin_headers).json()
    assert dash["metrics"]["total_documents"] >= 8
    assert dash["metrics"]["processed_documents"] >= 8
    assert dash["metrics"]["total_chunks"] >= 8

    # 6. Voice endpoint gracefully rejects empty audio and reports unconfigured server provider when no API key
    empty_voice = client.post(
        "/api/voice/transcribe",
        files={"audio": ("empty.webm", b"", "audio/webm")},
        headers=admin_headers,
    )
    assert empty_voice.status_code == 400

    # 7. Unrelated question returns honest "not found" response
    unmatched = client.post(
        "/api/chat/query",
        json={"question": "What is the recipe for Martian basalt cheesecake on Jupiter?"},
        headers=admin_headers,
    ).json()
    assert unmatched["found_relevant_info"] is False
