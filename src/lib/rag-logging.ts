import { AsyncLocalStorage } from "node:async_hooks";
import { randomUUID } from "node:crypto";

type Trace = { id: string; started: number; level: "off" | "summary" | "full" };
const traces = new AsyncLocalStorage<Trace>();
const sensitiveKey =
  /authorization|cookie|api[_-]?key|secret|password|service[_-]?token|access[_-]?token|refresh[_-]?token|database[_-]?url/i;

function redact(value: unknown): unknown {
  if (value instanceof Error)
    return redact({ name: value.name, message: value.message });
  if (typeof value === "string") {
    let text = value.replace(/Bearer\s+[^\s"']+/gi, "Bearer [REDACTED]");
    for (const [key, secret] of Object.entries(process.env)) {
      if (sensitiveKey.test(key) && secret && secret.length >= 8)
        text = text.split(secret).join("[REDACTED]");
    }
    return text;
  }
  if (Array.isArray(value)) return value.map(redact);
  if (value && typeof value === "object")
    return Object.fromEntries(
      Object.entries(value).map(([key, item]) => [
        key,
        sensitiveKey.test(key) ? "[REDACTED]" : redact(item),
      ]),
    );
  return value;
}

export function logRag(
  event: string,
  summary: Record<string, unknown>,
  detail?: Record<string, unknown>,
) {
  const trace = traces.getStore();
  if (!trace || trace.level === "off") return;
  // Logging must never interrupt a query or its stream.
  try {
    console.info(
      "[rag] " +
        JSON.stringify({
          timestamp: new Date().toISOString(),
          trace_id: trace.id,
          event,
          elapsed_ms: Math.round(performance.now() - trace.started),
          data: redact(
            trace.level === "full" ? { ...summary, ...detail } : summary,
          ),
        }),
    );
  } catch {
    /* Preserve application behavior if the log sink is unavailable. */
  }
}

export async function withRagTrace(
  request: Request,
  handler: () => Promise<Response>,
) {
  const setting = process.env.RAG_LOG_LEVEL;
  const trace: Trace = {
    id: randomUUID(),
    started: performance.now(),
    level: setting === "full" || setting === "summary" ? setting : "off",
  };
  return traces.run(trace, async () => {
    logRag("http.request", {
      method: request.method,
      path: new URL(request.url).pathname,
    });
    try {
      const response = await handler();
      response.headers.set("X-RAG-Trace-ID", trace.id);
      logRag("http.response", {
        status: response.status,
        streaming:
          response.headers.get("Content-Type")?.includes("text/event-stream") ??
          false,
      });
      return response;
    } catch (error) {
      logRag("http.error", { error });
      throw error;
    }
  });
}

/** Log only endpoint and JSON body; never copy HTTP authentication headers. */
export async function ragFetch(stage: string, url: string, init: RequestInit) {
  const started = performance.now();
  const trace = traces.getStore();
  let body: Record<string, unknown> | undefined;
  try {
    body = typeof init.body === "string" ? JSON.parse(init.body) : undefined;
  } catch {
    /* Only JSON bodies are logged. */
  }
  const endpoint = new URL(url);
  logRag(
    `provider.${stage}.request`,
    {
      endpoint: endpoint.origin + endpoint.pathname,
      model: body?.model,
      stream: body?.stream ?? false,
    },
    { body },
  );
  try {
    const response = await fetch(url, init);
    let payload: unknown;
    if (trace?.level === "full" && body?.stream !== true) {
      try {
        payload = await response.clone().json();
      } catch {
        /* Non-JSON provider error. */
      }
    }
    logRag(
      `provider.${stage}.response`,
      {
        status: response.status,
        duration_ms: Math.round(performance.now() - started),
        streaming: body?.stream === true,
      },
      { body: payload },
    );
    return response;
  } catch (error) {
    logRag(`provider.${stage}.error`, {
      error,
      duration_ms: Math.round(performance.now() - started),
    });
    throw error;
  }
}
