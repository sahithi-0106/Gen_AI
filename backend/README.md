# Individual Faculty Development Summary — Backend

A production-oriented FastAPI backend for managing faculty profiles, tracking Faculty Development Programme (FDP) participation records, computing institutional and individual analytics, generating evidence-grounded appraisal summaries via Groq (`openai/gpt-oss-120b`), and exporting institutional PDF reports with ReportLab.

---

## 1. Project Overview

Higher education institutions need accurate, auditable records of faculty professional development across FDPs, workshops, seminars, conferences, and training programmes. This backend provides:

- **Faculty & FDP Record Management**: Full CRUD with strict validation, duplicate prevention, SQLAlchemy filtering, and pagination.
- **Database-Driven Analytics**: Real-time SQLAlchemy aggregations for dashboards, Recharts-ready category/year visualizations, and individual faculty profiles.
- **Grounded AI Appraisal Summaries**: Groq SDK integration (`openai/gpt-oss-120b`) that builds formal appraisal summaries strictly from verified database records and pre-calculated statistics.
- **Institutional PDF Reports**: Multi-page ReportLab PDF generation with faculty metadata, category tables, complete participation history, AI summaries, and page numbering.

---

## 2. Technology Stack

- **Python** `3.11+`
- **FastAPI** — REST API framework
- **SQLAlchemy** `2.x` — ORM & SQL aggregations
- **SQLite** — Relational database (`PRAGMA foreign_keys=ON` enabled)
- **Pydantic** `v2` — Request & response schema validation
- **Groq Python SDK** — AI integration using model `openai/gpt-oss-120b`
- **Uvicorn** — ASGI server
- **ReportLab** — PDF report generation
- **Python-dotenv** — Environment variable management
- **Pytest + HTTPX** — Automated test suite

---

## 3. Backend Architecture

The codebase follows a clean layered architecture:

```text
backend/
├── app/
│   ├── main.py                  # FastAPI app, lifespan DB init, CORS, error handlers
│   ├── config.py                # Environment configuration (.env via python-dotenv)
│   ├── database.py              # SQLAlchemy engine, SessionLocal, get_db, init_db
│   ├── exceptions.py            # Domain exceptions (400, 404, 409, 503)
│   ├── models/                  # SQLAlchemy ORM models (faculty, fdp_records, ai_summaries)
│   ├── schemas/                 # Pydantic v2 validation & response schemas
│   ├── routes/                  # Thin FastAPI routers mounted under /api
│   └── services/                # Business logic, analytics, Groq AI, and ReportLab PDF
├── tests/                       # Pytest test suite (isolated temp SQLite DB + mocked Groq)
├── .env.example                 # Environment variable template
├── .gitignore
├── render.yaml                  # Render deployment blueprint
├── requirements.txt
├── run.py                       # Uvicorn runner
└── README.md
```

---

## 4. Database Schema Explanation

SQLite enforces foreign keys (`PRAGMA foreign_keys=ON`) with `ondelete="RESTRICT"` on child foreign keys so faculty participation records and AI summaries cannot be deleted accidentally.

### A. `faculty`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | Integer | Primary Key | Internal record ID |
| `faculty_id` | String(50) | Unique, Not Null | Institutional ID (e.g., `FAC-101`) |
| `full_name` | String(150) | Not Null | Faculty member full name |
| `department` | String(120) | Not Null | Academic department |
| `designation` | String(120) | Nullable | Academic designation |
| `email` | String(255) | Unique, Not Null | Institutional email (normalized lowercase) |
| `created_at` | DateTime | Not Null | UTC creation timestamp |

### B. `fdp_records`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | Integer | Primary Key | Internal record ID |
| `faculty_id` | Integer | FK -> `faculty.id` (`RESTRICT`), Not Null | Owner faculty member |
| `programme_title` | String(255) | Not Null | Programme title |
| `programme_type` | String(100) | Not Null | Supported category enum |
| `organizing_institution` | String(255) | Not Null | Host institution |
| `start_date` | Date | Not Null | Start date (`YYYY-MM-DD`) |
| `end_date` | Date | Not Null | End date (`>= start_date`) |
| `duration_hours` | Float | Not Null (`> 0`) | Total hours |
| `academic_year` | String(20) | Not Null | Consecutive `YYYY-YYYY` (e.g., `2025-2026`) |
| `mode` | String(20) | Not Null | `Online`, `Offline`, or `Hybrid` |
| `certificate_reference` | String(255) | Nullable | Certificate ID or URL |
| `description` | Text | Nullable | Programme overview |
| `created_at` / `updated_at` | DateTime | Not Null | UTC timestamps |

### C. `ai_summaries`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | Integer | Primary Key | Internal summary ID |
| `faculty_id` | Integer | FK -> `faculty.id` (`RESTRICT`), Not Null | Target faculty member |
| `academic_year` | String(20) | Nullable | Optional scoped academic year |
| `summary_text` | Text | Not Null | Generated appraisal text |
| `total_records` | Integer | Not Null | Verified FDP count used |
| `total_hours` | Float | Not Null | Verified total hours used |
| `generated_at` | DateTime | Not Null | UTC generation timestamp |

---

## 5. Installation & Setup (Windows PowerShell)

1. **Navigate to the backend folder:**
   ```powershell
   cd "c:\Users\Sahithi Redrouthu\Gen_AI\backend"
   ```

2. **Create and activate a Python virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. **Install dependencies:**
   ```powershell
   python -m pip install -r requirements.txt
   ```

