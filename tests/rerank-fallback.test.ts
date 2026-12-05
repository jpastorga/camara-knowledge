import { afterEach, beforeEach, describe, it, expect, vi } from "vitest";
const providers = vi.hoisted(() => ({ embedQuery: vi.fn(), rerank: vi.fn() }));
vi.mock("@/lib/providers", () => providers);
import { retrieve } from "@/lib/retrieval";
const snapshot = "11111111-1111-4111-8111-111111111111";
const source = (id: string) => ({
  id,
  api: "sim-swap",
  version: "1",
  title: "Check",
  content: "SIM check",
  source_url: "https://github.com/camaraproject/SimSwap/blob/abc/spec.yaml",
  score: 1,
});
function database(
  hits = Array.from({ length: 40 }, (_, i) =>
    source(String(i).padStart(2, "0")),
  ),
) {
  const chain: any = {
    select: () => chain,
    eq: () => chain,
    order: () => chain,
    limit: () => chain,
    maybeSingle: async () => ({
      data: {
        id: snapshot,
        embedding_model: "text-embedding-3-small",
        embedding_dimensions: 768,
      },
      error: null,
    }),
  };
  const rpc = vi.fn(async () => ({ data: hits, error: null }));
  return { from: () => chain, rpc } as any;
}
describe("reranking boundary", () => {
  afterEach(() => vi.unstubAllEnvs());
  beforeEach(() => {
    vi.resetAllMocks();
    providers.embedQuery.mockResolvedValue({
      vector: Array(768).fill(0),
      usage: {},
    });
  });
  it("returns hybrid sources and explicit warning when OpenCode reranking fails", async () => {
    providers.rerank.mockRejectedValue(new Error("Provider unavailable"));
    const db = database();
    const result = await retrieve(db, "SIM Swap", "rerank", {
      snapshot,
      api: "sim-swap",
      version: "1",
    });
    expect(result.rerank_applied).toBe(false);
    expect(result.warning).toContain("Reranking no disponible");
    expect(result.sources).toHaveLength(10);
    expect(providers.rerank.mock.calls[0][1]).toHaveLength(30);
    expect(
      db.rpc.mock.calls.every(
        (call: any) =>
          call[1].p_api === "sim-swap" && call[1].p_version === "1",
      ),
    ).toBe(true);
  });
  it("passes through reranker evidence and usage on success", async () => {
    providers.rerank.mockImplementation(
      async (_query: string, hits: any[]) => ({
        sources: [{ ...hits[9], score: 0.95, rerank_score: 0.95 }],
        usage: { cost_usd: null },
      }),
    );
    const result = await retrieve(database(), "SIM Swap", "rerank", {
      snapshot,
    });
    expect(result.rerank_applied).toBe(true);
    expect(result.sources[0].id).toBe("09");
    expect(result.sources[0].hybrid_rank).toBe(10);
  });
  it("does not spend a reranking request on an empty candidate set", async () => {
    const result = await retrieve(database([]), "unknown", "rerank", {
      snapshot,
    });
    expect(result.sources).toEqual([]);
    expect(providers.rerank).not.toHaveBeenCalled();
    expect(result.rerank_applied).toBe(false);
  });
  it("filters only BM25 while embeddings and reranking see the full query", async () => {
    vi.stubEnv("BM25_REMOVE_STOPWORDS", "true");
    providers.rerank.mockImplementation(async (_query, hits) => ({
      sources: hits.slice(0, 10),
      usage: {},
    }));
    const db = database();
    const query = "The tenureDate is not optional in POST /check-tenure 0.3.0";
    const result = await retrieve(db, query, "rerank", { snapshot });
    expect(db.rpc).toHaveBeenCalledWith(
      "ck_search_bm25",
      expect.objectContaining({
        p_query: "tenuredate not optional in post check tenure 0 3 0",
      }),
    );
    expect(providers.embedQuery).toHaveBeenCalledWith(query);
    expect(providers.rerank.mock.calls[0][0]).toBe(query);
    expect(result.usage.bm25_preprocessing).toMatchObject({
      enabled: true,
      removed_terms: ["the", "is"],
    });
  });
  it("keeps query text out of usage metadata logged in summary mode", async () => {
    const result = await retrieve(database(), "private query content", "bm25", {
      snapshot,
    });
    expect(JSON.stringify(result.usage)).not.toContain("private query content");
    expect(result.usage.bm25_preprocessing).toMatchObject({ enabled: false });
  });
  it("allows semantic candidates when BM25 has only stopwords", async () => {
    vi.stubEnv("BM25_REMOVE_STOPWORDS", "true");
    const db = database();
    const result = await retrieve(db, "the of is", "hybrid", { snapshot });
    expect(db.rpc.mock.calls.map((call: any) => call[0])).toEqual([
      "ck_search_dense",
    ]);
    expect(result.sources).toHaveLength(10);
    const lexical = await retrieve(database(), "the of is", "bm25", {
      snapshot,
    });
    expect(lexical.sources).toEqual([]);
  });
});
