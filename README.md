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

Run these commands from the **repository root**:

1. Install dependencies:
   ```bash
   npm ci
   ```
2. Start the development server (runs on `http://localhost:3000`):
   ```bash
   npm run dev
   ```
3. Run TypeScript type-checking and build for production:
   ```bash
   npx tsc --noEmit
   npm run build
   ```
4. Preview the production build locally:
   ```bash
   npm run preview
   ```

---

## 🐍 Running the Local FastAPI Backend

The backend currently provides the FastAPI foundation and `GET /api/health` liveness endpoint with explicit CORS support for the Vite frontend dev origin (`http://localhost:3000` and `http://127.0.0.1:3000`). No database, model server, or API keys are required. Tested on **Python 3.14.4**.

Run all backend commands below from the **`backend/`** directory:

1. Create a virtual environment and install pinned dependencies:
   ```bash
   cd backend
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
2. Optional: copy the local example config (defaults work out of the box without `.env`):
   ```bash
   cp .env.example .env
   ```
3. Run the backend test suite (`backend/`):
   ```bash
   .venv/bin/pytest -v
   ```
4. Start the Uvicorn server (`backend/`):
   ```bash
   .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
5. Verify the health endpoint and OpenAPI docs (from any directory while Uvicorn is running):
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

## 🧩 Architecture

```txt
.
├─ backend/
│  ├─ app/
│  │  ├─ __init__.py
│  │  ├─ config.py
│  │  └─ main.py
│  ├─ tests/
│  │  └─ test_health.py
│  ├─ .env.example
│  ├─ pytest.ini
│  └─ requirements.txt
├─ components/
│  ├─ IntroAnimation.tsx
│  ├─ Navbar.tsx
│  ├─ Hero.tsx
│  ├─ AISimulator.tsx
│  ├─ ResumeParserDemo.tsx
│  ├─ Flowcharts.tsx
│  ├─ ROICalculator.tsx
│  ├─ Metrics.tsx
│  ├─ Integrations.tsx
│  ├─ Testimonials.tsx
│  ├─ FAQ.tsx
│  ├─ CTA.tsx
│  └─ Footer.tsx
├─ App.tsx
├─ index.tsx
└─ vite.config.ts
```
