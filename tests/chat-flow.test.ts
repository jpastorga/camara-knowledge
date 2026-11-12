import { beforeEach, describe, it, expect, vi } from "vitest";
const mocks = vi.hoisted(() => ({
  retrieve: vi.fn(),
  generate: vi.fn(),
  reserve: vi.fn(),
  writes: [] as any[],
}));
vi.mock("@/lib/http", () => ({
  checkOrigin: () => {},
  authenticated: async () => ({
    user: { id: "user-1" },
    db: {
      from: (table: string) => ({
        insert: (row: any) => {
          if (table === "ck_messages") {
            mocks.writes.push(row);
            return Promise.resolve({ error: null });
          }
          return {
            select: () => ({
              single: async () => ({
                data: { id: "11111111-1111-4111-8111-111111111111" },
                error: null,
              }),
            }),
          };
        },
      }),
    },
  }),
  reserveQuery: mocks.reserve,
  HttpError: class extends Error {},
  failure: () => Response.json({ error: "failed" }, { status: 500 }),
}));
vi.mock("@/lib/retrieval", async (original) => {
  const value = await original<typeof import("@/lib/retrieval")>();
  return { ...value, retrieve: mocks.retrieve };
});
vi.mock("@/lib/providers", () => ({ generateAnswer: mocks.generate }));
import { POST } from "@/app/api/chat/route";
const evidence = {
  method: "rerank",
  snapshot: "11111111-1111-4111-8111-111111111111",
  sources: [
    {
      id: "source",
      api: "SIMSwap",
      version: "1",
      title: "Check",
      content: "SIM evidence",
      source_url: "https://github.com/camaraproject/SimSwap/blob/abc/spec.yaml",
      score: 0.9,
    },
  ],
  rerank_applied: true,
  timings: { total_ms: 1 },
  usage: {},
};
async function request() {
  const response = await POST(
    new Request("http://localhost/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query: "SIM Swap" }),
    }),
  );
  return {
    response,
    events: (await response.text())
      .trim()
      .split("\n\n")
      .map((frame) => JSON.parse(frame.slice(6))),
  };
}
describe("authenticated chat orchestration", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.writes.length = 0;
    mocks.retrieve.mockResolvedValue(evidence);
  });
  it("streams sources and validated citations, then persists the completed answer", async () => {
    mocks.generate.mockImplementation(async function* () {
      yield { type: "delta", text: "Ver [1] y [" };
      yield { type: "delta", text: "99]." };
      yield { type: "usage", usage: { output_tokens: 10 } };
    });
    const { response, events } = await request();
    expect(response.status).toBe(200);
    expect(events[0].type).toBe("sources");
    expect(events.at(-1).type).toBe("done");
    expect(
      events
        .filter((x) => x.type === "delta")
        .map((x) => x.text)
        .join(""),
    ).toBe("Ver [1] y [referencia no disponible].");
    expect(mocks.writes.map((x) => x.role)).toEqual(["user", "assistant"]);
    expect(mocks.writes[1].content).toBe(
      "Ver [1] y [referencia no disponible].",
    );
    expect(mocks.writes[1].sources).toEqual(evidence.sources);
    expect(mocks.reserve).toHaveBeenCalledOnce();
  });
  it("reports interrupted generation without persisting a completed assistant answer", async () => {
    mocks.generate.mockImplementation(async function* () {
      yield { type: "delta", text: "Partial" };
      throw new Error("provider interrupted");
    });
    const { events } = await request();
    expect(events.at(-1).type).toBe("error");
    expect(events.some((x) => x.type === "done")).toBe(false);
    expect(mocks.writes.map((x) => x.role)).toEqual(["user"]);
  });
  it("abstains without a generation call when retrieval finds no evidence", async () => {
    mocks.retrieve.mockResolvedValue({ ...evidence, sources: [] });
    const { events } = await request();
    expect(mocks.generate).not.toHaveBeenCalled();
    expect(events.find((x) => x.type === "delta").text).toContain(
      "No encontré evidencia",
    );
    expect(mocks.writes[1].role).toBe("assistant");
  });
});
