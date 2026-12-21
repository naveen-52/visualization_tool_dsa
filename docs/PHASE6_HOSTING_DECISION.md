# Phase 6 — Hosting Architecture Evaluation & Decision Report (Corrected)

**Date:** 2026-12-21  
**Branch:** `audit/production-readiness`  
**Mode:** Read-only architecture evaluation (no application code, config, dependencies, or Git history modified).  
**Labels Used:** **Verified** (confirmed from source, tests, or official docs), **Estimated** (calculated with explicit assumptions), **Hypothesis** (requires staging validation), **Unknown** (cannot currently be established).

---

## 1. Executive Summary
- **Recommended Initial Architecture:** **Option B — React SPA on Vercel (Hobby `$0/mo` non-commercial) + Dedicated Flask Backend on Render (`Starter` `$7/mo` for staging; `Standard 1 CPU / 2 GB` `$25/mo` as initial low-cost production starting point, scaling to `Pro 2 CPU / 4 GB` `$85/mo` only if staging rendering tests prove 1 vCPU insufficient)**, with **Option C (Docker + Nginx + Gunicorn)** as the fallback.
- **Why:**
  - **Verified** Phase 5 local Waitress tests show a single Python process handles `100` concurrent mixed/cached users cleanly (`613.52 RPS`, `p95 = 34.25 ms`, `0.0%` errors), **but fails under 50 simultaneous unique uncached Matplotlib renders (`90.0%` client timeouts)** due to the Python GIL.
  - **Vercel (Option A)** *does* scale concurrent Python Function invocations via Fluid Compute (`2 GB / 1 vCPU` Hobby, up to `4 GB / 2 vCPU` Pro), **but** loses process-local `LRUCache` and `SlidingWindowRateLimiter` state across cold starts/instances, incurs Python cold-start overhead (`matplotlib` + `networkx` + `pillow`), and currently returns `404` for `/react`.
  - **Option B** keeps static React delivery on Vercel's CDN while giving the Python backend an always-on host with persistent in-process caching and predictable flat monthly compute pricing.

---

## 2. Current Architecture Verified from Source (`Verified`)
- **Vercel Entrypoint:** `pyproject.toml:15-16` sets `[tool.vercel] entrypoint = "backend/run.py"` (`api/index.py:1-12` also wraps `backend/run.py`). Live Vercel (`https://visualization-tool-dsa-three.vercel.app/`) serves Jinja pages (`/`, `/dashboard`, `/graph`, `/mst`, `/huffman`) and `/api/dashboard/stats` (`200`), while `/react` and `/health` return `404` because `frontend/dist` is gitignored (`.gitignore:11-12`) and not built in the Python-only Vercel deployment.
- **Frontend-Backend Communication:** React SPA (`frontend/src/api/client.ts`) uses relative paths (`/api/*`, `/contact`) with `AbortController` timeouts (`30s` API, `15s` contact, `10s` stats). `frontend/vite.config.ts:11-28` proxies `/api`, `/image`, `/contact`, `/health` in dev. `frontend/vercel.json` has a standalone catch-all rewrite `/(.*) -> /index.html`.
- **Rendering & Compute Paths:** Pure algorithms take `< 1 ms` (`30v–40v`), whereas Matplotlib rendering (`api_routes.py:35-43`, `mst_routes.py:255-470` at `110 dpi`, `graph_routes.py`, `graph_builder.py`) uses thread-safe `Figure` + `FigureCanvasAgg` with `fig.clf()` cleanup.
- **Process, Cache & Rate Limiter:** `backend/run.py:290-315` runs Waitress (`THREADS=32`, `CONNECTION_LIMIT=250`, `CHANNEL_TIMEOUT=30`). `start_production.sh:24-26` configures Gunicorn (`-w 4 --threads 8`). `LRUCache(capacity=200)` (`api_routes.py:68`) and `SlidingWindowRateLimiter` (`rate_limit.py:8-75`) are **in-memory and process-local** (separate per Gunicorn worker process, even on a single host).
- **Persistence & Proxy:** Zero database or writable filesystem dependency. `backend/run.py:58,181-187,210-212` enforces `CSRFProtect` on 6 Jinja forms and `ALLOWED_ORIGINS` CORS. Waitress 3.0.2 strips untrusted `X-Forwarded-For` unless `trusted_proxy` is set (`nginx.conf:68-78` forwards client IP headers).

