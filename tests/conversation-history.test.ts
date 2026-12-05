import { beforeEach, describe, it, expect, vi } from "vitest";
const state = vi.hoisted(() => ({ filter: "" }));
const rows = Array.from({ length: 205 }, (_, i) => ({
  id: `00000000-0000-4000-8000-${String(i).padStart(12, "0")}`,
  role: "user",
  content: String(i),
  created_at: new Date(i * 1000).toISOString(),
  sources: [],
}));
vi.mock("@/lib/http", () => {
  class HttpError extends Error {
    constructor(
      public status: number,
      message: string,
    ) {
      super(message);
    }
  }
  return {
    authenticated: async () => ({
      db: {
        from: (_table: string) => {
          let ascending = true;
          let filter = "";
          const chain: any = {
            select: () => chain,
            eq: () => chain,
            maybeSingle: async () => ({ data: { id: "found" }, error: null }),
            order: (_field: string, options: { ascending: boolean }) => {
              ascending = options.ascending;
              return chain;
            },
            or: (value: string) => {
              filter = value;
              state.filter = value;
              return chain;
            },
            limit: async (n: number) => {
              let selected = [...rows];
              if (filter) {
                const time = filter.split("created_at.lt.")[1].split(",")[0];
                const id = filter.split("id.lt.")[1].split(")")[0];
                selected = selected.filter(
                  (row) =>
                    row.created_at < time ||
                    (row.created_at === time && row.id < id),
                );
              }
              return {
                data: (ascending ? selected : selected.reverse()).slice(0, n),
                error: null,
              };
            },
          };
          return chain;
        },
      },
    }),
    failure: (error: any) =>
      Response.json({ error: error.message }, { status: error.status ?? 500 }),
    HttpError,
  };
});
import { GET } from "@/app/api/conversations/[id]/route";
const params = {
  params: Promise.resolve({ id: "11111111-1111-4111-8111-111111111111" }),
};
describe("long conversations", () => {
  beforeEach(() => {
    state.filter = "";
  });
  it("returns the latest 200 messages in chronological order", async () => {
    const response = await GET(
      new Request("http://localhost/api/conversations/test"),
      params,
    );
    const result = await response.json();
    expect(result.messages).toHaveLength(200);
    expect(result.messages[0].content).toBe("5");
    expect(result.messages.at(-1).content).toBe("204");
    expect(result.next_cursor).toBeTypeOf("string");
  });
  it("loads remaining older messages without repeats", async () => {
    const first = await (
      await GET(new Request("http://localhost/api/conversations/test"), params)
    ).json();
    const second = await (
      await GET(
        new Request(
          "http://localhost/api/conversations/test?cursor=" + first.next_cursor,
        ),
        params,
      )
    ).json();
    expect(second.messages.map((x: any) => x.content)).toEqual([
      "0",
      "1",
      "2",
      "3",
      "4",
    ]);
    expect(second.next_cursor).toBeNull();
    expect(state.filter).toContain("created_at.lt.");
  });
  it("rejects malformed cursors before executing a message query", async () => {
    const response = await GET(
      new Request("http://localhost/api/conversations/test?cursor=invalid"),
      params,
    );
    expect(response.status).toBe(400);
    expect(state.filter).toBe("");
  });
});
