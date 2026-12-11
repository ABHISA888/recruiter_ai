# RecruiterAI – AI-Powered Hiring Automation Platform (Landing Page)

RecruiterAI is a high-conversion, responsive landing page built to showcase an AI-powered recruiting automation platform that screens candidates, schedules interviews, and re-engages talent automatically.

This project was built as part of an internship assignment with a strong focus on:
- Product thinking
- UX clarity
- Clean component architecture
- Motion-driven storytelling

---

## 🚀 Live Demo

🔗 Deployed Link: [Live](https://recruiter-ai-blue.vercel.app/)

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
- FastAPI + Pydantic Settings + Uvicorn (local backend foundation)
- PostgreSQL 16 + SQLAlchemy 2.1 + Alembic + psycopg 3 (resume revisions and interview history persistence)

---

## 💻 Running the Current Frontend

No API keys or backend services are required to run or build the frontend. Any local `.env` / `*.local` files are ignored by Git and are not injected into the browser bundle.

Run these commands from the **repository root** (entering `frontend/`):

1. Install dependencies and start the development server (`http://localhost:3000`):
   ```bash
   cd frontend
   npm ci
   npm run dev
   ```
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

### Deployment (Vercel)
Because the React app now lives under `frontend/`, configure the Vercel project dashboard with:
- **Root Directory**: `frontend`
- **Build Command**: `npm run build`
- **Output Directory**: `dist`

*(Coordinate updating the Vercel Root Directory to `frontend` in the Vercel dashboard when merging this PR.)*

---

## ✅ Pull Request CI Checks & Solo Merge Rule

GitHub Actions (`.github/workflows/ci.yml`) runs two independent jobs on every pull request targeting `main` and every push to `main`:

| Check Name | What It Catches | Local Command (Directory) |
| --- | --- | --- |
| **Frontend checks** | Broken dependency lockfiles, ESLint/React Hooks errors, TypeScript type errors, UI interaction regressions (e.g., dialog/Escape focus flow), and Vite production build failures | `npm ci && npm run lint && npx tsc --noEmit && npm test && npm run build` (`frontend/`) |
| **Backend checks** | Broken Python pins, Alembic migration regressions on a fresh PostgreSQL database, Ruff lint/import issues, `/api/health` offline-DB contract regressions, owner isolation, turn uniqueness, and cascade deletion regressions | `.venv/bin/alembic -c ../database/alembic.ini upgrade head && .venv/bin/ruff check . ../database && .venv/bin/pytest -v` (`backend/`) |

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
      └─ 80ac63dd28c8_initial_resume_and_interview_schema.py
```

### Schema Relationships & Retention

| Table | Purpose | Key Constraints & Ownership | On Resume Deletion |
| --- | --- | --- | --- |
| `practice_owners` | Anonymous local practice session owners | `session_token_hash` (SHA-256 hex, unique) | **Preserved** (owner keeps other resumes) |
| `resumes` | Resume metadata scoped to an owner | `owner_id` FK (`CASCADE`), unique `(id, owner_id)` | Target row **deleted** |
| `resume_pages` | Numbered extracted pages per resume | `resume_id` FK (`CASCADE`), unique `(resume_id, page_number)`, `page_number >= 1` | **Cascade deleted** |
| `resume_revisions` | Immutable reviewed text snapshots | `resume_id` FK (`CASCADE`), unique `(resume_id, revision_number)`, `revision_number >= 1` | **Cascade deleted** |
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

## 🎭 Current Showcase vs. Planned Local Practice Mode

### What is currently available
- **Frontend Showcase**: Standalone client-side animated landing page (`IntroAnimation.tsx`, `Hero.tsx`, `AISimulator.tsx`, `ResumeParserDemo.tsx`, `Flowcharts.tsx`, `ROICalculator.tsx`, `Metrics.tsx`, `Integrations.tsx`, `Testimonials.tsx`, `FAQ.tsx`) plus interactive synthetic sample modals.
- **Backend & Database (`backend/`, `database/`)**: FastAPI `create_app()` factory, Pydantic `Settings`, explicit Vite dev-origin CORS, `GET /api/health` returning `{"status":"ok"}` even when PostgreSQL is offline, PostgreSQL 16 Docker setup, Alembic schema migrations, SQLAlchemy models, and owner-scoped data access.

### What the future local practice mode will add (Planned — Not Yet Implemented)
Upcoming work will extend this foundation with:
- Real text-PDF resume upload, parsing, and page review UI (starting in issue `#7`)
- Local LLM interview question generation and multi-turn practice sessions powered by Ollama
- Frontend connection to live local backend endpoints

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
├─ frontend/                 React + TypeScript landing page, Vite config, and UI tests
│  ├─ src/                   Application source code, styles, constants, and components
│  ├─ public/                Static images served at root URLs
│  └─ tests/                 Vitest + Testing Library frontend tests
├─ backend/                  FastAPI application, SQLAlchemy models, data access, and pytest suite
│  ├─ app/                   FastAPI startup, configuration, DB session, ORM models, and data access
│  └─ tests/                 Backend health, CORS, schema, isolation, and cascade tests
├─ database/                 PostgreSQL Docker setup, role init script, and Alembic migrations
│  ├─ init/                  Non-superuser role and app/test database bootstrap script
│  └─ alembic/               Migration environment and schema revision history
├─ .github/workflows/ci.yml  Pull request and main-branch CI workflow
├─ .gitignore                Shared Git ignore rules for dependencies, builds, and secrets
└─ README.md                 Project setup, schema, structure, and CI guide
```

### Quick Edit Guide
- To change the navbar, edit `frontend/src/components/Navbar.tsx`.
- To change API startup or route registration, edit `backend/app/main.py`.
- To change ORM models or owner-scoped queries, edit `backend/app/models/practice.py` and `backend/app/data_access.py`.
- To change CI checks, edit `.github/workflows/ci.yml`.