---

## 3. Phase 1–5 Evidence & Capacity Limitations (`Verified`)
- **Synthetic Local Waitress Results (NOT live Vercel capacity):**
  - `CleanMixed-10u/25u/50u/75u/100u` (`0.15s` think time): `0.0%` errors across all stages; `100u` reached `613.52 RPS`, `p95 = 34.25 ms`, RSS `99.04 MB`. **Note:** `613.52 RPS` is a synthetic local benchmark for a specific mixed profile with `0.15s` think time—it is **not** a guarantee of real-world 100-user production capacity.
  - `CacheHitOnly-100u`: `263.51 RPS`, `p95 = 372.70 ms`, `0.0%` errors.
  - `CacheMissOnly-50u` (50 simultaneous unique MST renders): **`90.0%` client timeouts (`45/50` > 20s)**, `2.46 RPS`, RSS `347.83 MB` (Python GIL bottleneck).
  - `SustainedMixed-100u-90s`: `26,239` reqs, `285.44 RPS`, `0.0%` errors, flat RSS (`196.49 → 197.36 MB`). **A `90s` soak is NOT a `15-minute` soak**; Render/Gunicorn rendering capacity remains a **Hypothesis** until tested on staging.

---

## 4. Provider Capabilities & Official Pricing (`Verified` 2026-12-21)

