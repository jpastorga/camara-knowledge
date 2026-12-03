import { describe, expect, it } from "vitest";
import { responseEnvelope, responseText } from "@/lib/provider-responses";

describe("provider response validation", () => {
  it("accepts reasoning items and joins validated output text", () => {
    const data = responseEnvelope.parse({
      status: "completed",
      output: [
        { type: "reasoning", summary: [] },
        { type: "message", content: [{ type: "output_text", text: "answer" }] },
      ],
      usage: { cost: 0.01, output_tokens: 4 },
    });
    expect(responseText(data)).toBe("answer");
  });
  it.each([
    {
      status: "completed",
      output: [
        {
          type: "message",
          content: [{ type: "output_text", text: { bad: true } }],
        },
      ],
    },
    { status: "completed", output: "not an array" },
    { status: "completed", usage: { cost: "unknown" } },
    null,
  ])("rejects malformed provider data", (data) => {
    expect(() => responseEnvelope.parse(data)).toThrow();
  });
});
