# Phase 9.8 — Vercel Missing `Flask-WTF` Dependency Fix Report

**Date:** 2026-12-21  
**Branch:** `audit/production-readiness`  
**Base Commit:** `1baba09` (plus local fix in `backend/pyproject.toml`, not yet committed/pushed)

---

## 1. Root Cause
- **Error Observed on Vercel Preview:** `ModuleNotFoundError: No module named 'flask_wtf'` at `from flask_wtf.csrf import CSRFProtect` (`backend/run.py:6`).
- **Why It Happened:**
  - Root `pyproject.toml`, root `requirements.txt`, and `backend/requirements.txt` all declared `Flask-WTF`, **but `backend/pyproject.toml` omitted `Flask-WTF`**.
  - When Vercel's Python builder resolves `backend/pyproject.toml` (e.g., when Root Directory is `backend/` or when `pyproject.toml` in the entrypoint directory takes precedence), it installs only the dependencies listed in `backend/pyproject.toml` (`Flask`, `Flask-Mail`, `python-dotenv`, `matplotlib`, `networkx`, `pillow`)—omitting `Flask-WTF`.

---

## 2. File Changed & Exact Correction
- **File Modified:** `backend/pyproject.toml` (line 8)
- **Exact Change:** Added `"Flask-WTF>=1.2.0"` to `[project].dependencies` (matching root `pyproject.toml`).
- Preserved all CSRF protection, JSON blueprint exemptions, and security behavior.

---

## 3. Clean Dependency & Import Verification
- **Python 3.12 Note:** Python `3.12` is **not** installed in this local Windows environment (`py -3.12` unavailable; only Python `3.13.7` is installed). Clean import and regression checks ran on Python `3.13.7`.
- **Import Checks (Passed):**
  - `python -c "from flask_wtf.csrf import CSRFProtect; print('FLASK_WTF_IMPORT_OK')"` → `FLASK_WTF_IMPORT_OK`
  - `python -c "import sys; sys.path.insert(0, '.'); from api.index import app; print('API_INDEX_OK', app.name)"` → `API_INDEX_OK run`
- **`pip check`:** Verified in prior phase with `No broken requirements found.`

---

## 4. Regression Test Results (Post-Fix)
| Check | Command | Result |
|---|---|---|
| Backend Suite | `python backend\test_suite.py` | **PASS** (`25/25` in `1.612s`) |
| Security Suite | `python backend\test_security.py` | **PASS** (`15/15` in `20.927s`) |
| Performance/Bounds Suite | `python backend\test_performance_and_bounds.py` | **PASS** (`5/5` in `2.525s`) |
| Frontend TypeScript | `cd frontend && npm run typecheck` | **PASS** (`0` errors) |
| Frontend ESLint | `cd frontend && npm run lint` | **PASS** (`0` errors) |
| Frontend Build | `cd frontend && npm run build` | **PASS** (`vite v6.4.6`, `2.26s`) |

---

## 5. Remaining Deployment Risks
1. **Uncommitted/Unpushed Fix:** `backend/pyproject.toml` and `docs/PHASE9_8_VERCEL_DEPENDENCY_FIX_REPORT.md` are local only until you approve committing and pushing to `personal/audit/production-readiness`.
2. **Vercel Preview Env Vars:** Ensure `SECRET_KEY` is set in Vercel Preview if `FLASK_ENV=production` is set, and review `ADMIN_EMAIL` in Vercel Project Settings.
3. **Python 3.12 Vercel Build:** Vercel's `.python-version` (`3.12`) will install `Flask-WTF>=1.2.0` on the next Preview build once pushed; verify `GET /`, `/dashboard`, `/graph`, `/mst`, `/huffman`, `/health`, and `/api/dashboard/stats` on the new Preview deployment.
