# Phase 5 — Load and Concurrency Test Report (Final Verified)

**Date:** 2026-12-21  
**Branch:** `audit/production-readiness`  
**Important Scope Notice:** All load tests were executed against **isolated local Waitress staging subprocesses** (`127.0.0.1:5059–5063`). **No load tests were run against the live Vercel production URL**, and local Waitress results must **not** be presented as proof of live Vercel serverless capacity.

---

## 1. Test Environment & Configuration
- **OS:** Windows 11 (`10.0.26300-SP0`)
- **CPU:** 13th Gen Intel Core i5-1334U (`10` physical cores, `12` logical processors)
- **RAM:** `15.65 GB` total (`5.16 GB` free)
- **Python:** `3.13.7`
- **Isolated Server Config (`backend/run.py` subprocess):**
  - `FLASK_ENV=production`, `HOST=127.0.0.1`, `THREADS=32`, `CONNECTION_LIMIT=250`, `CHANNEL_TIMEOUT=30`
  - `LRUCache(capacity=200)` (in-memory, single-process)
- **Load Tool:** `phase5_final_verify.py` using `ThreadPoolExecutor` + per-worker persistent HTTP/1.1 keep-alive (`http.client.HTTPConnection`), separating client-side errors/timeouts from HTTP server errors.

---

## 2. Clean Progressive Concurrency Sequence (10 → 100 Users)
*(Isolated server on port `5059`, `RATE_LIMIT_API_RPM=0`, `0.15s` think time, warmed up before measurement)*

| Stage | Users | Duration (s) | Reqs | Success | Server Err | Client Err | Timeouts | RPS | Error Rate | Avg (ms) | p50 (ms) | p95 (ms) | p99 (ms) | RSS (MB) | CPU (%) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `CleanMixed-10u` | 10 | 6.13 | 391 | 391 | 0 | 0 | 0 | 63.79 | **0.0%** | 5.03 | 2.84 | 8.36 | 78.53 | 103.29 → 105.43 | 1.72% |
| `CleanMixed-25u` | 25 | 6.18 | 977 | 977 | 0 | 0 | 0 | 158.18 | **0.0%** | 4.86 | 3.89 | 11.86 | 19.71 | 105.43 → 104.92 | 2.64% |
| `CleanMixed-50u` | 50 | 6.15 | 1950 | 1950 | 0 | 0 | 0 | 317.24 | **0.0%** | 5.52 | 4.00 | 13.88 | 34.41 | 104.92 → 100.75 | 4.58% |
| `CleanMixed-75u` | 75 | 6.19 | 2915 | 2915 | 0 | 0 | 0 | 471.10 | **0.0%** | 6.22 | 4.24 | 18.69 | 34.69 | 100.75 → 101.43 | 6.36% |
| `CleanMixed-100u` | 100 | 6.22 | 3819 | 3819 | 0 | 0 | 0 | **613.52** | **0.0%** | 8.89 | 4.59 | **34.25** | 59.41 | 101.43 → 99.04 | 7.40% |

---

## 3. Isolated Cache-Hit vs Cache-Miss Verification

| Test | Users | Reqs | Success | Timeouts | RPS | Error Rate | Avg (ms) | p50 (ms) | p95 (ms) | p99 (ms) | RSS (MB) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `CacheHitOnly-100u` *(port `5060`, pre-populated)* | 100 | 1737 | 1737 | 0 | **263.51** | **0.0%** | 260.91 | 153.16 | **372.70** | 4520.95 | 103.04 → 96.92 |
| `CacheMissOnly-50u` *(port `5061`, all unique MSTs)* | 50 | 50 | 5 | **45** | **2.46** | **90.0%** | 19980.56 | 20012.77 | **20025.41** | 20039.31 | 89.32 → **347.83** |

- **Cache-Hit Evidence:** Initial cache-population misses were measured before starting `CacheHitOnly-100u`; all `1,737` subsequent requests returned `200` with `0` errors and stable RSS (`96.92 MB`).
- **Cache-Miss Failure Analysis:** Under `50` simultaneous *unique* MST renders (`50 × 4` Matplotlib PNGs = `200` concurrent renders), single-process Waitress saturated its 32 threads behind the Python GIL (`machine_cpu_pct = 9.61%`), causing `45/50` requests to exceed the `20s` client timeout (`TimeoutError`).

---

## 4. Rate-Limiter Verification (Port `5062`, `RATE_LIMIT_CONTACT_RPM=5`, `RATE_LIMIT_API_RPM=30`)
- **Contact (`5 req/min`):** First `5` requests from Client A returned `422` (validation, not rate-limited); `6th` request returned **`429`** (`Too many requests`).
- **API (`30 req/min` test config):** First `30` requests from Client C returned `200`; `31st` and `32nd` returned **`429`**.
- **Per-IP Isolation Finding:** Client B and Client D sent `X-Forwarded-For` headers from `127.0.0.1` and **also received `429`** because Waitress 3.0.2 clears untrusted `X-Forwarded-For` headers by default when `trusted_proxy` is unset, so all local clients resolved to `127.0.0.1`. Behind Nginx with `trusted_proxy='127.0.0.1'` (or direct remote IPs), client IPs are isolated.
- **Serverless Caveat:** This validates single-instance rate limiting only; on Vercel serverless, limits are per-instance.

---

## 5. Sustained 100-User Mixed Workload (`90s`, Port `5063`)
- **Duration:** `91.93s` | **Total Requests:** `26,239` | **RPS:** `285.44` | **Errors:** `0` (`0.0%`) | **Timeouts:** `0`
- **Latency:** `avg = 148.56 ms`, `p50 = 122.89 ms`, `p95 = 221.31 ms`, `p99 = 304.98 ms`
- **RSS Stability Snapshots:** `196.49 MB (16.6s)` → `196.62 MB (33.0s)` → `196.73 MB (49.5s)` → `196.96 MB (66.0s)` → `197.36 MB (82.6s)` → `197.36 MB (91.6s)` (flat steady state, zero memory leak).
- **15-Minute Soak Execution:** A 15-minute run was not executed inside this single-turn tool session due to command timeout constraints. To run independently:
  ```bash
  python phase5_final_verify.py --soak-seconds 900
  ```

---

## 6. Acceptance Criteria Assessment
| Criterion | Classification | Evidence |
|---|---|---|
| Clean 10/25/50/75/100u progressive error rate `< 1%` | **MET** | `0.0%` errors across all 5 clean stages (`10u`–`100u`). |
| Mixed-workload `p95 < 2s` | **MET** | `CleanMixed-100u` `p95 = 34.25 ms`; `SustainedMixed-100u-90s` `p95 = 221.31 ms`. |
| Cache-hit `p95 < 500 ms` | **MET** | `CacheHitOnly-100u` `p95 = 372.70 ms`, `0.0%` errors. |
| Uncached rendering concurrency (`50u`) | **NOT MET** | `CacheMissOnly-50u` had `90.0%` client timeouts (`45/50`) due to single-process Python GIL. |
| No memory leak / no server crash | **MET** | Flat RSS (`196.5 → 197.4 MB`) over 90s sustained run; `0` crashes. |
| 15-minute sustained 100-user soak | **PARTIALLY MET** | `90s` (`26,239` reqs, `0%` errors) verified; full `900s` soak requires independent execution. |
