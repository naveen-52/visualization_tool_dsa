## Summary
Describe the change and why it is needed.

## Related Issue
Closes #(issue)

## Verification Checklist
- [ ] `python backend/test_suite.py` passes
- [ ] `python backend/test_security.py` passes
- [ ] `python backend/test_performance_and_bounds.py` passes
- [ ] `cd frontend && npm run typecheck && npm run lint && npm run build` passes
- [ ] No `.env` files, secrets, or credentials are included
