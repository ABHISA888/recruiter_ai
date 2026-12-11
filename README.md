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
| **Backend checks** | Broken Python pins, Ruff lint/import/exception issues, `/api/health` contract regressions, and CORS origin misconfigurations | `.venv/bin/ruff check . && .venv/bin/pytest -v` (`backend/`) |

### Solo Merge Rule
- Both **Frontend checks** and **Backend checks** must pass on the **latest commit** of a pull request before merging into `main`.
- **Enforcement status**: `main` currently has branch protection disabled (`protected: false`), so GitHub does **not** automatically enforce required status checks or require a second reviewer.
- **Manual solo-maintainer procedure**:
  1. Push your branch and open a PR targeting `main`.
  2. Wait for both **Frontend checks** and **Backend checks** to report green on the latest PR commit (re-run locally if either fails using the commands above).
  3. Merge once both checks pass — no second reviewer is required for this solo repository. (If you later enable branch protection on `main`, require both `Frontend checks` and `Backend checks` with 0 required approving reviews.)

---

## 🐍 Running the Local FastAPI Backend

The backend currently provides the FastAPI foundation and `GET /api/health` liveness endpoint with explicit CORS support for the Vite frontend dev origin (`http://localhost:3000` and `http://127.0.0.1:3000`). No database, model server, or API keys are required. Tested on **Python 3.14.4**.

Run these commands from the **repository root** (entering `backend/`):

1. Create a virtual environment, install pinned dependencies, and start the Uvicorn server:
   ```bash
   cd backend
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
2. Optional: copy the local example config (from `backend/`; defaults work out of the box without `.env`):
   ```bash
   cp .env.example .env
   ```
3. Run Ruff lint and the backend test suite (from `backend/`):
   ```bash
   .venv/bin/ruff check .
   .venv/bin/pytest -v
   ```
4. Verify the health endpoint and OpenAPI docs (from any directory while Uvicorn is running):
   ```bash
   curl -i http://127.0.0.1:8000/api/health
   curl -i http://127.0.0.1:8000/docs
   ```
   *(If a local shell proxy intercepts loopback requests, pass `--noproxy 127.0.0.1` to `curl`.)*

---

## 🎭 Current Showcase vs. Planned Local Practice Mode

### What is currently available
- **Frontend Showcase**: Standalone client-side animated landing page (`IntroAnimation.tsx`, `Hero.tsx`, `AISimulator.tsx`, `ResumeParserDemo.tsx`, `Flowcharts.tsx`, `ROICalculator.tsx`, `Metrics.tsx`, `Integrations.tsx`, `Testimonials.tsx`, `FAQ.tsx`) plus interactive synthetic sample modals.
- **Backend Foundation (`backend/`)**: FastAPI `create_app()` factory, Pydantic `Settings`, explicit Vite dev-origin CORS, and `GET /api/health` returning `{"status":"ok"}`.

### What the future local practice mode will add (Planned — Not Yet Implemented)
Upcoming work will extend this foundation with:
- PostgreSQL persistence for uploaded resumes and interview session history
- Real text-PDF resume upload, parsing, and page review UI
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
├─ backend/                  FastAPI application, Pydantic settings, and pytest suite
│  ├─ app/                   FastAPI startup, configuration, and routes
│  └─ tests/                 Backend health and CORS tests
├─ .github/workflows/ci.yml  Pull request and main-branch CI workflow
├─ .gitignore                Shared Git ignore rules for dependencies, builds, and secrets
└─ README.md                 Project setup, structure, and CI guide
```

*(Planned: issue `#6` will add `database/` for PostgreSQL Docker setup and Alembic migrations — not yet implemented.)*

### Quick Edit Guide
- To change the navbar, edit `frontend/src/components/Navbar.tsx`.
- To change API startup or route registration, edit `backend/app/main.py`.
- To change CI checks, edit `.github/workflows/ci.yml`.
