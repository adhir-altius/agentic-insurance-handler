import { expect, test } from "@playwright/test";

test("the instructions page shows the agent's instructions, read only", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Instructions" }).click();
  await expect(
    page.getByRole("region", { name: "Running the queue" }),
  ).toContainText("You organize the work.");
  await expect(
    page.getByRole("region", { name: "Working a claim" }),
  ).toContainText("You're given one claim.");
  await expect(page.getByRole("textbox")).toHaveCount(0);
  await expect(page.getByRole("button")).toHaveCount(0);
});
