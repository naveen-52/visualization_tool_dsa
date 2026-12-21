# Phase 8.1 — Repository Cleanup Audit Report

**Date:** 2026-12-21  
**Branch:** `audit/production-readiness` (at `6a8697c`)  
**Mode:** Inspection only — zero files deleted, moved, renamed, or modified.

---

## Summary by Category

| Category | Count | Recommended Action |
|---|---|---|
| **A — Confirmed unused** | 12 | `DELETE` (after owner approval) |
| **B — Possible unused** | 9 | `INVESTIGATE` |
| **C — Required files** | 68+ | `KEEP` |
| **D — Generated / cache artifacts** | 4 groups (`frontend/dist/`, `backend/dist/`, `frontend/node_modules/`, `__pycache__/`) | `KEEP` (regenerate) / `DELETE` stale `backend/dist/` |
| **E — User & project documentation** | 20 (`README.md`, `LICENSE`, `PROJECT_STUDY_GUIDE.txt`, `docs/*` reports, community files) | `KEEP` (except 3 duplicate community files in `docs/` listed in Category A) |

---

## Category A — Confirmed Unused (`DELETE` with Owner Approval)

| Exact Relative Path | Purpose | Reason Unused | References Checked | Risk | Action |
|---|---|---|---|---|---|
| `backend/dist/` (`index.html`, `assets/index-Ck44GkJU.css`, `assets/index-D4jOTLBN.js`, `image/*`) | Stale Vite build copy | Superseded by `frontend/dist/` (`vite v6.4.6`); untracked/gitignored | `backend/run.py:249-266` checks `frontend/dist` first; `backend/dist` has old hashes | **Low** | **DELETE** |
| `backend/templates/huffman/tree_page.html` | Old Huffman tree template | Never rendered by any Flask route or Jinja `include` | Recursive search across all `.py`, `.html`, `.js` (`NO_MATCH`) | **Low** | **DELETE** |
| `backend/static/videos/Animate_this_image.mp4` | Unused animation video | Never referenced in any template, CSS, JS, or Python file | Recursive search across all `.py`, `.html`, `.css`, `.js` (`NO_MATCH`) | **Low** | **DELETE** |
| `backend/videos/Animate_this_image.mp4` | Duplicate unused video | Not referenced; `backend/run.py` has no `/videos/` route | Recursive search (`NO_MATCH` for filename; `nginx.conf:61` aliases `/videos/`) | **Low** | **DELETE** |
| `backend/static/images/graph-coloring.png` | Unused illustration | Never referenced in templates, React, CSS, or Python | Recursive search across all source files (`NO_MATCH`) | **Low** | **DELETE** |
| `backend/static/images/huffman-coding.png` | Unused illustration | Never referenced in templates, React, CSS, or Python | Recursive search across all source files (`NO_MATCH`) | **Low** | **DELETE** |
| `backend/static/images/minimum-spanning-tree.png` | Unused illustration | Never referenced in templates, React, CSS, or Python | Recursive search across all source files (`NO_MATCH`) | **Low** | **DELETE** |
| `docs/CONTRIBUTING.md` | Duplicate of root `CONTRIBUTING.md` | Root `CONTRIBUTING.md` is the active GitHub-discoverable file | `README.md` links to root `CONTRIBUTING.md` | **Low** | **DELETE** |
| `docs/CODE_OF_CONDUCT.md` | Duplicate of root `CODE_OF_CONDUCT.md` | Root `CODE_OF_CONDUCT.md` is the active GitHub-discoverable file | `README.md` links to root `CODE_OF_CONDUCT.md` | **Low** | **DELETE** |
| `docs/SECURITY.md` | Duplicate of root `SECURITY.md` | Root `SECURITY.md` is the active GitHub-discoverable file | `README.md` links to root `SECURITY.md` | **Low** | **DELETE** |
| `frontend/.bolt/config.json` | Bolt.new IDE scaffolding | Not used by Vite, TypeScript, ESLint, Flask, or Vercel | Recursive search (`NO_MATCH`) | **Low** | **DELETE** |
| `frontend/.bolt/prompt` | Bolt.new prompt artifact | Not used by Vite, TypeScript, ESLint, Flask, or Vercel | Recursive search (`NO_MATCH`) | **Low** | **DELETE** |

---

## Category B — Possible Unused (`INVESTIGATE`)

