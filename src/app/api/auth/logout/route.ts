import { serverClient } from "@/lib/supabase/server";
import { checkOrigin, failure } from "@/lib/http";
export async function POST(request: Request) {
  try {
    checkOrigin(request);
    const db = await serverClient();
    const { error } = await db.auth.signOut();
    if (error) throw error;
    return request.headers.get("content-type")?.includes("application/json")
      ? Response.json({ ok: true })
      : Response.redirect(new URL("/login", request.url), 303);
  } catch (error) {
    return failure(error);
  }
}
