import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";
const snapshot = "11111111-1111-4111-8111-111111111111";
const source = {
  id: "a",
  api: "sim-swap",
  version: "1",
  title: "Evidence",
  content: "Technical evidence",
  source_url: "https://github.com/camaraproject/SimSwap",
  score: -0.4,
  rerank_score: -0.4,
};
test("Cross-Encoder can be selected in chat and compared with explicit fallback metrics", async ({
  page,
}) => {
  await page.route("**/api/catalog*", (route) =>
    route.fulfill({
      json: {
        snapshots: [
          {
            id: snapshot,
            label: "Fixture",
            created_at: "2026-12-05T00:00:00Z",
            chunks_count: 1,
            coverage: {},
          },
        ],
        apis: [{ api: "sim-swap", version: "1", experimental: false }],
      },
    }),
  );
  await page.route("**/api/conversations", (route) =>
    route.fulfill({ json: { conversations: [] } }),
  );
  await page.route("**/api/prepare", (route) =>
    route.fulfill({ json: { query: "SIM Swap", usage: {} } }),
  );
  let chatMethod = "";
  await page.route("**/api/chat", (route) => {
    chatMethod = route.request().postDataJSON().method;
    return route.fulfill({
      contentType: "text/event-stream",
      body: [
        {
          type: "sources",
          conversation_id: snapshot,
          result: {
            method: chatMethod,
            snapshot,
            sources: [source],
            rerank_applied: true,
            timings: {},
            usage: {},
          },
        },
        { type: "delta", text: "Answer [1]." },
        { type: "done", usage: {} },
      ]
        .map((x) => "data: " + JSON.stringify(x) + "\n\n")
        .join(""),
    });
  });
  let comparisons = 0;
  await page.route("**/api/compare", (route) => {
    comparisons++;
    return route.fulfill({
      json: {
        results: Object.fromEntries(
          ["bm25", "semantic", "hybrid", "rerank", "cross_encoder"].map(
            (method) => [
              method,
              {
                method,
                snapshot,
                sources: [source],
                rerank_applied: method === "rerank",
                timings: { total_ms: 1 },
                usage: {},
                ...(method === "cross_encoder"
                  ? {
                      warning:
                        "Cross-Encoder no disponible: se muestran los resultados de búsqueda híbrida.",
                    }
                  : {}),
              },
            ],
          ),
        ),
        errors: {},
      },
    });
  });
  await page.goto("/tests/browser/index.html");
  await expect(page.getByLabel("Corpus", { exact: true })).toHaveValue(
    snapshot,
  );
  await page.getByRole("radio", { name: /Híbrida \+ Cross-Encoder/ }).check();
  await page
    .getByRole("textbox", { name: "Tu pregunta", exact: true })
    .fill("Question");
  await page.getByRole("button", { name: "Consultar", exact: true }).click();
  await expect(page.getByText("Answer", { exact: false })).toBeVisible();
  expect(chatMethod).toBe("cross_encoder");
  await page.getByRole("button", { name: "Laboratorio", exact: true }).click();
  await page.getByLabel("Pregunta de comparación").fill("Question");
  await page
    .getByRole("button", { name: "Comparar métodos", exact: true })
    .click();
  await expect(page.locator(".method-column")).toHaveCount(5);
  const panel = page.getByRole("region", {
    name: "Métricas de recuperación",
    exact: true,
  });
  await panel
    .getByText("Anotar relevancia de los chunks (1)", { exact: true })
    .click();
  await panel
    .getByLabel("Relevancia del chunk 1", { exact: true })
    .selectOption("2");
  const row = panel.getByRole("row").filter({
    has: page.getByRole("rowheader", {
      name: "Híbrida + Cross-Encoder",
      exact: true,
    }),
  });
  await expect(row).toContainText("Fallback híbrido");
  await expect(row.getByRole("cell").nth(5)).toHaveText("1.000");
  const download = page.waitForEvent("download");
  await panel.getByRole("button", { name: "Exportar evaluación JSON" }).click();
  const report = JSON.parse(
    await readFile((await (await download).path())!, "utf8"),
  );
  expect(report.metric_policy.failed_reranker).toBe("hybrid_fallback_included");
  expect(
    report.metrics.find((x: { method: string }) => x.method === "cross_encoder")
      .metrics.ndcg_at_10,
  ).toBe(1);
  expect(
    report.conditional_reranker_metrics.find(
      (x: { method: string }) => x.method === "cross_encoder",
    ).metrics,
  ).toBeNull();
  expect(comparisons).toBe(1);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});
