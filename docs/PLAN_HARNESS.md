# Plan: the harness

This plan builds what `docs/HARNESS.md` asks for. When it's done, one command starts one run, and the Claims Agent works the whole queue: it plans a to-do list, hands each claim to a fresh helper, tries failed claims again, checks for claims it missed and finishes with a summary. Handlers watch the list on the queue page.

There are six phases. The backend's new records come first, then looking up the manual and the wording, then a claim worker that survives failures, then the agent that runs the queue, then the dashboard, then a live run on five claims.

## The approach, and why

**Two agents, both ours.** The queue agent and the claim helper are each a LangChain `create_agent`, as in the pilot. The queue agent has a `work_claim` tool that starts a new helper with an empty conversation and returns one line. The helper's documents and reasoning never enter the queue agent's conversation, so later claims cost about the same as early ones. The `deepagents` package offers the same pieces, but the brief rules out another framework.

**The model organizes; code guarantees.** The model chooses the order, writes the to-do list and decides the claims. Anything that must always be true is in code:

| Guarantee | Where it lives |
|---|---|
| No claim is decided or paid twice | The backend |
| A claim that fails twice is left for a handler | The backend |
| A run never works more claims than its cap | The `work_claim` tool |
| A failed claim doesn't stop the run or stay in progress | The `work_claim` tool |
| No waiting claim is missed | A check that runs when the queue agent tries to finish |

**A run is a record in the backend.** It holds the cap, the to-do list, the status (`running`, `finished`, `failed` or `stopped`) and the summary. The dashboard shows the latest run. Starting a run marks an unfinished earlier run as `stopped` and puts any claim it left in progress back in the queue, so even a killed process leaves nothing stuck for long. This means only one run at a time.

**Our own `write_todos` tool.** LangChain's `TodoListMiddleware` allows only three statuses, and the brief needs a fourth, "left for a handler". It also keeps the list inside the agent, where the dashboard can't see it. Our tool saves the list through one API operation, like the agent's other tools.

**A fifth claim status, `left_for_handler`.** A claim that fails twice has no decision, so recording it as "refer" would put words in the agent's mouth. A separate status keeps failures apart from real referrals.

**Failures are dealt with in three layers:**

1. A model call or a tool call that fails is retried with a growing delay, by LangChain's `ModelRetryMiddleware` and `ToolRetryMiddleware`. Model calls also get a timeout. A retried payment is safe, because the backend refuses a second one.
2. If the helper still fails, uses more than 40 model calls or stops without a decision, `work_claim` reports the failure to the backend. The first failure puts the claim back to `waiting`; the second makes it `left_for_handler`. The queue agent is told which.
3. If the queue agent's own model calls keep failing, the run ends as `failed` and the remaining claims stay waiting. This way, a provider outage doesn't use up every claim's two attempts.

If a claim is approved but the helper fails before paying, the claim isn't worked again. `work_claim` makes the payment itself through the same operation, so the sign-off rule still applies.

**One claim at a time.** `work_claim` holds a lock, so a model that calls it twice in one step still works the claims in turn. This keeps the cap exact and the to-do list easy to follow.

**The check for missed claims.** When the queue agent stops, middleware asks the backend for waiting claims. If any remain within the cap, or a to-do is still open, it tells the agent which and sends it back to work. Claims already started don't count against the cap when retried. After three reminders in a row with no claim worked, the run ends as `failed` and names the claims it missed.

**Looking things up.** The helper gets two tools in place of the whole wording:

- `list_sections` returns the contents of both documents: each section's number and title, and the bold topics inside it, such as "Wild animals" in section 7 of the manual.
- `read_section` returns one section of one document.

A handler works the same way, from the contents page. At this size, the contents list is enough to find anything, so there's no search index. The claim page shows each section read as a step, by name.

**The steps of a failed attempt are kept.** Today, starting a claim clears its steps. The brief wants every step recorded, so a second attempt now adds to the first, with a "Problem" step between them.

**One named claim** goes straight to the helper, without the queue agent, which saves model calls. It's still a run, with a one-item list written by code, and it's still tried twice.

## Decisions for you to review

1. The new status, "Left for a handler", rather than "refer". The dashboard shows it, but handlers have no way to act on it yet, because the brief doesn't ask for one.
2. The $1,000 rule, the sign-off control and the four pilot statuses don't change.
3. The backend will also refuse an approval with a payout of $0.00. It could never be paid, and the manual says such a claim is declined.
4. `GET /api/policy-wording` and its tool go, because sections replace them.
5. **The database's tables change, so `npm run seed` is needed after Phase 1. This clears the pilot's decisions in your local database.**

## Not in this plan

- Claims worked in parallel, resuming a run midway, evaluations and versioned instructions.
- Scoring against `data/evals/`. Nothing in the build opens it.
- A process killed in the instant between a decision and its payment. The claim stays decided and shows "Not paid".

