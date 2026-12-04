# Research executive summary

CAMARA Knowledge is a retrieval assistant over **8 APIs, 41 stable API/version combinations and 589 structural chunks**. The historical set contains 16 answerable questions and four without an answer. This table uses English-prepared queries and original parameters.

| Method                 |    P@5 |    R@5 |  Hit@5 | MRR@10 | MAP@10 | nDCG@10 | p50 (s) |
| ---------------------- | -----: | -----: | -----: | -----: | -----: | ------: | ------: |
| BM25                   | 0.1500 | 0.4271 | 0.6250 | 0.5885 | 0.4410 |  0.5797 |   0.652 |
| Semantic               | 0.2000 | 0.5854 | 0.8125 | 0.4284 | 0.3497 |  0.4975 |   1.162 |
| Hybrid (RRF)           | 0.2375 | 0.6792 | 0.9375 | 0.5792 | 0.4707 |  0.6304 |   1.843 |
| Hybrid + LLM reranking | 0.3500 | 0.9042 | 1.0000 | 1.0000 | 0.9128 |  0.9730 |   8.314 |

Ranking means: 16 answerable questions, grades 0/1/2; no-answer cases are N/A. Latency: 20 observations per method, sequential Python retrieval excluding rewriting/generation/judges, not web wall time. [Metrics](six-metrics-2026-11-30/translated-en/metrics.json) · [Uncertainty](methodology-2026-12-03/README.md) · [Latency/cost](rag-pipeline-2026-12-03/latency-cost-summary.csv).

## Three findings

1. **Reranking traded latency for observed quality:** nDCG@10 0.9730 versus hybrid's 0.6304; retrieval p50 8.314 versus 1.843 seconds. The recorded reranker component averaged **USD 0.002711/query**; total cost is incomplete. All four methods are selectable. Cost-effectiveness and acceptable user latency were not established.
2. **Combining rankings does not guarantee improvement:** hybrid versus BM25 did not establish an nDCG difference (six-pair Holm p=0.8105). Splitting identifiers alone reduced original BM25 nDCG from 0.5797 to 0.5359; adding stemming gave 0.5910 with unchanged k1/b. [Parameter sweep](parameter-sweep-2026-12-03/README.md) · [Lexical study](ir-understanding-2026-12-03/README.md).
3. **HNSW existed but was not used in the 59 SQL cases measured:** the function chose exact retrieval. Forced HNSW lost neighbors; ef_search=200 still gave ANN Recall@50=0.9633 with API+version filtering. Neighbor recall differs from relevance recall. [Plans and measurements](ir-understanding-2026-12-03/README.md).

## Implementation, candidates and the remaining validation

The application retains BM25 **1.5/0.75**, RRF **60** and the original tokenizer; BM25 parameters remain SQL constants. The selected standalone BM25 pair was **0.9/0.5**, while joint hybrid selected **0.9/0.3/30**. These are development candidates, not deployed or independently validated optima.

**The main limitation is data validity:** assistant-origin labels, later positive confirmation, reused development questions, no completed independent double annotation or sealed test. The expanded bank remains a draft. Next: at least 50 newly reviewed answerable questions, blind annotation with a second annotator on ≥20%, and a frozen test before final evaluation.

[Reviewer guide and verification](../REVIEWING.md). This summary adds no experimental results. Review assistance used [Scientific Agent Skills](https://doi.org/10.48550/arXiv.2609.00065); this reference documents tools, not evidence for the results.
