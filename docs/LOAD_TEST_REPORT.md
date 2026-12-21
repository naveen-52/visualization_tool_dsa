# NEC AlgoViz — Phase 5 Load & Performance Test Report (Baseline)

**Test Date:** 2026-12-21  
**Branch:** `audit/production-readiness`  
**Target:** 100 simultaneous active users, `< 1%` HTTP error rate, `< 500 ms` p95 latency on normal APIs, zero crashes.  
**Test Environment:** Isolated Waitress WSGI server (`127.0.0.1:5056`, `threads=32`, `connection_limit=250`, `channel_timeout=30`), `TESTING=False`, no external SMTP calls.

---

## 1. Baseline Results

### A. Gradual Concurrency Ramp — Mixed Workload (10 → 100 Users)
| Stage | Concurrency | Total Reqs | Duration (s) | RPS | Error Rate | Avg (ms) | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|---|---|---|---|---|---|
| Mixed-10u | 10 | 50 | 1.79 | 27.88 | 0.0% | 258.59 | 11.80 | 1233.15 | 1255.11 |
| Mixed-25u | 25 | 125 | 0.22 | 576.69 | 0.0% | 11.01 | 9.77 | 23.32 | 30.12 |
| Mixed-50u | 50 | 250 | 0.37 | 672.37 | 0.0% | 35.53 | 33.92 | 59.54 | 63.31 |
| Mixed-75u | 75 | 375 | 0.51 | 728.67 | 0.0% | 57.49 | 65.10 | 73.71 | 76.70 |
| Mixed-100u | 100 | 500 | 0.82 | 611.42 | 0.0% | 110.29 | 127.48 | 180.29 | 188.05 |

*(Note: `Mixed-10u` includes first-request cold-start Matplotlib font cache warm-up, which is why p95 was 1233 ms on the initial 10-user stage and dropped to 23 ms once warmed and cached.)*

### B. Focused Workload Tests (100u Static/Normal API, 50u Uncached Compute)
| Stage | Concurrency | Total Reqs | Duration (s) | RPS | Error Rate | Timeouts | Avg (ms) | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|---|---|---|---|---|---|---|
| Static-100u | 100 | 500 | 0.58 | 861.19 | 0.0% | 0 | 70.14 | 75.86 | 103.61 | 106.10 |
| NormalAPI-100u | 100 | 500 | 0.66 | 760.37 | 0.0% | 0 | 82.14 | 89.64 | 122.33 | 125.18 |
| ComputeUncached-50u | 50 | 100 | 7.46 | 13.41 | 0.0% | 0 | 2682.12 | 482.71 | **7066.32** | **7206.53** |

---

## 2. Bottleneck Analysis

1. **Global `_render_lock` Serialization (`backend/app/routes/api_routes.py`, `backend/app/routes/mst_routes.py`):**
   - Both modules use `matplotlib.pyplot` (`plt.figure()`, `plt.savefig()`, `plt.close()`), which mutates global pyplot state.
   - To avoid thread race conditions, all image generation is guarded by a global `threading.Lock()` (`_render_lock`).
   - Under uncached compute load (`ComputeUncached-50u`), all 32 Waitress worker threads serialize on `_render_lock`, causing Waitress's task queue depth to spike to `17` and `p95` latency to reach `7.07 s`.
2. **Thread-Unsafe `pyplot` in `graph_routes.py`:**
   - `graph_routes.py` uses `plt` without a lock, which risks figure corruption under concurrent Jinja requests.
3. **Waitress Single-Process GIL Limit:**
   - On Windows, Waitress runs in a single Python process (`32` threads). Using object-oriented `matplotlib.figure.Figure` + `FigureCanvasAgg` eliminates global pyplot state and `_render_lock` contention, while on Linux, Gunicorn multi-worker (`-w 4 --threads 8`) provides true multi-core parallelism.

---

## 3. Baseline Target Assessment

- **100 concurrent users (Static / Normal API / Cached Mixed):** **MET** (`0.0%` error rate, `p95 = 103.6–180.3 ms`, `611–861 RPS`, `0` crashes/timeouts).
- **Uncached Compute Under Concurrency:** **BOTTLENECK IDENTIFIED** (`p95 = 7066 ms` at 50u due to `_render_lock`). Optimization and re-test will be performed in Phase 8.
