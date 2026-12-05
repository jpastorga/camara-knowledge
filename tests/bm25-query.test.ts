import { afterEach, expect, it, vi } from "vitest";
import { execFileSync } from "node:child_process";
import { prepareBm25Query } from "@/lib/bm25-query";

const examples = [
  {
    input:
      "The tenureDate of POST /check-tenure is required in 0.3.0, not optional.",
    output: "tenuredate post check tenure required in 0 3 0 not optional",
    removed: ["the", "of", "is"],
  },
  {
    input: "The isValid of a_be is NOT false without maxAge=24",
    output: "isvalid a_be not false without maxage 24",
    removed: ["the", "of", "is"],
  },
  {
    input: "A an THE of is are was were be been being",
    output: "",
    removed: [
      "a",
      "an",
      "the",
      "of",
      "is",
      "are",
      "was",
      "were",
      "be",
      "been",
      "being",
    ],
  },
  {
    input: "GET /verify maxAge 2.2.0",
    output: "get verify maxage 2 2 0",
    removed: [],
  },
];

afterEach(() => vi.unstubAllEnvs());

it("keeps the original query by default", () => {
  vi.stubEnv("BM25_REMOVE_STOPWORDS", "false");
  expect(prepareBm25Query(examples[0].input).query).toBe(examples[0].input);
  vi.stubEnv("BM25_REMOVE_STOPWORDS", "true");
  expect(prepareBm25Query(examples[0].input).query).toBe(examples[0].output);
});

it("matches Python exactly, preserving technical tokens and negations", () => {
  const actual = examples.map(({ input, output, removed }) => {
    const result = prepareBm25Query(input, true);
    expect(result.query).toBe(output);
    expect(result.removed_terms).toEqual(removed);
    expect(prepareBm25Query(input, false).query).toBe(input);
    return result;
  });
  const python = execFileSync(
    "python3",
    [
      "-c",
      "import json,sys; from scripts.camara.bm25_query import prepare_bm25_query; print(json.dumps([prepare_bm25_query(q, True) for q in json.load(sys.stdin)]))",
    ],
    { input: JSON.stringify(examples.map((x) => x.input)), encoding: "utf8" },
  );
  expect(JSON.parse(python)).toEqual(actual);
});
