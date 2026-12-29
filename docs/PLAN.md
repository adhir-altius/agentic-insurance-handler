# Plan: the pilot

This plan builds the claims pilot in `docs/SPEC.md`. When it's done, the Claims Agent works the queue from the command line: it reads each claim, the policy, the customer's claim history and the policy wording, then approves, declines or refers the claim, works out the payout, gives its reasons and pays. Handlers watch all of this on the dashboard. The backend is the system of record. It blocks any payment over $1,000 until a handler signs off.

There are six phases, and each builds on the one before: the backend's records, then the claim workflow and the payment rule, then the agent, then the dashboard in two parts, then the whole pilot run end to end.

## The approach, and why

**The backend is the only way in.** The agent reaches claims, policies, the wording and its own instructions only through the API (`docs/TECH_STACK.md`), so the backend can enforce the rules whatever the agent does. The $1,000 sign-off rule lives in the payment operation, not in the agent's instructions. Each API operation is a small function with an `operation_id`, a one-line docstring and only required inputs, which means each of the agent's tools maps to one operation.

**SQLite through Python's built-in `sqlite3`.** No ORM and no new dependency. The tables hold what the system looks up or changes: claims, policies, customers, handlers and the agent's steps. Each source record is stored as JSON next to the few columns that change, such as the status, the decision and the payment. The policy wording and the payout limit are reference data, so the backend reads them straight from `data/policy_wording.md` and `data/company.json`. The database file is `backend/claims.db`, which `*.db` in `.gitignore` already covers. The environment variable `CLAIMS_DB` points tests and the end-to-end run at a database of their own.

**A claim's status** is one of the four the spec names: `waiting`, `in_progress`, `waiting_for_sign_off` and `decided`. A claim starts as `waiting` and moves to `in_progress` when the agent starts on it. A decline or a referral is then `decided`. An approval up to $1,000 is `decided`, and the agent pays it. An approval over $1,000 is `waiting_for_sign_off`, and the payment is refused until a handler signs off.

**The payment rule.** `pay_claim` takes the amount, as the tech stack asks, and the backend refuses it when:

- the claim has no approval,
- the amount isn't the approved payout (otherwise an agent could approve $900 and pay $5,000),
- the claim has already been paid, or
- the payout is over the limit in `data/company.json` ($1,000.00) and no handler has signed off.

A refusal comes back as `409` with a plain message, such as "A payout over $1,000.00 needs a handler's sign-off before it is paid." The agent sees that message in its tool result. A payout of exactly $1,000.00 needs no sign-off, because the rule applies to payouts over $1,000.

**Sign-off.** The spec's "What the team needs to see" lists only views, but its rule says a payment waits "until a handler signs off", and claims waiting for sign-off would otherwise stay stuck. So the plan adds one operation, `sign_off_claim`, which takes a handler id, records who signed off and releases the payment. The claim page gets one control for it: pick a handler, then "Sign off and pay". There's no sign-in, so the handler is picked from a list. The agent has no tool for this operation. **If you'd rather keep the pilot read-only, strike this from Phases 2 and 5.** The payment rule still holds without it, but claims over $1,000 then stay waiting for sign-off.

**The agent** uses LangChain's `create_agent` on OpenRouter, as in the skeleton. It has six tools, each a call to one API operation: `get_claim`, `get_policy`, `get_customer_history`, `get_policy_wording`, `record_decision` and `pay_claim`. The history operation returns the customer's name and earlier claims, without contact details or date of birth, because the agent doesn't need them. `run(claim_id, thread_id)` starts the claim, fetches the instructions from the API, runs the agent and streams its progress. Each tool call, each tool result and each message is posted to the backend as a step, so the dashboard can show the work as it happens. Recording the steps is the harness's job, not the model's, so no step is lost when the model forgets to report one. When an operation is refused, the tool returns the refusal as text so the model can read it, instead of raising an error.

**The agent's instructions** are in `backend/instructions.md`, and the backend serves them. They state the goal rather than a script: decide the claim the way a handler would, from the policy wording; refer it when it needs someone's judgment or more information, such as a missing document the wording requires; work out the payout as section 10 of the wording describes; record the decision with a reason of two or three sentences and the relevant section; then pay an approved claim. They also say that a payment over $1,000 is held for sign-off, so a refusal is expected and not worth retrying. The policy wording comes from a tool, not from the instructions, which keeps the instructions short enough to read on the dashboard.

