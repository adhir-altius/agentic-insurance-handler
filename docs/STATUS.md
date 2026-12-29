# Status

The pilot is being built from `docs/PLAN.md`. Phases 1 and 2 of 6 are done.

## What's built

- `backend/`: FastAPI on SQLite. The database is `backend/claims.db`, loaded from `data/` (never `data/evals/`). Read operations for the claims queue, a claim, a policy, a customer's claim history, the handlers, the policy wording and the agent's instructions, which are in `backend/instructions.md`. The claim workflow: start a claim, record the agent's steps, record a decision, pay, and sign off.
- The payment rule: a payment must be the approved payout, is made once, and a payout over the limit in `data/company.json` ($1,000.00) is refused until a handler signs off. A sign-off releases the payment.
- `agent/`: the skeleton's entry point `run(claim_id, thread_id)`, with one tool that calls the health route.
- `dashboard/`: one page that shows whether the backend is up.
- `e2e/`: one test of that page.

## How to run it

- `npm run dev` starts the backend on port 8000 and the dashboard on port 5173. The backend creates and seeds the database if it's missing.
- `npm run seed`, or `uv run -m backend.seed`, resets the database to the records in `data/`.
- `npm run check` runs every check.
