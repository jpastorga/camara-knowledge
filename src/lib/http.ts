import { serverClient } from "@/lib/supabase/server";
export class HttpError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}
export async function authenticated() {
  const db = await serverClient();
  const { data, error } = await db.auth.getUser();
  if (error || !data.user)
    throw new HttpError(401, "Iniciá sesión para continuar.");
  const { data: member, error: accessError } = await db
    .from("ck_members")
    .select("user_id")
    .eq("user_id", data.user.id)
    .maybeSingle();
  if (accessError) throw accessError;
  if (!member)
    throw new HttpError(
      403,
      "Tu cuenta todavía no tiene una invitación. Contactá al administrador.",
    );
  return { db, user: data.user };
}
export function checkOrigin(request: Request) {
  const origin = request.headers.get("origin");
  const target = new URL(request.url);
  const host = request.headers.get("host");
  // Next.js can construct request.url with its internal listening hostname.
  if (host) target.host = host;
  if (origin && origin !== target.origin)
    throw new HttpError(403, "Origen no permitido.");
}
export function failure(error: unknown) {
  if (error instanceof HttpError)
    return Response.json({ error: error.message }, { status: error.status });
  if (error instanceof Error && error.name === "ZodError")
    return Response.json(
      { error: "Revisá la consulta y los filtros." },
      { status: 400 },
    );
  console.error(
    "Request failed:",
    error instanceof Error ? error.name : "UnknownError",
  );
  return Response.json(
    {
      error:
        "No se pudo completar la consulta. Revisá la configuración o intentá nuevamente.",
    },
    { status: 503 },
  );
}
export async function reserveQuery(
  db: Awaited<ReturnType<typeof serverClient>>,
) {
  const { error } = await db.rpc("ck_reserve_query");
  if (error?.message.includes("quota_exceeded"))
    throw new HttpError(429, "Alcanzaste el límite diario de consultas.");
  if (error) throw error;
}
