# NEC AlgoViz — Phase 4 OWASP Security Audit Report

**Audit Date:** 2026-12-21  
**Branch:** `audit/production-readiness`  
**Scope:** OWASP Top 10 defensive review across Flask backend, React/Vite frontend, Jinja2 templates, Contact/SMTP subsystem, dependencies, and Git history.  
**Note:** No secrets or credentials are printed in this report.

---

## Executive Summary

| Area | Status | Highest Risk |
|---|---|---|
| A. Injection (SQL/Command/Exec) | Clean | Informational (no DB, no `eval`/`exec`/`subprocess`) |
| B. Cross-Site Scripting (XSS) | Vulnerable in legacy Jinja | Medium (DOM XSS via `.innerHTML` in Jinja Huffman templates) |
| C. Request Security (Headers/CSRF/CORS) | Missing Controls | High (no security headers, no CSP, no `X-Frame-Options`) |
| D. API Security & DoS | Vulnerable | High (no `MAX_CONTENT_LENGTH`, no rate limiting, unbounded matrix size, raw error disclosure) |
| E. Secrets & Git History | Clean in Git/Bundle | Medium (weak `"dev_key"` `SECRET_KEY` fallback in `run.py`) |
| F. Infrastructure & Dependencies | Needs Hardening | High (`29` npm audit issues incl. `2` critical in devDeps, `1` high `ws` via unused `@supabase/supabase-js`; unconditional dev flags in `run.py`) |
| G. Contact Endpoint | Vulnerable | High (no rate limit, no field length caps, `reply_to` newline risk, verbose SMTP error/config disclosure) |

---

## Detailed Findings

### A. Injection
- **SQL Injection:** Not applicable — no SQL/NoSQL database queries exist.
- **Command / Code Injection:** Clean — static scan of `backend/` found zero calls to `eval()`, `exec()`, `subprocess`, `os.system()`, `pickle.loads()`, or `yaml.load()`.

### B. Cross-Site Scripting (XSS)
1. **[Medium] DOM-based XSS in Legacy Jinja Huffman Templates**
   - **Files:** `backend/templates/huffman/result_page.html` (line 80), `backend/templates/huffman/index.html` (line 1010), `backend/templates/huffman/decoder.html` (line 836), `backend/templates/huffman/decoder_visualize.html` (line 558)
   - **Issue:** Character keys (`ch`, `char`) and decoded values are interpolated into `.innerHTML` template strings without HTML escaping.
   - **Remediation:** Replace `.innerHTML` interpolation with `document.createElement` + `textContent` (or escape HTML entities).
   - **React SPA (`frontend/src/`):** Clean — zero uses of `dangerouslySetInnerHTML` or `innerHTML`.

### C. Request Security
2. **[High] Missing HTTP Security Headers**
   - **Files:** `backend/run.py`, `nginx.conf`
   - **Issue:** Responses lack `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, and `Content-Security-Policy`.
   - **Remediation:** Add an `@app.after_request` security header middleware in `backend/run.py` (and matching headers in `nginx.conf`).

3. **[Low] CSRF on Legacy Jinja Form POSTs**
   - **Files:** `backend/app/routes/graph_routes.py`, `backend/app/routes/mst_routes.py`
   - **Issue:** Legacy Jinja `<form>` POST routes do not use CSRF tokens, though they only compute stateless/session visualizations (no auth or persistent state).

### D. API Security & Resource Exhaustion (DoS)
4. **[High] Missing Request Size Limit (`MAX_CONTENT_LENGTH`)**
   - **File:** `backend/run.py`
   - **Issue:** Unbounded POST bodies can be sent to `/api/*` and `/contact`.
   - **Remediation:** Set `app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024` (2 MB) and add a `413` JSON error handler.

5. **[High] Unbounded Graph / Matrix Size & Algorithmic DoS**
   - **Files:** `backend/app/routes/api_routes.py`, `backend/app/routes/graph_routes.py`, `backend/app/routes/mst_routes.py`
   - **Issue:** `num_vertices` and `matrix` dimensions are not capped, and malformed types (`num_vertices: "abc"`, `text: 12345`) trigger unhandled `ValueError`/`TypeError` -> HTTP 500.
   - **Remediation:** Enforce strict type checks, square-matrix validation, and safe vertex upper bounds (e.g. `MAX_VERTICES = 60` for `/api/graph/*` and `MAX_MST_VERTICES = 30` for `/api/mst/run` step-by-step PNG rendering).

6. **[High] No Rate Limiting on Expensive Endpoints or `/contact`**
   - **Files:** `backend/app/routes/api_routes.py`, `backend/app/routes/contact_routes.py`
   - **Issue:** Public clients can flood `/contact` (SMTP spam) or `/api/mst/run` / `/api/graph/all-colorings` (CPU exhaustion).
   - **Remediation:** Add thread-safe sliding-window in-memory rate limiting per client IP (stricter on `/contact`, e.g., 5 req/min; generous on `/api/*` compute routes, e.g., 120 req/min).

7. **[Medium] Error Information Disclosure**
   - **Files:** `backend/app/routes/api_routes.py`, `backend/app/routes/huffman_routes.py`, `backend/app/routes/contact_routes.py`
   - **Issue:** Raw Python exception messages (`str(e)`, `details: str(e)`, SMTP errors) are returned in HTTP 500 JSON responses.
   - **Remediation:** Log full errors server-side and return generic, safe error messages to clients.

### E. Secrets & Git History
8. **[Clean] Git History & Frontend Bundle**
   - `git log --all --stat -- .env backend/.env` returned empty — `.env` has never been committed.
   - `frontend/dist/assets/*.js` scan found zero `MAIL_PASSWORD`, `SECRET_KEY`, or credential strings.
9. **[Medium] Hardcoded `SECRET_KEY` Fallback**
   - **File:** `backend/run.py` line 25 (`os.environ.get("SECRET_KEY", "dev_key")`)
   - **Remediation:** Generate an ephemeral cryptographically random key (`secrets.token_hex(32)`) if `SECRET_KEY` is unset in non-dev mode, and log a warning.

### F. Infrastructure & Dependencies
10. **[Medium] Unconditional Dev Settings in `backend/run.py`**
    - `TEMPLATES_AUTO_RELOAD = True` and `SEND_FILE_MAX_AGE_DEFAULT = 0` are active even when `FLASK_ENV=production`.
11. **[Medium] Frontend Dependency Vulnerabilities (`npm audit`)**
    - Full `npm audit`: `29` vulnerabilities (`3` low, `15` moderate, `9` high, `2` critical) — `28` are in dev/build tooling (`vite`, `esbuild`, `eslint`, etc.).
    - Production-only (`npm audit --omit=dev`): `1` high vulnerability in `ws` (transitive dependency of unused `@supabase/supabase-js`).
    - **Remediation:** Remove unused `@supabase/supabase-js` from `frontend/package.json` (eliminating the only production dependency vulnerability).

### G. Contact Endpoint (`backend/app/routes/contact_routes.py`)
12. **[High] Missing Length Limits, Header-Injection Guard, and SMTP Log Redaction**
    - **Issue:** No max length on `name`/`email`/`subject`/`message`; `reply_to=email` does not strip `\r`/`\n`; logs `MAIL_USERNAME` and `ADMIN_EMAIL` on every POST.
    - **Remediation:** Enforce field length limits, strict email regex without `\r`/`\n`, rate limiting, and redact email addresses in logs.
