import { authenticated, failure } from "@/lib/http";
export async function GET() {
  try {
    const { db } = await authenticated();
    const { data, error } = await db
      .from("ck_conversations")
      .select("id,title,created_at")
      .order("created_at", { ascending: false })
      .limit(50);
    if (error) throw error;
    return Response.json(
      { conversations: data },
      { headers: { "Cache-Control": "private, no-store" } },
    );
  } catch (error) {
    return failure(error);
  }
}
