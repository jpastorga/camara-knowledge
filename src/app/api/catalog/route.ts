import { authenticated, failure } from "@/lib/http";
import { z } from "zod";
export async function GET(request: Request) {
  try {
    const { db } = await authenticated();
    const requested = new URL(request.url).searchParams.get("snapshot");
    if (requested) z.uuid().parse(requested);
    const { data: snapshots, error } = await db
      .from("ck_snapshots")
      .select("id,label,created_at,chunks_count,coverage")
      .eq("status", "complete")
      .order("created_at", { ascending: false })
      .limit(100);
    if (error) throw error;
    const selected = requested ?? snapshots?.[0]?.id;
    const { data: apis, error: apiError } = selected
      ? await db.rpc("ck_catalog", { p_snapshot: selected })
      : { data: [], error: null };
    if (apiError) throw apiError;
    return Response.json(
      { snapshots: snapshots ?? [], apis: apis ?? [] },
      { headers: { "Cache-Control": "private, no-store" } },
    );
  } catch (error) {
    return failure(error);
  }
}
