import { beforeEach, expect, it, vi } from "vitest";
vi.mock("server-only", () => ({}));
const deps = vi.hoisted(() => ({
  authenticated: vi.fn(),
  reserveQuery: vi.fn(),
  compareRetrieval: vi.fn(),
}));
vi.mock("@/lib/http", async (original) => ({
  ...(await original<typeof import("@/lib/http")>()),
  authenticated: deps.authenticated,
  reserveQuery: deps.reserveQuery,
}));
vi.mock("@/lib/retrieval", async (original) => ({
  ...(await original<typeof import("@/lib/retrieval")>()),
  compareRetrieval: deps.compareRetrieval,
}));
import { POST } from "@/app/api/compare/route";
import { HttpError } from "@/lib/http";
const request = (
  body: unknown = { query: "SIM Swap" },
  origin = "http://localhost",
) =>
  new Request("http://localhost/api/compare", {
    method: "POST",
    headers: { origin },
    body: JSON.stringify(body),
  });
beforeEach(() => {
  vi.resetAllMocks();
  deps.authenticated.mockResolvedValue({ db: {}, user: { id: "user" } });
  deps.reserveQuery.mockResolvedValue(undefined);
  deps.compareRetrieval.mockResolvedValue({ results: {}, errors: {} });
});
it("authenticates and reserves one quota before the shared comparison", async () => {
  const r = await POST(request());
  expect(r.status).toBe(200);
  expect(deps.reserveQuery).toHaveBeenCalledTimes(1);
  expect(deps.compareRetrieval).toHaveBeenCalledTimes(1);
  expect(deps.reserveQuery.mock.invocationCallOrder[0]).toBeLessThan(
    deps.compareRetrieval.mock.invocationCallOrder[0],
  );
  expect(r.headers.get("cache-control")).toBe("private, no-store");
});
it("does not run providers on invalid, foreign-origin, anonymous or quota-exhausted requests", async () => {
  expect((await POST(request({ query: "" }))).status).toBe(400);
  expect(
    (await POST(request({ query: "q" }, "https://other.test"))).status,
  ).toBe(403);
  deps.authenticated.mockRejectedValueOnce(new HttpError(401, "Login"));
  expect((await POST(request())).status).toBe(401);
  deps.reserveQuery.mockRejectedValueOnce(new HttpError(429, "Quota"));
  expect((await POST(request())).status).toBe(429);
  expect(deps.compareRetrieval).not.toHaveBeenCalled();
});