## The API

| Method and path | `operation_id` | Change |
|---|---|---|
| `POST /api/runs` | `start_run` | new: takes the cap, or null for the whole queue |
| `GET /api/runs/current` | `get_current_run` | new: the latest run, or null |
| `PUT /api/runs/{run_id}/todos` | `save_todos` | new: replaces the list |
| `POST /api/runs/{run_id}/finish` | `finish_run` | new: takes the status and the summary |
| `POST /api/claims/{claim_id}/fail` | `fail_claim` | new: takes the reason |
| `GET /api/sections` | `list_sections` | new |
| `GET /api/documents/{document}/sections/{number}` | `read_section` | new |
| `POST /api/claims/{claim_id}/start` | `start_claim` | only a waiting claim; keeps earlier steps |
| `GET /api/instructions` | `get_instructions` | returns two texts, `queue` and `claim` |
| `GET /api/policy-wording` | `get_policy_wording` | removed in Phase 2 |

A to-do has its text and a status: `to_do`, `in_progress`, `done` or `left_for_handler`.

## Phase 1: Runs, to-do lists and failures in the backend

**Builds:** the `runs` table, a `failures` count on each claim, the `left_for_handler` status, the `problem` step kind and the first five operations above. Operations that check a claim and then change it take SQLite's write lock first, so two requests at once can't both succeed.

**Why first:** as in the pilot, the rules are in place and tested before any model relies on them.

- [x] Starting a run with a cap of 5 returns it as `running` with an empty list, and `GET /api/runs/current` returns the same run. With no runs, it returns null
- [x] A saved to-do list comes back in order with all four statuses, and saving again replaces it
- [x] Finishing a run stores its status and summary
- [x] Starting a second run marks the unfinished first one `stopped` and returns its in-progress claim to `waiting`, without counting a failure
- [x] Failing CLM-1001 once returns it to `waiting` with a `problem` step giving the reason. Failing it again makes it `left_for_handler`, and starting it then returns `409`
- [x] Failing a claim that isn't in progress returns `409`, so a decided claim can't go back in the queue
- [x] Starting a claim that's already in progress returns `409`, and a second attempt keeps the first attempt's steps
- [x] In a test with two payments sent at once, one succeeds, the other returns `409` and one payment is recorded. The same holds for two decisions
- [x] Approving a claim for $0.00 returns `409`
- [x] The test of the API rules (an `operation_id`, a one-line docstring, no optional inputs) passes with the new operations
- [x] After `npm run seed`, the start, fail, start, fail sequence with `curl` gives the same responses
- [x] `npm run check` passes

## Phase 2: The claims manual, looked up by section

**Builds:** `backend/documents.py`, which splits `data/policy_wording.md` and `data/claims_manual.md` at their numbered headings, and the two section operations and tools. The instructions become `backend/instructions/claim.md` and `backend/instructions/queue.md`. This phase writes the claim instructions: follow the wording first and the manual where the wording leaves a question open, look up the sections the claim needs, always check for repeat claims, and say what a referral needs and who should look at it. On the claim page, a folded result shows its first line, such as "Claims manual, section 9. Repeat claims". The instructions page and `docs/SPEC.md` are updated to match.

**Why here:** it changes how claims are decided, and can be checked on one claim before the queue agent exists.

- [x] `list_sections` returns the wording's 12 sections and the manual's 14, with "Wild animals" listed under the manual's section 7
- [x] `read_section` returns the manual's section 9 with its title and full text, and nothing from section 10. An unknown document or section returns `404`
- [x] A test joins every section of each document and finds that no text after the introduction is lost
- [x] The helper's tools are exactly `get_claim`, `get_policy`, `get_customer_history`, `list_sections`, `read_section`, `record_decision` and `pay_claim`
- [x] A stub-model test reads two sections, and both show in the claim's steps by name
- [x] A Vitest test finds the section's name on a folded result
- [x] The claim instructions name no claim, customer or handler decision, and `grep -rn "evals" agent backend --include=*.py --include=*.md` finds only tests and comments that keep it out
- [x] `docs/SPEC.md` says decisions follow the wording and the manual, and the manual is no longer under "Not for now"
- [x] `npm run check` passes

## Phase 3: A claim worker that survives failures

**Builds:** the new default model, `deepseek/deepseek-v4.1-flash` with low reasoning effort; the timeout, the retries and the limit of 40 model calls; and `work_claim`, which runs a helper, reports a failure, completes a missed payment and returns one line. `uv run -m agent CLM-1001` uses it. The agent's code splits into small modules: tools, model, claim and, in Phase 4, queue.

**Why before the queue agent:** the queue agent is only as reliable as this step. Building it alone means each kind of failure can be tested by itself.

