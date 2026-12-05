export type RetrievalMetrics = {
  precision_at_5: number;
  recall_at_5: number;
  hit_rate_at_5: number;
  mrr_at_10: number;
  map_at_10: number;
  ndcg_at_10: number;
};

export function retrievalMetrics(
  ranking: string[],
  judgments: Record<string, number>,
): RetrievalMetrics | null {
  const ids = [...new Set(ranking)].slice(0, 10);
  const grades = Object.values(judgments);
  if (
    grades.some((grade) => ![0, 1, 2].includes(grade)) ||
    ids.some((id) => judgments[id] === undefined)
  )
    return null;
  const relevant = grades.filter((grade) => grade > 0);
  if (!relevant.length) return null;
  const firstRelevant = ids.findIndex((id) => judgments[id] > 0);
  const relevantAtFive = ids
    .slice(0, 5)
    .filter((id) => judgments[id] > 0).length;
  let found = 0;
  const precisionSum = ids.reduce((sum, id, index) => {
    if (judgments[id] <= 0) return sum;
    found += 1;
    return sum + found / (index + 1);
  }, 0);
  const dcg = (values: number[]) =>
    values
      .slice(0, 10)
      .reduce(
        (sum, grade, index) => sum + (2 ** grade - 1) / Math.log2(index + 2),
        0,
      );
  return {
    precision_at_5: relevantAtFive / 5,
    recall_at_5: relevantAtFive / relevant.length,
    hit_rate_at_5: relevantAtFive > 0 ? 1 : 0,
    mrr_at_10: firstRelevant < 0 ? 0 : 1 / (firstRelevant + 1),
    // AP@10 for this query; MAP@10 is its macro mean across queries.
    map_at_10: precisionSum / relevant.length,
    ndcg_at_10:
      dcg(ids.map((id) => judgments[id])) /
      dcg([...relevant].sort((a, b) => b - a)),
  };
}
