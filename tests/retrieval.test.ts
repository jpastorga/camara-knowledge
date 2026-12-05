import { describe, expect, it } from "vitest";
import { rrf, applyReranking, rerankDocument } from "@/lib/ranking";
import { Source } from "@/lib/types";
import { parseEvents, CitationFilter } from "@/lib/stream";
const hit = (id: string, score = 1): Source => ({
  id,
  score,
  api: "SIMSwap",
  version: "1",
  title: "Check",
  content: "body",
  source_url: "https://github.com/camaraproject/SIMSwap/blob/abc/test.yaml",
});
describe("hybrid retrieval", () => {
  it("fuses duplicate hits with one-based RRF and stable ties", () => {
    const results = rrf([hit("b"), hit("a")], [hit("a"), hit("c")]);
    expect(results.map((x) => x.id)).toEqual(["a", "b", "c"]);
    expect(results[0].score).toBeCloseTo(1 / 62 + 1 / 61);
    expect(results[0].hybrid_rank).toBe(1);
  });
  it("retains original IDs, filters and ranks when reranking", () => {
    const results = applyReranking(
      [hit("a"), hit("b")],
      [
        { index: 1, relevance_score: 0.9 },
        { index: 0, relevance_score: 0.3 },
      ],
    );
    expect(results[0]).toMatchObject({
      id: "b",
      api: "SIMSwap",
      version: "1",
      rerank_score: 0.9,
    });
  });
  it("rejects invented or duplicate provider indices instead of silently citing another source", () => {
    expect(() =>
      applyReranking([hit("a")], [{ index: 7, relevance_score: 0.9 }]),
    ).toThrow();
    expect(() =>
      applyReranking(
        [hit("a")],
        [
          { index: 0, relevance_score: 0.9 },
          { index: 0, relevance_score: 0.5 },
        ],
      ),
    ).toThrow();
  });
  it("serializes the same rerank document as the offline evaluator", () =>
    expect(rerankDocument(hit("a"))).toBe(
      "API: SIMSwap\nVersion: 1\nTitle: Check\n\nbody",
    ));
});
describe("stream integrity", () => {
  it("parses fragmented UTF-8 and SSE frames without losing deltas", async () => {
    const bytes = new TextEncoder().encode(
      'event: response.output_text.delta\ndata: {"delta":"verificación"}\n\ndata: [DONE]\n\n',
    );
    const stream = new ReadableStream<Uint8Array>({
      start(c) {
        for (let i = 0; i < bytes.length; i += 3)
          c.enqueue(bytes.slice(i, i + 3));
        c.close();
      },
    });
    const events = [];
    for await (const event of parseEvents(stream)) events.push(event);
    expect(events).toEqual([{ delta: "verificación" }]);
  });
  it("checks citations even when split across model packets", () => {
    const filter = new CitationFilter(2);
    const output =
      filter.push("Ver [") +
      filter.push("1] y [9") +
      filter.push("].") +
      filter.finish();
    expect(output).toBe("Ver [1] y [referencia no disponible].");
  });
});
