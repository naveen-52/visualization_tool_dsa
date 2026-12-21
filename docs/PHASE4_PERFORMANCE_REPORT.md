# Phase 4 — Backend Performance Optimization Report

**Date:** 2026-12-21  
**Branch:** `audit/production-readiness`  
**Environment:** Python `3.13.7`, `Windows-11-10.0.26300-SP0`, `12` logical CPUs.  
**Note:** Local microbenchmarks measure algorithm, rendering, and Flask test-client performance only; they are not proof of production 100-user capacity (evaluated in Phase 5).

---

## Issue Resolution Summary
| Issue | Status | Summary |
|---|---|---|
| **Issue 1 — Huffman Empty-Input & Invalid Bitstream Contract** | **RESOLVED** | Core `decode_huffman("", {})` returns `""` (round-trip with `build_huffman("")`), while empty bitstream with non-empty `codes`, non-binary characters, whitespace-only bitstreams, and incomplete trailing bits raise `ValueError` (`400` at API). Verified by `test_04_huffman_invalid_bitstreams`. |
| **Issue 2 — Repeatable Performance Benchmarks** | **RESOLVED** | Earlier timing regression (`0.159 ms -> 4.395 ms`) was caused by `tracemalloc.start()` running inside the timing loop. Separated `tracemalloc` from timing, added warmup (`3–5` calls) and `N=30` repetitions (`N=10–20` for uncached API). |
| **Issue 3 — Rendering Quality & Resource Cleanup** | **RESOLVED** | Wrapped `BytesIO` in `with io.BytesIO()` and added `try ... finally: fig.clf()` in `api_routes.py` and `mst_routes.py`. Verified `110 dpi` MST PNGs render at `>= 400x400 px` (`test_05_mst_rendering_quality_and_dimensions`). |
| **Issue 4 — Full Regression Testing** | **RESOLVED** | All backend (`25/25`), security (`14/14`), performance/bounds (`5/5`), frontend (`typecheck`, `lint`, `build`), and Playwright E2E (`43/43`) suites passed. |

---

## 1. Huffman Empty-Input & Round-Trip Contract
- **Core / Service Layer (`build_huffman`, `decode_huffman`, `process_encode`, `process_decode`):**
  - `process_encode("")` -> `{"encoded": "", "codes": {}, "tree": {}}`, and `process_decode("", {})` -> `{"decoded": ""}` (`decode(encode("")) == ""`).
  - Round-trip `decode(encode(text)) == text` verified for empty `""`, single char `"A"`, normal `"ALGORITHM VISUALIZER"`, repeated `"ZZZZZZZZZZ"`, and special chars `"!@#$%^&*()_+-=<>\"'"`.
  - Invalid inputs (`"invalid_bits_xyz"`, `"   "`, `""` with non-empty `codes`, and incomplete trailing bits `"0"`) raise `ValueError`.
- **API Layer (`/api/huffman/encode`, `/api/huffman/decode`, `/huffman/encode`, `/huffman/decode`):**
  - Intentionally rejects empty `text` or empty `encoded`/`codes` with HTTP `400`.

---

## 2. Corrected Benchmark Methodology & Repeatable Results
- **Why previous numbers were distorted:** In the initial Phase 4 run, `tracemalloc.start()` was active during the timed loop without warmup, inflating Python allocation latency by ~10–30×. Those contaminated numbers are discarded; the clean `N=30` measurements below serve as the verified Phase 4 benchmark baseline.
- **Methodology:** `5` warmup calls (`1–3` for API), `N=30` timed repetitions (`10–20` for uncached API) with `tracemalloc` disabled, followed by a separate `tracemalloc` pass for `peak_kb`.

