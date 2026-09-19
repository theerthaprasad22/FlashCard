# Recall AI — Quick Run Reference (Windows / Command Prompt)

Two things need to run at the same time, in **two separate cmd windows**:
1. The **backend** (Python/FastAPI) — port 8080
2. The **frontend** (React/Vite) — port 5173

---

## 1. Backend — activate venv & run

Open **Command Prompt**, then:

```cmd
cd C:\Users\ADMIN\Documents\Theertha\flashcard-engine-main\backend
.venv\Scripts\activate.bat
```

Your prompt should now start with `(.venv)` — that means it's activated.

Load your `.env` values and start the server:

```cmd
for /f "usebackq tokens=1,* delims==" %i in (".env") do set %i=%j
uvicorn app.main:app --reload --port 8080
```

Leave this window open. Backend is live at: **http://localhost:8080**
Health check: **http://localhost:8080/actuator/health** → should show `{"status":"UP"}`

To stop it later: press **Ctrl+C** in this window.

---

## 2. Frontend — run (new cmd window)

Open a **second** Command Prompt window:

```cmd
cd C:\Users\ADMIN\Documents\Theertha\flashcard-engine-main\frontend
npm run dev
```

(only run `npm install` again if you haven't already, or after pulling new frontend code)

Frontend is live at: **http://localhost:5173** — open this in your browser.

To stop it later: press **Ctrl+C** in this window.

---

## Every time you come back to work on this later

You do **not** need to reinstall anything — just reactivate and rerun:

**Backend window:**
```cmd
cd C:\Users\ADMIN\Documents\Theertha\flashcard-engine-main\backend
.venv\Scripts\activate.bat
for /f "usebackq tokens=1,* delims==" %i in (".env") do set %i=%j
uvicorn app.main:app --reload --port 8080
```

**Frontend window:**
```cmd
cd C:\Users\ADMIN\Documents\Theertha\flashcard-engine-main\frontend
npm run dev
```

---

## Notes

- Both windows must **stay open** while you're using the app — closing them stops the server.
- Always start the **backend first**, then the frontend.
- The `for /f ...` line re-loads `.env` every time — it doesn't persist between cmd sessions, so don't skip it.
- If you ever edit `.env`, close and reopen the backend cmd window (or Ctrl+C and rerun both commands) so the new values get picked up.
- If port 8080 or 5173 is already in use, close whatever old window is still running the server, or restart your computer to clear stuck processes.

---

## One-time setup (already done, for reference only)

```cmd
:: Backend
cd backend
python -m venv .venv
.venv\Scripts\activate.bat
pip install -r requirements.txt
copy .env.example .env
:: (then fill in .env with DB + JWT_SECRET + GEMINI_API_KEY)

:: Frontend
cd ..\frontend
npm install
```