**The dashboard** has three pages: the queue (`/`), a claim (`/claims/CLM-1001`) and the instructions (`/instructions`). It adds `react-router` for the routes; any page can be linked to directly, which the end-to-end tests rely on. Pages poll the API, every 2 seconds for the queue and every second for a claim, which is enough to watch the agent work and simpler than a push channel. The styling is one CSS file with the brand's fonts, colors and light and dark modes.

**The end-to-end tests run on their own servers.** Playwright starts a backend on port 8001 with a fresh database, seeded on every run, and a dashboard on port 5174 that talks to it. Running `npm run check` never touches the database behind `npm run dev`, so it can't wipe results that cost model calls to get. The dashboard's proxy reads its target from `BACKEND_URL`, which defaults to port 8000.

**Tests never call a model** (`docs/PROCESS.md`). The agent's tests use the skeleton's stub model with scripted tool calls, against the real backend through FastAPI's `TestClient` and a temporary database. Real model runs appear only as success criteria for Phases 3 and 6, and they cost a little on OpenRouter, or nothing with `MODEL_NAME=openrouter/free`.

## Not in this plan

- The claims manual, sign-in, real payments and messages to customers, which are under "Not for now" in the spec.
- Scoring the agent against `data/evals/`. The spec keeps the handlers' decisions for checking the agent's work, and `docs/PROCESS.md` says not to open that folder unless asked. Nothing in the build reads it.
- `data/security/` and `data/knowledge.json`. The spec doesn't use them, so the seed leaves them out.
- What later briefs add: retries, to-do lists, durable state, evaluations and versioned instructions.

## The API

| Method and path | `operation_id` | Phase |
|---|---|---|
| `GET /api/health` | `health` | in the skeleton |
| `GET /api/claims` | `list_claims` | 1 |
| `GET /api/claims/{claim_id}` | `get_claim` | 1 |
| `GET /api/policies/{policy_id}` | `get_policy` | 1 |
| `GET /api/customers/{customer_id}/history` | `get_customer_history` | 1 |
| `GET /api/handlers` | `list_handlers` | 1 |
| `GET /api/policy-wording` | `get_policy_wording` | 1 |
| `GET /api/instructions` | `get_instructions` | 1 |
| `POST /api/claims/{claim_id}/start` | `start_claim` | 2 |
| `GET /api/claims/{claim_id}/steps` | `list_steps` | 2 |
| `POST /api/claims/{claim_id}/steps` | `add_step` | 2 |
| `POST /api/claims/{claim_id}/decision` | `record_decision` | 2 |
| `POST /api/claims/{claim_id}/payment` | `pay_claim` | 2 |
| `POST /api/claims/{claim_id}/sign-off` | `sign_off_claim` | 2 |

The queue is in the order of `data/claims.json`, which is claim id order, CLM-1001 to CLM-1025.

## Phase 1: The backend's records

**Builds:** `backend/db.py`, which opens the database and creates the schema. `backend/seed.py`, so that `uv run -m backend.seed` (and `npm run seed`) drops the tables and reloads claims, policies, customers and handlers from `data/`, with every claim set to `waiting`. When the backend starts and finds no database file, it seeds one, so the first `npm run dev` works without a separate step. This phase also adds the seven read operations and a first draft of `backend/instructions.md`.

**Why first:** everything else reads these records. Starting with the reads means the data's shape is settled and tested before anything writes to it.

- [x] `uv run -m backend.seed` prints `Seeded 25 claims, 50 policies, 49 customers and 3 handlers.` and creates `backend/claims.db`
- [x] `GET /api/claims` returns 25 claims, CLM-1001 to CLM-1025 in order, each with its summary, type, amount claimed, date submitted and status `waiting`
- [x] `GET /api/claims/CLM-1001` returns the story, 3 items, 4 documents, `amount_claimed` 420.0, status `waiting` and no decision
- [x] `GET /api/policies/POL-2001` returns plan `premium`, no add-ons, and a trip to Rome from 2026-06-10 to 2026-06-18
- [x] `GET /api/customers/CUS-3001/history` returns Maya Patel and the earlier claim CLM-0412, and has no email, phone, address or date of birth
- [x] `GET /api/handlers` returns the three handlers
- [x] `GET /api/policy-wording` returns the text of `data/policy_wording.md`, and `GET /api/instructions` returns the text of `backend/instructions.md`
- [x] An unknown claim, policy or customer id returns `404`
- [x] A pytest test reads the OpenAPI schema and checks that every operation has an `operation_id`, a one-line docstring and no optional inputs
- [x] A pytest test checks that the seed reads no file under `data/evals/`, and that the queue's claim ids are exactly those in `data/claims.json`
- [x] Deleting `backend/claims.db` and starting the backend recreates it with 25 waiting claims
- [x] `npm run check:python` passes with coverage at 80% or more

