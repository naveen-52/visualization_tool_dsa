# Contributing to NEC AlgoViz

Thank you for your interest in contributing to NEC AlgoViz!

## Getting Started
1. Fork the repository and create a feature branch from `main`.
2. Copy `.env.example` to `.env` and configure any needed environment variables.
3. Install backend dependencies (`cd backend && pip install -r requirements.txt`) and frontend dependencies (`cd frontend && npm install`).

## Branch & Commit Conventions
- Branch names: `feat/<topic>`, `fix/<topic>`, or `docs/<topic>`.
- Write clear, concise commit messages describing the "why" of the change.

## Quality & Testing Requirements
Before opening a pull request, ensure all checks pass:
- Backend tests: `python backend/test_suite.py`
- Security tests: `python backend/test_security.py`
- Performance/bounds tests: `python backend/test_performance_and_bounds.py`
- Frontend TypeScript: `cd frontend && npm run typecheck`
- Frontend ESLint: `cd frontend && npm run lint`
- Frontend build: `cd frontend && npm run build`

## Guidelines
- Keep changes focused and preserve existing algorithm correctness.
- Never commit `.env` files, API keys, or SMTP credentials.
- Add regression tests for bug fixes or new endpoints.
