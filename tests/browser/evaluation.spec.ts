import { test, expect } from "@playwright/test";
import { readFile } from "node:fs/promises";

const snapshot = "11111111-1111-4111-8111-111111111111";
test("shared human judgments produce per-query metrics, include explicit fallback and reset for a new search", async ({
  page,
}) => {
  await page.route("**/api/catalog*", (route) =>
    route.fulfill({
      json: {
        snapshots: [
          {
            id: snapshot,
            label: "Corpus de prueba",
            created_at: "2026-11-11T00:00:00Z",
            chunks_count: 3,
            coverage: {},
          },
        ],
        apis: [{ api: "sim-swap", version: "2.2.0", experimental: false }],
      },
    }),
  );
  await page.route("**/api/conversations", (route) =>
    route.fulfill({ json: { conversations: [] } }),
  );
  await page.route("**/api/prepare", (route) =>
    route.fulfill({
      json: { query: route.request().postDataJSON().query, usage: {} },
    }),
  );
  await page.route("**/api/compare", (route) =>
    route.fulfill({
      json: {
        results: Object.fromEntries(
          ["bm25", "semantic", "hybrid", "rerank", "cross_encoder"].map(
            (method) => [
              method,
              {
                method,
                snapshot,
                rerank_applied: false,
                timings: { total_ms: 10 },
                usage: {},
                sources: (method === "bm25"
                  ? ["c", "a", "b"]
                  : ["b", "a", "c"]
                ).map((id) => ({
                  id,
                  api: "sim-swap",
                  version: "2.2.0",
                  title: `Pasaje ${id}`,
                  content: `Evidencia ${id}`,
                  score: 0.5,
                  source_url:
                    "https://github.com/camaraproject/SimSwap/blob/abc/README.md",
                })),
              },
            ],
          ),
        ),
        errors: {},
      },
    }),
  );
  await page.goto("/tests/browser/index.html");
  await expect(page.getByLabel("Corpus", { exact: true })).toHaveValue(
    snapshot,
  );
  await page.getByRole("button", { name: "Laboratorio", exact: true }).click();
  const panel = page.getByRole("region", {
    name: "Métricas de recuperación",
    exact: true,
  });
  await expect(
    panel.getByRole("columnheader", { name: "MRR@10", exact: true }),
  ).toBeVisible();
  await expect(panel.getByText("Sin consulta", { exact: true })).toHaveCount(5);
  await page.getByLabel("Pregunta de comparación").fill("¿Cambió la SIM?");
  await page
    .getByRole("button", { name: "Comparar métodos", exact: true })
    .click();
  await expect(panel.getByRole("status")).toContainText("Faltan 3 de 3");
  await panel
    .getByText("Anotar relevancia de los chunks (3)", { exact: true })
    .click();
  for (let i = 1; i <= 3; i++)
    await panel
      .getByLabel(`Relevancia del chunk ${i}`, { exact: true })
      .selectOption("0");
  await expect(
    panel.getByText("Sin relevantes identificados", { exact: true }),
  ).toHaveCount(3);
  await panel
    .getByLabel("Relevancia del chunk 1", { exact: true })
    .selectOption("2");
  await panel
    .getByLabel("Relevancia del chunk 2", { exact: true })
    .selectOption("1");
  const bm25 = panel.getByRole("row").filter({
    has: page.getByRole("rowheader", { name: "BM25", exact: true }),
  });
  await expect(bm25.getByRole("cell").nth(0)).toHaveText("0.400");
  await expect(bm25.getByRole("cell").nth(1)).toHaveText("1.000");
  await expect(bm25.getByRole("cell").nth(2)).toHaveText("1.000");
  await expect(bm25.getByRole("cell").nth(3)).toHaveText("0.500");
  await expect(bm25.getByRole("cell").nth(4)).toHaveText("0.583");
  await expect(
    panel.getByText("Fallback híbrido (reranking no aplicado)", {
      exact: true,
    }),
  ).toHaveCount(2);
  await expect(
    panel.getByRole("button", { name: "Exportar evaluación JSON" }),
  ).toBeEnabled();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.getByLabel("Pregunta de comparación").fill("Otra consulta");
  const downloaded = page.waitForEvent("download");
  await panel.getByRole("button", { name: "Exportar evaluación JSON" }).click();
  const report = JSON.parse(
    await readFile((await (await downloaded).path())!, "utf8"),
  );
  expect(report.query).toBe("¿Cambió la SIM?");
  expect(report.snapshot).toBe(snapshot);
  expect(
    report.metrics.find((item: { method: string }) => item.method === "bm25")
      .metrics,
  ).toMatchObject({ precision_at_5: 0.4, hit_rate_at_5: 1 });
  expect(
    report.judgments.map((item: { chunk_id: string; grade: number }) => [
      item.chunk_id,
      item.grade,
    ]),
  ).toEqual([
    ["a", 2],
    ["b", 1],
    ["c", 0],
  ]);
  expect(report.judgments[0].annotator).toBe("reviewer@example.test");
  expect(
    report.conditional_reranker_metrics.find(
      (item: { method: string }) => item.method === "rerank",
    ).metrics,
  ).toBeNull();
  await page
    .getByRole("button", { name: "Comparar métodos", exact: true })
    .click();
  await expect(panel.getByRole("status")).toContainText("Faltan 3 de 3");
  await expect(
    panel.getByRole("button", { name: "Exportar evaluación JSON" }),
  ).toBeDisabled();
});