## Phase 2: The claim workflow and the payment rule

**Builds:** the six write and step operations. `start_claim` moves a `waiting` claim to `in_progress` and clears earlier steps. An `in_progress` claim can be started again after a crashed run, and any other status returns `409`. `add_step` and `list_steps` store the agent's steps in order, each with a kind (`tool_call`, `tool_result` or `message`), its text and a time. `record_decision` takes the decision (`approve`, `decline` or `refer`), the payout, the reason and the policy section. It is accepted only for an `in_progress` claim, and a decline or a referral must have a payout of 0. `pay_claim` and `sign_off_claim` enforce the payment rule described above.

**Why now:** this is where the spec's rules live. Building and testing them before the agent exists shows they hold whatever the agent does, including when it tries to pay too early.

- [ ] Starting CLM-1001 sets it to `in_progress`. Starting a `decided` claim returns `409`
- [ ] Two steps added to a claim come back from `list_steps` in the order they were added, and starting the claim again clears them
- [ ] Recording a decision on a claim that isn't in progress returns `409`, and so does a decline with a payout above 0
- [ ] Approving CLM-1001 for $420.00 sets it to `decided`. Paying $420.00 records the payment, paying it a second time returns `409`, and paying a different amount returns `409`
- [ ] Approving a claim for $1,150.00 sets it to `waiting_for_sign_off`. Paying $1,150.00 returns `409` with the sign-off message, and nothing is recorded as paid
- [ ] A claim approved for exactly $1,000.00 can be paid without a sign-off
- [ ] Signing off the $1,150.00 claim as HND-01 records Dana Whitfield, pays $1,150.00 and sets the claim to `decided`. Signing off a claim that isn't waiting for sign-off returns `409`, and an unknown handler returns `404`
- [ ] The limit comes from `data/company.json`: a test that changes it changes which payouts need a sign-off
- [ ] With the backend running, the same sequence done with `curl` gives the same responses
- [ ] `npm run check:python` passes with coverage at 80% or more

## Phase 3: The Claims Agent

**Builds:** the agent's six tools and `run(claim_id, thread_id)` in `agent/main.py`, which posts every step to the backend as described above. `agent/__main__.py` provides `uv run -m agent`, which works every waiting claim in queue order, and `uv run -m agent CLM-1001`, which works one claim. Each prints one line per claim, such as `CLM-1001  approve  $420.00  decided`. This phase also finishes `backend/instructions.md`. The model stays `openai/gpt-6-luna` with low reasoning effort, or `MODEL_NAME` when it's set.

**Why here:** the agent is a client of the API, so it comes once the API is complete and tested. It's built before the dashboard so the dashboard can be checked against real steps and decisions.

- [ ] A stub-model test works CLM-1001 through the tools: it reads the claim, the policy, the history and the wording, approves $420.00 and pays. The claim ends `decided` and paid, with the tool calls, results and final message recorded as steps
- [ ] A stub-model test approves a claim for $1,150.00 and then tries to pay. The tool result carries the sign-off message, and the claim ends `waiting_for_sign_off` and unpaid
- [ ] A test checks that the agent's tools are exactly the six above, with no sign-off tool
- [ ] A test checks that `run` takes its instructions from `GET /api/instructions`, so changing the backend's file changes what the model is given
- [ ] CLI tests: with no argument, it runs only the waiting claims, in queue order; with a claim id, it runs that one claim
- [ ] `grep -rn "data/" agent/` finds nothing, because the agent reads nothing from the data folder directly
- [ ] With `npm run dev` running, `uv run -m agent CLM-1001` makes real model calls, prints a decision line, and `GET /api/claims/CLM-1001` shows a decision, a reason of two or three sentences and a policy section
- [ ] `npm run check:python` passes with coverage at 80% or more

## Phase 4: The dashboard's queue and instructions

**Builds:** the layout, with "Agentic Insurance Handler" and a short tagline in Instrument Serif, and links to the Queue and the Instructions. The brand's fonts from Google Fonts, its colors and its light and dark modes, in `dashboard/src/styles.css`. The queue page: a count of claims in each status and a table of claims, with the id, summary, type, amount claimed, date submitted, status and the decision with its payout once there is one. Each row links to its claim. The page polls every 2 seconds. The instructions page shows the text, read only. Status colors follow `docs/BRAND.md`: Sea Green for decided, Marigold for in progress, Coral for waiting for sign-off and Cerulean for waiting. Decisions are Sea Green for approve, Marigold for refer and Coral for decline. Ids and money are in JetBrains Mono, with money written as $1,250.00. The Playwright setup moves to its own servers and database as described above, and the skeleton's health page and its tests give way to the new pages.

