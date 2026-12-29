import { expect, test } from "@playwright/test";

test("the to-do list fills in and is ticked off while the page is open", async ({
  page,
  request,
}) => {
  await page.goto("/");
  const started = await request.post("/api/runs", { data: { cap: 2 } });
  const { run_id } = (await started.json()) as { run_id: number };
  const run = page.getByRole("region", { name: "The agent's run" });
  await expect(run.getByText("The agent is planning its work.")).toBeVisible();

  const save = (first: string, second: string) =>
    request.put(`/api/runs/${String(run_id)}/todos`, {
      data: {
        todos: [
          { content: "Work CLM-1004", status: first },
          { content: "Work CLM-1005", status: second },
        ],
      },
    });
  await save("in_progress", "to_do");
  const items = run.getByRole("listitem");
  await expect(items).toHaveText([/In progress$/, /To do$/]);
  await save("done", "left_for_handler");
  await expect(items).toHaveText([/Done$/, /Left for a handler$/]);
  await expect(run.getByText("2 of 2")).toBeVisible();

  await request.post(`/api/runs/${String(run_id)}/finish`, {
    data: { status: "finished", summary: "One claim approved, one left." },
  });
  await expect(run.getByText("Finished", { exact: true })).toBeVisible();
  await expect(run.getByText("One claim approved, one left.")).toBeVisible();
});
