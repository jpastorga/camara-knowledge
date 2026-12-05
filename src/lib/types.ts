export const methods = [
  "bm25",
  "semantic",
  "hybrid",
  "rerank",
  "cross_encoder",
] as const;
export type Method = (typeof methods)[number];
export type Source = {
  id: string;
  api: string;
  version: string;
  title: string;
  content: string;
  source_url: string;
  score: number;
  lexical_score?: number;
  semantic_score?: number;
  hybrid_rank?: number;
  rerank_score?: number;
  rerank_score_type?: "logit";
};
export type Filters = { snapshot?: string; api?: string; version?: string };
export type SearchResult = {
  retrieval_query?: string;
  method: Method;
  snapshot: string;
  sources: Source[];
  rerank_applied: boolean;
  warning?: string;
  timings: Record<string, number>;
  usage: Record<string, unknown>;
};
export type Catalog = {
  snapshots: {
    id: string;
    label: string;
    created_at: string;
    chunks_count: number;
    coverage: Record<string, unknown>;
  }[];
  apis: { api: string; version: string; experimental: boolean }[];
};
export type ChatEvent =
  | { type: "sources"; result: SearchResult; conversation_id: string }
  | { type: "delta"; text: string }
  | { type: "done"; usage: unknown }
  | { type: "error"; message: string };

export function isRerankingMethod(method: Method) {
  return method === "rerank" || method === "cross_encoder";
}

export type ComparisonResult = {
  results: Partial<Record<Method, SearchResult>>;
  errors: Partial<Record<Method, string>>;
};