### A. Pure Algorithm Benchmarks (Separated from Rendering, `N=30`)
| Benchmark | Samples | Avg (ms) | p50 (ms) | p95 (ms) | Throughput (ops/s) | Peak RAM (KB) |
|---|---|---|---|---|---|---|
| `graph_coloring_small_5v` | 30 | 0.068 | 0.067 | 0.072 | 14,729.0 | 3.77 |
| `graph_coloring_medium_15v` | 30 | 0.202 | 0.194 | 0.210 | 4,946.9 | 11.21 |
| `graph_coloring_large_40v` | 30 | 0.493 | 0.462 | 0.721 | 2,028.4 | 21.90 |
| `mst_prim_small_5v` | 30 | 0.008 | 0.008 | 0.009 | 118,764.8 | 1.55 |
| `mst_kruskal_small_5v` | 30 | 0.010 | 0.007 | 0.023 | 103,591.2 | 1.09 |
| `mst_prim_medium_15v` | 30 | 0.033 | 0.030 | 0.040 | 29,940.1 | 3.74 |
| `mst_kruskal_medium_15v` | 30 | 0.029 | 0.021 | 0.035 | 34,948.7 | 2.79 |
| `mst_prim_large_30v` | 30 | 0.094 | 0.090 | 0.115 | 10,607.5 | 9.95 |
| `mst_kruskal_large_30v` | 30 | 0.058 | 0.058 | 0.059 | 17,263.2 | 6.85 |
| `huffman_encode_small_20c` | 30 | 0.186 | 0.165 | 0.257 | 5,368.1 | 15.92 |
| `huffman_decode_small_20c` | 30 | 0.018 | 0.018 | 0.019 | 54,161.4 | 1.43 |
| `huffman_encode_medium_1000c` | 30 | 0.422 | 0.394 | 0.524 | 2,370.0 | 19.78 |
| `huffman_decode_medium_1000c` | 30 | 0.865 | 0.823 | 0.983 | 1,155.6 | 42.23 |
| `huffman_encode_large_20000c` | 30 | 3.626 | 3.478 | 4.291 | 275.8 | 253.95 |
| `huffman_decode_large_20000c` | 30 | 19.728 | 17.974 | 27.721 | 50.7 | 806.61 |

### B. Uncached Rendering vs Cache Hit API Benchmarks
| Endpoint | Initial Miss (ms) | Uncached Avg / p95 (ms) | Cached Avg / p50 / p95 (ms) | Cached Throughput (ops/s) | Peak RAM (KB) |
|---|---|---|---|---|---|
| `POST /api/graph/color` (`10v`) | 38.146 | 96.113 / 111.719 (`N=15`) | 0.745 / 0.450 / 1.554 (`N=30`) | 1,342.2 | 579.27 (miss) / 128.63 (hit) |
| `POST /api/mst/run` (`8v`, Prim) | 543.290 | 2104.995 / 4411.059 (`N=10`) | 1.645 / 1.256 / 3.551 (`N=30`) | 608.0 | 2150.04 (miss) / 738.10 (hit) |
| `POST /api/huffman/encode` | — | 1.518 / 2.689 (`N=20`) | 1.308 / 0.801 / 2.733 (`N=30`) | 764.3 | 149.07 (miss) / 70.22 (hit) |

*(Cache hit verification: `_api_cache` was cleared before the miss/hit run and held `3` entries afterward; latency dropped from `38.15 ms` -> `0.75 ms` for Graph Coloring and `543.29 ms` -> `1.65 ms` for MST. On Vercel serverless, cache is strictly instance-local.)*

---

## 3. Rendering Quality & Resource Cleanup
- `api_routes.py:_render_figure_b64` and `mst_routes.py:draw_mst_figure` wrap `io.BytesIO()` in a `with` context manager and call `fig.clf()` inside `try ... finally`, guaranteeing buffers and Matplotlib artists are released even if rendering raises an exception.
- `test_05_mst_rendering_quality_and_dimensions` verified `110 dpi` MST PNGs render cleanly at `>= 400x400 px` with `~23%` lower peak RAM than `140 dpi`.

---

## 4. Full Regression Test Results (Post-Final-Edit)
- `python backend\test_suite.py`: **25/25 passed** (`0.567s`)
- `python backend\test_security.py`: **14/14 passed** (`8.981s`)
- `python backend\test_performance_and_bounds.py`: **5/5 passed** (`2.335s`)
- `cd frontend && npm run typecheck`: **PASS** (`0` errors)
- `cd frontend && npm run lint`: **PASS** (`0` errors)
- `cd frontend && npm run build`: **PASS** (`2.79s`)
- `python e2e_runner.py`: **43/43 passed** (`0` console errors)

---

## 5. Remaining Limitations
- Uncached Matplotlib rendering (especially multi-step MST) dominates request latency (`~0.5–2.1s` for 8-step MST) and shares the Python GIL within a single Waitress process. Multi-process Gunicorn (`-w 4 --threads 8`) or client-side rendering is recommended for heavy uncached traffic.
