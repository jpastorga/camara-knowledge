import { describe, it, expect } from "vitest";
import { conversationQuery } from "@/lib/retrieval";
describe("conversation retrieval context", () => {
  it("retains the API named earlier for an anaphoric follow-up", () => {
    const result = conversationQuery("¿Qué errores devuelve?", [
      { role: "user", content: "¿Cómo funciona Number Verification?" },
      { role: "assistant", content: "Unverified assistant claims" },
    ]);
    expect(result).toContain("Number Verification");
    expect(result).toContain("¿Qué errores devuelve?");
    expect(result).not.toContain("Unverified assistant claims");
  });
  it("keeps standalone questions intact and bounds retrieval context", () => {
    expect(conversationQuery("SIM Swap", [])).toBe("SIM Swap");
    const question = "x".repeat(1800);
    const result = conversationQuery(question, [
      { role: "user", content: "y".repeat(5000) },
    ]);
    expect(result.startsWith(question)).toBe(true);
    expect(result.length).toBeLessThanOrEqual(2000);
  });
});
