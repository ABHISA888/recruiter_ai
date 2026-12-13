# RecruiterAI – AI-Powered Hiring Automation Platform (Landing Page)

RecruiterAI is a high-conversion, responsive landing page built to showcase an AI-powered recruiting automation platform that screens candidates, schedules interviews, and re-engages talent automatically.

This project was built as part of an internship assignment with a strong focus on:
- Product thinking
- UX clarity
- Clean component architecture
- Motion-driven storytelling

---

## 🚀 Live Demo & Verified Release

- **Public Sample URL**: [https://recruiter-ai-blue.vercel.app/](https://recruiter-ai-blue.vercel.app/)
  - Strictly static scripted sample (`Synthetic Sample • Simulated Preview`): visitors can skip the intro (`Skip intro`), launch the scripted screening sample (`Try a sample`), and return to the showcase (`Back to showcase`).
  - Makes **zero requests** to `localhost` or `/api` and does not expose real resume upload (`Upload my resume` is disabled outside loopback practice hosts or when `VITE_PRACTICE_MODE=false`).
- **Verified Public Deployment SHA**: `4c476685cb0f9adbd89d918037cd1111c6014351` (deployed `2026-12-13T14:44:25Z` via PR `#27` / preview `https://recruiter-42g39tmw5-abhisa8888-gmailcoms-projects.vercel.app`)
- **Local Practice Walkthrough Recording**: [docs/walkthrough/local-practice-walkthrough.mp4](docs/walkthrough/local-practice-walkthrough.mp4) (end-to-end local browser session: synthetic two-page PDF upload, Page 2 correction and save, Revision `#1` confirmation, grounded 3-turn interview with expanded source quotes/pages via local Ollama `qwen2.5:3b`, and final constructive feedback)

---

## 🏗️ System Architecture

```txt
┌────────────────────────────────────────────────────────────────────────────┐
│ Public Demo (Vercel: https://recruiter-ai-blue.vercel.app/)                │
│  isLocalPracticeMode() === false                                           │
│  React + Vite SPA -> Scripted Sample Replay (0 /api or localhost calls)    │
└────────────────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────────────────┐
│ Local Practice Mode (127.0.0.1 / localhost)                                │
│  React + Vite (/api/* proxy -> http://127.0.0.1:8000 or 8001)              │
│     │                                                                      │
│     ▼                                                                      │
│  FastAPI Backend (backend/app/main.py)                                     │
│     ├─ Owner Session Cookie (recruiterai_session HttpOnly)                 │
│     ├─ PDF Parser & Review (pypdf -> draft pages -> confirmed revision)    │
│     ├─ Retrieval (PostgreSQL FTS GIN index + lazy pre-RAG backfill)        │
│     ├─ Grounding Validator (exact quote in retrieved excerpts & page)      │
│     └─ Interview State Machine (3 idempotent turns + Ollama qwen2.5:3b)    │
│     │                                                                      │
│     ▼                                                                      │
│  PostgreSQL 16 (database/alembic/ revisions -> head 8c8a9f57b68b)          │
│     practice_owners ─▶ resumes ─▶ resume_pages / resume_revisions          │
│                                      ├─▶ resume_sections (tsvector GIN)    │
│                                      └─▶ interview_sessions ─▶ Q&A turns   │
└────────────────────────────────────────────────────────────────────────────┘
```

- Confirmed revisions created prior to migration `8c8a9f57b68b` (with zero rows in `resume_sections`) are lazily backfilled from their stored `pages_snapshot` on first query or interview start without requiring a re-upload.

---

## 🧠 Product Thinking

Recruiting is slow, manual, and expensive for most companies.

RecruiterAI positions itself as a **virtual HR team powered by AI**, solving:

- Resume overload  
- Slow response times  
- Biased screening  
- Long hiring cycles  

The landing page visually communicates automation, speed, and reliability using animated flows and conversational UI.

---

## ✨ Key Features

- Animated Hero section with real-world hiring pain points  
- Framer Motion–powered automation flowcharts  
- Interactive AI Interview Simulator  
- Impact metrics visualization  
- Infinite scrolling integrations marquee  
- Testimonials & FAQ accordion  
- Fully responsive (mobile-first)

---

## 🛠 Tech Stack

- React (Vite)  
- TypeScript  
- Tailwind CSS  
- Framer Motion  
- Lucide Icons  
- FastAPI + Pydantic Settings + Uvicorn + pypdf (local backend foundation & PDF parsing)
- PostgreSQL 16 + SQLAlchemy 2.1 + Alembic + psycopg 3 (resume revisions and interview history persistence)

---

## 💻 Running the Current Frontend

No API keys or backend services are required to run or build the frontend. Any local `.env` / `*.local` files are ignored by Git and are not injected into the browser bundle.

Run these commands from the **repository root** (entering `frontend/`):

1. Install dependencies and start the development server (`http://localhost:3000`, proxying `/api/*` to `VITE_API_PROXY_TARGET` or `http://127.0.0.1:8000` in local practice mode):
   ```bash
   cd frontend
   npm ci
   npm run dev
   ```
   - On loopback hosts (`localhost`, `127.0.0.1`, `[::1]`), local practice mode enables **"Upload my resume"** and a client-side synthetic two-page PDF option backed by FastAPI + PostgreSQL using `credentials: "include"` (`recruiterai_session` `HttpOnly` cookie).
   - On public deployments (such as Vercel), local practice mode stays disabled (`isLocalPracticeMode()` returns `false`, or set `VITE_PRACTICE_MODE=false`), keeping the site strictly in synthetic sample mode with zero requests to `localhost` or `/api`.
2. Run lint, TypeScript type-checking, tests, and production build (from `frontend/`):
   ```bash
   npm run lint
   npx tsc --noEmit
   npm test
   npm run build
   ```
3. Preview the production build locally (from `frontend/`):
   ```bash
   npm run preview
   ```

### Deployment (Vercel) & CI-Gated Production Release

Because the React app lives under `frontend/`, configure the Vercel project dashboard with:
- **Root Directory**: `frontend`
- **Build Command**: `npm run build`
- **Output Directory**: `dist`

#### CI Gate Configuration (`frontend/vercel.json` + `.github/workflows/ci.yml`)
1. `frontend/vercel.json` sets `"git": { "deploymentEnabled": { "main": false } }` so pushes/merges to `main` no longer trigger un-gated `vercel[bot]` production deploys ahead of GitHub Actions, while PR preview deployments stay enabled on feature branches.
2. On `push` to `main`, `.github/workflows/ci.yml` runs the `Promote public demo` (`promote`) job only after both `frontend` (`Frontend checks`) and `backend` (`Backend checks`) finish with `success`.
3. `.github/scripts/promote_demo.py` verifies `frontend=success` and `backend=success` on the exact `github.sha`, verifies the built `frontend/dist` bundle (`VITE_PRACTICE_MODE=false`) contains zero hardcoded loopback URLs or practice overrides, and runs `vercel pull`, `vercel build --prod`, and `vercel deploy --prebuilt --prod` inside `frontend/`.

#### Required Repository Secrets & Dashboard Settings
Configure these **GitHub Actions Repository Secrets** before enabling live CI promotion:
- `VERCEL_TOKEN`: Vercel personal/team access token with deployment scope
- `VERCEL_ORG_ID`: Vercel Team/Personal Account ID
- `VERCEL_PROJECT_ID`: Vercel project ID for `recruiter_ai`

In the **Vercel Project Dashboard** (`Settings -> Git`), confirm:
- **Ignored Build Step** / Git settings respect `frontend/vercel.json` (`deploymentEnabled.main: false`) so `main` is only promoted by `.github/workflows/ci.yml`. *(Verification note: because `VERCEL_TOKEN`, `VERCEL_ORG_ID`, and `VERCEL_PROJECT_ID` are not yet set in repository secrets, live `vercel deploy --prod` from GitHub Actions remains pending secret configuration; local and pytest verification confirmed `.github/scripts/promote_demo.py` exits `1` and leaves the target untouched when `backend=failure`, and exits `0` promoting the exact verified build when both checks pass.)*

#### Rollback Steps
1. **Immediate Vercel Production Rollback**: In Vercel Dashboard (`Deployments`), select the last known-good production deployment (for example SHA `4c476685cb0f9adbd89d918037cd1111c6014351`) and click **Instant Rollback** (or run `npx vercel rollback <deployment-url> --token "$VERCEL_TOKEN"`).
2. **Git Re-promotion**: Revert the offending commit on `main` via a new PR, wait for `Frontend checks` and `Backend checks` to pass, and let the `Promote public demo` job promote the reverted commit.

---

## ✅ Pull Request CI Checks & Solo Merge Rule

GitHub Actions (`.github/workflows/ci.yml`) runs two independent jobs on every pull request targeting `main` and every push to `main`:

| Check Name | What It Catches | Local Command (Directory) |
| --- | --- | --- |
| **Frontend checks** | Broken dependency lockfiles, ESLint/React Hooks errors, TypeScript type errors, UI interaction regressions (e.g., dialog/Escape focus flow), and Vite production build failures | `npm ci && npm run lint && npx tsc --noEmit && npm test && npm run build` (`frontend/`) |
| **Backend checks** | Broken Python pins, Alembic migration regressions on a fresh PostgreSQL database, Ruff lint/import issues, `/api/health` offline-DB contract regressions, PDF upload/review lifecycle regressions, owner isolation, turn uniqueness, and cascade deletion regressions | `.venv/bin/alembic -c ../database/alembic.ini upgrade head && .venv/bin/ruff check . ../database && .venv/bin/pytest -v` (`backend/`) |

### Solo Merge Rule
- Both **Frontend checks** and **Backend checks** must pass on the **latest commit** of a pull request before merging into `main`.
- **Enforcement status**: `main` currently has branch protection disabled (`protected: false`), so GitHub does **not** automatically enforce required status checks or require a second reviewer.
- **Manual solo-maintainer procedure**:
  1. Push your branch and open a PR targeting `main`.
  2. Wait for both **Frontend checks** and **Backend checks** to report green on the latest PR commit (re-run locally if either fails using the commands above).
  3. Merge once both checks pass — no second reviewer is required for this solo repository. (If you later enable branch protection on `main`, require both `Frontend checks` and `Backend checks` with 0 required approving reviews.)

---

## 🐍 Running the Local FastAPI Backend

The backend provides the FastAPI application, `GET /api/health` liveness endpoint (usable even when PostgreSQL is offline), explicit CORS support for the Vite frontend dev origin (`http://localhost:3000` and `http://127.0.0.1:3000`), SQLAlchemy 2.x models, and owner-scoped PostgreSQL data access. Tested on **Python 3.14.4**.

Run these commands from the **repository root**:

1. Create a virtual environment and install pinned dependencies:
   ```bash
   python3 -m venv backend/.venv
   backend/.venv/bin/pip install -r backend/requirements.txt
   ```
2. Create restricted local config (`backend/.env`) from the blank template (no credentials are hardcoded in `Settings`; leave `DATABASE_URL` empty if you only run `/api/health` without PostgreSQL):
   ```bash
   cp backend/.env.example backend/.env
   chmod 600 backend/.env
   ```
3. Start the Uvicorn server (from `backend/`):
   ```bash
   cd backend
   .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
4. Verify the health endpoint and OpenAPI docs (from any directory while Uvicorn is running; `GET /api/health` continues returning `200 {"status":"ok"}` while PostgreSQL is stopped):
   ```bash
   curl -i http://127.0.0.1:8000/api/health
   curl -i http://127.0.0.1:8000/docs
   ```
   *(If a local shell proxy intercepts loopback requests, pass `--noproxy 127.0.0.1` to `curl`.)*

---

## 🗄️ Local PostgreSQL & Schema (`database/`)

Local persistence runs PostgreSQL 16 in Docker with a named volume (`recruiterai_pgdata`), a container health check, a non-superuser application role (`recruiterai_app`), a dedicated test database (`recruiterai_test`), and a configurable loopback port (`127.0.0.1:${POSTGRES_PORT:-5434}`, leaving `5432` and `5433` untouched). Never commit database volumes or real resumes.

### Database Folder Tree

```txt
database/
├─ .env.example                              Blank template for local database role and port settings
├─ docker-compose.yml                        Local PostgreSQL 16 service, health check, named volume, 127.0.0.1:5434
├─ init/
│  └─ 01_init_roles_and_dbs.sh               Idempotent init script creating non-superuser role + app/test DBs
├─ alembic.ini                               Alembic configuration pointing to database/alembic
└─ alembic/
   ├─ env.py                                 Loads backend/app/models metadata and DATABASE_URL
   ├─ script.py.mako                         Migration template
   └─ versions/
      ├─ 80ac63dd28c8_initial_resume_and_interview_schema.py
      ├─ b94d0615112c_add_resume_draft_state_and_page_.py
      ├─ ac4ed9a6d2a3_add_interview_grounding_and_feedback_.py
      └─ 8c8a9f57b68b_add_resume_sections_fts_table_and_.py
```

### Schema Relationships & Retention

| Table | Purpose | Key Constraints & Ownership | On Resume Deletion |
| --- | --- | --- | --- |
| `practice_owners` | Anonymous local practice session owners | `session_token_hash` (SHA-256 hex, unique) | **Preserved** (owner keeps other resumes) |
| `resumes` | Resume metadata scoped to an owner | `owner_id` FK (`CASCADE`), unique `(id, owner_id)` | Target row **deleted** |
| `resume_pages` | Numbered extracted pages per resume | `resume_id` FK (`CASCADE`), unique `(resume_id, page_number)`, `page_number >= 1` | **Cascade deleted** |
| `resume_revisions` | Immutable reviewed text snapshots | `resume_id` FK (`CASCADE`), unique `(resume_id, revision_number)`, `revision_number >= 1` | **Cascade deleted** |
| `resume_sections` | Indexed revision sections (`source_id`, `page_number`, stored `tsvector` GIN index) | Composite FKs to `practice_owners`, `resumes(id, owner_id)`, `resume_revisions(id, resume_id)` (`CASCADE`) | **Cascade deleted** |
| `interview_sessions` | Practice interviews pinned to a revision | Composite FKs to `resumes(id, owner_id)` and `resume_revisions(id, resume_id)` (`CASCADE`) | **Cascade deleted** |
| `interview_questions` | Ordered interview turns | `interview_session_id` FK (`CASCADE`), unique `(interview_session_id, turn_number)` | **Cascade deleted** |
| `interview_answers` | Single answer per question | `question_id` FK (`CASCADE`), unique `question_id` | **Cascade deleted** |

Every data-access helper in `backend/app/data_access.py` scopes reads, revision appends, interview queries, and deletions by `owner_id` so one anonymous session cannot access or delete another session's data. Saving a new revision inserts a new `resume_revisions` row, leaving earlier interviews pinned to the original `resume_revision_id`.

### Startup, Migration, and Test Commands (from Repository Root)

1. Create gitignored env files with restricted permissions and two distinct generated passwords (never commit `.env` files):
   ```bash
   cp database/.env.example database/.env
   cp backend/.env.example backend/.env
   chmod 600 database/.env backend/.env
   # Generate two separate secrets and set POSTGRES_ADMIN_PASSWORD & POSTGRES_APP_PASSWORD in database/.env,
   # plus matching DATABASE_URL & TEST_DATABASE_URL in backend/.env:
   python3 -c 'import secrets; print(secrets.token_urlsafe(24))'
   python3 -c 'import secrets; print(secrets.token_urlsafe(24))'
   ```
2. Start PostgreSQL with Docker Compose (or use the Docker CLI fallback if Compose is not installed):
   ```bash
   docker compose --env-file database/.env -f database/docker-compose.yml up -d --wait
   ```
   Docker CLI fallback (dedicated container using `database/.env`, the init script, named volume `recruiterai_pgdata`, and port `127.0.0.1:5434`):
   ```bash
   set -a && . ./database/.env && set +a
   docker volume create recruiterai_pgdata
   docker run -d \
     --name recruiterai-postgres \
     -e POSTGRES_USER="$POSTGRES_ADMIN_USER" \
     -e POSTGRES_PASSWORD="$POSTGRES_ADMIN_PASSWORD" \
     -e POSTGRES_DB=postgres \
     -e APP_DB_USER="$POSTGRES_APP_USER" \
     -e APP_DB_PASSWORD="$POSTGRES_APP_PASSWORD" \
     -e APP_DB_NAME="$POSTGRES_APP_DB" \
     -e TEST_DB_NAME="$POSTGRES_TEST_DB" \
     -p "127.0.0.1:${POSTGRES_PORT:-5434}:5432" \
     -v recruiterai_pgdata:/var/lib/postgresql/data \
     -v "$PWD/database/init:/docker-entrypoint-initdb.d:ro" \
     --health-cmd="pg_isready -h 127.0.0.1 -U $POSTGRES_APP_USER -d $POSTGRES_APP_DB" \
     --health-interval=5s \
     --health-timeout=5s \
     --health-retries=10 \
     postgres:16-alpine
   ```
3. Apply Alembic migrations to the local development database (reads `DATABASE_URL` from `backend/.env` or environment):
   ```bash
   backend/.venv/bin/alembic -c database/alembic.ini upgrade head
   ```
4. Run Ruff lint and the full backend pytest suite (reads `TEST_DATABASE_URL` from `backend/.env` or environment):
   ```bash
   cd backend
   .venv/bin/ruff check . ../database
   .venv/bin/pytest -v
   ```

---

## 📄 Resume PDF Upload & Review API

All resume operations are scoped to an anonymous server-issued session credential stored in an `HttpOnly`, `SameSite=Lax` cookie (`recruiterai_session`).

- **Session ownership:** `POST /api/resumes` (or `POST /api/sessions`) mints a high-entropy token if none is active and hashes it with SHA-256 into `practice_owners.session_token_hash`. Client-supplied `owner_id` query parameters or headers never grant access; missing/unknown cookies receive `401 Unauthorized`, and accessing another owner's resume returns `404 Not Found`.
- **Frontend integration (issue `#8`):** Send `fetch(..., { credentials: "include" })` from the React client and align the frontend/backend loopback hostname (`localhost` or `127.0.0.1`, or proxy `/api` through Vite) so `SameSite=Lax` cookies are preserved across upload, edit, confirm, and delete requests.
- **Upload limits & privacy:** Accepts one text-based PDF up to **5 MiB** (`413` enforced while reading) and **15 pages** (`422` above 15). Discards raw uploaded bytes immediately after parsing, preserves line breaks and blank-page positions (flagging blank pages in `warnings`), rejects encrypted/malformed/image-only PDFs with actionable errors, never logs filenames or resume text, and leaves no partial DB rows on failure.

### Endpoint Reference

| Method & Path | Purpose | Request Body | Success Response |
| --- | --- | --- | --- |
| `POST /api/sessions` | Bootstrap or verify anonymous session cookie | — | `201` / `200` `{"session_active": true}` + `Set-Cookie` |
| `POST /api/resumes` | Upload & parse PDF into draft pages | `multipart/form-data`: `file` (PDF), optional `title` | `201` `ResumeDetailOut` (`status="draft"`, `pages[]`, `warnings[]`) |
| `GET /api/resumes` | List caller's resumes | — | `200` `{"resumes": [ResumeSummaryOut...]}` |
| `GET /api/resumes/{resume_id}` | Read resume, original `extracted_text`, `draft_text`, and revisions | — | `200` `ResumeDetailOut` |
| `PATCH /api/resumes/{resume_id}/pages/{page_number}` | Edit draft text for 1-based page (`extracted_text` & prior revisions stay intact) | `{"draft_text": "..."}` | `200` `{"resume_id", "status": "draft", "page": ResumePageOut}` |
| `POST /api/resumes/{resume_id}/confirm` | Save confirmed immutable revision (idempotent if unchanged) | Optional `{"review_notes": "..."}` | `200` `{"resume_id", "status": "confirmed", "created_new_revision", "revision"}` |
| `GET /api/resumes/{resume_id}/revisions/{revision_number}` | Fetch a specific confirmed revision snapshot owned by the caller | — | `200` `ResumeRevisionOut` (`reviewed_text`, `pages[]`) |
| `GET /api/resumes/{resume_id}/revisions/{revision_number}/sections` | List or search (`?q=`) FTS-indexed sections for a confirmed revision | Optional `?q=` query string | `200` `ResumeSectionListOut` (or `422` if `?q=` matches no evidence) |
| `DELETE /api/resumes/{resume_id}` | Delete resume and cascade pages, revisions, and interviews | — | `204 No Content` |

### Reproducible `curl` Walkthrough (Synthetic PDF)

With PostgreSQL running, migrations applied (`b94d0615112c`), and Uvicorn listening on `http://127.0.0.1:8000`, run from the repository root:

```bash
# 1. Generate a synthetic 2-page PDF in /tmp
backend/.venv/bin/python - <<'PY'
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

writer = PdfWriter()
for lines in [
    ["Alex Rivera - Synthetic Resume", "Built FastAPI services and PostgreSQL schemas"],
    ["Page 2 Experience", "Maintained 2 internal automation tools"],
]:
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    font_ref = writer._add_object(font)
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})
    })
    ops = ["BT", "/F1 12 Tf", "72 720 Td"]
    for idx, line in enumerate(lines):
        if idx > 0:
            ops.append("0 -18 Td")
        ops.append(f"({line}) Tj")
    ops.append("ET")
    stream = DecodedStreamObject()
    stream.set_data("\n".join(ops).encode("latin-1"))
    page[NameObject("/Contents")] = writer._add_object(stream)

with open("/tmp/synthetic_resume.pdf", "wb") as f:
    writer.write(f)
PY

# 2. Upload PDF and save the server-issued session cookie
UPLOAD_JSON=$(curl -sS --noproxy 127.0.0.1 -c /tmp/recruiterai_cookies.txt \
  -F "file=@/tmp/synthetic_resume.pdf;type=application/pdf" \
  -F "title=Synthetic Backend Resume" \
  http://127.0.0.1:8000/api/resumes)
echo "$UPLOAD_JSON"
RESUME_ID=$(backend/.venv/bin/python -c "import json,sys; print(json.loads(sys.argv[1])['id'])" "$UPLOAD_JSON")

# 3. Correct page 2 while preserving original extraction
curl -sS --noproxy 127.0.0.1 -b /tmp/recruiterai_cookies.txt -X PATCH \
  -H "Content-Type: application/json" \
  -d '{"draft_text":"Page 2 Experience\nMaintained 5 internal automation tools"}' \
  "http://127.0.0.1:8000/api/resumes/${RESUME_ID}/pages/2"

# 4. Confirm revision 1 and retrieve the saved revision
curl -sS --noproxy 127.0.0.1 -b /tmp/recruiterai_cookies.txt -X POST \
  -H "Content-Type: application/json" \
  -d '{"review_notes":"Updated tool count on page 2"}' \
  "http://127.0.0.1:8000/api/resumes/${RESUME_ID}/confirm"

curl -sS --noproxy 127.0.0.1 -b /tmp/recruiterai_cookies.txt \
  "http://127.0.0.1:8000/api/resumes/${RESUME_ID}/revisions/1"

# 5. Clean up synthetic resume and temp files
curl -sS -o /dev/null -w "%{http_code}\n" --noproxy 127.0.0.1 -b /tmp/recruiterai_cookies.txt \
  -X DELETE "http://127.0.0.1:8000/api/resumes/${RESUME_ID}"
rm -f /tmp/synthetic_resume.pdf /tmp/recruiterai_cookies.txt
```

---

## 🧠 Evidence-Backed Question Generation (`POST /api/questions/generate`)

Retrieves up to three matching sections from a **confirmed** resume revision via PostgreSQL full-text search (`resume_sections`) and generates one grounded interview question using the local Ollama server (`OLLAMA_BASE_URL=http://127.0.0.1:11434`, `OLLAMA_MODEL=qwen2.5:3b`, `OLLAMA_TIMEOUT_SECONDS=30.0`).

- **Endpoint:** `POST /api/questions/generate` (requires `recruiterai_session` cookie; owner-scoped to `resume_id` + confirmed `revision_number`)
- **Request JSON:** `{"resume_id": "<uuid>", "revision_number": 1, "job_title": "<optional>", "job_description": "<optional>", "topic": "<optional>"}`
- **Response JSON (`200`):** `{"question": "...", "source_quote": "...", "page": 1, "source_id": "p1-s1-...", "retrieved_sources": [{"source_id": "...", "page": 1, "text": "...", "rank": 0.4}], "model": "qwen2.5:3b", "resume_id": "<uuid>", "revision_number": 1}`
- **No-Evidence Response (`422`):** When `job_title`, `job_description`, or `topic` contains no matching terms in the owner's pinned `resume_sections`, returns `422 Unprocessable Content` with `{"detail": "No matching resume evidence was found in the confirmed revision for the provided role, job description, or topic. Broaden the topic or update your resume review."}` without calling Ollama.
- **Prompt & Grounding Guards:**
  - Only the top-3 retrieved excerpts (with `source_id` and `page`) are passed to Ollama, wrapped strictly as untrusted data (`<resume_pages>` / `<job_context>`).
  - Job context guides topic selection only; candidate claims must come from the retrieved excerpts.
  - Validator (`backend/app/services/grounding.py`) enforces that `source_quote` appears verbatim in **both** the retrieved excerpts and the cited `page` of the confirmed revision, AND rejects questions that leak job-only requirements, invent numbers/technologies, or presuppose unsupported leadership/scope (`422`), plus clear errors for unconfirmed/missing revisions (`404`), malformed model JSON (`502`), unavailable Ollama/model (`503`), and timeouts (`504`).

---

## 💬 Three-Question Practice Interview API (Issue `#10` / Frontend Contract for `#11`)

Runs a resumable, owner-scoped 3-question practice interview pinned to a **confirmed** resume revision using the local Ollama provider (`qwen2.5:3b`). All endpoints require the `recruiterai_session` `HttpOnly` cookie (`credentials: "include"` in `fetch`) and return `401` when unauthenticated or `404` for another owner's resume or interview.

### Endpoint Reference

| Method & Path | Purpose | Request Body / Headers | Success Response |
| --- | --- | --- | --- |
| `POST /api/interviews` | Pin confirmed revision and generate Q1 | `{"resume_id", "revision_number", "job_title?", "job_description?"}` | `201` `InterviewSessionOut` (`status="in_progress"`, `current_question=Q1`) |
| `GET /api/interviews` | List caller's interview sessions (`?resume_id=` optional) | — | `200` `{"interviews": [InterviewSummaryOut...]}` |
| `GET /api/interviews/{interview_id}` | Restore full session state after page refresh | — | `200` `InterviewSessionOut` (`turns[]`, `current_question`, `needs_retry`, `feedback`) |
| `POST /api/interviews/{interview_id}/answers` | Save one typed answer and return next question or final feedback | `{"answer_text", "question_id?", "idempotency_key?"}` + optional `Idempotency-Key` header | `200` `InterviewSessionOut` (`Q2`, `Q3`, or `status="completed"` + `feedback`) |
| `POST /api/interviews/{interview_id}/retry` | Retry next-question or feedback generation when `needs_retry=true` | — | `200` `InterviewSessionOut` |

### Response Shape (`InterviewSessionOut`)

```json
{
  "id": "<uuid>",
  "resume_id": "<uuid>",
  "resume_revision_id": "<uuid>",
  "revision_number": 1,
  "job_title": "Backend Engineer",
  "job_description": null,
  "target_role": "Backend Engineer",
  "status": "in_progress | completed | abandoned",
  "total_questions": 3,
  "answered_count": 1,
  "current_question": {
    "id": "<uuid>",
    "turn_number": 2,
    "prompt_text": "...",
    "source_quote": "...",
    "page": 2,
    "model": "qwen2.5:3b",
    "created_at": "2026-12-13T12:58:14Z",
    "answer": null
  },
  "needs_retry": false,
  "turns": ["..."],
  "feedback": {
    "strength": {
      "text": "Specific strength tied to a candidate answer",
      "turn_number": 2,
      "question_id": "<uuid>",
      "answer_id": "<uuid>"
    },
    "suggestion": {
      "text": "Actionable improvement tied to a candidate answer",
      "turn_number": 2,
      "question_id": "<uuid>",
      "answer_id": "<uuid>"
    }
  },
  "started_at": "2026-12-13T12:58:02Z",
  "completed_at": "2026-12-13T12:59:29Z"
}
```

### Frontend Integration Guarantees (Issue `#11`)
- **Revision Pinning:** Subsequent edits (`revision_number=2+`) never mutate an active or completed interview; Q1–Q3 always ground against the pinned `resume_revision_id`.
- **Refresh & Resume:** `GET /api/interviews/{interview_id}` returns every saved question (`prompt_text`, expandable `source_quote`, `page`), every saved `answer`, `answered_count`, `current_question`, `needs_retry`, and final `feedback`.
- **Double-Click / Duplicate POST Safety:** Pass `question_id: current_question.id` (and/or `Idempotency-Key` / `idempotency_key`) when submitting answers. Re-sending the same submission returns `200` with the already-recorded state without saving a duplicate answer or skipping a turn; sending a conflicting answer for an already-answered question returns `409 Conflict`.
- **Safe Timeout Retries (`needs_retry`):** Answers are committed to PostgreSQL *before* calling Ollama for the next question or final feedback. If Ollama times out (`504`) or is unavailable (`503`) after an answer is saved, `GET /api/interviews/{id}` returns `needs_retry: true` and `current_question: null`. Retrying either `POST /api/interviews/{id}/answers` (with the saved payload) or `POST /api/interviews/{id}/retry` generates at most one next question without duplicating the saved answer.
- **Turn Cap & Constructive Feedback:** Only 3 questions are asked; submitting a 4th answer after `status="completed"` returns `409 Conflict`. Final `feedback` returns one specific `strength` and one actionable `suggestion` each tied to `turn_number`, `question_id`, and `answer_id`—with rankings, hire decisions, and personality scores explicitly rejected (`422`).

---

## 🔍 PostgreSQL FTS Retrieval & Grounding Evaluation (Issue `#12`)

Confirmed resume revisions are automatically split into deterministic sections (`source_id`, `page_number`, `section_text`) and indexed in `resume_sections` using a PostgreSQL stored `tsvector('english', ...)` column with a GIN index. Both `POST /api/questions/generate` and `POST /api/interviews` (plus `/answers` and `/retry`) retrieve up to 3 owner- and revision-scoped excerpts, pass **only** those excerpts to Ollama, verify returned quotes against **both** the retrieved excerpts and original cited page, and return `422` when no evidence matches.

Run the synthetic evaluation harness against PostgreSQL and local Ollama (`qwen2.5:3b`) from `backend/`:

```bash
.venv/bin/python eval_rag.py
```

Observed results across the 12-case synthetic dataset (`backend/tests/fixtures/synthetic_rag_eval.json`: 9 positive cases across 3–4 page resumes + 3 no-match cases):

| Metric | PostgreSQL FTS Top-3 | Full-Resume Baseline |
| --- | --- | --- |
| Expected-page hit@3 (positive) | `8/9` (1 honest keyword-gap miss: `r1_paraphrase_container_orchestration`) | N/A |
| No-match abstentions | `3/3` (`422` without calling Ollama) | `0/3` (passes full resume anyway) |
| Expected page cited (verified) | `6/9` | `5/9` |
| Total citation / grounding errors (12 cases) | `3/12` | `6/12` |
| Average observed latency | `4114.02 ms` (`5.65 ms` FTS) | `4507.81 ms` |

*Honest miss note:* `r1_paraphrase_container_orchestration` queries `"container orchestration"` against a page mentioning `"Docker Compose local environments"` without the literal words `"container"` or `"orchestration"`, demonstrating the lexical boundary of keyword FTS.

---

## 🎭 Current Showcase vs. Local Practice Mode

### What is currently available
- **Frontend Showcase & Local Practice UI (`frontend/`)**: Standalone client-side animated landing page (`IntroAnimation.tsx` with Skip intro control, `Hero.tsx`, `AISimulator.tsx` visibly labeled `Scripted Sample`, `ResumeParserDemo.tsx`, `Flowcharts.tsx`, `ROICalculator.tsx`, `Metrics.tsx`, `Integrations.tsx`, `Testimonials.tsx`, `FAQ.tsx`) plus interactive synthetic sample modals on public deployments, and the local-only `ResumeReviewWorkspace.tsx` + `PracticeInterviewPanel.tsx` for uploading text PDFs, comparing/editing numbered pages, confirming immutable revisions, running resumable 3-question interviews with expandable source quotes/pages and safe timeout retries, and viewing constructive final feedback via `HttpOnly` session cookies.
- **Backend & Database (`backend/`, `database/`)**: FastAPI `create_app()` factory, Pydantic `Settings`, explicit Vite dev-origin CORS (`allow_credentials=True`), `GET /api/health` returning `{"status":"ok"}` even when PostgreSQL is offline, PostgreSQL 16 Docker setup, Alembic schema migrations, SQLAlchemy models (`resume_sections` with GIN FTS), owner-scoped data access, server-issued anonymous session cookies, bounded PDF text extraction (`pypdf`), draft/revision review endpoints, PostgreSQL FTS retrieval + dual grounding validation (`422` on no-match), and the resumable three-question practice interview API with answer-tied feedback via local Ollama (`qwen2.5:3b`).

### Future Enhancements
- Semantic / embedding-based retrieval fallback if paraphrase misses in keyword FTS warrant it.

---

## 🎨 Design System

Strictly followed the provided color palette:

- Primary Blue: `#3B82F6`  
- Light Background: `#EFF6FF`  
- White: `#FFFFFF`  
- Text: `#404040`, `#737373`  
- Accents: `#A5D8FF`, `#D0BCFF`, `#B197FC`

Font: Inter / system sans-serif

---

## 🧩 Project Structure

```txt
recruiter_ai/
├─ frontend/                 React + TypeScript landing page, Vite `/api` proxy, review UI, and tests
│  ├─ src/                   Components, `services/resumes.ts` API client, `utils/` helpers, styles, constants
│  ├─ public/                Static images served at root URLs
│  └─ tests/                 Vitest + Testing Library landing and save-before-confirm UI tests
├─ backend/                  FastAPI application, SQLAlchemy models, PDF parser, and pytest suite
│  ├─ app/                   Startup, config, DB session, ORM models, session auth, routers, schemas, services
│  └─ tests/                 Backend health, CORS, schema, isolation, and PDF upload/review API tests
├─ database/                 PostgreSQL Docker setup, role init script, and Alembic migrations
│  ├─ init/                  Non-superuser role and app/test database bootstrap script
│  └─ alembic/               Migration environment and schema revision history
├─ docs/walkthrough/         Recorded E2E local practice walkthrough MP4
├─ .github/
│  ├─ workflows/ci.yml       PR checks + CI-gated main production promotion job
│  └─ scripts/promote_demo.py Release gate, public bundle scan, and Vercel promoter
├─ .gitignore                Shared Git ignore rules for dependencies, builds, and secrets
└─ README.md                 Project setup, architecture, eval, release gate, and walkthrough guide
```

### Quick Edit Guide
- To change the navbar, edit `frontend/src/components/Navbar.tsx`.
- To change API startup or route registration, edit `backend/app/main.py`.
- To change ORM models or owner-scoped queries, edit `backend/app/models/practice.py` and `backend/app/data_access.py`.
- To change CI checks or the promotion gate, edit `.github/workflows/ci.yml` and `.github/scripts/promote_demo.py`.

---

## 📋 Issue & Merged PR Delivery Index

| Issue | Merged PR | Merge SHA | Summary |
| --- | --- | --- | --- |
| `#3` | `#16` (`chore/frontend-baseline`) | `5d9dcb8` | Prepare frontend baseline for local practice backend |
| `#14` | `#17` (`feat/landing-navigation-actions`) | `994cc09` | Make landing navigation and scripted sample modal functional |
| `#4` | `#18` (`feat/fastapi-foundation`) | `6fc398c` | FastAPI foundation, settings, and offline-safe `/api/health` |
| `#5` | `#19` (`ci/github-actions-checks`) | `eb9a887` | GitHub Actions checks for frontend and backend |
| `—` | `#20` (`refactor/organize-project-folders`) | `7a4ec07` | Organize React app under `frontend/` |
| `#6` | `#21` (`feat/postgres-schema`) | `22c5d69` | PostgreSQL 16 schema and Alembic migrations |
| `#7` | `#22` (`feat/pdf-upload-review-api`) | `05c4af4` | Text PDF upload, page drafts, and confirmed revisions API |
| `#8` | `#23` (`feat/resume-review-ui`) | `a9c359` | Resume upload and page-by-page review UI |
| `#9` | `#24` (`feat/ollama-grounded-question`) | `55805cd` | Grounded question generation via local Ollama |
| `#10` | `#25` (`feat/interview-session-api`) | `132dea4` | Persistent, retry-safe 3-question interview API |
| `#11` | `#26` (`feat/practice-interview-ui`) | `302d208` | Live 3-question practice interview UI in local practice mode |
| `#12` | `#27` (`feat/rag-retrieval-evaluation`) | `4c47668` | PostgreSQL FTS retrieval, strict grounding, and evaluation |
| `#13` | Pending (`ci/verified-demo-release`) | `—` | CI-gated Vercel release, public demo verification, walkthrough video, and README |
