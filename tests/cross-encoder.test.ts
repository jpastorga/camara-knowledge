import { afterEach, expect, it, vi } from "vitest";
import { rerankCrossEncoder } from "@/lib/cross-encoder";
import type { Source } from "@/lib/types";
const hits: Source[] = ["a", "b"].map((id) => ({
  id,
  api: "sim-swap",
  version: "1",
  title: id,
  content: "evidence",
  source_url: "https://github.com/camaraproject/SimSwap",
  score: 1,
}));
const payload = {
  results: [
    { index: 1, relevance_score: 2 },
    { index: 0, relevance_score: -3 },
  ],
  model: "fixture",
  revision: "abc",
  device: "cpu",
  max_length: 8192,
  truncated_pairs: [0],
  candidate_count: 2,
  inference_ms: 10,
};
afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});
it("keeps scores and evidence and sends credentials only to the server-configured endpoint", async () => {
  vi.stubEnv("CROSS_ENCODER_SERVICE_URL", "http://127.0.0.1:8001");
  vi.stubEnv("CROSS_ENCODER_SERVICE_TOKEN", "fixture-token");
  const send = vi.fn(async () => Response.json(payload));
  vi.stubGlobal("fetch", send);
  const result = await rerankCrossEncoder("q", hits);
  expect(result.sources.map((x) => x.id)).toEqual(["b", "a"]);
  expect(result.sources[1].rerank_score).toBe(-3);
  expect(result.usage).toMatchObject({
    model: "fixture",
    truncated_pairs: [0],
    candidate_count: 2,
  });
  expect(JSON.stringify(result)).not.toContain("fixture-token");
  const [url, request] = send.mock.calls[0] as unknown as [string, RequestInit];
  expect(url).toBe("http://127.0.0.1:8001/rerank");
  expect(request.headers).toMatchObject({
    Authorization: "Bearer fixture-token",
  });
  expect(JSON.parse(request.body as string).documents[0]).toContain(
    "API: sim-swap",
  );
});
it.each([
  {
    ...payload,
    results: [
      { index: 0, relevance_score: 1 },
      { index: 0, relevance_score: 0 },
    ],
  },
  {
    ...payload,
    results: [
      { index: 9, relevance_score: 1 },
      { index: 0, relevance_score: 0 },
    ],
  },
  { ...payload, results: [{ index: 0, relevance_score: 1 }] },
  { ...payload, candidate_count: 3 },
  { ...payload, truncated_pairs: [3] },
  {
    ...payload,
    results: [
      { index: 0, relevance_score: -5 },
      { index: 1, relevance_score: 3 },
    ],
  },
])("rejects invalid rankings rather than mixing sources", async (value) => {
  vi.stubEnv("CROSS_ENCODER_SERVICE_URL", "http://127.0.0.1:8001");
  vi.stubEnv("CROSS_ENCODER_SERVICE_TOKEN", "token");
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => Response.json(value)),
  );
  await expect(rerankCrossEncoder("q", hits)).rejects.toThrow();
});
it("does not call an unconfigured service or spend a request on no candidates", async () => {
  const send = vi.fn();
  vi.stubGlobal("fetch", send);
  vi.stubEnv("CROSS_ENCODER_SERVICE_URL", "");
  expect((await rerankCrossEncoder("q", [])).sources).toEqual([]);
  await expect(rerankCrossEncoder("q", hits)).rejects.toThrow();
  expect(send).not.toHaveBeenCalled();
});
