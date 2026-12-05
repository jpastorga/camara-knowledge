import { execFileSync } from "node:child_process";
import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import type { Source } from "@/lib/types";
const fixtures: {
  tokens: { text: string; expected: string[] }[];
  rrf: {
    lexical: Source[];
    semantic: Source[];
    expected_ids: string[];
    expected_scores: number[];
  }[];
  rerank: {
    documents: Source[];
    indices: number[];
    expected_ids: string[];
    expected_documents: string[];
    count: number;
    expected_instructions: string;
  };
  metrics: {
    ranking: string[];
    judgments: Record<string, number>;
    expected: Record<string, number>;
  }[];
} = JSON.parse(
  readFileSync(
    new URL("./fixtures/retrieval-parity.json", import.meta.url),
    "utf8",
  ),
);
import {
  rrf,
  rerankDocument,
  rerankInstructions,
  applyReranking,
} from "@/lib/ranking";
import { tokenize } from "@/lib/bm25-query";
import { retrievalMetrics } from "@/lib/evaluation-metrics";

describe("shared retrieval contract", () => {
  it("pins tokenizer, fusion, evidence text and rerank mapping to synthetic expectations", () => {
    for (const row of fixtures.tokens)
      expect(tokenize(row.text)).toEqual(row.expected);
    for (const row of fixtures.rrf) {
      const result = rrf(row.lexical, row.semantic);
      expect(result.map((hit) => hit.id)).toEqual(row.expected_ids);
      result.forEach((hit, index) =>
        expect(hit.score).toBeCloseTo(row.expected_scores[index], 14),
      );
    }
    const row = fixtures.rerank;
    expect(row.documents.map(rerankDocument)).toEqual(row.expected_documents);
    expect(rerankInstructions(row.count)).toBe(row.expected_instructions);
    expect(
      applyReranking(
        row.documents,
        row.indices.map((index, rank) => ({
          index,
          relevance_score: 1 / (rank + 1),
        })),
      ).map((hit) => hit.id),
    ).toEqual(row.expected_ids);
    for (const row of fixtures.metrics)
      expect(retrievalMetrics(row.ranking, row.judgments)).toEqual(
        expect.objectContaining(row.expected),
      );
  });
  it.each([
    { index: -1, relevance_score: 0.9 },
    { index: 0.5, relevance_score: 0.9 },
    { index: 0, relevance_score: Number.NaN },
    { index: 0, relevance_score: Number.POSITIVE_INFINITY },
  ])("rejects unsafe rerank mapping %j", (result) => {
    expect(() => applyReranking(fixtures.rerank.documents, [result])).toThrow(
      "Invalid reranker response",
    );
  });
  it("matches Python on the same public fixtures", () => {
    const script = `import json,sys
from scripts.camara.corpus import tokenize
from scripts.camara.retrieval import rrf,rerank_documents,rerank_instructions
from scripts.camara.metrics import metrics
f=json.load(sys.stdin)
result={"tokens":[tokenize(r["text"]) for r in f["tokens"]],"rrf":[rrf(r["lexical"],r["semantic"]) for r in f["rrf"]],"documents":rerank_documents(f["rerank"]["documents"]),"instructions":rerank_instructions(f["rerank"]["count"]),"metrics":[metrics(r["ranking"],r["judgments"]) for r in f["metrics"]]}
print(json.dumps(result))`;
    const result = JSON.parse(
      execFileSync("python3", ["-c", script], {
        input: JSON.stringify(fixtures),
        encoding: "utf8",
      }),
    );
    expect(result.tokens).toEqual(fixtures.tokens.map((row) => row.expected));
    result.rrf.forEach(
      (hits: { id: string; score: number }[], index: number) => {
        expect(hits.map((hit) => hit.id)).toEqual(
          fixtures.rrf[index].expected_ids,
        );
        hits.forEach((hit, rank) =>
          expect(hit.score).toBeCloseTo(
            fixtures.rrf[index].expected_scores[rank],
            14,
          ),
        );
      },
    );
    expect(result.documents).toEqual(fixtures.rerank.expected_documents);
    expect(result.instructions).toBe(fixtures.rerank.expected_instructions);
    result.metrics.forEach((row: Record<string, number>, index: number) => {
      row.mrr_at_10 = row.mrr;
      delete row.mrr;
      const expected = fixtures.metrics[index].expected;
      for (const [key, value] of Object.entries(expected))
        expect(row[key]).toBeCloseTo(value, 14);
    });
  });
});
