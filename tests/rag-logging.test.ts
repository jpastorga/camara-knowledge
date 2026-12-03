import { afterEach, expect, it, vi } from "vitest";
import { logRag, withRagTrace, ragFetch } from "@/lib/rag-logging";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});
const request = () =>
  new Request("http://localhost/api/search", { method: "POST" });

it("keeps concurrent request traces separate and returns their IDs", async () => {
  vi.stubEnv("RAG_LOG_LEVEL", "full");
  const output = vi.spyOn(console, "info").mockImplementation(() => {});
  const responses = await Promise.all(
    ["first", "second"].map((query) =>
      withRagTrace(request(), async () => {
        await new Promise((resolve) =>
          setTimeout(resolve, query === "first" ? 5 : 0),
        );
        logRag("query", { query });
        return Response.json({ query });
      }),
    ),
  );
  const records = output.mock.calls.map(([line]) => JSON.parse(line.slice(6)));
  expect(responses[0].headers.get("X-RAG-Trace-ID")).not.toBe(
    responses[1].headers.get("X-RAG-Trace-ID"),
  );
  for (const [index, query] of ["first", "second"].entries()) {
    expect(
      records.find((row) => row.event === "query" && row.data.query === query)
        .trace_id,
    ).toBe(responses[index].headers.get("X-RAG-Trace-ID"));
  }
});

it("logs full provider payloads while redacting credentials in keys and strings", async () => {
  vi.stubEnv("RAG_LOG_LEVEL", "full");
  vi.stubEnv("OPENAI_API_KEY", "secret-fixture-openai");
  const output = vi.spyOn(console, "info").mockImplementation(() => {});
  vi.stubGlobal(
    "fetch",
    vi.fn(async () =>
      Response.json({ output: "Evidence", leaked: "secret-fixture-openai" }),
    ),
  );
  await withRagTrace(request(), async () => {
    const result = await ragFetch(
      "embeddings",
      "https://api.openai.com/v1/embeddings",
      {
        method: "POST",
        headers: { Authorization: "Bearer secret-fixture-openai" },
        body: JSON.stringify({ input: "SIM Swap", api_key: "another-secret" }),
      },
    );
    expect(await result.json()).toEqual({
      output: "Evidence",
      leaked: "secret-fixture-openai",
    });
    return Response.json({ ok: true });
  });
  const logged = output.mock.calls.map(([line]) => line).join("\n");
  expect(logged).toContain("SIM Swap");
  expect(logged).toContain("Evidence");
  expect(logged).toContain("[REDACTED]");
  expect(logged).not.toContain("secret-fixture-openai");
  expect(logged).not.toContain("another-secret");
  expect(logged).not.toContain("Authorization");
});

it("omits detailed content in summary mode and emits nothing when disabled", async () => {
  const output = vi.spyOn(console, "info").mockImplementation(() => {});
  vi.stubEnv("RAG_LOG_LEVEL", "summary");
  await withRagTrace(request(), async () => {
    logRag(
      "retrieval.result",
      { count: 1 },
      { sources: [{ content: "private passage" }] },
    );
    return Response.json({ ok: true });
  });
  expect(output.mock.calls.map(([line]) => line).join()).not.toContain(
    "private passage",
  );
  expect(output.mock.calls.map(([line]) => line).join()).toContain('"count":1');
  output.mockClear();
  vi.stubEnv("RAG_LOG_LEVEL", "off");
  await withRagTrace(request(), async () => {
    logRag("query", { query: "hidden" });
    return Response.json({ ok: true });
  });
  expect(output).not.toHaveBeenCalled();
});
