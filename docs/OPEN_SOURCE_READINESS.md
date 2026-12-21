# NEC AlgoViz — Phase 6 Open-Source Readiness Report

**Review Date:** 2026-12-21  
**Branch:** `audit/production-readiness`

---

## Checklist

| Item | Status | Notes |
|---|---|---|
| `README.md` | Partial | Accurately covers local dev (`python run.py --dev`, `npm run dev`, `npm run build`), but lacks `.env` setup, API docs, test commands, and Docker/production instructions. |
| `LICENSE` | Missing | No open-source license file present. |
| `.gitignore` | Good | Ignores `.env`, `node_modules`, `frontend/dist`, `__pycache__`, `.venv`, `.vite`. |
| `.env.example` | Missing | New contributors have no template for `SECRET_KEY`, `MAIL_*`, `ADMIN_EMAIL`, `THREADS`, `PORT`. |
| `requirements.txt` | Drift | `backend/requirements.txt` includes `waitress` & `gunicorn`; root `requirements.txt` omits them. |
| `frontend/package.json` | Good (1 unused dep) | Scripts (`dev`, `build`, `lint`, `typecheck`, `preview`) are accurate; `@supabase/supabase-js` is unused. |
| `CONTRIBUTING.md` | Missing | No PR/branch/code-style/testing guidelines. |
| `CODE_OF_CONDUCT.md` | Missing | No contributor code of conduct. |
| `SECURITY.md` | Missing | No responsible vulnerability disclosure policy. |
| API Documentation | Missing | REST endpoints (`/api/*`, `/contact`) are undocumented. |

---

## Verification of Clone-and-Run Flow
- Backend dev/test setup (`cd backend && pip install -r requirements.txt && python test_suite.py`) works out of the box.
- Frontend dev/build setup (`cd frontend && npm install && npm run typecheck && npm run lint && npm run build`) works out of the box after Phase 2 ESLint fixes.

*(Missing `.env.example`, `LICENSE`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, and README API/env docs will be added in Phase 8.)*
