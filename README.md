# Agentic Insurance Handler

A demo of an AI agent that works a travel insurer's claims queue. The agent reads each claim, checks it against the policy and the policy wording, and approves, declines or refers it with a payout and a reason. Claims handlers follow its work on a dashboard and sign off payouts over $1,000.

The insurer, Acme Travel Insurance, is fictional, and all the data is invented.

## Status

The repo is a working skeleton: a backend, a dashboard and an agent that talk to each other, with every check in place. The claims features in [docs/SPEC.md](docs/SPEC.md) are still to be built. [docs/STATUS.md](docs/STATUS.md) says what exists today.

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
