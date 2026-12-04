# Research executive summary

**Conclusion:** reranking leads on development queries; its generalization to the held-out test and the quality of the deployed assistant remain unconfirmed. The corpus contains **8 APIs, 41 stable API/version combinations and 589 structural chunks**.

## What was measured

The table uses the same **31 answerable dev needs**, grouped into **10 families**, with baseline BM25 1.5/0.75 and RRF 60. One reranker failure is excluded from all four methods in this paired comparison. Negative needs are N/A for ranking means.

| Method             |    P@5 |    R@5 |  Hit@5 | MRR@10 | MAP@10 | nDCG@10 |
| ------------------ | -----: | -----: | -----: | -----: | -----: | ------: |
| BM25               | 0.2258 | 0.6435 | 0.8387 | 0.5823 | 0.4463 |  0.5483 |
| Semantic           | 0.1613 | 0.5108 | 0.6452 | 0.4049 | 0.3515 |  0.4493 |
| Hybrid             | 0.2323 | 0.6597 | 0.8710 | 0.6382 | 0.5019 |  0.6034 |
| Hybrid + reranking | 0.3806 | 0.9306 | 1.0000 | 0.9839 | 0.9081 |  0.9145 |

Reranking minus hybrid nDCG is **+0.3110**, individual 95% CI [0.2055, 0.3701], Holm-six p=0.02344 and Holm-36 p=0.14063. Hybrid minus BM25 is +0.0551, CI [−0.0502, 0.2327], Holm-six p=0.60547. These are exploratory dev comparisons, not confirmatory superiority or equivalence. The known-label P@5 ceiling is **0.43226** on the common 31 needs. [Full statistics](prospective-study-2026-12-04/dev/paired-comparisons.csv).

Dev has 1,733 judged pairs, including 69 positives. Double annotation covers 377 pairs from eight of 40 needs; weighted kappa is 1.00. Two independent human annotators were declared by the responsible user. The authorship correction and declaration are retained; agreement alone establishes neither independence nor correctness. [Annotation provenance](prospective-study-2026-12-04/README.md).

## Test versus production

The frozen test contains **72 needs: 56 proposed answerable and 16 negative**. Its rankings are collected; **test labels and final metrics are pending**. It uses selected BM25 0.9/0.5, hybrid 0.9/0.3/RRF 60, frozen English queries and local exact cosine. Production retains 1.5/0.75/RRF 60 pending held-out validation and prepares queries dynamically. PostgreSQL chooses the dense-search plan: all 59 measured SQL plans were exact; authenticated HTTP plans were not inspected. An HNSW index exists, but its presence does not establish use. [Frozen test](prospective-study-2026-12-04/test/selected-config.json), [plan evidence](ir-understanding-2026-12-03/README.md#3-hnsw-frente-a-búsqueda-exacta).

## Additional evidence and reading order

1. [Follow-up measurements and A–H status](followup-2026-12-04/README.md): expanded-pool contributions, reranker repetitions, and API-filtered long-context comparison. These remain dev experiments; automated judges do not replace human review.
2. [English-preparation ablation](rag-pipeline-2026-12-03/rewrite-ablation.csv): historical assistant-origin labels, 16 answerable needs. nDCG rises slightly for BM25 (0.5679→0.5797), semantic (0.4563→0.4975) and hybrid (0.6205→0.6304), while BM25 P@5 falls 0.225→0.150. Twenty preparation calls add p50/p95 1.60/1.92 seconds and mean recorded USD 0.00006777. This does not establish a benefit on the new test.
3. [Reviewer guide](../REVIEWING.md): offline checks and evidence locations. The core evaluated claim concerns chunk retrieval; the chat is a demonstration whose answer correctness, human citation precision and multi-turn retrieval still need independent validation.

English translation equivalence and judge calibration remain unverified. A completed test would assess new questions within this corpus, not other APIs or domains. Historical 16-question and current dev findings remain separate. Review tooling: [Scientific Agent Skills](https://doi.org/10.48550/arXiv.2609.00065).
