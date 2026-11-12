import {
  authenticated,
  checkOrigin,
  failure,
  HttpError,
  reserveQuery,
} from "@/lib/http";
import { querySchema, retrieve, conversationQuery } from "@/lib/retrieval";
import { generateAnswer } from "@/lib/providers";
import { CitationFilter } from "@/lib/stream";
export const maxDuration = 120;
export async function POST(request: Request) {
  try {
    checkOrigin(request);
    const { db, user } = await authenticated();
    const input = querySchema.parse(await request.json());
    let conversation = input.conversation_id;
    let history: { role: string; content: string }[] = [];
    if (conversation) {
      const { data, error } = await db
        .from("ck_conversations")
        .select("id")
        .eq("id", conversation)
        .maybeSingle();
      if (error) throw error;
      if (!data) throw new HttpError(404, "Conversación no encontrada.");
      const { data: messages, error: historyError } = await db
        .from("ck_messages")
        .select("role,content")
        .eq("conversation_id", conversation)
        .order("created_at", { ascending: false })
        .limit(6);
      if (historyError) throw historyError;
      history = (messages ?? []).reverse();
    }
    await reserveQuery(db);
    const result = await retrieve(
      db,
      conversationQuery(input.query, history),
      input.method,
      input,
    );
    if (!conversation) {
      const { data, error } = await db
        .from("ck_conversations")
        .insert({ user_id: user.id, title: input.query.slice(0, 100) })
        .select("id")
        .single();
      if (error) throw error;
      conversation = data.id;
    }
    const { error: writeError } = await db.from("ck_messages").insert({
      conversation_id: conversation,
      role: "user",
      content: input.query,
    });
    if (writeError) throw writeError;
    const encoder = new TextEncoder();
    const stream = new ReadableStream({
      async start(controller) {
        const send = (event: unknown) =>
          controller.enqueue(
            encoder.encode(`data: ${JSON.stringify(event)}\n\n`),
          );
        let answer = "";
        let usage: Record<string, unknown> = {};
        try {
          send({ type: "sources", result, conversation_id: conversation });
          if (!result.sources.length) {
            answer =
              "No encontré evidencia en el corpus para responder esta consulta con los filtros seleccionados.";
            send({ type: "delta", text: answer });
          } else {
            const filter = new CitationFilter(result.sources.length);
            for await (const event of generateAnswer(
              input.query,
              result.sources,
              history,
              request.signal,
            )) {
              if (event.type === "delta") {
                const text = filter.push(event.text);
                answer += text;
                if (text) send({ type: "delta", text });
              } else usage = event.usage as Record<string, unknown>;
            }
            const tail = filter.finish();
            answer += tail;
            if (tail) send({ type: "delta", text: tail });
          }
          const { error } = await db.from("ck_messages").insert({
            conversation_id: conversation,
            role: "assistant",
            content: answer,
            sources: result.sources,
            usage: {
              ...result.usage,
              generation: usage,
              timings: result.timings,
              rerank_applied: result.rerank_applied,
              warning: result.warning,
            },
          });
          if (error) throw error;
          send({ type: "done", usage: { ...result.usage, generation: usage } });
        } catch {
          send({
            type: "error",
            message:
              "La respuesta no se completó. Intentá nuevamente; las fuentes recuperadas siguen disponibles.",
          });
        } finally {
          controller.close();
        }
      },
    });
    return new Response(stream, {
      headers: {
        "Content-Type": "text/event-stream; charset=utf-8",
        "Cache-Control": "private, no-cache, no-store",
        "X-Accel-Buffering": "no",
      },
    });
  } catch (error) {
    return failure(error);
  }
}
