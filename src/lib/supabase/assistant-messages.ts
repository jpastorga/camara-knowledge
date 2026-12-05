import "server-only";
import { createClient } from "@supabase/supabase-js";
import { required } from "@/lib/env";

/** The owner must come from authenticated(), never from the request body. */
export async function storeAssistantMessage(
  owner: string,
  message: {
    conversation_id: string;
    content: string;
    sources: unknown[];
    usage: Record<string, unknown>;
  },
) {
  const db = createClient(
    required("NEXT_PUBLIC_SUPABASE_URL"),
    required("SUPABASE_SECRET_KEY"),
    { auth: { persistSession: false, autoRefreshToken: false } },
  );
  const { error } = await db.rpc("ck_store_assistant_message", {
    p_user: owner,
    p_conversation: message.conversation_id,
    p_content: message.content,
    p_sources: message.sources,
    p_usage: message.usage,
  });
  if (error) throw error;
}
