# NEC AlgoViz — Phase 3 End-to-End Test Report

**Test Date:** 2026-12-21  
**Branch:** `audit/production-readiness`  
**Environment:** Isolated local Flask test client + Waitress test server (`127.0.0.1:5055`) + Headless Microsoft Edge (Playwright 1.63.0), with SMTP mocked (`unittest.mock.patch`) so no real emails were sent.

---

## Summary

- **Total E2E Checks:** 43
- **Passed:** 39
- **Failed:** 4

---

## Results by Module

### 1. Landing & Dashboard (5/5 Passed)
- `GET /` (Jinja landing): **PASS** (`200`)
- `GET /dashboard` (Jinja dashboard): **PASS** (`200`)
- `GET /about` (About page): **PASS** (`200`)
- `GET /react` (React SPA): **PASS** (`200`)
- `GET /api/dashboard/stats`: **PASS** (`200`, `success: true`, `stats`, `recent_activity`)

### 2. Graph Coloring (7/8 Passed)
- Valid graph generation (`4` vertices, `4` edges): **PASS** (`200`)
- Valid 4-cycle vertex coloring ($\chi = 2$): **PASS** (`200`)
- Disconnected graph coloring ($2 \times K_2$, $\chi = 2$): **PASS** (`200`)
- Empty graph (`0` edges) rejected: **PASS** (`400`)
- Single vertex rejected: **PASS** (`400`)
- Weighted/non-binary adjacency matrix handled: **PASS** (`200`)
- Large graph (`25` vertices cycle): **PASS** (`200`, $\chi = 3$)
- Invalid parameter type (`num_vertices: "abc"`): **FAIL** — returned `500` instead of `400` (`int()` raises `ValueError` inside generic `except Exception`).

### 3. Minimum Spanning Tree (7/7 Passed)
- Prim's connected graph (expected weight `10`): **PASS** (`200`, `total_weight=10`)
- Kruskal's connected graph (expected weight `10`): **PASS** (`200`, `total_weight=10`)
- Disconnected graph: Kruskal finds spanning forest (`11`), Prim finds component (`4`): **PASS** (`200`)
- Negative edge weights (`-5 + 2 = -3`): **PASS** (`200`, `total_weight=-3`)
- Single vertex rejected: **PASS** (`400`)
- Empty graph (`0` edges) rejected: **PASS** (`400`)
- Large graph (`15` vertices chain, expected weight `105`): **PASS** (`200`, `total_weight=105`)

### 4. Huffman Coding (8/8 Passed)
- Normal text round-trip (`"ALGORITHM VISUALIZER"`): **PASS** (`200`)
- Single character round-trip (`"A"`): **PASS** (`200`)
- Repeated characters round-trip (`"ZZZZZZZZZZ"`): **PASS** (`200`)
- Special characters round-trip: **PASS** (`200`)
- Unicode text round-trip (`"Hello 世界 🚀 αβγ"`): **PASS** (`200`)
- Long input round-trip (`4800` chars): **PASS** (`200`)
- Empty input rejected: **PASS** (`400`)
- Invalid encoded bitstream handling: **PASS** (`200`, `decoded=""`)

### 5. Contact Form (Mocked SMTP) (5/5 Passed)
- Valid submission (mocked SMTP): **PASS** (`200`)
- Invalid email rejected: **PASS** (`422`)
- Empty fields rejected: **PASS** (`422`)
- Long input & HTML/script payload: **PASS** (`200` — note: accepted without length cap; flagged in Phase 4 Security Audit)
- SMTP unavailable (`OSError`): **PASS** (`500`, `success: false`)

### 6. API Input & Error Handling (2/3 Passed)
- Malformed JSON body: **PASS** (`400`)
- Missing parameters (`{}` to `/api/mst/run`): **PASS** (`400`)
- Incorrect data type (`{"text": 12345}` to `/api/huffman/encode`): **FAIL** — returned `500` instead of `400`.

### 7. Live Browser E2E (Playwright) (5/7 Passed)
- React Landing page renders at `/react`: **PASS**
- React Dashboard renders modules & stats: **PASS**
- Graph Coloring interactive execution in UI: **PASS** (`imgs=1`)
- MST interactive execution in UI: **PASS** (`imgs=1`)
- Huffman interactive encode in UI: **PASS**
- Mobile viewport (`375x812`) horizontal overflow check on `#dashboard`: **FAIL** (`document.documentElement.scrollWidth > window.innerWidth + 5`)
- Zero console/page errors: **FAIL** (`1` error: `Failed to load resource: the server responded with a status of 404 (NOT FOUND)`)

---

## Actionable Defects Identified for Phase 8
1. Validate input types (`isinstance(num_vertices, int)`, `isinstance(text, str)`, `isinstance(matrix, list)`) before processing so bad types return `400` instead of `500`.
2. Fix the `404` static resource on `/react` (missing `vite.svg` / `favicon.ico` in `frontend/dist`).
3. Fix mobile horizontal overflow on `#dashboard` at `375px` width.
