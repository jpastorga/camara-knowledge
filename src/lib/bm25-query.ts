import contract from "../../config/retrieval-contract.json";
import stopwords from "../../config/bm25-stopwords.json";

const excluded = new Set(stopwords.words);

export function tokenize(text: string): string[] {
  return (
    text.toLowerCase().match(new RegExp(contract.token_pattern, "g")) ?? []
  );
}

/** Matches the ASCII tokenizer used by corpus.py and ck_search_bm25. */
export function prepareBm25Query(
  query: string,
  enabled = process.env.BM25_REMOVE_STOPWORDS === "true",
) {
  const tokens = tokenize(query);
  return {
    enabled,
    version: stopwords.version,
    query: enabled
      ? tokens.filter((term) => !excluded.has(term)).join(" ")
      : query,
    removed_terms: enabled ? tokens.filter((term) => excluded.has(term)) : [],
  };
}
