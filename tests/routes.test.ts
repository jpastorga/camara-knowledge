import { describe, expect, it, vi, beforeEach } from "vitest";
const auth = vi.hoisted(() => ({ getUser: vi.fn() }));
const members = vi.hoisted(() => ({ result: { data: null, error: null } }));
vi.mock("@/lib/supabase/server", () => ({
  serverClient: async () => ({
    auth,
    from: () => ({
      select: () => ({
        eq: () => ({ maybeSingle: async () => members.result }),
      }),
    }),
  }),
}));
import { POST as search } from "@/app/api/search/route";
import { POST as chat } from "@/app/api/chat/route";
import { GET as catalog } from "@/app/api/catalog/route";
describe("private API boundary", () => {
  beforeEach(() =>
    auth.getUser.mockResolvedValue({ data: { user: null }, error: null }),
  );
  it("rejects anonymous search before touching corpus or providers", async () =>
    expect(
      (
        await search(
          new Request("http://localhost/api/search", {
            method: "POST",
            body: JSON.stringify({ query: "SIM Swap" }),
          }),
        )
      ).status,
    ).toBe(401));
  it("rejects authenticated accounts without an invitation", async () => {
    auth.getUser.mockResolvedValue({
      data: { user: { id: "uninvited" } },
      error: null,
    });
    expect(
      (await catalog(new Request("http://localhost/api/catalog"))).status,
    ).toBe(403);
  });
  it("rejects anonymous chat", async () =>
    expect(
      (
        await chat(
          new Request("http://localhost/api/chat", {
            method: "POST",
            body: "{}",
          }),
        )
      ).status,
    ).toBe(401));
  it("rejects anonymous catalog", async () =>
    expect(
      (await catalog(new Request("http://localhost/api/catalog"))).status,
    ).toBe(401));
  it("rejects cross-origin state changes", async () =>
    expect(
      (
        await search(
          new Request("http://localhost/api/search", {
            method: "POST",
            headers: { origin: "https://other.example" },
            body: "{}",
          }),
        )
      ).status,
    ).toBe(403));
});
