# Phase 2 — Vercel Deployment Architecture and API Reliability Report

**Date:** 2026-12-21  
**Branch:** `audit/production-readiness`  
**Note:** Local verification does **not** prove the live Vercel deployment is updated; no production deployment or push was performed.

---

## 1. Existing Architecture
- **Live Vercel Production (`https://visualization-tool-dsa-three.vercel.app/`):** Serves the **Flask + Jinja2** application (`/`, `/dashboard`, `/graph`, `/mst`, `/huffman`, `/api/dashboard/stats`) via `pyproject.toml` (`[tool.vercel] entrypoint = "backend/run.py"`) and `api/index.py`.
- **React SPA (`frontend/`):** Hash-routed React 18 + TypeScript + Vite interface served by Flask at `/react` when `frontend/dist` or `backend/dist` exists. Currently `/react` returns `404` on live Vercel because `frontend/dist` is gitignored and Vercel only runs the Python deployment without building `frontend/`.

## 2. Recommended Architecture Comparison

| Option | Complexity | Performance | Cost | Reliability |
|---|---|---|---|---|
| **A. Flask + Jinja on Vercel** *(current live)* | Low | Cold starts on Matplotlib | Free/Low | Stateless per invocation; `/react` stays 404 unless built |
| **B. React + Flask together on Vercel** | Medium | Cold starts on Matplotlib | Free/Low | Requires root `vercel.json` build; still hits Python serverless cold-start/size limits |
| **C. React on Vercel + Dedicated Flask Backend (Docker/Render)** | Medium-High | High (no cold starts, persistent LRU cache & multi-worker Gunicorn) | Low–Medium | Best for 100 concurrent users; requires CORS & two-service ops |

- **Recommendation:** Preserve **Option A** (working Flask + Jinja interface) as the zero-risk immediate baseline, while evaluating **Option C (or full Docker/Render)** in Phase 6 for 100-user uncached compute scalability. No architectural migration was performed.

## 3. Vercel Configuration Analysis
- **Entrypoints:** `pyproject.toml` (`[tool.vercel] entrypoint = "backend/run.py"`), `backend/pyproject.toml` (`entrypoint = "run:app"`), and `api/index.py` (`from run import app`).
- **Python Runtime:** `.python-version` and `backend/.python-version` specify `3.12`; `pyproject.toml` specifies `>=3.10`.
- **Conflicting/Redundant Configs:** `frontend/vercel.json` has a catch-all rewrite `/(.*) -> /index.html` meant only for standalone frontend hosting; root `requirements.txt` omits `waitress` and `gunicorn` (present in `backend/requirements.txt`).
- **Persistence:** No database is used; `LRUCache` and `SlidingWindowRateLimiter` are in-memory and do not persist across Vercel serverless cold starts or instances.

## 4. Changes Made (Low-Risk Reliability Fixes)
1. **Dev Proxy Completeness (`frontend/vite.config.ts`):** Added `/contact` and `/health` proxies alongside `/api` and `/image` so the Contact modal and health probe work during `npm run dev`.
2. **Resilient API Client (`frontend/src/api/client.ts`):** Added a shared `postJson` helper with a `30s` `AbortController` timeout (`10s` on dashboard stats, `15s` on contact) and content-type checking so non-JSON proxy/server errors return a clean `{ success: false, error }` object instead of throwing a `SyntaxError`.

## 5. Files Modified
- `frontend/vite.config.ts`
- `frontend/src/api/client.ts`

## 6. Backend Verification
- **Command:** `python backend\test_suite.py`
- **Result:** **PASS** — `Ran 25 tests in 1.069s — OK` (covers `/`, `/dashboard`, `/about`, `/react`, `/assets/*`, `/graph`, `/mst`, `/huffman`, `/health`, `/api/health`, security headers, all algorithm APIs, invalid type `400`s, oversized graph `400`, and contact validation).

## 7. Frontend Verification
- **TypeScript (`cd frontend && npm run typecheck`):** **PASS** (`0` errors)
- **ESLint (`cd frontend && npm run lint`):** **PASS** (`0` errors, `0` warnings)
- **Production Build (`cd frontend && npm run build`):** **PASS** (`dist/index.html`, `dist/assets/index-BB74SX1t.css`, `dist/assets/index-DgpuVtVe.js` built in `6.11s`)

## 8. API & Browser E2E Verification
- **Command:** `python e2e_runner.py` (against local Waitress server on `127.0.0.1:5055` with mocked SMTP)
- **Result:** **PASS** — `43/43` checks passed (`0` failed), verifying Jinja routes, React SPA, Graph Coloring, MST Prim/Kruskal, Huffman encode/decode, Contact validation/mocked SMTP, mobile `375px` layout, and `0` browser console errors.

## 9. Remaining Problems
- Live Vercel deployment (`https://visualization-tool-dsa-three.vercel.app/`) still runs `personal/main` (`7c20e0f`), so `/react` and `/health` return `404` in production until a deployment is approved.
- `backend/app/routes/graph_routes.py` still uses global `matplotlib.pyplot` on legacy Jinja routes.
- Root `requirements.txt` and `backend/requirements.txt` remain slightly different (`waitress`/`gunicorn` only in `backend/requirements.txt`).

## 10. Risks
- Deploying `audit/production-readiness` to Vercel without a frontend build step will keep `/react` as `404` (while keeping Jinja `/`, `/dashboard`, `/graph`, `/mst`, `/huffman` working).
- In-memory rate limiting and LRU caching are per-instance on serverless platforms.

## 11. Production Deployment Instructions (Do Not Execute Without Approval)
1. Review and approve changes on `audit/production-readiness`.
2. Merge `audit/production-readiness` into `main` (or deploy preview from `audit/production-readiness`).
3. Ensure `SECRET_KEY`, `MAIL_USERNAME`, `MAIL_PASSWORD`, and `ADMIN_EMAIL` are configured in Vercel Environment Variables.
4. Verify `/health`, `/`, `/dashboard`, `/graph`, `/mst`, `/huffman`, and `/api/dashboard/stats` post-deploy.

## 12. Explicit Approval Required
No changes were pushed or deployed to production. **Awaiting your explicit approval before proceeding to Phase 3 (Security Hardening).**
