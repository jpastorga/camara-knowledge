import stopwords from "../../config/bm25-stopwords.json";

const excluded = new Set(stopwords.words);

/** Matches the ASCII tokenizer used by corpus.py and ck_search_bm25. */
export function prepareBm25Query(
  query: string,
  enabled = process.env.BM25_REMOVE_STOPWORDS === "true",
) {
  const tokens = query.toLowerCase().match(/[a-z0-9_]+/g) ?? [];
  return {
    enabled,
    version: stopwords.version,
    query: enabled
      ? tokens.filter((term) => !excluded.has(term)).join(" ")
      : query,
    removed_terms: enabled ? tokens.filter((term) => excluded.has(term)) : [],
  };
}
