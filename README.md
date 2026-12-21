# NEC AlgoViz — Algorithm Visualization Platform

NEC AlgoViz is an interactive full-stack educational platform for visualizing **Graph Coloring (Welsh-Powell)**, **Minimum Spanning Trees (Prim's & Kruskal's)**, and **Huffman Coding** with a **Flask** backend and a **React + TypeScript + Vite** frontend.

- **Live Deployment:** https://visualization-tool-dsa-three.vercel.app/ *(Currently serves the Flask/Jinja2 interface; `/react` requires building `frontend/dist`.)*

---

## Prerequisites

- **Python:** `3.12+` (tested on `3.12` / `3.13`)
- **Node.js:** `22+` and **npm** `10+` (for the React SPA)

---

## Project Structure

```text
NEC-ALGOVIZ/
├── backend/
│   ├── app/
│   │   ├── algorithms/     # Graph Coloring, MST, and Huffman core algorithms
│   │   ├── routes/         # Flask blueprints (api, graph, mst, huffman, contact)
│   │   ├── services/       # Graph builder & Huffman orchestration
│   │   └── utils/          # Input validators & per-IP rate limiter
│   ├── templates/          # Jinja2 templates
│   ├── static/             # Static CSS, JS, and media
│   ├── requirements.txt    # Python dependencies (including Waitress & Gunicorn)
│   ├── test_suite.py       # Automated backend & API test suite
│   ├── test_security.py    # Security regression tests
│   ├── test_performance_and_bounds.py  # Concurrency & input bounds tests
│   └── run.py              # Flask/Waitress entry point (port 5000)
├── frontend/
│   ├── src/                # React TypeScript SPA
│   ├── public/             # Public static assets
│   └── package.json        # Frontend dependencies & scripts
├── .github/                # CI workflow, issue & PR templates
├── docs/                   # Audit, security, performance & architecture reports
├── .env.example            # Environment variable template
├── Dockerfile              # Multi-stage production container
├── nginx.conf              # Reverse proxy configuration
└── render.yaml             # Render Web Service manifest
```

---

## Getting Started

### 1. Environment Configuration
Copy `.env.example` to `.env` in the project root and set `SECRET_KEY` (required when `FLASK_ENV=production` or `VERCEL_ENV=production`):

- **Linux / macOS:** `cp .env.example .env`
- **Windows PowerShell:** `Copy-Item .env.example .env`

### 2. Running the Backend (Flask)
```bash
cd backend
pip install -r requirements.txt
python run.py --dev
```
The server starts at `http://127.0.0.1:5000` (Jinja app at `/`, React SPA at `/react` after building frontend, health check at `/health`).

### 3. Running the Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
Vite runs at `http://localhost:5173` and proxies `/api`, `/image`, `/contact`, and `/health` to `http://127.0.0.1:5000`.

To build for production:
```bash
cd frontend
npm run build
```

---

## Testing & Quality Checks

```bash
# Backend unit, security, and concurrency/bounds tests
python backend/test_suite.py
python backend/test_security.py
python backend/test_performance_and_bounds.py

# Frontend checks
cd frontend
npm run typecheck
npm run lint
npm run build
```

---

## REST API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health`, `/api/health` | Health check probe |
| `GET` | `/api/dashboard/stats` | Dashboard metrics & recent activity |
| `POST` | `/api/graph/generate` | Render undirected graph from adjacency matrix |
| `POST` | `/api/graph/color` | Welsh-Powell vertex coloring |
| `POST` | `/api/graph/edge-color` | Greedy edge coloring |
| `POST` | `/api/graph/all-colorings` | Minimal vertex coloring combinations |
| `POST` | `/api/graph/validate-manual` | Validate manual vertex coloring |
| `POST` | `/api/mst/run` | Prim's or Kruskal's MST step-by-step execution |
| `POST` | `/api/huffman/encode` | Huffman tree, prefix codes & bitstream encoding |
| `POST` | `/api/huffman/decode` | Bitstream decoding |
| `POST` | `/contact` | Contact form email dispatch (rate-limited) |

---

## Known Limitations
- **Serverless Cold Starts & Stateless Memory:** On Vercel Python Functions, `LRUCache` and `SlidingWindowRateLimiter` are instance-local and reset on cold starts.
- **Uncached Rendering Concurrency:** Single-process Waitress is bound by the Python GIL during simultaneous unique Matplotlib renders (use multi-worker Gunicorn behind Nginx for heavy uncached traffic).
- **Contact Form Fallback:** If `ADMIN_EMAIL` is unset while `MAIL_USERNAME`/`MAIL_PASSWORD` are configured, `contact_routes.py` falls back to the project's default institutional address.

---

## Production Deployment
- **Docker:** `docker build -t nec-algoviz . && docker run -p 5000:5000 --env-file .env nec-algoviz`
- **Linux (`start_production.sh`):** Builds frontend and runs Gunicorn (`-w 4 --threads 8`) or Waitress (`THREADS=32`).
- **Windows (`start_production.bat`):** Builds frontend and runs Waitress (`THREADS=32`, `CONNECTION_LIMIT=250`).

---

## Contributing, Security & License
- **License:** [MIT License](LICENSE)
- **Contributing:** See [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- **Security:** Report vulnerabilities privately per [SECURITY.md](SECURITY.md)
