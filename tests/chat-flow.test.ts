import { afterEach, beforeEach, describe, it, expect, vi } from "vitest";
const mocks = vi.hoisted(() => ({
  retrieve: vi.fn(),
  generate: vi.fn(),
  prepare: vi.fn(),
  reserve: vi.fn(),
  persist: vi.fn(),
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
vi.mock("@/lib/supabase/assistant-messages", () => ({
  storeAssistantMessage: mocks.persist,
}));
vi.mock("@/lib/retrieval", async (original) => {
  const value = await original<typeof import("@/lib/retrieval")>();
  return { ...value, retrieve: mocks.retrieve };
});
vi.mock("@/lib/providers", () => ({
  generateAnswer: mocks.generate,
  prepareRetrievalQuery: mocks.prepare,
}));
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
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
  });
  beforeEach(() => {
    vi.clearAllMocks();
    mocks.writes.length = 0;
    mocks.persist.mockImplementation(async (_userId, row) => {
      mocks.writes.push({ ...row, role: "assistant" });
    });
    mocks.retrieve.mockResolvedValue(structuredClone(evidence));
    mocks.prepare.mockResolvedValue({
      query: "SIM Swap authentication flow",
      usage: { input_tokens: 8 },
    });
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
    expect(mocks.persist).toHaveBeenCalledWith(
      "user-1",
      expect.objectContaining({
        conversation_id: "11111111-1111-4111-8111-111111111111",
      }),
    );
  });
  it("retrieves with the prepared English query while preserving the original user question", async () => {
    mocks.generate.mockImplementation(async function* () {
      yield { type: "delta", text: "Answer [1]" };
    });
    const { events } = await request();
    expect(mocks.retrieve.mock.calls[0][1]).toBe(
      "SIM Swap authentication flow",
    );
    expect(mocks.generate.mock.calls[0][0]).toBe("SIM Swap");
    expect(mocks.writes[0].content).toBe("SIM Swap");
    expect(events[0].result.retrieval_query).toBe(
      "SIM Swap authentication flow",
    );
    expect(mocks.writes[1].usage.query_preparation).toMatchObject({
      input_tokens: 8,
    });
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
  it("traces the completed stream and its final answer with the request ID", async () => {
    vi.stubEnv("RAG_LOG_LEVEL", "full");
    const output = vi.spyOn(console, "info").mockImplementation(() => {});
    mocks.generate.mockImplementation(async function* () {
      await Promise.resolve();
      yield { type: "delta", text: "Answer [1]" };
    });
    const { response, events } = await request();
    const records = output.mock.calls.map(([line]) =>
      JSON.parse(line.slice(6)),
    );
    expect(
      records.every(
        (row) => row.trace_id === response.headers.get("X-RAG-Trace-ID"),
      ),
    ).toBe(true);
    expect(
      records.find((row) => row.event === "chat.complete").data.answer,
    ).toBe("Answer [1]");
    expect(
      records.find((row) => row.event === "query.prepared").data
        .retrieval_query,
    ).toBe("SIM Swap authentication flow");
    expect(events.at(-1).type).toBe("done");
  });
});
