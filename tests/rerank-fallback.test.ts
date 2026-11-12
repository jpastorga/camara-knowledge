import { beforeEach, describe, it, expect, vi } from "vitest";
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
        embedding_model: "gemini-embedding-001",
        embedding_dimensions: 768,
      },
      error: null,
    }),
  };
  const rpc = vi.fn(async () => ({ data: hits, error: null }));
  return { from: () => chain, rpc } as any;
}
describe("reranking boundary", () => {
  beforeEach(() => {
    vi.resetAllMocks();
    providers.embedQuery.mockResolvedValue({
      vector: Array(768).fill(0),
      usage: {},
    });
  });
  it("returns hybrid sources and explicit warning when Cohere fails", async () => {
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
});