4. **Configure environment variables:**
   Copy `.env.example` to `.env` (if `.env` does not exist) and fill in your `GROQ_API_KEY`:
   ```powershell
   Copy-Item .env.example .env
   ```
   ```env
   DATABASE_URL=sqlite:///./faculty_development.db
   GROQ_API_KEY=your_groq_api_key
   FRONTEND_URL=http://localhost:5173
   ENVIRONMENT=development
   ```
   > **Security Note:** Never commit `.env` to GitHub. `.gitignore` excludes `.env`, `.venv/`, and `*.db`.

5. **Initialize the SQLite database:**
   ```powershell
   .\.venv\Scripts\python.exe -c "from app.database import init_db; init_db()"
   ```
   *(Tables are also automatically created on FastAPI startup via `lifespan`.)*

6. **Start the development server:**
   ```powershell
   .\.venv\Scripts\python.exe run.py
   ```
   Or directly via Uvicorn:
   ```powershell
   .\.venv\Scripts\uvicorn.exe app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

---

## 6. API Endpoint Documentation

Base prefix: `/api`

### Health
- `GET /` — Application metadata
- `GET /api/health` — API and database connectivity check

### Faculty Management
- `POST /api/faculty/` — Register a new faculty member (`409` on duplicate `faculty_id` or `email`)
- `GET /api/faculty/` — List/search faculty (`search`, `faculty_id`, `full_name`, `department`, `skip`, `limit`)
- `GET /api/faculty/{id}` — Get faculty details
- `PUT /api/faculty/{id}` — Update faculty details
- `DELETE /api/faculty/{id}` — Delete faculty (blocked with `409` if FDP records or AI summaries exist)
- `GET /api/faculty/{id}/profile` — Individual profile with totals, distributions, FDP history, and AI summaries

### FDP Record Management
- `POST /api/fdp/` — Add an FDP record
- `GET /api/fdp/` — List/filter/paginate FDP records (`faculty_id`, `faculty_code`, `faculty_name`, `department`, `programme_title`, `programme_type`, `academic_year`, `organizing_institution`, `mode`, `start_date`, `end_date`, `min_duration`, `max_duration`, `search`, `skip`, `limit`)
- `GET /api/fdp/{id}` — Get a single FDP record
- `PUT /api/fdp/{id}` — Update an FDP record
- `DELETE /api/fdp/{id}` — Delete an FDP record

### Dashboard & Analytics
- `GET /api/dashboard/` — Institutional totals, category/year/department distributions, recent FDPs
- `GET /api/analytics/categories` — Category-wise counts, hours, and percentages (Recharts-ready)
- `GET /api/analytics/academic-years` — Year-wise counts, hours, and participating faculty counts (Recharts-ready)

### Groq AI Appraisal Summaries
- `POST /api/ai/generate-summary/{faculty_id}` — Generate and save an appraisal summary (optional `academic_year` query param or JSON body)
- `GET /api/ai/summaries/{faculty_id}` — Retrieve previously generated AI summaries

### PDF Reports
- `GET /api/reports/faculty/{faculty_id}/pdf` — Download ReportLab PDF report (optional `academic_year` query param)

---

## 7. Swagger UI Instructions

1. Start the server (`python run.py`).
2. Open **`http://127.0.0.1:8000/docs`** in your browser.
3. Test endpoints interactively using **Try it out**:
   - Create a faculty member (`POST /api/faculty/`).
   - Add one or more FDP records (`POST /api/fdp/`) using the returned `id`.
   - Inspect `/api/dashboard/`, `/api/analytics/categories`, `/api/analytics/academic-years`, and `/api/faculty/{id}/profile`.
   - Generate an AI appraisal summary (`POST /api/ai/generate-summary/{faculty_id}`).
   - Download the PDF report (`GET /api/reports/faculty/{faculty_id}/pdf`).

---

## 8. Running Automated Tests

All tests use an isolated temporary SQLite database and mocked Groq SDK calls:

```powershell
cd "c:\Users\Sahithi Redrouthu\Gen_AI\backend"
.\.venv\Scripts\pytest.exe -v
```

---

## 9. Render Deployment Steps

1. Push your repository to GitHub (confirm `.env` is **not** committed).
2. In **Render**, create a new **Web Service** (or Blueprint using `backend/render.yaml`):
   - **Root Directory**: `backend`
   - **Runtime**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path**: `/api/health`
3. Configure **Environment Variables** in Render:
   - `ENVIRONMENT=production`
   - `DATABASE_URL=sqlite:///./faculty_development.db` *(for persistent storage on Render, attach a Persistent Disk and point `DATABASE_URL` to the mounted disk path, e.g., `sqlite:////var/data/faculty_development.db`)*
   - `GROQ_API_KEY=<your-real-groq-api-key>`
   - `FRONTEND_URL=https://<your-vercel-app>.vercel.app`
4. Deploy and verify `https://<your-render-service>.onrender.com/api/health`.

---

## 10. Frontend Integration Instructions (React + Vite)

1. Set the backend base URL in your React Vite `.env`:
   ```env
   VITE_API_BASE_URL=http://127.0.0.1:8000/api
   ```
   *(In Vercel production, set `VITE_API_BASE_URL=https://<your-render-service>.onrender.com/api`.)*
2. Ensure `FRONTEND_URL` in the backend matches your Vite dev origin (`http://localhost:5173`) or Vercel production URL (`https://your-app.vercel.app`).
3. For PDF downloads from React (`fetch` or `axios` with `responseType: "blob"`), the backend exposes `Content-Disposition` in CORS `expose_headers` so the client can extract the suggested filename cleanly.
