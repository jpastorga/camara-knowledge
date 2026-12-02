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
import { logRag } from "@/lib/rag-logging";
import { prepareBm25Query } from "@/lib/bm25-query";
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
      (process.env.EMBEDDING_MODEL ?? "text-embedding-3-small") ||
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
  logRag(
    "retrieval.start",
    { method, snapshot, api: filters.api, version: filters.version },
    { query },
  );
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
    const prepared = prepareBm25Query(query);
    usage.bm25_preprocessing = {
      enabled: prepared.enabled,
      version: prepared.version,
      removed_terms: prepared.removed_terms,
    };
    logRag(
      "retrieval.bm25.request",
      { ...args, enabled: prepared.enabled, version: prepared.version },
      { p_query: prepared.query, removed_terms: prepared.removed_terms },
    );
    if (!prepared.query) {
      timings.bm25_ms = performance.now() - start;
      return [];
    }
    const { data, error } = await db.rpc("ck_search_bm25", {
      ...args,
      p_query: prepared.query,
    });
    if (error) {
      logRag("retrieval.bm25.error", { error });
      throw error;
    }
    timings.bm25_ms = performance.now() - start;
    logRag(
      "retrieval.bm25.response",
      { count: data?.length ?? 0, duration_ms: timings.bm25_ms },
      { sources: data },
    );
    return data as Source[];
  }
  async function dense() {
    const start = performance.now();
    const embedding = await embedQuery(query);
    timings.embedding_ms = performance.now() - start;
    usage.embeddings = embedding.usage;
    const searchStart = performance.now();
    logRag(
      "retrieval.dense.request",
      { ...args, dimensions: embedding.vector.length },
      { p_embedding: embedding.vector },
    );
    const { data, error } = await db.rpc("ck_search_dense", {
      ...args,
      p_embedding: JSON.stringify(embedding.vector),
    });
    if (error) {
      logRag("retrieval.dense.error", { error });
      throw error;
    }
    timings.vector_ms = performance.now() - searchStart;
    logRag(
      "retrieval.dense.response",
      { count: data?.length ?? 0, duration_ms: timings.vector_ms },
      { sources: data },
    );
    return data as Source[];
  }
  let sources: Source[];
  if (method === "bm25") sources = await lexical();
  else if (method === "semantic") sources = await dense();
  else {
    const [a, b] = await Promise.all([lexical(), dense()]);
    sources = rrf(a, b);
    logRag(
      "retrieval.rrf",
      {
        k: 60,
        bm25_count: a.length,
        semantic_count: b.length,
        unique_count: sources.length,
      },
      { sources },
    );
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
    } catch (error) {
      warning =
        "Reranking no disponible: se muestran los resultados de búsqueda híbrida.";
      logRag("retrieval.rerank_fallback", { error, warning });
    }
    timings.rerank_ms = performance.now() - start;
  }
  timings.total_ms = performance.now() - started;
  logRag(
    "retrieval.result",
    {
      method,
      snapshot,
      rerank_applied: rerankApplied,
      warning,
      timings,
      usage,
      count: Math.min(sources.length, 10),
      ranking: sources
        .slice(0, 10)
        .map(
          ({
            id,
            title,
            api,
            version,
            score,
            lexical_score,
            semantic_score,
            hybrid_rank,
            rerank_score,
          }) => ({
            id,
            title,
            api,
            version,
            score,
            lexical_score,
            semantic_score,
            hybrid_rank,
            rerank_score,
          }),
        ),
    },
    { sources: sources.slice(0, 10) },
  );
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
