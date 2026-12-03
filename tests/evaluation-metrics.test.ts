import { describe, expect, it } from "vitest";
import { retrievalMetrics } from "@/lib/evaluation-metrics";
import { execFileSync } from "node:child_process";

describe("retrieval metrics from shared human judgments", () => {
  it("uses all known relevant passages for recall and graded gains for nDCG", () => {
    const result = retrievalMetrics(["a", "b", "c"], {
      a: 0,
      b: 1,
      c: 2,
      d: 2,
    });
    expect(result?.recall_at_5).toBeCloseTo(2 / 3);
    expect(result?.mrr_at_10).toBe(0.5);
    expect(result?.precision_at_5).toBeCloseTo(2 / 5);
    expect(result?.hit_rate_at_5).toBe(1);
    expect(result?.map_at_10).toBeCloseTo((1 / 2 + 2 / 3) / 3);
    const expected =
      (1 / Math.log2(3) + 3 / Math.log2(4)) /
      (3 + 3 / Math.log2(3) + 1 / Math.log2(4));
    expect(result?.ndcg_at_10).toBeCloseTo(expected);
  });

  it("does not invent values with incomplete judgments or no known relevant passage", () => {
    expect(retrievalMetrics(["a", "b"], { a: 2 })).toBeNull();
    expect(retrievalMetrics(["a"], { a: 0 })).toBeNull();
    expect(retrievalMetrics(["a"], { a: Number.NaN })).toBeNull();
  });

  it("deduplicates passages and cuts reciprocal rank at ten", () => {
    const ids = Array.from({ length: 11 }, (_, i) => String(i));
    const judgments = Object.fromEntries(
      ids.map((id, i) => [id, i === 10 ? 2 : 0]),
    );
    expect(retrievalMetrics(ids, judgments)).toEqual({
      precision_at_5: 0,
      recall_at_5: 0,
      hit_rate_at_5: 0,
      mrr_at_10: 0,
      map_at_10: 0,
      ndcg_at_10: 0,
    });
    expect(retrievalMetrics(["a", "a", "b"], { a: 0, b: 2 })?.mrr_at_10).toBe(
      0.5,
    );
  });
  it("matches Python for short rankings, duplicates, cutoff and missing relevant chunks", () => {
    const cases = [
      { ranking: ["a", "b"], judgments: { a: 2 } },
      { ranking: ["a"], judgments: { a: 3 } },
      { ranking: ["a", "b", "b", "c"], judgments: { a: 0, b: 1, c: 2, d: 2 } },
      { ranking: [], judgments: { a: 2 } },
      { ranking: ["a"], judgments: { a: 0 } },
      {
        ranking: Array.from({ length: 12 }, (_, i) => String(i)),
        judgments: Object.fromEntries(
          Array.from({ length: 12 }, (_, i) => [String(i), 2]),
        ),
      },
      {
        ranking: Array.from({ length: 11 }, (_, i) => String(i)),
        judgments: Object.fromEntries(
          Array.from({ length: 11 }, (_, i) => [String(i), i === 10 ? 2 : 0]),
        ),
      },
    ];
    const python = JSON.parse(
      execFileSync(
        "python3",
        [
          "-c",
          "import json,sys; from scripts.camara.metrics import metrics; rows=[metrics(c['ranking'],c['judgments']) for c in json.load(sys.stdin)]; [r.update(mrr_at_10=r.pop('mrr')) for r in rows]; print(json.dumps(rows))",
        ],
        { input: JSON.stringify(cases), encoding: "utf8" },
      ),
    );
    cases.forEach((c, index) => {
      const result = retrievalMetrics(c.ranking, c.judgments);
      if (!result)
        expect(Object.values(python[index]).every((x) => x === null)).toBe(
          true,
        );
      else
        for (const [key, value] of Object.entries(result))
          expect(value).toBeCloseTo(python[index][key], 12);
    });
    expect(
      retrievalMetrics(cases[5].ranking, cases[5].judgments)?.map_at_10,
    ).toBeCloseTo(10 / 12);
  });
});
