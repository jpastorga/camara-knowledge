import { afterEach, expect, it, vi } from "vitest";
import { embedQuery } from "@/lib/providers";
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});
function provider(vector: unknown) {
  vi.stubEnv("OPENAI_API_KEY", "fixture-only");
  vi.stubEnv("EMBEDDING_MODEL", "text-embedding-3-small");
  const send = vi.fn(async (_url: unknown, _init?: RequestInit) =>
    Response.json({
      data: [{ embedding: vector }],
      usage: { prompt_tokens: 9, total_tokens: 9 },
    }),
  );
  vi.stubGlobal("fetch", send);
  return send;
}
it("requests compatible OpenAI vectors and records token usage", async () => {
  const send = provider([3, 4, ...Array(766).fill(0)]);
  const result = await embedQuery("SIM Swap");
  expect(send.mock.calls[0][0]).toBe("https://api.openai.com/v1/embeddings");
  expect(JSON.parse(send.mock.calls[0][1]?.body as string)).toEqual({
    model: "text-embedding-3-small",
    input: "SIM Swap",
    dimensions: 768,
    encoding_format: "float",
  });
  expect(result.vector.slice(0, 2)).toEqual([0.6, 0.8]);
  expect(result.usage).toMatchObject({
    model: "text-embedding-3-small",
    dimensions: 768,
    prompt_tokens: 9,
    total_tokens: 9,
  });
});
it.each([
  [[1, 2]],
  [Array(768).fill(0)],
  [Array(768).fill(Number.MAX_VALUE)],
  [["bad", ...Array(767).fill(0)]],
])("rejects malformed OpenAI embeddings", async (vector) => {
  provider(vector);
  await expect(embedQuery("SIM Swap")).rejects.toThrow();
});
