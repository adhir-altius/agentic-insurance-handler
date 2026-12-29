# Agentic Insurance Handler

A demo of an AI agent that works a travel insurer's claims queue. The agent reads each claim, checks it against the policy, the policy wording and the claims manual, and approves, declines or refers it with a payout and a reason. Claims handlers follow its work on a dashboard and sign off payouts over $1,000.

The insurer, Acme Travel Insurance, is fictional, and all the data is invented.

## Status

The pilot and the harness are built: the backend, the dashboard, and a Claims Agent that organizes its own work through the queue. [docs/STATUS.md](docs/STATUS.md) describes it in full.

## How it's built

This repo is also a worked example of building a product step by step with a coding agent. Each piece of work goes through the same steps, and each step is a commit:

1. **The brief** says what the business needs. The pilot's is [docs/SPEC.md](docs/SPEC.md).
2. **The plan** turns the brief into phases, each with success criteria. A person reviews it before any code is written.
3. **Each phase** adds its code and tests, ticks off its criteria in the plan and updates [docs/STATUS.md](docs/STATUS.md).

Run `git log --oneline --reverse` to see the steps in order, `git show <commit>` to see one, and `git checkout <commit>` to go back to one.

## Setup

You need [uv](https://docs.astral.sh/uv/) and Node 26.

```
uv sync
npm install
cp .env.example .env
```

`npm install` also installs a git pre-commit hook and Playwright's Chromium. Add your OpenRouter key to `.env` to run the agent.

## Commands

| Command | What it does |
|---|---|
| `npm run dev` | Starts the backend on port 8000 and the dashboard on port 5173 |
| `npm run seed` | Resets the database to the records in `data/` |
| `uv run -m agent` | Works every waiting claim, with the backend running |
| `uv run -m agent --cap 5` | Works at most five claims |
| `uv run -m agent CLM-1001` | Works one claim |
| `npm run check` | Runs every lint, type, unit and end-to-end check |
| `npm run format` | Formats the Python and TypeScript |

## Folders

- `backend/`: the FastAPI backend
- `agent/`: the Claims Agent, built with LangChain
- `dashboard/`: the React dashboard for claims handlers
- `e2e/`: Playwright end-to-end tests
- `data/`: seed data and evaluation sets, described in [data/README.md](data/README.md)
- `context/`: business definitions and rules in a structured form
- `docs/`: the spec, tech stack, standards and process
