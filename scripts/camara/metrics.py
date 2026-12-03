"""Pure retrieval metrics shared by public tests and private research runners."""

import math


def metrics(ranking, qrels):
    unique = list(dict.fromkeys(ranking))[:10]
    invalid = any(
        type(grade) not in (int, float) or grade not in (0, 1, 2)
        for grade in qrels.values()
    ) or any(chunk not in qrels for chunk in unique)
    relevant = {k: v for k, v in qrels.items() if not invalid and v > 0}
    if invalid or not relevant:
        return {
            k: None
            for k in (
                "precision_at_5",
                "recall_at_5",
                "hit_rate_at_5",
                "mrr",
                "map_at_10",
                "ndcg_at_10",
            )
        }
    at_five = sum(x in relevant for x in unique[:5])
    recall = at_five / len(relevant)
    reciprocal = next((1 / i for i, x in enumerate(unique, 1) if x in relevant), 0)
    found = 0
    precision_sum = 0
    for i, x in enumerate(unique, 1):
        if x in relevant:
            found += 1
            precision_sum += found / i
    dcg = sum(
        (2 ** qrels.get(x, 0) - 1) / math.log2(i + 1)
        for i, x in enumerate(unique[:10], 1)
    )
    ideal = sum(
        (2**v - 1) / math.log2(i + 1)
        for i, v in enumerate(sorted(relevant.values(), reverse=True)[:10], 1)
    )
    return {
        "precision_at_5": at_five / 5,
        "recall_at_5": recall,
        "hit_rate_at_5": int(at_five > 0),
        "mrr": reciprocal,
        "map_at_10": precision_sum / len(relevant),
        "ndcg_at_10": dcg / ideal,
    }
