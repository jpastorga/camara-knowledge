import { describe, expect, it, vi, beforeEach } from "vitest";
vi.mock("server-only", () => ({}));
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
import { POST as prepare } from "@/app/api/prepare/route";
import { GET as catalog } from "@/app/api/catalog/route";
import { checkOrigin } from "@/lib/http";
describe("request origin validation", () => {
  it.each(["localhost:3000", "127.0.0.1:3000"])(
    "accepts same-origin requests to %s when Next.js uses an internal hostname",
    (host) => {
      const request = new Request("http://localhost:3000/api/search", {
        method: "POST",
        headers: { host, origin: `http://${host}` },
      });
      expect(() => checkOrigin(request)).not.toThrow();
    },
  );
  it.each([
    "https://other.example",
    "http://127.0.0.1:3001",
    "https://127.0.0.1:3000",
    "null",
  ])("rejects the different origin %s", (origin) => {
    const request = new Request("http://localhost:3000/api/search", {
      method: "POST",
      headers: { host: "127.0.0.1:3000", origin },
    });
    expect(() => checkOrigin(request)).toThrow("Origen no permitido.");
  });
  it("does not trust a forwarded host to authorize an external origin", () => {
    const request = new Request("http://localhost:3000/api/search", {
      method: "POST",
      headers: {
        host: "127.0.0.1:3000",
        origin: "https://other.example",
        "x-forwarded-host": "other.example",
        "x-forwarded-proto": "https",
      },
    });
    expect(() => checkOrigin(request)).toThrow("Origen no permitido.");
  });
});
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
  it("rejects anonymous query preparation before calling the provider", async () => {
    const send = vi.fn();
    vi.stubGlobal("fetch", send);
    const response = await prepare(
      new Request("http://localhost/api/prepare", {
        method: "POST",
        body: JSON.stringify({ query: "SIM Swap" }),
      }),
    );
    expect(response.status).toBe(401);
    expect(send).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });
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
