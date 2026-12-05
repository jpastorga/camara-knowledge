export async function* parseEvents(
  body: ReadableStream<Uint8Array>,
): AsyncGenerator<Record<string, unknown>> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  const parse = (frame: string) => {
    const data = frame
      .split(/\r?\n/)
      .filter((line) => line.startsWith("data:"))
      .map((line) => line.slice(5).trimStart())
      .join("\n");
    if (!data || data === "[DONE]") return undefined;
    return JSON.parse(data) as Record<string, unknown>;
  };
  try {
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      let match: RegExpExecArray | null;
      while ((match = /\r?\n\r?\n/.exec(buffer))) {
        const frame = buffer.slice(0, match.index);
        buffer = buffer.slice(match.index + match[0].length);
        const event = parse(frame);
        if (event) yield event;
      }
      if (done) {
        const event = parse(buffer);
        if (event) yield event;
        break;
      }
    }
  } finally {
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
}
export class CitationFilter {
  private buffer = "";
  constructor(private count: number) {}
  private validate(text: string) {
    return text.replace(/\[(\d+)\]/g, (match, n) =>
      Number(n) >= 1 && Number(n) <= this.count
        ? match
        : "[referencia no disponible]",
    );
  }
  push(text: string) {
    this.buffer += text;
    const incomplete = /\[\d*$/.exec(this.buffer);
    const split = incomplete?.index ?? this.buffer.length;
    const out = this.validate(this.buffer.slice(0, split));
    this.buffer = this.buffer.slice(split);
    return out;
  }
  finish() {
    const out = this.validate(this.buffer);
    this.buffer = "";
    return out;
  }
}
