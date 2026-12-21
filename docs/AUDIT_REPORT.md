# NEC AlgoViz — Phase 1 Codebase Audit Report

**Audit Date:** 2026-12-21  
**Branch:** `audit/production-readiness` (branched from `main` @ `6a8697c`)  
**Baseline Status:**
- Backend Tests (`python backend/test_suite.py`): **20/20 passed** (0.882s)
- Frontend TypeScript (`npm run typecheck`): **Passed** (0 errors)
- Frontend Build (`npm run build`): **Passed** (`dist/index.html`, CSS, JS)
- Frontend ESLint (`npm run lint`): **Failed** (6 errors, 0 warnings)
- Git Working Tree: **Clean**

---

## 1. Architecture Overview

- **Backend:** Python / Flask (`backend/run.py`), served in production via Waitress (Windows/default) or Gunicorn (`start_production.sh`), with five blueprints:
  - `graph_bp` (`backend/app/routes/graph_routes.py`) — Jinja HTML UI + session-backed Graph Coloring
  - `mst_bp` (`backend/app/routes/mst_routes.py`) — Jinja HTML UI + Matplotlib MST rendering
  - `huffman_bp` (`backend/app/routes/huffman_routes.py`) — Jinja HTML UI + Huffman encode/decode JSON endpoints
  - `contact_bp` (`backend/app/routes/contact_routes.py`) — `POST /contact` SMTP feedback handler
  - `api_bp` (`backend/app/routes/api_routes.py`) — JSON API (`/api/dashboard/stats`, `/api/graph/*`, `/api/mst/run`, `/api/huffman/*`) with in-memory `LRUCache(capacity=500)` and `_render_lock`
- **Frontend:** React 18 + TypeScript + Vite + Tailwind CSS (`frontend/src/`), hash-routed SPA (`App.tsx`) consuming `/api/*` and `/contact`.
- **Database:** None currently wired (no SQLite/Postgres/MongoDB persistence; `/api/dashboard/stats` returns static mock metrics).

---

## 2. Audit Findings by Severity

### High

1. **Unbounded Graph / Matrix Input & Algorithmic DoS Risk**
   - **Location:** `backend/app/routes/api_routes.py`, `backend/app/routes/graph_routes.py`, `backend/app/routes/mst_routes.py`
   - **Issue:** Graph and MST endpoints do not enforce a maximum `num_vertices` or validate that `matrix` is square (`len(row) == num_vertices`) and bounded. Additionally, `api_mst_run` renders a full Matplotlib PNG for every step of the algorithm. Large inputs (e.g. 200+ vertices) can exhaust CPU/memory or stall Waitress worker threads.
   - **Impact:** Denial of Service under concurrent load.

2. **Missing Request Size Limit (`MAX_CONTENT_LENGTH`)**
   - **Location:** `backend/run.py`
   - **Issue:** Flask `MAX_CONTENT_LENGTH` is not configured, allowing arbitrarily large JSON payloads to be parsed into memory.

3. **Missing HTTP Security Headers & Rate Limiting**
   - **Location:** `backend/run.py`, `nginx.conf`
   - **Issue:** No `X-Content-Type-Options: nosniff`, `X-Frame-Options`, `Content-Security-Policy`, `Referrer-Policy`, or API/contact rate limiting.
   - **Impact:** Clickjacking, MIME-sniffing, and abuse of `/contact` (SMTP spam) or `/api/*` compute endpoints.

4. **Error Information Disclosure & Verbose SMTP Logging**
   - **Location:** `backend/app/routes/contact_routes.py`, `backend/app/routes/api_routes.py`, `backend/app/routes/huffman_routes.py`
   - **Issue:** `contact_routes.py` returns raw exception strings (`conn_err`, `auth_err`, `smtp_err`, `exc`) to clients on HTTP 500 and logs `MAIL_USERNAME` and `ADMIN_EMAIL` on every request. `api_routes.py` and `huffman_routes.py` return raw `str(e)` on 500 errors.

5. **Hardcoded Weak `SECRET_KEY` Fallback & Dev Flags in Production**
   - **Location:** `backend/run.py` (lines 25–28)
   - **Issue:** `app.secret_key = os.environ.get("SECRET_KEY", "dev_key")` falls back to `"dev_key"` if `SECRET_KEY` is unset. `TEMPLATES_AUTO_RELOAD = True` and `SEND_FILE_MAX_AGE_DEFAULT = 0` are enabled unconditionally.

### Medium

6. **Thread-Unsafe Matplotlib Usage in Jinja Routes**
   - **Location:** `backend/app/routes/graph_routes.py`
   - **Issue:** Unlike `api_routes.py` and `mst_routes.py`, `graph_routes.py` calls `plt.figure()` / `plt.savefig()` / `plt.close()` without a `threading.Lock`, which can cause race conditions across Waitress threads.

7. **Contact Form Input Validation & Header Injection Risk**
   - **Location:** `backend/app/routes/contact_routes.py`
   - **Issue:** No maximum length validation on `name`, `email`, `subject`, or `message`; minimal email regex check; `reply_to=email` is passed without stripping `\r`/`\n` (header injection defense); synchronous SMTP pre-check + `mail.send()` blocks worker threads.

8. **Frontend ESLint Failures (6 Errors)**
   - **Location:** `frontend/src/api/client.ts`, `frontend/src/components/ContactModal.tsx`, `frontend/src/pages/GraphColoringPage.tsx`, `frontend/src/pages/MSTPage.tsx`, `frontend/src/types/index.ts`
   - **Issue:** 1 unused variable (`err`) and 5 `no-explicit-any` errors cause `npm run lint` to fail.

9. **Unused Dependency & Duplicate/Drifted Configs**
   - **Location:** `frontend/package.json`, `requirements.txt` vs `backend/requirements.txt`, `frontend/vercel.json` vs `api/index.py`
   - **Issue:**
     - `@supabase/supabase-js` is listed in `frontend/package.json` but unused in `frontend/src/`.
     - Root `requirements.txt` omits `waitress` and `gunicorn`, whereas `backend/requirements.txt` includes them.
     - `frontend/vercel.json` rewrites all routes to `/index.html`, while `api/index.py` sits at root with no root `vercel.json`.

### Low / Informational

10. **Missing Health Check Endpoint**
    - **Location:** `backend/run.py` / `backend/app/routes/api_routes.py`
    - **Issue:** No `/health` or `/api/health` endpoint for Docker, Nginx, or Render readiness probes.

11. **Hardcoded Fallback Admin Email in Startup Banner**
    - **Location:** `backend/run.py` (line 51, 108)
    - **Issue:** `ADMIN_EMAIL` defaults to `'24205005@nec.edu.in'` and is printed directly in `_validate_mail_config()`.

12. **Open-Source & Contributor Gaps**
    - **Location:** Root directory
    - **Issue:** Missing `LICENSE`, `.env.example`, `CONTRIBUTING.md`, `SECURITY.md`, and API documentation. `TODO.md` also notes pending `/dashboard` CSS polish.