| Exact Relative Path | Purpose | Reason Appears Unused | References Checked | Risk | Action |
|---|---|---|---|---|---|
| `backend/videos/Create_an_–_second_premium.mp4` | Duplicate video (non-ASCII dash) | Duplicate of `backend/static/videos/create_an_-_secind_premium.mp4`; `run.py` has no `/videos/` route | `home.html:58` uses `/static/videos/...`; `nginx.conf:61` maps `/videos/` to `backend/videos/` | **Medium** (Nginx config) | **INVESTIGATE** |
| `backend/videos/Create_a_second_cinematic_a.mp4` | Duplicate video | Duplicate of `backend/static/videos/Create_a_second_cinematic_a.mp4` | `index.html:34,661`, `decoder.html:638` use `/static/videos/...`; `nginx.conf:61` maps `/videos/` | **Medium** (Nginx config) | **INVESTIGATE** |
| `backend/videos/Create_a_second_cinematic_a (1).mp4` | Duplicate video `(1)` | Duplicate of `backend/static/videos/Create_a_second_cinematic_a(1).mp4` | Recursive search (`NO_MATCH` for `(1)` in HTML; `nginx.conf:61` maps `/videos/`) | **Low–Medium** | **INVESTIGATE** |
| `backend/videos/Create_a_second_cinematic_a (2).mp4` | Duplicate video `(2)` | Duplicate of `backend/static/videos/Create_a_second_cinematic_a(2).mp4` | Recursive search (`NO_MATCH` for `(2)` in HTML; `nginx.conf:61` maps `/videos/`) | **Low–Medium** | **INVESTIGATE** |
| `backend/static/videos/Create_a_second_cinematic_a(1).mp4` & `(2).mp4` | Video variants | Only `Create_a_second_cinematic_a.mp4` (and `create_an_-_secind_premium.mp4`) matched in HTML | `index.html:34,661`, `decoder.html:638`, `home.html:58` | **Low–Medium** | **INVESTIGATE** |
| `backend/static/images/GraphColoring.*`, `Huffman.*`, `MinimumSpanning.*` (6 files) | Illustrations in `/static/images/` | Also exist in `backend/image/` (served at `/image/`) and `frontend/public/image/` | `LandingPage.tsx`, `vite.config.ts` use `/image/`; check Jinja CSS/HTML before removing | **Medium** | **INVESTIGATE** |
| `backend/app/services/graph_builder.py:65` (`generate_huffman_tree_image`) | Legacy helper function | Defined in `graph_builder.py`, not currently called in routes | Recursive search (`graph_builder.py:65` only) | **Low** | **INVESTIGATE** |
| `frontend/vercel.json` | Standalone frontend Vercel rewrite | Only used if `frontend/` is deployed standalone on Vercel | `api/index.py`, `pyproject.toml` | **Medium** (Phase 6 Option B) | **INVESTIGATE** (KEEP if migrating to Option B) |
| `Procfile` | Heroku/Render Procfile | `render.yaml` and `Dockerfile` already define start commands | `render.yaml`, `Dockerfile` | **Low** | **INVESTIGATE** |

---

## Category C — Required Files (`KEEP`)
- **Backend Core:** `backend/run.py`, `backend/app/__init__.py` (package marker), `backend/app/algorithms/{__init__,graph_coloring,huffman,mst}.py`, `backend/app/routes/{__init__,api_routes,contact_routes,graph_routes,huffman_routes,mst_routes}.py`, `backend/app/services/{__init__,graph_builder,huffman_service}.py`, `backend/app/utils/{__init__,rate_limit,validators}.py`.
- **Templates & Active Static:** `backend/templates/{about,home,landing,layout}.html`, `backend/templates/graph_coloring/{chromatic_index,graph,index,manual_color,manual_color_result,matrix}.html`, `backend/templates/huffman/{decoder,decoder_visualize,index,result_page,visualize}.html`, `backend/templates/mst/{index,matrix,result}.html`, `backend/static/css/style.css`, `backend/static/Gemini_Generated_Image_ly5ov8ly5ov8ly5o.{png,webp}`, `backend/static/videos/{create_an_-_secind_premium,Create_a_second_cinematic_a}.mp4`, `backend/image/*`.
- **Tests:** `backend/test_suite.py`, `backend/test_security.py`, `backend/test_performance_and_bounds.py`.
- **Frontend Core:** `frontend/index.html`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/vite.config.ts`, `frontend/tsconfig*.json`, `frontend/tailwind.config.js`, `frontend/postcss.config.js`, `frontend/eslint.config.js`, `frontend/public/vite.svg`, `frontend/public/image/*`, all files in `frontend/src/`.
- **Deployment & Env:** `.gitignore`, `.env.example`, `.python-version`, `backend/.python-version`, `pyproject.toml`, `backend/pyproject.toml`, `requirements.txt`, `backend/requirements.txt`, `api/index.py`, `Dockerfile`, `nginx.conf`, `render.yaml`, `start_production.sh`, `start_production.bat`, `.github/*`.
- **Local Untracked Secrets (Ignored by Git):** `.env`, `backend/.env` — **KEEP** (never delete user's local `.env`!).

---

## Category D — Generated Files (`KEEP` / Regenerable)
- `frontend/dist/` (generated by `npm run build`, gitignored).
- `frontend/node_modules/` (generated by `npm install`, gitignored).
- `backend/**/__pycache__/` (Python bytecode, gitignored).
- `backend/dist/` (stale Vite build — listed in Category A for deletion).

---

## Category E — User & Project Documentation (`KEEP`)
- Root: `README.md`, `LICENSE`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `PROJECT_STUDY_GUIDE.txt` (user-created study guide — **KEEP**).
- `docs/`: `PROJECT_DOCUMENTATION.md`, `README_ALGOVIZ.md`, `TODO.md`, `AUDIT_REPORT.md`, `E2E_TEST_REPORT.md`, `SECURITY_AUDIT.md`, `LOAD_TEST_REPORT.md`, `OPEN_SOURCE_READINESS.md`, `FINAL_PRODUCTION_READINESS.md`, and all `PHASE1`–`PHASE7` reports + this `PHASE8_CLEANUP_AUDIT.md`.

---

## Git Safety Check
- **Current Branch:** `audit/production-readiness` (at `6a8697c`; `main` untouched).
- **Protected User Files:** `.env`, `backend/.env`, `PROJECT_STUDY_GUIDE.txt`, `docs/PROJECT_DOCUMENTATION.md`, `docs/README_ALGOVIZ.md`, `docs/TODO.md`, and all `audit/production-readiness` work are explicitly preserved.
- **No files were deleted or modified in Phase 8.1.**
