export function GET() {
  const names = [
    "NEXT_PUBLIC_SUPABASE_URL",
    "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY",
    "SUPABASE_SECRET_KEY",
    "OPENCODE_API_KEY",
    "OPENAI_API_KEY",
  ];
  const missing = names.filter((name) => !process.env[name]);
  return Response.json(
    {
      status: missing.length ? "configuration_required" : "configured",
      missing,
    },
    { headers: { "Cache-Control": "no-store" } },
  );
}
