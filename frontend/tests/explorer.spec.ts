import { test, expect } from "@playwright/test";

test("question to graph to relationship and source, with return trail", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: "Begin exploring" }),
  ).toBeEnabled();
  await expect(page.locator(".graph-node")).toHaveCount(1);
  await page.screenshot({
    path: "test-results/01-beginning.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Begin exploring" }).click();
  await expect(page.locator(".inspector h1")).toHaveText(
    "Why does anything exist at all?",
  );
  await expect(page.locator(".graph-node")).not.toHaveCount(1);
  await page.locator(".connections button").first().click();
  await expect(page.locator(".explanation")).not.toBeEmpty();
  await expect(
    page.getByText("This relationship has not been independently reviewed."),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/02-connection.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Return to question" }).click();
  await page
    .locator(".sources > details")
    .first()
    .locator("summary")
    .first()
    .click();
  await expect(
    page.getByRole("link", { name: "Read source" }).first(),
  ).toHaveAttribute("href", /^https:\/\/plato.stanford.edu/);
  await page
    .getByRole("textbox", { name: "Search questions and concepts" })
    .fill("What is time");
  await page.locator(".search-results button").first().click();
  await expect(page.locator(".inspector h1")).toHaveText("What is time?");
  await page.getByRole("button", { name: "Zoom in", exact: true }).click();
  await page.getByRole("button", { name: "Reset graph view" }).click();
  await page
    .getByRole("navigation", { name: "Exploration trail" })
    .getByRole("button", { name: "The beginning" })
    .click();
  await expect(page.locator(".inspector h1")).toHaveText(
    "Why does anything exist at all?",
  );
  expect(errors).toEqual([]);
});

test("cached article import remains local and exposes revision attribution", async ({
  page,
}) => {
  await page.route("https://**/*", (route) => route.abort());
  await page.goto("/");
  await page.getByRole("button", { name: "Add a reading" }).click();
  await page.getByLabel("Article title", { exact: true }).fill("Computation");
  await page.getByLabel("Use cached responses only").check();
  await page
    .getByRole("button", { name: "Import reading", exact: false })
    .click();
  await expect(page.locator(".inspector h1")).toHaveText("Computation");
  await expect(
    page.getByText(/1 article imported · 0 HTTP requests/),
  ).toBeVisible();
  const source = page
    .locator(".sources > details")
    .filter({ has: page.locator("summary", { hasText: "Computation" }) })
    .first();
  await source.locator("summary").first().click();
  await expect(source.getByText("CC-BY-SA-4.0", { exact: true })).toBeVisible();
  await expect(
    source.getByRole("link", { name: "Read source" }),
  ).toHaveAttribute("href", /oldid=/);
  await page.screenshot({
    path: "test-results/03-cached-reading.png",
    fullPage: true,
  });
});

test("mobile initial view fits and graph node is keyboard operable", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.locator(".graph-node")).toHaveCount(1);
  await page.locator(".graph-node").focus();
  await page.keyboard.press("Enter");
  await expect(page.locator(".inspector h1")).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({ path: "test-results/04-mobile.png", fullPage: true });
});

test("late discovery cannot populate another selected question", async ({
  page,
}) => {
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/discover/**", async (route) => {
    await gate;
    await route.fulfill({
      json: {
        candidates: [
          { target: "q:infinity", score: 0.9, signals: { diversity: 1 } },
        ],
      },
    });
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Begin exploring" }).click();
  await page.getByRole("button", { name: "Find a distant connection" }).click();
  await page
    .locator(".graph-stage")
    .getByRole("button", { name: "What is time?", exact: true })
    .locator(".node-label")
    .click();
  release();
  await expect(page.locator(".inspector h1")).not.toHaveText(
    "Why does anything exist at all?",
  );
  await page.waitForTimeout(400);
  await expect(page.locator(".discoveries")).toHaveCount(0);
});
