import { afterEach, expect, it, vi } from "vitest";
import { GET } from "@/app/api/health/route";
afterEach(() => vi.unstubAllEnvs());
it("reports the missing server writer key without exposing configured credentials", async () => {
  for (const name of [
    "NEXT_PUBLIC_SUPABASE_URL",
    "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY",
    "OPENCODE_API_KEY",
    "OPENAI_API_KEY",
  ])
    vi.stubEnv(name, "private-fixture-value");
  vi.stubEnv("SUPABASE_SECRET_KEY", "");
  const response = GET();
  const body = await response.json();
  expect(body).toEqual({
    status: "configuration_required",
    missing: ["SUPABASE_SECRET_KEY"],
  });
  expect(JSON.stringify(body)).not.toContain("private-fixture-value");
  expect(response.headers.get("cache-control")).toBe("no-store");
});
