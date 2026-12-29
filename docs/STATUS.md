# Status

The pilot from `docs/SPEC.md` is built, as planned in `docs/PLAN.md`.

The harness from `docs/HARNESS.md` is built, as planned in `docs/PLAN_HARNESS.md`.

## What's built

- `backend/`: FastAPI on SQLite. The database is `backend/claims.db`, loaded from `data/` (never `data/evals/` or `data/security/`). It holds the claims, policies, customers and handlers, and the agent's steps. The policy wording and the claims manual are read from `data/` and served by section (`backend/documents.py`), and the payout limit from `data/company.json`. The agent's instructions are in `backend/instructions/`: `queue.md` for running the queue and `claim.md` for working a claim.
- The API: the queue, a claim, a policy, a customer's claim history (with no contact details), the handlers, the sections of the two documents and the instructions; then start a claim, record and list its steps, record a decision, pay, sign off, and record a failure; and start a run, get the latest one, save its to-do list and finish it. Every operation has an `operation_id`, a one-line docstring and no optional inputs.
- The payment rule, enforced by the backend: a claim is paid only once it's approved, only the approved payout, and only once. A payout over the limit in `data/company.json` ($1,000.00) is refused until a handler signs off, and the sign-off releases the payment.
- Runs, in `backend/runs.py`: a run of the queue has a cap, a to-do list, a status and a summary. One runs at a time: starting a run stops an unfinished one and puts its claim in progress back in the queue. A claim that fails goes back to waiting the first time and is left for a handler the second. Changes take SQLite's write lock first, so no claim is decided or paid twice.
- `agent/`: the Claims Agent, LangChain's `create_agent` on OpenRouter (`deepseek/deepseek-v4.1-flash` with low reasoning effort, or `MODEL_NAME`).
  - The queue agent (`agent/queue.py`) works the whole queue in one run. It has three tools: `list_waiting_claims`, `write_todos`, which saves its to-do list to the run, and `work_claim`, which hands a claim to a helper and returns one line. Claims are worked one at a time and within the run's cap. If the agent stops while claims within the cap are waiting or to-dos are open, it's sent back to work; after three reminders with no claim worked, the run ends as failed and names the claims it missed. If its own model calls keep failing, the run ends as failed and the other claims stay waiting.
  - A helper (`agent/claim.py`) works one claim from a clean start. It takes its instructions from the backend, and each tool call, result and message is posted to the backend as a step. It has seven tools, each one API operation: `get_claim`, `get_policy`, `get_customer_history`, `list_sections`, `read_section`, `record_decision` and `pay_claim`. It has no tool to sign off, and a refusal comes back to the model as text.
  - Failed model and tool calls are retried with a growing delay (`agent/model.py`). A helper that still fails, makes more than 40 model calls or stops without a decision is reported to the backend as a failure. If it fails between an approval and its payment, the payment is made for it.
- `dashboard/`: React with `react-router`, in Acme's brand, with light and dark modes.
  - The queue (`/`) shows the latest run: its status, its cap, the agent's to-do list and its summary. Below that, it shows how many claims are in each status, and every claim with its status, decision and payout. It refreshes every 2 seconds.
  - A claim (`/claims/CLM-1001`) shows the claim in full (story, items and documents), the policy, the customer's earlier claims, and the decision with its reason, policy section and payment. It also shows the agent's steps as they arrive, refreshing every second, with each section it read by name and any problem that ended an attempt. A claim waiting for sign-off has a control to pick a handler and "Sign off and pay".
  - The instructions page (`/instructions`) shows both sets of instructions, read only.
- `e2e/`: Playwright tests of the queue, the instructions, the claim page, including a sign-off, and a run's to-do list. They run on their own servers (the backend on port 8001, the dashboard on port 5174) with a fresh database in the system's temp folder, so they never touch the database behind `npm run dev`.

## How to run it

- `npm run dev` starts the backend on port 8000 and the dashboard at http://localhost:5173. The backend creates and seeds the database if it's missing.
- `npm run seed`, or `uv run -m backend.seed`, resets the database to the records in `data/`.
- `uv run -m agent` works every waiting claim in one run, `uv run -m agent --cap 5` works at most five and leaves the rest waiting, and `uv run -m agent CLM-1001` works one claim. The backend must be running. Each claim prints a line such as `CLM-1001  approve  $420.00  decided`, and a run ends with its summary. Run one at a time: a new run stops an unfinished one. Ctrl+C stops a queue run once the claim in hand is finished, and a claim cut off by a killed run goes back to waiting when the next run starts.
- `npm run check` runs every check: ruff, pyright and pytest; Prettier, ESLint, tsc and vitest; and Playwright.

## Not built yet

What the spec leaves out: sign-in, real payments and messages to customers. Nothing yet scores the agent against the handlers' decisions in `data/evals/`.
