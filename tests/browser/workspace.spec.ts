import { test, expect } from "@playwright/test";
const snapshot = "11111111-1111-4111-8111-111111111111";
const source = {
  id: "source-1",
  api: "SIMSwap",
  version: "1.0",
  title: "SIM Swap Check",
  content: "Check whether a SIM swap occurred.",
  source_url:
    "https://github.com/camaraproject/SimSwap/blob/abc/code/API_definitions/sim-swap.yaml",
  score: 0.9,
  hybrid_rank: 1,
  rerank_score: 0.9,
};
const result = {
  method: "rerank",
  snapshot,
  sources: [source],
  rerank_applied: true,
  timings: { total_ms: 70 },
  usage: {},
};
async function mock(page: import("@playwright/test").Page, empty = false) {
  await page.route("**/api/catalog*", (route) =>
    route.fulfill({
      json: {
        snapshots: empty
          ? []
          : [
              {
                id: snapshot,
                label: "CAMARA fixture",
                created_at: "2026-11-11T00:00:00Z",
                chunks_count: 1,
                coverage: { complete: true },
              },
            ],
        apis: empty
          ? []
          : [{ api: "SIMSwap", version: "1.0", experimental: false }],
      },
    }),
  );
  await page.route("**/api/conversations", (route) =>
    route.fulfill({ json: { conversations: [] } }),
  );
}
test("invited login is labeled, supports password visibility and reports rejected credentials", async ({
  page,
}) => {
  await page.route("**/api/auth/login", (route) =>
    route.fulfill({
      status: 401,
      json: { error: "Email o contraseña incorrectos." },
    }),
  );
  await page.goto("/tests/browser/index.html?login");
  await page.getByLabel("Email", { exact: true }).fill("reviewer@example.test");
  await page.getByLabel("Contraseña", { exact: true }).fill("example-password");
  await page.getByRole("button", { name: "Mostrar contraseña" }).click();
  await expect(page.getByLabel("Contraseña", { exact: true })).toHaveAttribute(
    "type",
    "text",
  );
  await page.getByRole("button", { name: "Ingresar al espacio" }).click();
  await expect(page.getByRole("alert")).toContainText("incorrectos");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});
