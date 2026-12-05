import { afterEach, describe, it, expect, vi } from "vitest";
import { generateAnswer } from "@/lib/providers";
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});
describe("paid generation history budget", () => {
  it("bounds stored history before sending it to a paid model", async () => {
    vi.stubEnv("OPENCODE_API_KEY", "fixture-only");
    const body =
      'data: {"type":"response.completed","response":{"usage":{}}}\n\n';
    const send = vi.fn(
      async (_input: unknown, _init?: RequestInit) =>
        new Response(body, {
          headers: { "Content-Type": "text/event-stream" },
        }),
    );
    vi.stubGlobal("fetch", send);
    const history = Array.from({ length: 6 }, () => ({
      role: "assistant",
      content: "x".repeat(100000),
    }));
    for await (const event of generateAnswer(
      "Current question",
      [],
      history,
      new AbortController().signal,
    )) {
      void event;
    }
    const input = JSON.parse(send.mock.calls[0][1]?.body as string).input;
    expect(
      input.slice(0, -1).reduce((n: number, m: any) => n + m.content.length, 0),
    ).toBeLessThanOrEqual(12000);
    expect(input.at(-1).content).toContain("Current question");
  });
});
