# Research executive summary

CAMARA Knowledge retrieves evidence over **8 APIs, 41 stable API/version combinations and 589 structural chunks**. The new [prospective study](prospective-study-2026-12-04/README.md) publishes a 120-need bilingual bank, development judgments and parameter selection, followed by a **72-query frozen test**. **Test judgments and final test relevance metrics are still pending.**

## Development evidence

A labels 1,733 pooled pairs across 40 dev needs: 32 answerable and eight negative candidates. B labels 377 pairs from eight needs (20%). The user confirmed two humans worked independently and blind; a correction from supplied assistant identifiers to human pseudonyms and the later confirmation are retained. Weighted kappa is 1.00 with no disagreements in that sample; this does not establish exhaustive or error-free judgments.

The table compares the same **31 answerable dev needs**, because one of 32 reranking runs failed. Settings here are the baseline BM25 1.5/0.75 and RRF 60; negatives are N/A for ranking means.

| Method             |    P@5 |    R@5 |  Hit@5 | MRR@10 | MAP@10 | nDCG@10 |
| ------------------ | -----: | -----: | -----: | -----: | -----: | ------: |
| BM25               | 0.2258 | 0.6435 | 0.8387 | 0.5823 | 0.4463 |  0.5483 |
| Semantic           | 0.1613 | 0.5108 | 0.6452 | 0.4049 | 0.3515 |  0.4493 |
| Hybrid             | 0.2323 | 0.6597 | 0.8710 | 0.6382 | 0.5019 |  0.6034 |
| Hybrid + reranking | 0.3806 | 0.9306 | 1.0000 | 0.9839 | 0.9081 |  0.9145 |

The 69 known positive pairs impose a P@5 ceiling of **0.43125** across 32 answerable dev needs, or **0.43226** on the common 31. Reranking is close to that known-label ceiling. The ideal and recall denominator depend on the judged pool, not all possible relevant chunks.

Reranking minus hybrid nDCG is +0.3110, individual 95% CI [0.2055, 0.3701], Holm-six p=0.02344; conservative Holm over 36 comparisons gives p=0.14063. Hybrid minus BM25 is +0.0551, CI [−0.0502, 0.2327], Holm-six p=0.60547. These ten-family **development** comparisons do not establish held-out superiority or equivalence. [Intervals and contrasts](prospective-study-2026-12-04/dev/paired-comparisons.csv).

## Selection and held-out collection

On the same 32 dev answerable needs, the sweep selects standalone BM25 **0.9/0.5** (nDCG 0.5503 versus base 0.5386), and hybrid **0.9/0.3/RRF 60** (0.6325 versus 0.6104). These independently tuned systems have different lexical b values. The test reranker receives the selected hybrid's candidates. Production retains BM25 **1.5/0.75** and RRF **60** because the selected settings have only dev evidence; deployment awaits held-out validation.

Eight proposed answerable test cases were excluded for evidence gaps in indexed chunks. The remaining **56 proposed answerable and 16 negative needs** were collected after freezing texts, models, corpus, code and parameters; all 72 rerankings completed. The recorded reranker component totals **USD 0.20453177**; total monetary cost is incomplete. Local exact-retrieval timings are not deployed Supabase latency. [Frozen configuration and evidence](prospective-study-2026-12-04/test/selected-config.json).

## English query preparation: historical evidence

The earlier comparison holds corpus, retrieval parameters, questions and qrels fixed, contrasting original Spanish queries with one frozen English preparation per query. Ranking means cover **16 answerable questions with assistant-origin labels**, separate from the prospective dev results above.

| Method   | Language |   P@5 |    R@5 |  Hit@5 | MRR@10 | MAP@10 | nDCG@10 |
| -------- | -------- | ----: | -----: | -----: | -----: | -----: | ------: |
| BM25     | Spanish  | 0.225 | 0.6667 | 0.8750 | 0.5625 | 0.4495 |  0.5679 |
| BM25     | English  | 0.150 | 0.4271 | 0.6250 | 0.5885 | 0.4410 |  0.5797 |
| Semantic | Spanish  | 0.150 | 0.4396 | 0.5625 | 0.3607 | 0.3123 |  0.4563 |
| Semantic | English  | 0.200 | 0.5854 | 0.8125 | 0.4284 | 0.3497 |  0.4975 |
| Hybrid   | Spanish  | 0.225 | 0.6479 | 0.8125 | 0.5367 | 0.4839 |  0.6205 |
| Hybrid   | English  | 0.238 | 0.6792 | 0.9375 | 0.5792 | 0.4707 |  0.6304 |

The effect differs by method. English preparation helps dense retrieval at every cutoff (Hit@5 **0.5625 to 0.8125**, R@5 **0.4396 to 0.5854**) but hurts the top of the BM25 ranking: R@5 falls from **0.6667 to 0.4271**, Hit@5 from **0.875 to 0.625** and P@5 from **0.225 to 0.150**, while nDCG@10 rises slightly because deeper ranks partly recover. Hybrid gains modestly at all cutoffs except MAP@10. With 16 questions these are descriptive differences, not tested effects. Across all 20 preparation calls, recorded latency p50/p95 is **1.60/1.92 seconds** (linear percentiles), with mean recorded cost **USD 0.00006777 per call**. This adds a model call and a failure point; fallback to the original question can reduce lexical matching quality. Reranker differences also include variability from new model calls, so they do not isolate preparation alone. These descriptive findings do not establish a benefit on the prospective test. [Ablation](rag-pipeline-2026-12-03/rewrite-ablation.csv), [preparation timing and cost](selected-2026-11-29-en/translations.json).

## Remaining limits

Final test labels, agreement, six metrics, uncertainty and conclusions are not complete.

The frozen test evaluates a **controlled configuration, not the deployed pipeline**: it uses BM25 0.9/0.5 and hybrid 0.9/0.3 where production uses 1.5/0.75; frozen assistant-prepared English queries where production prepares each query with a live model call and may fall back to the original text; and local exact cosine search where production uses the approximate pgvector HNSW index. A favorable test result would therefore support the selected configuration, not the quality of the deployed system, until production adopts those settings and dynamic preparation and HNSW recall are measured on the same needs.

The reranker runs once per query without a fixed seed, so its **run-to-run variance is unmeasured**. Its +0.3110 dev gain, the largest in the pipeline, includes that unquantified variability; repeated runs on a dev subset are needed before treating single-run differences as stable.

Even a completed test would assess new queries within this corpus, not establish generalization to other APIs or domains. English translation equivalence lacks separate human validation. Pooling may miss relevant chunks, and a large query count alone does not guarantee independent needs or statistical power. RAGAS and DeepEval historically share gpt-4o-mini; two frameworks are not independent judge models, and human calibration, generation abstention and semantic citation precision remain pending.

The earlier 16-answerable-question study retains its assistant-origin labels, reused development set, nDCG 0.9730 reranker result and P@5 ceiling 0.4000. It is preserved as historical exploration rather than upgraded by the new annotations. [Reviewer guide](../REVIEWING.md) includes offline verification. Review assistance used [Scientific Agent Skills](https://doi.org/10.48550/arXiv.2609.00065); that documents tooling, not validation of results.
