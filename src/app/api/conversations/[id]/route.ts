import { authenticated, failure, HttpError } from "@/lib/http";
import { z } from "zod";
export async function GET(
  request: Request,
  context: { params: Promise<{ id: string }> },
) {
  try {
    const { db } = await authenticated();
    const { id } = await context.params;
    z.uuid().parse(id);
    const { data: conversation, error: lookupError } = await db
      .from("ck_conversations")
      .select("id")
      .eq("id", id)
      .maybeSingle();
    if (lookupError) throw lookupError;
    if (!conversation) throw new HttpError(404, "Conversación no encontrada.");
    let query = db
      .from("ck_messages")
      .select("id,role,content,sources,usage,created_at")
      .eq("conversation_id", id)
      .order("created_at", { ascending: false })
      .order("id", { ascending: false });
    const encoded = new URL(request.url).searchParams.get("cursor");
    if (encoded) {
      let cursor: { id: string; created_at: string };
      try {
        if (encoded.length > 512) throw new Error();
        cursor = z
          .object({
            id: z.uuid(),
            created_at: z.iso.datetime({ offset: true }),
          })
          .parse(
            JSON.parse(Buffer.from(encoded, "base64url").toString("utf8")),
          );
      } catch {
        throw new HttpError(400, "El cursor del historial no es válido.");
      }
      query = query.or(
        `created_at.lt.${cursor.created_at},and(created_at.eq.${cursor.created_at},id.lt.${cursor.id})`,
      );
    }
    const { data, error } = await query.limit(201);
    if (error) throw error;
    const rows = data ?? [];
    const page = rows.slice(0, 200);
    const oldest = page.at(-1);
    const next_cursor =
      rows.length > 200 && oldest
        ? Buffer.from(
            JSON.stringify({ id: oldest.id, created_at: oldest.created_at }),
          ).toString("base64url")
        : null;
    return Response.json(
      { messages: page.reverse(), next_cursor },
      { headers: { "Cache-Control": "private, no-store" } },
    );
  } catch (error) {
    return failure(error);
  }
}
