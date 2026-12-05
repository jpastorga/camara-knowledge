import { afterEach, expect, it, vi } from "vitest";
import { prepareRetrievalQuery } from "@/lib/providers";
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});
const question = "¿Qué flujo de autenticación utiliza Number Verification?";
function provider(text: string, status = "completed") {
  vi.stubEnv("OPENCODE_API_KEY", "fixture-only");
  const send = vi.fn(async (_url: unknown, _init?: RequestInit) =>
    Response.json({
      status,
      output: [{ type: "message", content: [{ type: "output_text", text }] }],
      usage: { input_tokens: 10 },
    }),
  );
  vi.stubGlobal("fetch", send);
  return send;
}
it("prepares an English retrieval query via OpenCode and records usage", async () => {
  const send = provider("Number Verification authentication flow");
  const result = await prepareRetrievalQuery(question);
  expect(result.query).toBe("Number Verification authentication flow");
  expect(result.usage).toMatchObject({ input_tokens: 10 });
  expect(result.warning).toBeUndefined();
  expect(send.mock.calls[0][0]).toBe(
    "https://opencode.ai/inference/openai/v1/responses",
  );
  expect(JSON.parse(send.mock.calls[0][1]?.body as string).input).toBe(
    question,
  );
});
it.each([
  ["", "completed"],
  ["x".repeat(2001), "completed"],
  ["Number Verification", "incomplete"],
])(
  "preserves original query with a warning for unusable preparation",
  async (text, status) => {
    provider(text, status);
    const result = await prepareRetrievalQuery(question);
    expect(result.query).toBe(question);
    expect(result.warning).toContain("consulta original");
    expect(result.usage).toMatchObject({ input_tokens: 10 });
  },
);
it("preserves original query when the provider is unavailable", async () => {
  vi.stubEnv("OPENCODE_API_KEY", "fixture-only");
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response("", { status: 503 })),
  );
  const result = await prepareRetrievalQuery(question);
  expect(result.query).toBe(question);
  expect(result.warning).toBeTruthy();
});
