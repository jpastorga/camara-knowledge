import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
vi.mock("server-only", () => ({}));
import { storeAssistantMessage } from "@/lib/supabase/assistant-messages";
const owner = "44444444-4444-4444-8444-444444444444";
const message = {
  conversation_id: "77777777-7777-4777-8777-777777777777",
  content: "Server-generated answer",
  sources: [{ title: "Evidence" }],
  usage: { output_tokens: 5 },
};
describe("server assistant persistence", () => {
  beforeEach(() => {
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "https://database.example.test");
    vi.stubEnv("SUPABASE_SECRET_KEY", "test-server-secret");
  });
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
  });
  it("writes through the privileged owner-checked RPC with the verified user identity", async () => {
    const fetch = vi.fn().mockResolvedValue(
      new Response("null", {
        status: 200,
        headers: { "content-type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetch);
    await storeAssistantMessage(owner, message);
    const [url, init] = fetch.mock.calls[0];
    expect(String(url)).toBe(
      "https://database.example.test/rest/v1/rpc/ck_store_assistant_message",
    );
    expect(new Headers(init.headers).get("apikey")).toBe("test-server-secret");
    expect(JSON.parse(init.body)).toEqual({
      p_user: owner,
      p_conversation: message.conversation_id,
      p_content: message.content,
      p_sources: message.sources,
      p_usage: message.usage,
    });
  });
  it("propagates rejected ownership or revoked membership instead of accepting the answer", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          new Response(
            JSON.stringify({ message: "unauthorized", code: "P0001" }),
            { status: 403, headers: { "content-type": "application/json" } },
          ),
        ),
    );
    await expect(storeAssistantMessage(owner, message)).rejects.toMatchObject({
      message: "unauthorized",
    });
  });
  it("fails before a request when the server secret is absent", async () => {
    vi.stubEnv("SUPABASE_SECRET_KEY", "");
    const fetch = vi.fn();
    vi.stubGlobal("fetch", fetch);
    await expect(storeAssistantMessage(owner, message)).rejects.toThrow(
      "SUPABASE_SECRET_KEY",
    );
    expect(fetch).not.toHaveBeenCalled();
  });
});
