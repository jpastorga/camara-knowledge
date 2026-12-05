import { afterEach, expect, it, vi } from "vitest";
import { rerank } from "@/lib/providers";
const hits = ["a", "b"].map((id) => ({
  id,
  api: "sim-swap",
  version: "1",
  title: id,
  content: "Check SIM",
  source_url: "https://github.com/camaraproject/SimSwap",
  score: 1,
}));
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});
function response(indices: number[]) {
  vi.stubEnv("OPENCODE_API_KEY", "fixture-only");
  const send = vi.fn(async () =>
    Response.json({
      status: "completed",
      output: [
        {
          type: "message",
          content: [{ type: "output_text", text: JSON.stringify({ indices }) }],
        },
      ],
      usage: { input_tokens: 42 },
    }),
  );
  vi.stubGlobal("fetch", send);
  return send;
}
it("ranks original evidence using only the OpenCode credential", async () => {
  const send = response([1, 0]);
  const result = await rerank("SIM Swap", hits);
  expect(result.sources.map((s) => s.id)).toEqual(["b", "a"]);
  expect(result.sources[0].content).toBe(hits[1].content);
  expect(send.mock.calls[0]).toBeDefined();
  expect(result.usage).toMatchObject({ input_tokens: 42 });
});
it.each([[[1, 1]], [[2, 0]], [[0]]])(
  "rejects invalid or incomplete ranking %j",
  async (indices) => {
    response(indices);
    await expect(rerank("SIM Swap", hits)).rejects.toThrow();
  },
);
it("does not call a provider for empty results", async () => {
  const send = response([]);
  expect((await rerank("SIM Swap", [])).sources).toEqual([]);
  expect(send).not.toHaveBeenCalled();
});
