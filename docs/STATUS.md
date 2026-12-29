# Status

The pilot is being built from `docs/PLAN.md`. Phase 1 of 6 is done.

## What's built

- `backend/`: FastAPI on SQLite. The database is `backend/claims.db`, loaded from `data/` (never `data/evals/`). Read operations for the claims queue, a claim, a policy, a customer's claim history, the handlers, the policy wording and the agent's instructions, which are in `backend/instructions.md`.
- `agent/`: the skeleton's entry point `run(claim_id, thread_id)`, with one tool that calls the health route.
- `dashboard/`: one page that shows whether the backend is up.
- `e2e/`: one test of that page.

## How to run it

- `npm run dev` starts the backend on port 8000 and the dashboard on port 5173. The backend creates and seeds the database if it's missing.
- `npm run seed`, or `uv run -m backend.seed`, resets the database to the records in `data/`.
- `npm run check` runs every check.
