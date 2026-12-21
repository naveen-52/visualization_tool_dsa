# Phase 1 — Production Architecture and Deployment Audit

**Date:** 2026-12-21  
**Branch:** `audit/production-readiness` (branched from `main` @ `6a8697c`, preserving unpushed commit)  
**Production URL Audited (read-only):** `https://visualization-tool-dsa-three.vercel.app/`

---

## 1. Repository & Git State Verification
- `main` is at `6a8697c` (1 commit ahead of `personal/main` @ `7c20e0f`).
- `audit/production-readiness` holds the Phase 1–8 hardening work from the prior pass (Waitress/Flask fixes, `validators.py`, `rate_limit.py`, ESLint fixes, `nginx.conf`, `render.yaml`, `docs/`).
- Local environment: Python `3.13` (whereas `.python-version` specifies `3.12`), Node/npm with Vite `5.4.21`. `vercel` CLI is not installed locally.

---

## 2. Live Vercel Deployment Probe (Read-Only)

| Endpoint | Status | Content-Type | Notes |
|---|---|---|---|
| `GET /` | `200` | `text/html; charset=utf-8` | Flask Jinja landing page (`23,477` bytes) |
| `GET /dashboard` | `200` | `text/html; charset=utf-8` | Flask Jinja dashboard (`30,642` bytes) |
| `GET /graph` | `200` | `text/html; charset=utf-8` | Flask Jinja Graph Coloring (`24,772` bytes) |
| `GET /mst` | `200` | `text/html; charset=utf-8` | Flask Jinja MST (`26,265` bytes) |
| `GET /huffman` | `200` | `text/html; charset=utf-8` | Flask Jinja Huffman (`58,454` bytes) |
| `GET /api/dashboard/stats` | `200` | `application/json` | Flask API JSON (`414` bytes) |
| `GET /react` | **`404`** | `text/html` | **React SPA not built/bundled in Vercel Python deployment** |
| `GET /health` | **`404`** | `text/html` | Not yet deployed (exists only on `audit/production-readiness`) |

---

## 3. Architecture & Vercel Configuration Findings

1. **Dual Frontend Architecture (Jinja2 vs React SPA):**
   - Vercel deploys the Flask backend via `pyproject.toml` (`[tool.vercel] entrypoint = "backend/run.py"`) and `api/index.py`.
   - Because `frontend/dist` is gitignored and there is no root `vercel.json` build pipeline compiling `frontend/`, `/react` returns `404` in production on Vercel.
   - `frontend/vercel.json` exists inside `frontend/` with a catch-all rewrite to `/index.html`, which conflicts with backend `/api/*` routing if `frontend/` is ever deployed standalone without an `/api` proxy.

2. **Python Runtime & Dependency Drift:**
   - `.python-version` specifies `3.12`; `pyproject.toml` specifies `requires-python = ">=3.10"`.
   - Root `requirements.txt` omits `waitress` and `gunicorn`, while `backend/requirements.txt` includes both.

3. **Matplotlib & Stateless Serverless Constraints on Vercel:**
   - On Vercel Python Functions, each cold start loads `matplotlib`, `networkx`, and `pillow`.
   - In-memory `LRUCache(capacity=500)` (`api_routes.py`) and in-memory `SlidingWindowRateLimiter` (`rate_limit.py`) are per-instance only — they do not persist across serverless cold starts or multiple instances.
   - `backend/app/routes/graph_routes.py` still uses global `matplotlib.pyplot` without a lock on legacy Jinja routes, and `backend/templates/huffman/decoder.html` / `decoder_visualize.html` still use `.innerHTML` interpolation.

4. **Function Logs & Observability:**
   - `vercel` CLI is not installed/authenticated in this environment, so live Vercel runtime logs could not be pulled directly (marked **BLOCKED** for log inspection until Vercel CLI auth is available).

5. **Security & Deployment Config Summary:**
   - On `audit/production-readiness`, security headers, `MAX_CONTENT_LENGTH` (2 MB), `/health`, input validators, rate limiting, and `FigureCanvasAgg` rendering are implemented and passing `25/25` backend tests and `43/43` E2E tests locally.
   - On live Vercel (`personal/main` @ `7c20e0f`), those hardening changes are not yet deployed, and `/react` is `404`.
