import { z } from "zod";
import {
  methods,
  type Filters,
  type Method,
  type SearchResult,
  type Source,
} from "@/lib/types";
import { rrf } from "@/lib/ranking";
import { embedQuery, rerank } from "@/lib/providers";
import { HttpError } from "@/lib/http";
import type { serverClient } from "@/lib/supabase/server";
export const querySchema = z.object({
  query: z.string().trim().min(1).max(2000),
  method: z.enum(methods).default("rerank"),
  snapshot: z.uuid().optional(),
  api: z.string().min(1).max(200).optional(),
  version: z.string().min(1).max(100).optional(),
  conversation_id: z.uuid().optional(),
});
type Db = Awaited<ReturnType<typeof serverClient>>;
export async function resolveSnapshot(db: Db, id?: string) {
  let query = db
    .from("ck_snapshots")
    .select("id,embedding_model,embedding_dimensions")
    .eq("status", "complete");
  if (id) query = query.eq("id", id);
  const { data, error } = await query
    .order("created_at", { ascending: false })
    .limit(1)
    .maybeSingle();
  if (error) throw error;
  if (!data)
    throw new HttpError(
      404,
      "Todavía no hay un corpus publicado para esta selección.",
    );
  if (
    data.embedding_model !==
      (process.env.EMBEDDING_MODEL ?? "gemini-embedding-001") ||
    data.embedding_dimensions !== 768
  )
    throw new HttpError(
      503,
      "El modelo de embeddings no coincide con el corpus.",
    );
  return data.id as string;
}
export async function retrieve(
  db: Db,
  query: string,
  method: Method,
  filters: Filters,
): Promise<SearchResult> {
  const started = performance.now();
  const snapshot = await resolveSnapshot(db, filters.snapshot);
  const args = {
    p_snapshot: snapshot,
    p_api: filters.api ?? null,
    p_version: filters.version ?? null,
    p_count: 50,
  };
  const timings: Record<string, number> = {};
  const usage: Record<string, unknown> = {};
  async function lexical() {
    const start = performance.now();
    const { data, error } = await db.rpc("ck_search_bm25", {
      ...args,
      p_query: query,
    });
    if (error) throw error;
    timings.bm25_ms = performance.now() - start;
    return data as Source[];
  }
  async function dense() {
    const start = performance.now();
    const embedding = await embedQuery(query);
    timings.embedding_ms = performance.now() - start;
    usage.embeddings = embedding.usage;
    const searchStart = performance.now();
    const { data, error } = await db.rpc("ck_search_dense", {
      ...args,
      p_embedding: JSON.stringify(embedding.vector),
    });
    if (error) throw error;
    timings.vector_ms = performance.now() - searchStart;
    return data as Source[];
  }
  let sources: Source[];
  if (method === "bm25") sources = await lexical();
  else if (method === "semantic") sources = await dense();
  else {
    const [a, b] = await Promise.all([lexical(), dense()]);
    sources = rrf(a, b);
  }
  let rerankApplied = false;
  let warning: string | undefined;
  if (method === "rerank" && sources.length) {
    const start = performance.now();
    try {
      const result = await rerank(query, sources.slice(0, 30));
      sources = result.sources;
      usage.rerank = result.usage;
      rerankApplied = true;
    } catch {
      warning =
        "Reranking no disponible: se muestran los resultados de búsqueda híbrida.";
    }
    timings.rerank_ms = performance.now() - start;
  }
  timings.total_ms = performance.now() - started;
  return {
    method,
    snapshot,
    sources: sources.slice(0, 10),
    rerank_applied: rerankApplied,
    warning,
    timings,
    usage,
  };
}

export function conversationQuery(
  question: string,
  history: { role: string; content: string }[],
): string {
  const previous = history
    .filter((message) => message.role === "user")
    .slice(-3)
    .reverse()
    .map((message) => message.content.slice(0, 400))
    .join("\n");
  if (!previous) return question;
  const separator = "\n\nPrevious questions for context:\n";
  const budget = 2000 - question.length - separator.length;
  return budget > 0
    ? question + separator + previous.slice(0, budget)
    : question;
}
