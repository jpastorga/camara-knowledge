import { serverClient } from "@/lib/supabase/server";
import { checkOrigin, failure, HttpError } from "@/lib/http";
import { z } from "zod";
const schema = z.object({
  email: z.email().max(320),
  password: z.string().min(1).max(1024),
});
export async function POST(request: Request) {
  const json = request.headers
    .get("content-type")
    ?.includes("application/json");
  try {
    checkOrigin(request);
    const body = json
      ? await request.json()
      : Object.fromEntries(await request.formData());
    const input = schema.parse(body);
    const db = await serverClient();
    const { error } = await db.auth.signInWithPassword(input);
    if (error) throw new HttpError(401, "Email o contraseña incorrectos.");
    const {
      data: { user },
    } = await db.auth.getUser();
    const { data: member, error: accessError } = await db
      .from("ck_members")
      .select("user_id")
      .eq("user_id", user?.id ?? "")
      .maybeSingle();
    if (accessError || !member) {
      await db.auth.signOut();
      throw new HttpError(
        403,
        "Tu cuenta no está invitada o el acceso todavía no fue configurado.",
      );
    }
    return json
      ? Response.json({ ok: true })
      : Response.redirect(new URL("/", request.url), 303);
  } catch (error) {
    return json
      ? failure(error)
      : Response.redirect(
          new URL("/login?error=credentials", request.url),
          303,
        );
  }
}