**Why this split:** the queue and the instructions are simple read-only views that set up the shared pieces: routing, polling, formatting and the brand. The claim page, the most detailed screen, then builds on them.

- [ ] Vitest tests cover the queue's rows, status labels and counts, money formatting ($1,150.00), and the instructions page
- [ ] A Playwright test finds 25 claims on the queue, follows CLM-1001 to `/claims/CLM-1001`, and finds the instructions page shows the text with no field or button to edit it
- [ ] In the browser, through the Playwright MCP server with `npm run dev` running, the queue shows the brand's fonts and status colors in both light and dark modes, with rounded panels, no outlines, no border on one edge and no line across the top of the page
- [ ] A claim decided in the `npm run dev` database is still decided after `npm run e2e` runs
- [ ] `npm run check:ts` and `npm run e2e` pass, with vitest coverage at 80% or more

## Phase 5: The claim page

**Builds:** `/claims/:claimId`, which shows:

- the claim's id, summary and status
- the story, the items with their amounts, and each document's name, type and text
- the policy: the plan, add-ons, trip dates, trip cost and travelers
- the customer's earlier claims
- the decision: approve, decline or refer, the payout, the reason, the policy section, and the payment as paid, not paid, or waiting for sign-off with who signed off
- the sign-off control when the claim is waiting for sign-off
- the agent's steps in order: each tool call with its inputs, each result (folded away in a `<details>` element when it's long, such as the policy wording) and each message

The page polls every second, so steps appear as the agent works.

**Why:** this covers three of the four things the team needs to see: each claim in full, the agent's decision and reasons, and what the agent is doing step by step.

- [ ] Vitest tests cover a waiting claim with no decision, a decided claim with its reason, section and payment, a claim waiting for sign-off whose control posts the chosen handler and refreshes the page, and steps with a long result folded away
- [ ] A Playwright test starts CLM-1001 through the API, adds steps, approves $420.00 and pays. The page shows Decided, Approve, $420.00, Paid, the reason, the section and the steps
- [ ] A Playwright test approves CLM-1011 for $1,200.00, and the API refuses the payment. The page shows Waiting for sign-off and Not paid. Choosing Dana Whitfield and clicking "Sign off and pay $1,200.00" changes it to Decided, Paid $1,200.00, signed off by Dana Whitfield
- [ ] A Playwright test adds a step through the API while the page is open, and the step appears without a reload
- [ ] In the browser, through the Playwright MCP server, a claim page reads well in light and dark modes, and its money, ids and dates are in JetBrains Mono
- [ ] `npm run check` passes

## Phase 6: The pilot end to end

**Builds:** no new features. This phase runs the whole pilot on a real model, fixes what the run shows, checks the build against the spec and finishes `docs/STATUS.md`.

**Why:** the stub-model tests prove the plumbing works, and only a real run shows that the instructions and tools lead a model to sound decisions. It's also the check that the spec's needs are all met.

- [ ] After `npm run seed` and with `npm run dev` running, `uv run -m agent` works all 25 claims and prints a line for each
- [ ] Every claim ends `decided` or `waiting_for_sign_off`. Any claim left `in_progress` is traced through its steps, and the cause is fixed in the instructions or the tools
- [ ] Through the API: every decision has a reason of two or three sentences and a policy section, no claim with a payout over $1,000 is paid without a sign-off, and every claim approved for $1,000 or less is paid
- [ ] In the browser, through the Playwright MCP server, while `uv run -m agent CLM-1001` runs after a fresh seed, the queue shows CLM-1001 in progress and its claim page shows steps arriving
- [ ] Each point under "The pilot", "What the team needs to see" and "Rules" in `docs/SPEC.md` is checked against the build
- [ ] `docs/STATUS.md` says what's built and gives the commands: `npm run dev`, `npm run seed` (or `uv run -m backend.seed`), `uv run -m agent`, `uv run -m agent CLM-1001` and `npm run check`
- [ ] `npm run check` passes in full

## Before implementing

The browser checks in Phases 4 to 6 use the Playwright MCP server, which isn't set up in this project yet. To add it, run `claude mcp add playwright -- npx -y @playwright/mcp@latest` in the project's folder, then restart Claude Code.
