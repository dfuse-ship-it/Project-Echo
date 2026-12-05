# Project Echo

**Turn scattered company knowledge into a searchable organizational memory.**

Project Echo lets teams upload meeting notes, project updates, and reports, then ask questions across those files. It retrieves relevant passages, connects information across documents and dates, and returns answers with source citations. Access checks are applied before retrieval so users only search documents they are allowed to view.

## What it does

- Upload and process Markdown, PDF, Word, and PowerPoint documents.
- Search with retrieval-augmented generation (RAG), with citations linking answers to source passages.
- Follow project decisions and changes through a timeline and cross-document links.
- Explore related information in a knowledge graph and insights views.
- Restrict document visibility by organization, department, project, role, or explicit permission.
- Ask questions by typing or voice. Browser speech recognition is used when available; server transcription can use Gemini.
- Run locally with SQLite and local vector search. PostgreSQL with pgvector is optional.

## Demo walkthrough

1. Sign in with the local administrator account shown below.
2. Create or select **Project Alpha** and upload the three files in `sample_docs/` in date order.
3. In **AI Memory**, ask: “Explain the complete history of Project Alpha. What decisions were made, what changes happened and why?”
4. Open the citations to show the supporting passages, then explore the timeline or graph.
5. Sign out and use the employee account to demonstrate permission-aware retrieval.

## Run locally (Windows PowerShell)

Requirements: Python 3.10+, Node.js, and npm. PostgreSQL/Docker is optional.

### Backend

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `backend/.env` and set a unique `JWT_SECRET_KEY`. To enable Gemini answers and server-side voice transcription, add your `GEMINI_API_KEY`. Without it, the app uses local grounded synthesis; browser speech recognition may still work.

Start the API from the `backend` directory:

```powershell
python -m uvicorn app.main:app --reload --port 8000
```

### Frontend

In a second terminal, from the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>. The API runs at <http://127.0.0.1:8000>; interactive API documentation is at <http://127.0.0.1:8000/docs>.

### Optional PostgreSQL + pgvector

```powershell
docker compose up -d
```

Then update `DATABASE_URL` in `backend/.env` with the PostgreSQL connection string described in `backend/.env.example`.

## Local demo accounts

| Role | Email | Password |
| --- | --- | --- |
| Administrator | `admin@echo.org` | `Admin@123` |
| Engineering Manager | `manager@echo.org` | `Manager@123` |
| Employee | `employee@echo.org` | `Employee@123` |
| Finance Manager | `finance@echo.org` | `Finance@123` |
| Separate organization | `nova@novalabs.org` | `Nova@123` |

These are sample accounts for a local demo only. Use new secrets and accounts for any shared or hosted deployment.

## Tech stack

- **Frontend:** React, TypeScript, Vite, Tailwind CSS, React Router, Recharts, React Flow
- **Backend:** FastAPI, SQLAlchemy, Pydantic
- **Storage and search:** local file storage, SQLite with local vector search, or PostgreSQL with pgvector
- **AI:** Gemini is optional; local grounded synthesis is available without an API key

## Project layout

```text
backend/       FastAPI API, document processing, retrieval, permissions
frontend/      React web app
sample_docs/   Three linked Project Alpha demo documents
```
