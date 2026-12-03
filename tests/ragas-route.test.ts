import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  reserve: vi.fn(),
  generate: vi.fn(),
  fetch: vi.fn(),
  auth: vi.fn(),
  chunks: vi.fn(),
  resolve: vi.fn(),
}));
vi.mock("@/lib/http", async (original) => ({
  ...(await original<typeof import("@/lib/http")>()),
  authenticated: mocks.auth,
  reserveQuery: mocks.reserve,
}));
vi.mock("@/lib/providers", () => ({ generateAnswer: mocks.generate }));
vi.mock("@/lib/retrieval", () => ({ resolveSnapshot: mocks.resolve }));
import { POST } from "@/app/api/evaluate/route";

const snapshot = "11111111-1111-4111-8111-111111111111";
const id = "22222222-2222-4222-8222-222222222222";
const source = {
  id,
  api: "sim-swap",
  version: "1",
  title: "Check",
  content: "Real corpus evidence",
  source_url: "https://example.com/doc",
};
const score = {
  metrics: { faithfulness: 0.8, answer_relevancy: 0.7, context_utilization: 1 },
  errors: {},
  evaluator_model: "gpt-4o-mini",
  embedding_model: "text-embedding-3-small",
  ragas_version: "0.4.4",
  evaluated_at: "2026-11-24T00:00:00Z",
};
function request(extra = {}, origin = "http://localhost") {
  return POST(
    new Request("http://localhost/api/evaluate", {
      method: "POST",
      headers: { origin, "Content-Type": "application/json" },
      body: JSON.stringify({
        query: "¿Cambió la SIM?",
        snapshot,
        method: "bm25",
        sources: [{ id }],
        rerank_applied: false,
        ...extra,
      }),
    }),
  );
}
describe("local RAGAS orchestration", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.stubEnv("RAGAS_SERVICE_URL", "http://127.0.0.1:8000");
    vi.stubEnv("RAGAS_SERVICE_TOKEN", "test-private-token");
    vi.stubGlobal("fetch", mocks.fetch);
    mocks.resolve.mockResolvedValue(snapshot);
    mocks.chunks.mockResolvedValue({ data: [source], error: null });
    mocks.auth.mockResolvedValue({
      db: {
        from: () => ({ select: () => ({ eq: () => ({ in: mocks.chunks }) }) }),
      },
    });
    mocks.generate.mockImplementation(async function* () {
      yield { type: "delta", text: "Respuesta [1] y [99]." };
      yield { type: "usage", usage: { output_tokens: 9 } };
    });
    mocks.fetch.mockImplementation(async (url: string) =>
      Response.json(url.endsWith("/health") ? { configured: true } : score),
    );
  });
  it("uses ordered corpus evidence and the original question without another retrieval", async () => {
    const response = await request();
    expect(response.status).toBe(200);
    const report = await response.json();
    expect(report.status).toBe("evaluated");
    expect(report.response).toBe("Respuesta [1] y [referencia no disponible].");
    expect(mocks.reserve).toHaveBeenCalledOnce();
    expect(mocks.generate.mock.calls[0][0]).toBe("¿Cambió la SIM?");
    expect(mocks.generate.mock.calls[0][1][0].content).toBe(source.content);
    const [url, options] = mocks.fetch.mock.calls[1];
    expect(url).toBe("http://127.0.0.1:8000/evaluate");
    expect(options.headers.Authorization).toBe("Bearer test-private-token");
    expect(JSON.parse(options.body).retrieved_contexts[0]).toContain(
      source.content,
    );
    expect(report.metrics).toEqual(score.metrics);
  });
  it("excludes reranking fallback without spending quota or calling models", async () => {
    expect((await (await request({ method: "rerank" })).json()).status).toBe(
      "excluded",
    );
    expect(mocks.reserve).not.toHaveBeenCalled();
    expect(mocks.generate).not.toHaveBeenCalled();
  });
  it("evaluates the same generated answer and evidence with both engines", async () => {
    mocks.fetch.mockImplementation(
      async (url: string, options?: RequestInit) => {
        if (url.endsWith("/health"))
          return Response.json({
            configured: true,
            evaluators: ["ragas", "deepeval"],
          });
        const sample = JSON.parse(options!.body as string);
        return Response.json(
          sample.framework === "deepeval"
            ? {
                metrics: {
                  faithfulness: 0.6,
                  answer_relevancy: 0.9,
                  contextual_relevancy: 0.7,
                },
                reasons: { faithfulness: "Una afirmación no está respaldada." },
                errors: {},
                evaluator_model: "gpt-4o-mini",
                deepeval_version: "4.3.5",
                evaluated_at: score.evaluated_at,
              }
            : score,
        );
      },
    );
    const response = await request({ evaluators: ["ragas", "deepeval"] });
    const report = await response.json();
    expect(response.status).toBe(200);
    expect(mocks.generate).toHaveBeenCalledOnce();
    expect(mocks.reserve).toHaveBeenCalledOnce();
    const samples = mocks.fetch.mock.calls
      .slice(1)
      .map(([, options]) => JSON.parse(options.body));
    expect(samples).toHaveLength(2);
    expect(samples[0].response).toBe(samples[1].response);
    expect(samples[0].retrieved_contexts).toEqual(
      samples[1].retrieved_contexts,
    );
    expect(report.evaluations.ragas.metrics.faithfulness).toBe(0.8);
    expect(report.evaluations.deepeval.metrics.faithfulness).toBe(0.6);
    expect(report.evaluations.deepeval.reasons.faithfulness).toContain(
      "afirmación",
    );
    expect(report.retrieved_contexts).toEqual(samples[0].retrieved_contexts);
  });
  it("preserves RAGAS scores when DeepEval fails", async () => {
    mocks.fetch.mockImplementation(
      async (url: string, options?: RequestInit) => {
        if (url.endsWith("/health"))
          return Response.json({
            configured: true,
            evaluators: ["ragas", "deepeval"],
          });
        if (JSON.parse(options!.body as string).framework === "deepeval")
          throw new Error("network");
        return Response.json(score);
      },
    );
    const report = await (
      await request({ evaluators: ["ragas", "deepeval"] })
    ).json();
    expect(report.status).toBe("partial");
    expect(report.evaluations.ragas.status).toBe("evaluated");
    expect(report.evaluations.deepeval.status).toBe("error");
    expect(report.evaluations.deepeval.metrics.faithfulness).toBeNull();
    expect(report.response).toContain("Respuesta");
  });
  it("rejects unavailable or invalid evaluators before spending quota", async () => {
    mocks.fetch.mockResolvedValue(
      Response.json({ configured: true, evaluators: ["ragas"] }),
    );
    expect((await request({ evaluators: ["deepeval"] })).status).toBe(503);
    expect((await request({ evaluators: ["unknown"] })).status).toBe(400);
    expect(mocks.reserve).not.toHaveBeenCalled();
  });
  it("rejects foreign snapshot sources and duplicate IDs", async () => {
    mocks.chunks.mockResolvedValue({ data: [], error: null });
    expect((await request()).status).toBe(400);
    expect((await request({ sources: [{ id }, { id }] })).status).toBe(400);
    expect(mocks.reserve).not.toHaveBeenCalled();
  });
  it("checks service configuration before generating a paid answer", async () => {
    mocks.fetch.mockResolvedValue(Response.json({ configured: false }));
    const response = await request();
    expect(response.status).toBe(503);
    expect((await response.json()).error).toContain("OPENAI_API_KEY");
    expect(mocks.generate).not.toHaveBeenCalled();
    expect(mocks.reserve).not.toHaveBeenCalled();
  });
  it("retains a completed answer on service failure and never turns missing scores into zero", async () => {
    mocks.fetch
      .mockResolvedValueOnce(Response.json({ configured: true }))
      .mockRejectedValueOnce(new Error("network"));
    const report = await (await request()).json();
    expect(report.response).toContain("Respuesta");
    expect(report.status).toBe("error");
    expect(report.metrics.faithfulness).toBeNull();
    expect(report.errors.service).toBeTruthy();
  });
  it("preserves partial metric failures", async () => {
    mocks.fetch
      .mockResolvedValueOnce(Response.json({ configured: true }))
      .mockResolvedValueOnce(
        Response.json({
          ...score,
          metrics: { ...score.metrics, faithfulness: null },
          errors: { faithfulness: "Tiempo agotado" },
        }),
      );
    const report = await (await request()).json();
    expect(report.status).toBe("partial");
    expect(report.metrics.faithfulness).toBeNull();
    expect(report.metrics.answer_relevancy).toBe(0.7);
  });
  it("rejects anonymous and cross-origin requests", async () => {
    const { HttpError } = await import("@/lib/http");
    mocks.auth.mockRejectedValue(new HttpError(401, "Iniciá sesión"));
    expect((await request()).status).toBe(401);
    expect((await request({}, "https://other.example")).status).toBe(403);
  });
});