- [x] A stub model that fails once and then answers leads to a decided claim with no failure recorded
- [x] A tool call that hits a connection error once is retried, and the claim is decided
- [x] A stub model that keeps failing returns the claim to `waiting`, and the line says what went wrong
- [x] A helper that stops without a decision, and one that passes 40 model calls, are each recorded as a failure
- [x] A helper that fails after approving $420.00 but before paying leaves the claim decided and paid once. The same at $1,150.00 leaves it waiting for sign-off and unpaid
- [x] A named claim that fails once is tried again and decided. One that fails twice ends `left_for_handler`, and the command exits normally
- [x] With `MODEL_NAME` unset, the model is `deepseek/deepseek-v4.1-flash` with low reasoning effort. With it set, that model is used
- [x] After reseeding, `uv run -m agent CLM-1001` decides the claim on the real model, and its steps show sections of both documents. This also confirms that the model handles several tool calls in a row through `langchain-openai`, which doesn't send its earlier reasoning back
- [x] `docs/TECH_STACK.md` gives the new default model
- [x] `npm run check` passes

## Phase 4: The agent that runs the queue

**Builds:** the queue agent, with three tools: `list_waiting_claims`, `write_todos` and `work_claim`. Also the cap, the lock, the check for missed claims and `backend/instructions/queue.md`. The commands are `uv run -m agent` for the whole queue and `uv run -m agent --cap 5` for a trial. Each prints a line per claim as it finishes, then the summary.

**Why here:** it joins the parts from Phases 1 to 3, so what's left to test is the organizing.

- [x] A stub run capped at 2 writes its list, works two claims and stores its summary. The other 23 claims stay `waiting`
- [x] A third claim asked for in that run is refused with a message that the cap is reached, and it stays `waiting`
- [x] Two `work_claim` calls in one step are worked one after the other
- [x] In a stub run of three claims where the second fails, the first and third are decided, and the second is tried again and decided
- [x] A claim that fails twice is `left_for_handler`, and the run still finishes
- [x] A queue agent that stops with a waiting claim within its cap is sent back, works it and then finishes. One that stops at its cap isn't sent back
- [x] A queue agent that ignores three reminders ends the run as `failed`, naming the missed claims
- [x] When the queue agent's model keeps failing, the run is `failed`, no claim is in progress and the command exits with an error
- [x] A test shows that the queue agent's conversation holds one line per claim, with no story, document or section text
- [x] CLI tests cover no argument, `--cap 5`, a claim id, a cap of 0 refused, and a cap with a claim id refused
- [x] `npm run check` passes

## Phase 5: The dashboard

**Builds:** a panel at the top of the queue page with the run's status, its cap, how many items are done, the to-do list and the summary, refreshed every 2 seconds. The "Left for a handler" status, in Raspberry, on the queue, the counts and the claim page. "Problem" steps on the claim page. The instructions page in two parts, "Running the queue" and "Working a claim".

**Why here:** the runs now produce real lists and failures to show.

- [x] Vitest tests cover the four to-do statuses, a running, finished, failed and stopped run, no run yet, a claim left for a handler, a problem step and both sets of instructions
- [x] A Playwright test starts a run through the API and saves its list twice while the page is open. The items appear and are then ticked off without a reload, and the summary shows when the run finishes
- [x] A Playwright test fails a claim twice, and the queue and the claim page show "Left for a handler" with both problems
- [x] In the browser, through the Playwright MCP server, the panel follows `docs/BRAND.md` in light and dark modes, and a list of 25 items is easy to read
- [x] `npm run check` passes

## Phase 6: A live run on five claims

**Builds:** no new features. It runs the real model, fixes what the run shows and finishes the documents. Each live run is reseeded and capped at five claims. At OpenRouter's listed prices for this model, I expect a run to cost a few cents at most.

**Why:** stub models prove the plumbing. Only a real run shows whether the instructions lead the model to plan, look things up and finish.

- [x] After `npm run seed` and with `npm run dev` running, `uv run -m agent --cap 5` works five claims without help, prints five lines and a summary, and leaves 20 claims `waiting`
- [x] In the browser, through the Playwright MCP server, during that run, the to-do list fills in and is ticked off, and a claim's page shows its steps arriving
- [x] No claim is left in progress. Each decision has a reason of two or three sentences and a section, and each claim's steps name the sections it read
- [x] No payout over $1,000 is paid without a sign-off, and every approval of $1,000 or less is paid once
- [x] The final to-do list agrees with where each of the five claims ended up
- [x] Killing a capped run partway and starting another returns the interrupted claim to the queue, and the new run finishes. (Ctrl+C is gentler than planned: the claim in hand is finished first)
- [x] Each point in `docs/HARNESS.md` is checked against the build
- [x] `docs/SPEC.md`, `docs/TECH_STACK.md` and `docs/STATUS.md` describe the product as it now is, with the new commands
- [x] `npm run check` passes in full, and the results are reported
