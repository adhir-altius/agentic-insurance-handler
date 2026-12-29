import { tmpdir } from "node:os";
import { join } from "node:path";
import { defineConfig } from "@playwright/test";

// The end-to-end tests run on their own ports and database, freshly seeded,
// so they never touch the database behind npm run dev.
const database = join(tmpdir(), "claims-e2e.db");

export default defineConfig({
  testDir: "e2e",
  outputDir: "e2e/test-results",
  // Starting a run requeues the claims in progress, so its test goes last.
  projects: [
    { name: "claims", testIgnore: "run.spec.ts" },
    { name: "runs", testMatch: "run.spec.ts", dependencies: ["claims"] },
  ],
  reporter: "list",
  use: { baseURL: "http://localhost:5174" },
  webServer: [
    {
      command:
        "uv run -m backend.seed && uv run -m uvicorn backend.main:app --port 8001",
      url: "http://127.0.0.1:8001/api/health",
      env: { CLAIMS_DB: database },
      reuseExistingServer: false,
    },
    {
      command: "npx vite dashboard --port 5174 --strictPort",
      url: "http://localhost:5174",
      env: { BACKEND_URL: "http://127.0.0.1:8001" },
      reuseExistingServer: false,
    },
  ],
});