| Provider | Compute Tiers | Workspace / Platform Fee | Autoscaling & Bandwidth | Regions (India Proximity) | Cold Start / Sleep | Official Source |
|---|---|---|---|---|---|---|
| **Vercel** | Fluid Compute: Hobby `2 GB / 1 vCPU` (`300s` max, `500 MB` Python bundle); Pro up to `4 GB / 2 vCPU` (`800s` std / `1,800s` beta, `500 MB` or `5 GB` beta) | Hobby `$0` (non-commercial); Pro `$20/mo` per seat (includes `$20` usage credit) | Auto-scales concurrent invocations (Fluid Compute); Active CPU (`~$0.128/CPU-hr`) + Provisioned Memory + Invocations | Global Edge CDN + regional Functions | Serverless cold starts on Python (`matplotlib`/`pillow`) | [vercel.com/docs/functions/limitations](https://vercel.com/docs/functions/limitations) |
| **Render** | Free `0.1 CPU / 512 MB` (`$0`); Starter `0.5 CPU / 512 MB` (`$7/mo`); Standard `1 CPU / 2 GB` (`$25/mo`); Pro `2 CPU / 4 GB` (`$85/mo`) | **Hobby `$0/mo`** (no autoscaling); **Pro `$25/mo`** (required for horizontal autoscaling) | Hobby: `5 GB/mo` egress; Pro: `25 GB/mo` egress; overage `$0.15/GB`. Autoscaling multiplies per-instance compute | **Singapore (`singapore`)** — **no Mumbai region** | Free sleeps after `15m` (`30–60s` wake); Paid tiers always-on | [render.com/pricing](https://render.com/pricing) |
| **Fly.io** | Usage-billed Machines: `shared-cpu-1x` (`~$2.19–$2.50+/mo` US base), `performance-1x 2 GB` (`~$33+/mo` US base, regional multiplier) | `$0` platform fee | India/Africa egress: **`$0.12/GB`** (inbound & same-region free) | **Mumbai, India (`bom1`)** | Always-on if auto-stop disabled | [fly.io/pricing](https://fly.io/pricing/) |
| **Railway** | Metered per-sec: `~$10/GB-mo` RAM, `~$20/vCPU-mo` CPU | Hobby `$5/mo` (`$5` credit); Pro `$20/mo` (`$20` credit) | `$0.05/GB` egress | **Singapore (`asia-southeast1`)** (no India region) | Always-on | [docs.railway.com](https://docs.railway.com/) |

---

## 5. Architecture Diagrams

### Option A — Vercel-Only
```mermaid
flowchart LR
    U["Users (100 Concurrent)"] --> VEdge["Vercel Edge CDN"]
    VEdge --> VPy["Vercel Fluid Compute Python Functions (Auto-Scaling Invocations)"]
    VPy --> CacheA["Per-Instance In-Memory LRU Cache and Rate Limiter"]
```

### Option B — React on Vercel + Dedicated Flask Backend (Recommended)
```mermaid
flowchart LR
    U["Users (100 Concurrent)"] --> VStatic["Vercel Static CDN (React SPA)"]
    U --> RProxy["Render TLS Edge / Proxy"]
    RProxy --> Gunicorn["Gunicorn Workers (Separate Process GIL, Cache, and Rate Limiter per Worker)"]
```

### Option C — Docker + Nginx + Gunicorn
```mermaid
flowchart LR
    U["Users (100 Concurrent)"] --> Nginx["Nginx Container (Static React + Gzip + Proxy + Optional Rate Limit)"]
    Nginx --> G1["Gunicorn Worker 1 (Own GIL + LRU Cache)"]
    Nginx --> G2["Gunicorn Worker 2 (Own GIL + LRU Cache)"]
```

---

## 6. CPU, GIL, Multi-Worker & Cache/Rate-Limit Analysis
1. **Gunicorn Workers vs CPU Cores:**
   - Multiple Gunicorn worker processes each have their own Python GIL, **but** on Render `Standard` (`1 vCPU / 2 GB`, `$25/mo`), two processes **cannot** execute CPU-bound Matplotlib rendering simultaneously across two cores—they time-slice on 1 vCPU. Multi-worker (`-w 2 --threads 4`) on `1 vCPU` improves request isolation and I/O scheduling (e.g. preventing `/contact` SMTP waits from blocking `/health`), **not** raw parallel CPU capacity.
   - True 2-core parallel Matplotlib rendering requires **`2 CPU / 4 GB` (`$85/mo` Render Pro compute)** (`Hypothesis`: must be verified by staging `CacheMissOnly` tests before paying `$85/mo`).
   - Therefore, Render `1 CPU / 2 GB` (`$25/mo`) is an **initial low-cost production starting point / staging hypothesis** for mixed workloads, **not** a proven solution for heavy simultaneous uncached rendering.
2. **Process-Local Cache & Rate Limiting Even on ONE Instance:**
   - Even on a single Render instance, Gunicorn with `W >= 2` workers forks `W` separate OS processes, creating `W` independent `LRUCache(200)` dictionaries and `W` independent `SlidingWindowRateLimiter` instances.
   - **Consequences:** (a) Cache duplication (`W ×` memory) and cold misses when a client hits Worker 2 for a graph cached on Worker 1; (b) Rate-limit multiplication (`5 req/min` on `/contact` becomes up to `5 × W req/min` across workers, and `1200 req/min` on `/api/*` becomes `1200 × W req/min`).
   - **What can remain process-local initially:** `LRUCache` for `/api/graph/*` and `/api/mst/run` (read-only idempotent results) can remain process-local initially at small `W=2` (accepting temporary 50% miss rate until warmed), **or** use `W=1` with threads if strict single-cache consistency is preferred over worker isolation. **For strict rate limiting** (especially `/contact` SMTP spam protection), either proxy-level rate limiting (Nginx `limit_req_zone` / Cloudflare WAF) or shared Redis is required once `W >= 2` or multiple instances are used.
3. **Fair Comparison with Vercel Fluid Compute (Option A):**
   - Vercel Python Functions **do** scale concurrent requests automatically (Fluid Compute runs concurrent requests within an instance and spawns additional instances on demand, up to `2 GB / 1 vCPU` on Hobby and `4 GB / 2 vCPU` on Pro).
   - **Why a dedicated backend (Option B) is still preferred for NEC AlgoViz:** On Vercel, every cold-started instance loses the in-memory `LRUCache` (turning `1.65 ms` cached MST hits back into `~543 ms+` uncached renders), `matplotlib`+`networkx`+`pillow` increase cold-start latency (**unmeasured on live Vercel**), and long-running bursts bill Active CPU + Provisioned Memory unpredictably compared to flat `$7–$25/mo` always-on Render compute.
4. **India Latency & Region Selection (`Unknown`):**
   - Render offers **Singapore (`singapore`)**, **not Mumbai**. Fly.io offers **Mumbai (`bom1`)**. Actual network RTT from Tamil Nadu to Render Singapore vs Fly.io Mumbai has **not** been measured and must be benchmarked from target user networks rather than assuming Mumbai is faster.

---

## 7. Cost Comparison (`Estimated` — Based on Verified 2026-12-21 Provider Rates)

| Configuration | Compute / Seat Cost | Workspace / Autoscaling | Bandwidth Included & Assumptions | Estimated Monthly Total (USD) |
|---|---|---|---|---|
| **A. Render `1 CPU / 2 GB` + Vercel Hobby** | Render `$25/mo` + Vercel `$0` (non-comm.) | Render Hobby `$0` (**no autoscaling**) | `5 GB/mo` Render egress included; if `20 GB/mo` (`+15 GB × $0.15`), `+$2.25/mo` | **`$25.00 – $27.25 / mo`** |
| **B. Render `2 CPU / 4 GB` + Vercel Hobby** | Render `$85/mo` + Vercel `$0` (non-comm.) | Render Hobby `$0` (**no autoscaling**) | `5 GB/mo` Render egress included; if `20 GB/mo`, `+$2.25/mo` | **`$85.00 – $87.25 / mo`** |
| **C. Render `1 CPU / 2 GB` + Vercel Pro** | Render `$25/mo` + Vercel Pro `$20/mo` (1 seat) | Render Hobby `$0` (no autoscaling) | Vercel `$20` credit covers static/light usage; Render `5–20 GB/mo` | **`$45.00 – $47.25 / mo`** |
| **D. Render `2 CPU / 4 GB` + Render Pro Workspace (Autoscaling) + Vercel Hobby** | Render `$85/mo` (`1` base instance; `2` instances = `$170/mo`) + Vercel `$0` | **Render Pro Workspace `$25/mo`** (required for autoscaling) | `25 GB/mo` Render egress included (`$0.15/GB` overage) | **`$110.00 / mo` baseline** (`$195+/mo` if scaled to 2 instances) |

*(Excludes custom domain registration, optional managed Redis, and commercial Vercel Pro upgrades if required by project licensing.)*

---

## 8. Architecture Decision Matrix (1 = Poor, 5 = Excellent)

| Criterion | Option A (Vercel-Only) | Option B (React on Vercel + Render) | Option C (Docker + Nginx + Gunicorn) |
|---|---|---|---|
| CPU-Bound Rendering Performance | 2 (1–2 vCPU serverless, cold starts) | 4 (Dedicated always-on CPU, multi-worker on 2+ vCPU) | 5 (Nginx static + multi-worker Gunicorn) |
| Scalability (with Autoscaling Cost Noted) | 4 (Auto-scales invocations out of the box) | 3 (Manual vertical/horizontal on Hobby `$0`; autoscaling requires Pro `$25/mo` workspace) | 4 (Container host scaling) |
| Cost Predictability | 3 (Metered Active CPU + Memory + Invocations) | 5 (Flat `$7` / `$25` / `$85` compute tiers) | 4 (Flat VPS/Fly pricing; India egress `$0.12/GB` on Fly) |
| Operational Simplicity | 5 (Single git push) | 4 (Two managed services, zero OS admin) | 2 (Manage Nginx, container, TLS, restarts) |
| Reliability | 2 (Stateless cold starts lose LRU cache) | 4 (Always-on paid tiers, `/health` probes) | 5 (Nginx buffering + Gunicorn graceful reload) |
| Open-Source Maintainability | 4 (Familiar Vercel workflow) | 5 (Clean frontend/backend separation) | 4 (Standard Docker + Nginx) |
| Deployment Complexity | 5 (Lowest) | 3 (Requires `VITE_API_BASE_URL` + `ALLOWED_ORIGINS`) | 2 (Highest setup effort) |
| Suitability for 100-User Target | 2 (Cold starts + per-instance cache/limits) | **4.5** (Meets mixed 100u; scalable if staging proves need) | **4.5** (Best raw throughput, higher ops cost) |

---

## 9. Final Recommendation
- **Option B remains the best initial choice** because it preserves Vercel CDN speed for the React SPA (`$0` Hobby) while eliminating serverless cold starts and cache loss on the Python/Matplotlib backend, with flat predictable pricing.
- **Staging Tier:** Render **Starter (`0.5 CPU / 512 MB`, `$7/mo`)** (or Render Free `$0` only for smoke checks, not load tests).
- **Initial Production Starting Point:** Render **Standard (`1 CPU / 2 GB`, `$25/mo`)** + Render Hobby Workspace (`$0`, single instance, no autoscaling).
- **Evidence Required Before Full Production:**
  1. Staging `CacheMissOnly` rendering test on Render `1 CPU / 2 GB` (`p95 < 3 s` target for rendering-heavy usage) — if `1 vCPU` fails under expected unique rendering concurrency, upgrade to `2 CPU / 4 GB` (`$85/mo`).
  2. Full `15-minute` sustained 100-user mixed soak test on staging.
  3. Real latency measurement from Tamil Nadu to Render Singapore vs Fly.io Mumbai (`bom1`).
- **Remaining Limitations:** Multi-worker Gunicorn splits `LRUCache` and `SlidingWindowRateLimiter` per process; `/contact` rate limiting should move to Nginx/WAF/Redis if running `W >= 2` workers; base64 PNG responses (`~400–700 KB` per MST run) drive egress bandwidth.

---

## 10. Staged Migration Roadmap (Not Executed)
1. Provision Render staging (`Starter` `$7/mo`, Singapore) with `SECRET_KEY`, `FLASK_ENV=production`, `ALLOWED_ORIGINS`, `MAIL_*`.
2. Configure Gunicorn startup (`gunicorn -w 2 --threads 4 -b 0.0.0.0:$PORT run:app`).
3. Deploy backend to Render staging and verify `/health` (`200`).
4. Add `VITE_API_BASE_URL` support to `frontend/src/api/client.ts` and deploy React preview on Vercel (`frontend/`).
5. Verify CORS, CSRF, security headers, and `/contact` (with test/mocked SMTP).
6. Run functional Playwright E2E suite against staging URLs.
7. Run clean `10/25/50/75/100`-user progressive tests against staging.
8. Run isolated cache-hit and `CacheMissOnly` tests separately on staging.
9. Run full `15-minute` sustained 100-user soak test on staging.
10. Measure real latency from Tamil Nadu to Singapore vs Mumbai fallback.
11. Prepare rollback plan (revert Vercel Root Directory / DNS to current Jinja deployment).
12. Request explicit user approval before production cutover.

---

## 11. Unresolved Questions & Evidence Gaps (`Unknown`)
- `Unknown`: Multi-worker Gunicorn rendering throughput on Render `1 CPU / 2 GB` vs `2 CPU / 4 GB`.
- `Unknown`: `15-minute` sustained 100-user behavior on staging.
- `Unknown`: Real RTT from Tamil Nadu to Render Singapore vs Fly.io Mumbai (`bom1`).
- `Unknown`: Live Vercel Python cold-start latency and monthly production egress GB.
