import { test, expect, type Page } from "@playwright/test";
import { readFile } from "node:fs/promises";

const snapshot = "11111111-1111-4111-8111-111111111111";
async function openLab(page: Page) {
  await page.route("**/api/catalog*", (route) =>
    route.fulfill({
      json: {
        snapshots: [
          {
            id: snapshot,
            label: "Corpus",
            created_at: "2026-11-11",
            chunks_count: 1,
            coverage: {},
          },
        ],
        apis: [],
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
                timings: {},
                usage: {},
                sources: [
                  {
                    id: "22222222-2222-4222-8222-222222222222",
                    api: "sim-swap",
                    version: "1",
                    title: "Pasaje",
                    content: "Evidencia",
                    source_url: "https://example.com",
                    score: 1,
                  },
                ],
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
  await page.getByLabel("Pregunta de comparación").fill("¿Cambió la SIM?");
  await page
    .getByRole("button", { name: "Comparar métodos", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Evaluar con RAGAS", exact: true }),
  ).toBeEnabled();
}
function report(method: string) {
  return {
    method,
    snapshot,
    status: "evaluated",
    response: "La respuesta de prueba [1].",
    metrics: {
      faithfulness: 0.9,
      answer_relevancy: 0.8,
      context_utilization: 0.7,
    },
    errors: {},
    evaluator_model: "gpt-4o-mini",
    embedding_model: "text-embedding-3-small",
    generation_model: "gpt-6-luna",
    ragas_version: "0.4.4",
    evaluated_at: "2026-11-24T00:00:00Z",
    usage: {},
  };
}

test("RAGAS runs sequentially without judgments, exports partial failures and excludes rerank fallback", async ({
  page,
}) => {
  const calls: string[] = [];
  await page.route("**/api/evaluate", (route) => {
    const { method, query } = route.request().postDataJSON();
    calls.push(method);
    expect(query).toBe("¿Cambió la SIM?");
    if (method === "semantic")
      return route.fulfill({
        status: 503,
        json: { error: "Proveedor no disponible" },
      });
    return route.fulfill({ json: report(method) });
  });
  await openLab(page);
  await page
    .getByRole("button", { name: "Evaluar con RAGAS", exact: true })
    .click();
  const panel = page.getByRole("region", {
    name: "Evaluación automática con RAGAS y DeepEval",
    exact: true,
  });
  await expect(panel.getByRole("status")).toContainText("3 métodos procesados");
  expect(calls).toEqual(["bm25", "semantic", "hybrid"]);
  await expect(
    panel.getByText("Proveedor no disponible", { exact: false }),
  ).toBeVisible();
  const table = panel
    .getByRole("region", { name: "Métricas RAGAS por método", exact: true })
    .getByRole("table");
  const semantic = table.getByRole("row").filter({
    has: page.getByRole("rowheader", { name: "Embeddings", exact: true }),
  });
  await expect(semantic.getByRole("cell").first()).toHaveText("—");
  await expect(
    table.getByText("Excluido: reranking no aplicado", { exact: true }),
  ).toHaveCount(2);
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Exportar evaluación JSON" }).click();
  const data = JSON.parse(
    await readFile((await (await download).path())!, "utf8"),
  );
  expect(data.judgments).toEqual([]);
  expect(data.ragas.bm25.metrics.faithfulness).toBe(0.9);
  expect(data.ragas.semantic.metrics.faithfulness).toBeNull();
  expect(data.ragas.bm25.ragas_version).toBe("0.4.4");
  await page.getByLabel("Pregunta de comparación").fill("Otra pregunta");
  await page
    .getByRole("button", { name: "Comparar métodos", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Exportar evaluación JSON" }),
  ).toBeDisabled();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});

test("a pending evaluation cannot populate a new comparison", async ({
  page,
}) => {
  let release!: () => void;
  const pending = new Promise<void>((resolve) => {
    release = resolve;
  });
  let started!: () => void;
  const requestStarted = new Promise<void>((resolve) => {
    started = resolve;
  });
  const calls: string[] = [];
  await page.route("**/api/evaluate", async (route) => {
    calls.push(route.request().postDataJSON().method);
    started();
    await pending;
    await route.fulfill({ json: report("bm25") }).catch(() => {});
  });
  await openLab(page);
  await page
    .getByRole("button", { name: "Evaluar con RAGAS", exact: true })
    .click();
  await requestStarted;
  await page.getByLabel("Pregunta de comparación").fill("Nueva comparación");
  await page
    .getByRole("button", { name: "Comparar métodos", exact: true })
    .click();
  release();
  await expect(
    page.getByRole("button", { name: "Evaluar con RAGAS", exact: true }),
  ).toBeEnabled();
  await expect(
    page.getByRole("button", { name: "Exportar evaluación JSON" }),
  ).toBeDisabled();
  await expect(
    page.getByText("La respuesta de prueba [1].", { exact: true }),
  ).toHaveCount(0);
  expect(calls).toEqual(["bm25"]);
});

test("both evaluators expose separate scores, explanations and exportable references", async ({
  page,
}) => {
  await page.route("**/api/evaluate", (route) => {
    const { method, evaluators } = route.request().postDataJSON();
    expect(evaluators).toEqual(["ragas", "deepeval"]);
    const ragas = report(method);
    return route.fulfill({
      json: {
        ...ragas,
        evaluators,
        retrieved_contexts: ["Evidencia exacta del generador"],
        evaluations: {
          ragas,
          deepeval: {
            status: "partial",
            metrics: {
              faithfulness: 0.6,
              answer_relevancy: 0.9,
              contextual_relevancy: null,
            },
            reasons: { faithfulness: "Una afirmación carece de respaldo." },
            errors: { contextual_relevancy: "Tiempo de evaluación agotado." },
            evaluator_model: "gpt-4o-mini",
            deepeval_version: "4.3.5",
            evaluated_at: ragas.evaluated_at,
          },
        },
      },
    });
  });
  await openLab(page);
  await page
    .getByRole("button", { name: "Evaluar con ambos", exact: true })
    .click();
  await expect(
    page
      .getByRole("status")
      .filter({ hasText: "Evaluación RAGAS y DeepEval finalizada" }),
  ).toBeVisible();
  const deep = page.getByRole("region", {
    name: "Métricas DeepEval por método",
    exact: true,
  });
  const row = deep.getByRole("row").filter({
    has: page.getByRole("rowheader", { name: "BM25", exact: true }),
  });
  await expect(row.getByRole("cell").nth(0)).toHaveText("0.600");
  await expect(row.getByRole("cell").nth(2)).toHaveText("—");
  await expect(row.getByRole("cell").nth(3)).toHaveText("Evaluación parcial");
  await page
    .getByText("Definiciones y referencias de DeepEval", { exact: true })
    .click();
  await expect(
    page
      .getByRole("link", { name: "Contextual Relevancy", exact: true })
      .last(),
  ).toHaveAttribute(
    "href",
    "https://deepeval.com/docs/metrics-contextual-relevancy",
  );
  await page
    .getByText("Ver explicaciones del evaluador para BM25", { exact: true })
    .click();
  await expect(
    page
      .getByText("Una afirmación carece de respaldo.", { exact: false })
      .first(),
  ).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Exportar evaluación JSON" }).click();
  const data = JSON.parse(
    await readFile((await (await download).path())!, "utf8"),
  );
  expect(data.ragas.bm25.evaluations.deepeval.deepeval_version).toBe("4.3.5");
  expect(data.ragas.bm25.retrieved_contexts).toEqual([
    "Evidencia exacta del generador",
  ]);
  expect(data.metric_references.deepeval).toHaveLength(3);
  expect(data.metric_references.ragas).toHaveLength(3);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});
