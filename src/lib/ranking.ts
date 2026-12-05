import contract from "../../config/retrieval-contract.json";
import type { Source } from "@/lib/types";
export function rrf(lexical: Source[], dense: Source[]): Source[] {
  const hits = new Map<string, Source>();
  for (const [kind, list] of [
    ["lexical", lexical],
    ["semantic", dense],
  ] as const) {
    list.forEach((hit, index) => {
      const current = hits.get(hit.id) ?? { ...hit, score: 0 };
      current.score += 1 / (contract.rrf_constant + index + 1);
      if (kind === "lexical") current.lexical_score = hit.score;
      else current.semantic_score = hit.score;
      hits.set(hit.id, current);
    });
  }
  return [...hits.values()]
    .sort((a, b) => b.score - a.score || a.id.localeCompare(b.id))
    .map((hit, index) => ({ ...hit, hybrid_rank: index + 1 }));
}
export function rerankDocument(hit: Source) {
  return contract.rerank_document.replace(
    /\{(api|version|title|content)\}/g,
    (_, key: "api" | "version" | "title" | "content") => hit[key],
  );
}
export function rerankInstructions(count: number): string {
  return contract.rerank_instructions.replace("{count}", String(count));
}
export function applyReranking(
  hits: Source[],
  results: { index: number; relevance_score: number }[],
): Source[] {
  const seen = new Set<number>();
  return results.map((result) => {
    if (
      !Number.isInteger(result.index) ||
      !hits[result.index] ||
      seen.has(result.index) ||
      !Number.isFinite(result.relevance_score)
    )
      throw new Error("Invalid reranker response");
    seen.add(result.index);
    return {
      ...hits[result.index],
      score: result.relevance_score,
      rerank_score: result.relevance_score,
    };
  });
}
