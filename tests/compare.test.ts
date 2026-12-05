import { beforeEach, describe, expect, it, vi } from "vitest";
const providers = vi.hoisted(() => ({ embedQuery: vi.fn(), rerank: vi.fn() }));
const ce = vi.hoisted(() => ({ rerankCrossEncoder: vi.fn() }));
vi.mock("@/lib/providers", () => providers);
vi.mock("@/lib/cross-encoder", () => ce);
import { compareRetrieval, retrieve, querySchema } from "@/lib/retrieval";
const snapshot = "11111111-1111-4111-8111-111111111111";
const hits = Array.from({ length: 40 }, (_, i) => ({
  id: String(i).padStart(2, "0"),
  api: "sim-swap",
  version: "1",
  title: "check",
  content: "evidence",
  source_url: "https://github.com/camaraproject/SimSwap",
  score: 1,
}));
function database(failDense = false) {
  const chain: any = {
    select: () => chain,
    eq: () => chain,
    order: () => chain,
    limit: () => chain,
    maybeSingle: vi.fn(async () => ({
      data: {
        id: snapshot,
        embedding_model: "text-embedding-3-small",
        embedding_dimensions: 768,
      },
      error: null,
    })),
  };
  return {
    from: () => chain,
    rpc: vi.fn(async (name: string) =>
      name === "ck_search_dense" && failDense
        ? { data: null, error: new Error("dense failed") }
        : { data: hits, error: null },
    ),
  } as any;
}
beforeEach(() => {
  vi.resetAllMocks();
  providers.embedQuery.mockResolvedValue({
    vector: Array(768).fill(0),
    usage: {},
  });
  for (const mock of [providers.rerank, ce.rerankCrossEncoder])
    mock.mockImplementation(async (_q, rows) => ({
      sources: rows.slice(0, 10),
      usage: { truncated_pairs: [] },
    }));
});
describe("shared candidate comparison", () => {
  it("uses one pair of retrievals and exactly the same 30 candidates for both rerankers", async () => {
    const db = database();
    const result = await compareRetrieval(db, "q", { snapshot });
    expect(db.rpc).toHaveBeenCalledTimes(2);
    expect(providers.embedQuery).toHaveBeenCalledTimes(1);
    expect(Object.keys(result.results)).toHaveLength(5);
    expect(result.errors).toEqual({});
    expect(providers.rerank.mock.calls[0][1]).toHaveLength(30);
    expect(ce.rerankCrossEncoder.mock.calls[0][1]).toEqual(
      providers.rerank.mock.calls[0][1],
    );
  });
  it("keeps successful lexical results when the dense stage fails", async () => {
    const result = await compareRetrieval(database(true), "q", { snapshot });
    expect(result.results.bm25?.sources).toHaveLength(10);
    expect(result.errors.semantic).toBeTruthy();
  });
  it("uses the hybrid fallback if Cross-Encoder fails, while LLM results remain available", async () => {
    ce.rerankCrossEncoder.mockRejectedValue(new Error("unavailable"));
    const result = await compareRetrieval(database(), "q", { snapshot });
    expect(result.results.cross_encoder?.rerank_applied).toBe(false);
    expect(result.results.cross_encoder?.warning).toContain("Cross-Encoder");
    expect(result.results.cross_encoder?.sources).toEqual(
      result.results.hybrid?.sources,
    );
    expect(result.results.rerank?.rerank_applied).toBe(true);
  });
  it("accepts the fifth method in existing chat/search input", () =>
    expect(
      querySchema.parse({ query: "q", method: "cross_encoder" }).method,
    ).toBe("cross_encoder"));
  it("keeps Cross-Encoder truncation visible on successful retrieval", async () => {
    ce.rerankCrossEncoder.mockImplementation(async (_q, rows) => ({
      sources: rows.slice(0, 10),
      usage: { truncated_pairs: [2], max_length: 8192 },
    }));
    const result = await retrieve(database(), "q", "cross_encoder", {
      snapshot,
    });
    expect(result.rerank_applied).toBe(true);
    expect(result.warning).toContain("truncad");
  });
});
