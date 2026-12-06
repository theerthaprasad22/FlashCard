# Recall AI Flashcard Engine

An AI-powered spaced repetition flashcard platform built for Recall AI. Upload a PDF, and the engine automatically generates structured flashcards using the Gemini AI API, then schedules your study sessions using the SM-2 algorithm — with a unique Topology Gate that enforces correct learning order.

## Study Lab

Open a deck and select **Study Lab**.

- **AI Tutor** answers questions and handles follow-ups using the deck's material.
- **Practice** quizzes you one question at a time and gives feedback on each answer.
- **Revision Notes** generates an overview, key concepts, and self-check questions. Notes are saved to the deck and can be downloaded as a text file.

The backend needs `GEMINI_API_KEY` and applies migration V13 on startup. New decks save up to 60,000 characters of extracted PDF text. Older decks use their flashcards as the source. Study Lab sends the source material and prompts to Gemini when you ask for an answer or generate notes. Chat history stays in the open deck view.

---

## Architecture

```
React 18 + Vite (frontend/)          FastAPI (backend/)
       │                                       │
       │  REST / JSON over HTTP                │
       └──────────────────────────────────────►│
                                               ├─ Auth (JWT, refresh tokens)
                                               ├─ Decks (PDF upload, async processing)
                                               ├─ Cards (AI generation via Gemini API)
                                               ├─ Study (SM-2 scheduler + Topology Gate)
                                               ├─ Progress (mastery tracking)
                                               └─ PostgreSQL 16 (SQL migrations)
```

**Tech stack:** Python 3.12 · FastAPI · SQLAlchemy 2 · PostgreSQL 16 · pypdf · reportlab · python-jose (JWT) · bcrypt · React 18 · Vite · Zustand · Axios · React Router v6

---

## SM-2 Algorithm

The engine uses the [SM-2 spaced repetition algorithm](https://www.supermemo.com/en/articles/sm2):

- After each card review you rate your recall quality from **0 (complete blackout)** to **5 (perfect recall)**.
- **Rating < 3:** the card resets — repetitions go to 0, interval returns to 1 day.
- **Rating ≥ 3:** the easiness factor (EF) is updated: `new_EF = EF + 0.1 − (5−q)×(0.08 + (5−q)×0.02)`, floored at 1.3. The interval grows: 1 day → 6 days → `round(prev_interval × EF)` on subsequent reviews.
- `next_review_at = today + interval_days`

This means cards you know well surface less and less frequently, while cards you struggle with come back sooner.

---

## Topology Gate — The Differentiator

Most flashcard apps let you study cards in any order. The Flashcard Engine enforces **prerequisite mastery** before unlocking dependent cards.

### How it works

1. When generating flashcards from a PDF, the AI identifies **prerequisite relationships** between concepts — e.g. you cannot understand "Derivative Rules" without first mastering "Limits".
2. These relationships are stored as a directed graph in `card_dependencies`.
3. When building the study queue, the Topology Gate checks every card's prerequisites:
   - A prerequisite is **mastered** when `repetitions ≥ 2 AND easiness_factor ≥ 2.0`.
   - If **any** prerequisite is not yet mastered → the card is **excluded** from the queue.
   - Only cards with **all prerequisites mastered** (or no prerequisites at all) and a `next_review_at ≤ today` enter the queue.

### Why this matters

Students often struggle because they try to learn advanced concepts before solidifying the foundations. The Topology Gate makes this impossible — you are guided through the knowledge graph in the correct dependency order, ensuring every concept you encounter rests on a solid base.

---

## Running Locally

### Prerequisites
- Python 3.12+
- Node.js 18+
- Docker & Docker Compose

### 1. Start PostgreSQL

```bash
docker-compose up -d postgres
```

### 2. Configure environment

```bash
cd backend
cp .env.example .env
# Edit .env — set a real JWT_SECRET (Base64-encoded, 32+ bytes) and your GEMINI_API_KEY
```

### 3. Run the backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export $(cat .env | xargs)       # Windows: use a tool like `set-env` or load .env manually
uvicorn app.main:app --reload --port 8080
# API available at http://localhost:8080
# DB migrations in db/migration/ are applied automatically on startup
```

### 4. Run the frontend

```bash
cd frontend
cp .env.example .env    # VITE_API_BASE_URL=http://localhost:8080
npm install
npm run dev
# App available at http://localhost:5173
```

### Alternative: run everything with Docker Compose

```bash
docker-compose up --build
# Backend: http://localhost:8080
# Postgres: localhost:5437
```

---

## Required Environment Variables

| Variable | Description |
|---|---|
| `DATABASE_URL` | Postgres URL, e.g. `postgresql://localhost:5432/flashcard` |
| `DATABASE_USERNAME` | PostgreSQL username |
| `DATABASE_PASSWORD` | PostgreSQL password |
| `JWT_SECRET` | Base64-encoded HS256 signing secret — 32+ bytes once decoded |
| `JWT_ACCESS_EXPIRY_MS` | Access token lifetime in ms (default: 900000 = 15 min) |
| `JWT_REFRESH_EXPIRY_MS` | Refresh token lifetime in ms (default: 604800000 = 7 days) |
| `GEMINI_API_KEY` | Google Gemini API key |
| `CORS_ALLOWED_ORIGINS` | Comma-separated allowed origins, e.g. `http://localhost:5173` |

---

## API Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/auth/register` | — | Register new user |
| POST | `/api/auth/login` | — | Login, get JWT |
| POST | `/api/auth/refresh` | — | Refresh access token |
| GET | `/api/decks` | ✓ | List user's decks |
| POST | `/api/decks` | ✓ | Upload PDF (rate limited: 5/hr) |
| GET | `/api/decks/{id}` | ✓ | Get deck details |
| DELETE | `/api/decks/{id}` | ✓ | Delete deck |
| GET | `/api/decks/{id}/pdf` | ✓ | Download generated flashcard PDF |
| GET / POST | `/api/decks/{id}/study-notes` | ✓ | Read saved notes or generate them on demand |
| POST | `/api/decks/{id}/study-chat` | ✓ | Chat with the tutor or practice coach |
| GET | `/api/decks/{id}/cards` | ✓ | List AI-generated cards |
| GET | `/api/decks/{id}/graph` | ✓ | Prerequisite dependency graph |
| GET | `/api/decks/{id}/test` | ✓ | Get MCQ test for a deck |
| POST | `/api/decks/{id}/test/submit` | ✓ | Submit test answers |
| GET | `/api/test/history` | ✓ | Test history |
| GET | `/api/study/queue` | ✓ | Topology-gated study queue |
| POST | `/api/study/review` | ✓ | Submit SM-2 review rating |
| GET | `/api/progress/summary` | ✓ | Global mastery summary |
| GET | `/api/progress/deck/{id}` | ✓ | Per-deck mastery breakdown |

---

## Database Migrations

Migrations live in `backend/db/migration/` as plain SQL files (`V<N>__description.sql`), applied automatically in order on backend startup by a small built-in migration runner (tracked in a `schema_migrations` table).

| Version | Description |
|---|---|
| V1 | Create users table |
| V2 | Create refresh_tokens table |
| V3 | Create decks table |
| V4 | Create cards table |
| V5 | Create card_dependencies table |
| V6 | Create card_reviews table |
| V7 | Create misconception_logs table |
| V8 | Index on card_reviews(user_id, next_review_at) |
| V9 | Fix difficulty column type |
| V10 | Create test_sessions table |
| V11 | Add PDF columns to decks |
| V12 | Fix test session score type |
| V13 | Store extracted PDF text and saved revision notes |
| V12 | Fix test_sessions score_pct type |
