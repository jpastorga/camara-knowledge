import { redirect } from "next/navigation";
import { serverClient } from "@/lib/supabase/server";
import Workspace from "@/components/workspace";
export const dynamic = "force-dynamic";
export default async function Home() {
  if (
    !process.env.NEXT_PUBLIC_SUPABASE_URL ||
    !process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
  )
    redirect("/login");
  const db = await serverClient();
  const {
    data: { user },
  } = await db.auth.getUser();
  if (!user) redirect("/login");
  const { data: member, error } = await db
    .from("ck_members")
    .select("user_id")
    .eq("user_id", user.id)
    .maybeSingle();
  if (error || !member) redirect("/login?error=access");
  return <Workspace email={user.email ?? ""} />;
}
