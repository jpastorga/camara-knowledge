import { describe, it, expect } from "vitest";
import { readChatStream } from "@/components/stream";
import type { ChatEvent } from "@/lib/types";
describe("browser SSE parser", () => {
  it("handles UTF-8, CRLF boundaries and final frame without separator", async () => {
    const encoded = new TextEncoder().encode(
      'data: {"type":"delta","text":"verificación"}\r\n\r\ndata: {"type":"done","usage":{}}',
    );
    const events: ChatEvent[] = [];
    const stream = new ReadableStream<Uint8Array>({
      start(c) {
        for (let i = 0; i < encoded.length; i++)
          c.enqueue(encoded.slice(i, i + 1));
        c.close();
      },
    });
    await readChatStream(stream, (event) => events.push(event));
    expect(events).toEqual([
      { type: "delta", text: "verificación" },
      { type: "done", usage: {} },
    ]);
  });
  it("cancels the reader when the consumer rejects a server error", async () => {
    let canceled = false;
    const stream = new ReadableStream<Uint8Array>({
      start(c) {
        c.enqueue(
          new TextEncoder().encode(
            'data: {"type":"error","message":"failed"}\n\n',
          ),
        );
      },
      cancel() {
        canceled = true;
      },
    });
    await expect(
      readChatStream(stream, () => {
        throw new Error("failed");
      }),
    ).rejects.toThrow("failed");
    expect(canceled).toBe(true);
  });
});
