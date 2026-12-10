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

---

## 💻 Running the Current Frontend

No API keys or backend services are required to run or build the frontend. Any local `.env` / `*.local` files are ignored by Git and are not injected into the browser bundle.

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

## 🎭 Current Showcase vs. Planned Local Practice Mode

### What is currently simulated (Static Showcase Mode)
The current application is a standalone, client-side animated landing page with no live backend or external AI API calls:
- **Intro & Navigation (`IntroAnimation.tsx`, `Navbar.tsx`)**: Timed intro sequence followed by the landing page layout.
- **AI Chat Showcase (`AISimulator.tsx`)**: Loops through a pre-scripted candidate screening conversation and evaluation badge.
- **Resume Parser Showcase (`ResumeParserDemo.tsx`)**: Loops through a scripted scanning and extracted-attribute chip animation.
- **Flowcharts, ROI Calculator, Metrics, Integrations, Testimonials, FAQ**: Driven by static data and client-side UI/scroll animations.

### What the future local practice mode will add (Planned — Not Yet Implemented)
Upcoming work will extend this frontend baseline with a local-first practice stack (not included in this version):
- A local FastAPI backend service and health endpoint
- PostgreSQL persistence for uploaded resumes and interview session history
- Real text-PDF resume upload, parsing, and page review UI
- Local LLM interview question generation and multi-turn practice sessions powered by Ollama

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
