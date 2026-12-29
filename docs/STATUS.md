# Status

The pilot is being built from `docs/PLAN.md`. Phases 1 to 5 of 6 are done.

## What's built

- `backend/`: FastAPI on SQLite. The database is `backend/claims.db`, loaded from `data/` (never `data/evals/`). Read operations for the claims queue, a claim, a policy, a customer's claim history, the handlers, the policy wording and the agent's instructions, which are in `backend/instructions.md`. The claim workflow: start a claim, record the agent's steps, record a decision, pay, and sign off.
- The payment rule: a payment must be the approved payout, is made once, and a payout over the limit in `data/company.json` ($1,000.00) is refused until a handler signs off. A sign-off releases the payment.
- `agent/`: the Claims Agent, LangChain's `create_agent` on OpenRouter (`openai/gpt-6-luna` with low reasoning effort, or `MODEL_NAME`). `run(claim_id, thread_id)` starts the claim, takes its instructions from the backend and posts each tool call, result and message to the backend as a step. Six tools, each one API operation: `get_claim`, `get_policy`, `get_customer_history`, `get_policy_wording`, `record_decision` and `pay_claim`. It has no sign-off tool.
- `dashboard/`: React with `react-router`, in Acme's brand with light and dark modes. The queue (`/`) shows the count of claims in each status and every claim with its status, decision and payout, refreshed every 2 seconds. The instructions page (`/instructions`) shows the agent's instructions, read only. A claim page (`/claims/CLM-1001`) shows the claim in full (story, items and documents), the policy, the customer's earlier claims, the decision with its reason, policy section and payment, and the agent's steps as they arrive, refreshed every second. A claim waiting for sign-off has a control to pick a handler and "Sign off and pay".
- `e2e/`: Playwright tests of the queue, the instructions and the claim page, including a sign-off. They run on their own servers (backend on port 8001, dashboard on port 5174) with a fresh database in the system's temp folder, so they never touch the database behind `npm run dev`.

## How to run it

- `npm run dev` starts the backend on port 8000 and the dashboard on port 5173. The backend creates and seeds the database if it's missing.
- `npm run seed`, or `uv run -m backend.seed`, resets the database to the records in `data/`.
- `uv run -m agent` works every waiting claim in queue order, and `uv run -m agent CLM-1001` works one claim. The backend must be running. Each claim prints a line such as `CLM-1001  approve  $420.00  decided`.
- `npm run check` runs every check.
