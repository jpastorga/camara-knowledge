import { z } from "zod";
import { required } from "@/lib/env";
import { applyReranking, rerankDocument } from "@/lib/ranking";
import { ragFetch } from "@/lib/rag-logging";
import type { Source } from "@/lib/types";

const envelope = z.object({
  results: z
    .array(
      z.object({
        index: z.number().int().min(0),
        relevance_score: z.number().finite(),
      }),
    )
    .max(10),
  model: z.string().min(1),
  revision: z.string().min(1),
  device: z.string().min(1),
  max_length: z.number().int().min(8).max(8192),
  truncated_pairs: z.array(z.number().int().min(0)).max(30),
  candidate_count: z.number().int().min(1).max(30),
  inference_ms: z.number().finite().nonnegative(),
});
export async function rerankCrossEncoder(query: string, hits: Source[]) {
  if (!hits.length) return { sources: [], usage: {} };
  if (hits.length > 30) throw new Error("Too many Cross-Encoder candidates");
  const base = new URL(required("CROSS_ENCODER_SERVICE_URL"));
  if (
    !["http:", "https:"].includes(base.protocol) ||
    base.username ||
    base.password ||
    base.search ||
    base.hash
  )
    throw new Error("Invalid Cross-Encoder service URL");
  const response = await ragFetch(
    "cross_encoder",
    `${base.href.replace(/\/$/, "")}/rerank`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${required("CROSS_ENCODER_SERVICE_TOKEN")}`,
      },
      body: JSON.stringify({ query, documents: hits.map(rerankDocument) }),
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(60000),
    },
  );
  if (!response.ok) throw new Error("Cross-Encoder service unavailable");
  const { results, ...usage } = envelope.parse(await response.json());
  if (
    results.length !== Math.min(10, hits.length) ||
    usage.candidate_count !== hits.length ||
    usage.truncated_pairs.some((i) => i >= hits.length) ||
    new Set(usage.truncated_pairs).size !== usage.truncated_pairs.length ||
    results.some(
      (r, i) => i > 0 && r.relevance_score > results[i - 1].relevance_score,
    )
  )
    throw new Error("Invalid Cross-Encoder ranking");
  return {
    sources: applyReranking(hits, results).map((source) => ({
      ...source,
      rerank_score_type: "logit" as const,
    })),
    usage: { ...usage, score_type: "logit", cost_usd: null },
  };
}