test("empty corpus disables paid queries and never fabricates APIs", async ({
  page,
}) => {
  await mock(page, true);
  await page.goto("/tests/browser/index.html");
  await expect(
    page.getByText("Todavía no hay un corpus publicado.", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Consultar", exact: true }),
  ).toBeDisabled();
  await page
    .getByRole("button", { name: "Catálogo de APIs", exact: true })
    .click();
  await expect(
    page.getByText("La biblioteca está lista para recibir documentación."),
  ).toBeVisible();
});
test("chat, citations, catalog and five-method comparison work with explicit fixture responses", async ({
  page,
}) => {
  await mock(page);
  await page.route("**/api/chat", (route) =>
    route.fulfill({
      contentType: "text/event-stream",
      body: [
        { type: "sources", result, conversation_id: snapshot },
        { type: "delta", text: "La operación verifica cambios de SIM [1]." },
        { type: "done", usage: {} },
      ]
        .map((x) => "data: " + JSON.stringify(x) + "\n\n")
        .join(""),
    }),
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
            (method) => [method, { ...result, method }],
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
  await page
    .getByRole("textbox", { name: "Tu pregunta", exact: true })
    .fill("¿Cómo funciona SIM Swap?");
  await page.getByRole("button", { name: "Consultar", exact: true }).click();
  await expect(
    page.getByText("La operación verifica cambios de SIM", { exact: false }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Fuente 1: SIM Swap Check" }),
  ).toHaveAttribute("href", source.source_url);
  await page
    .getByRole("button", { name: "Catálogo de APIs", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "SIMSwap", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Laboratorio", exact: true }).click();
  await page.getByLabel("Pregunta de comparación").fill("SIM Swap");
  await page
    .getByRole("button", { name: "Comparar métodos", exact: true })
    .click();
  await expect(page.locator(".method-column .source-card")).toHaveCount(5);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
});

test("a delayed initial history response cannot hide a newer conversation", async ({
  page,
}) => {
  await mock(page);
  let held: import("@playwright/test").Route | undefined;
  let calls = 0;
  await page.route("**/api/conversations", async (route) => {
    if (++calls === 1) {
      held = route;
      return;
    }
    await route.fulfill({
      json: {
        conversations: [
          {
            id: snapshot,
            title: "Recent conversation",
            created_at: "2026-11-11T00:00:00Z",
          },
        ],
      },
    });
  });
  await page.route("**/api/chat", (route) =>
    route.fulfill({
      contentType: "text/event-stream",
      body: [
        { type: "sources", result, conversation_id: snapshot },
        { type: "delta", text: "Respuesta [1]." },
        { type: "done", usage: {} },
      ]
        .map((x) => "data: " + JSON.stringify(x) + "\n\n")
        .join(""),
    }),
  );
  await page.goto("/tests/browser/index.html");
  await expect.poll(() => Boolean(held)).toBe(true);
  await expect(page.getByLabel("Corpus", { exact: true })).toHaveValue(
    snapshot,
  );
  await page
    .getByRole("textbox", { name: "Tu pregunta", exact: true })
    .fill("SIM Swap");
  await page.getByRole("button", { name: "Consultar", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Recent conversation", exact: true }),
  ).toBeVisible();
  const oldResponse = page.waitForResponse(
    (response) => response.headers()["x-history-test"] === "old",
  );
  await held!.fulfill({
    json: { conversations: [] },
    headers: { "X-History-Test": "old" },
  });
  await (await oldResponse).finished();
  await page.evaluate(
    () =>
      new Promise((resolve) =>
        requestAnimationFrame(() => requestAnimationFrame(() => resolve(true))),
      ),
  );
  await expect(
    page.getByRole("button", { name: "Recent conversation", exact: true }),
  ).toBeVisible();
});
test("older conversation messages can be loaded without replacing recent messages", async ({
  page,
}) => {
  await mock(page);
  await page.route("**/api/conversations", (route) =>
    route.fulfill({
      json: {
        conversations: [
          {
            id: snapshot,
            title: "Long conversation",
            created_at: "2026-11-11T00:00:00Z",
          },
        ],
      },
    }),
  );
  await page.route("**/api/conversations/" + snapshot + "*", (route) =>
    route.fulfill({
      json: route.request().url().includes("?cursor=")
        ? {
            messages: [
              {
                id: "old",
                role: "user",
                content: "Earlier question",
                sources: [],
              },
            ],
            next_cursor: null,
          }
        : {
            messages: [
              {
                id: "new",
                role: "assistant",
                content: "Recent answer",
                sources: [],
              },
            ],
            next_cursor: "fixture-cursor",
          },
    }),
  );
  await page.goto("/tests/browser/index.html");
  await page
    .getByRole("button", { name: "Long conversation", exact: true })
    .click();
  await expect(page.getByText("Recent answer", { exact: true })).toBeVisible();
  await page
    .getByRole("button", { name: "Cargar mensajes anteriores", exact: true })
    .click();
  await expect(
    page.getByText("Earlier question", { exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Recent answer", { exact: true })).toBeVisible();
  await expect(
    page.getByRole("button", {
      name: "Cargar mensajes anteriores",
      exact: true,
    }),
  ).toHaveCount(0);
});

test("selection resets and drafts survive switching workspace views", async ({
  page,
}) => {
  await mock(page);
  const secondSnapshot = "22222222-2222-4222-8222-222222222222";
  await page.route("**/api/catalog*", (route) =>
    route.fulfill({
      json: {
        snapshots: [snapshot, secondSnapshot].map((id) => ({
          id,
          label: id,
          created_at: "2026-11-11T00:00:00Z",
          chunks_count: 2,
          coverage: {},
        })),
        apis: [
          { api: "SIMSwap", version: "1.0" },
          { api: "NumberVerification", version: "2.0" },
        ],
      },
    }),
  );
  await page.goto("/tests/browser/index.html");
  await expect(page.getByLabel("Corpus", { exact: true })).toHaveValue(
    snapshot,
  );
  await page.getByLabel("API", { exact: true }).selectOption("SIMSwap");
  await page.getByLabel("Versión", { exact: true }).selectOption("1.0");
  await page
    .getByLabel("API", { exact: true })
    .selectOption("NumberVerification");
  await expect(page.getByLabel("Versión", { exact: true })).toHaveValue("");
  await page.getByLabel("Versión", { exact: true }).selectOption("2.0");
  await page.getByLabel("Corpus", { exact: true }).selectOption(secondSnapshot);
  await expect(page.getByLabel("API", { exact: true })).toHaveValue("");
  await expect(page.getByLabel("Versión", { exact: true })).toHaveValue("");
  await page
    .getByRole("textbox", { name: "Tu pregunta", exact: true })
    .fill("Borrador de chat");
  await page.getByRole("button", { name: "Laboratorio", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
  await page
    .getByLabel("Pregunta de comparación")
    .fill("Borrador de comparación");
  await page.getByRole("button", { name: "Asistente", exact: true }).click();
  await expect(
    page.getByRole("textbox", { name: "Tu pregunta", exact: true }),
  ).toHaveValue("Borrador de chat");
  await page.getByRole("button", { name: "Laboratorio", exact: true }).click();
  await expect(page.getByLabel("Pregunta de comparación")).toHaveValue(
    "Borrador de comparación",
  );
  await page
    .getByRole("button", { name: "Nueva conversación", exact: true })
    .click();
  await expect(
    page.getByRole("textbox", { name: "Tu pregunta", exact: true }),
  ).toHaveValue("");
  await expect(
    page.getByRole("textbox", { name: "Tu pregunta", exact: true }),
  ).toBeFocused();
});

test("an active chat keeps the shared busy lock across views and reports interruption", async ({
  page,
}) => {
  await mock(page);
  let held: import("@playwright/test").Route | undefined;
  await page.route("**/api/chat", (route) => {
    held = route;
  });
  await page.goto("/tests/browser/index.html");
  await expect(page.getByLabel("Corpus", { exact: true })).toHaveValue(
    snapshot,
  );
  await page
    .getByRole("textbox", { name: "Tu pregunta", exact: true })
    .fill("SIM Swap");
  await page.getByRole("button", { name: "Consultar", exact: true }).click();
  await expect.poll(() => Boolean(held)).toBe(true);
  await page.getByRole("button", { name: "Laboratorio", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "Comparando…", exact: true }),
  ).toBeDisabled();
  await expect(page.getByLabel("Corpus", { exact: true })).toBeDisabled();
  await expect(
    page.getByRole("button", { name: "Nueva conversación", exact: true }),
  ).toBeDisabled();
  await held!.fulfill({
    contentType: "text/event-stream",
    body: 'data: {"type":"delta","text":"Respuesta parcial"}\n\n',
  });
  await expect(page.getByRole("alert")).toContainText(
    "La respuesta se interrumpió",
  );
  await expect(
    page.getByRole("button", { name: "Comparar métodos", exact: true }),
  ).toBeEnabled();
  await page.getByRole("button", { name: "Asistente", exact: true }).click();
  await expect(
    page.getByText("Respuesta parcial", { exact: true }),
  ).toBeVisible();
  await expect(page.getByRole("alert")).toHaveCount(0);
});
