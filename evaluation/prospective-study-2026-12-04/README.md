# Prospective CAMARA evaluation — 4 December 2026

**Current state:** the Spanish query bank was reviewed by the user; development annotations are recorded as human, with independent blind work subsequently confirmed by the user. Development metrics and calibration are available. The selected test configuration was frozen before collecting 72 test queries. **Test relevance judgments and final test metrics are still pending.**

## Verify without credentials

From the repository root, use Python 3.12+ and the declared research dependencies:

```sh
python -m pip install -r requirements-research.txt
python evaluation/prospective-study-2026-12-04/review.py verify
python -m unittest discover -s evaluation/prospective-study-2026-12-04 -p test_review.py
```

These commands validate hashes, reconstruct the six development metrics and confidence intervals, recalculate all 48 calibration cells, check weighted kappa, and verify the frozen test inputs. They make no model calls, need no Supabase account, embedding caches or pytest, and do not modify the evidence.

## Dataset and annotation provenance

The bank contains 120 information needs with paired Spanish/English texts across eight APIs: proposed dev 40 and test 80. The Spanish texts and proposed reference answers retain the user's recorded review; English translation equivalence has not been independently human-validated. Translations are not counted as additional independent questions.

Eight proposed answerable test needs were excluded before collection because component names or rules present in the original YAML were absent from the indexed chunks. The eligible frozen test has **56 proposed answerable needs and 16 negative candidates**. It is not yet a completed human-annotated benchmark.

Development has 32 answerable needs and eight negative candidates. A labels all 1,733 pooled query–chunk pairs. B labels 377 pairs across eight dev needs (20%). Grades are 0 irrelevant, 1 partial and 2 direct evidence for at least one requested component. Author identifiers were corrected; the responsible user declared two independent human annotators, represented by `humano-A`/`humano-B`. The correction record retains the original metadata, which does not by itself establish who assigned the labels. Grades, dates and grading comments are unchanged. This is declared provenance, not an independently audited identity verification.

Private conversation quotations have been removed from the two declaration records. Their original hashes and the redaction scope are retained in [the authorship trace](authorship-trace-verification.json); all other fields are checked separately. The redacted copies cannot reproduce the original quotation bytes. This privacy edit does not change annotation data, numerical results or the frozen test configuration, and preserves the Git history of the correction.

Weighted Cohen kappa is **1.00**, exact agreement 100%, with no disagreements in the shared dev sample. Most shared pairs are grade 0: confusion matrix `[[359,0,0],[0,8,0],[0,0,10]]`. The sample has eight information needs, not 377 independent needs. Perfect observed agreement does not establish exhaustive relevance or error-free labels.

The numerical dev snapshot predates the independence confirmation and preserves its then-pending status. Read [the later confirmation](annotation-independence-confirmation.json) and [current dev annotation status](dev/current-annotation-status.json) together with it. Historical bytes have not been rewritten to backdate that declaration.

## Development results: common set of 31 answerable needs

Baseline settings: BM25 1.5/0.75, RRF 60. A reranker failure excludes one of the 32 answerable needs from the common comparison; available-method denominators are also preserved separately. The eight negatives are N/A for ranking averages.

| Method | P@5 | R@5 | Hit@5 | MRR@10 | MAP@10 | nDCG@10 |
|---|---:|---:|---:|---:|---:|---:|
| BM25 | 0.2258 | 0.6435 | 0.8387 | 0.5823 | 0.4463 | 0.5483 |
| Semantic | 0.1613 | 0.5108 | 0.6452 | 0.4049 | 0.3515 | 0.4493 |
| Hybrid | 0.2323 | 0.6597 | 0.8710 | 0.6382 | 0.5019 | 0.6034 |
| Hybrid + reranking | 0.3806 | 0.9306 | 1.0000 | 0.9839 | 0.9081 | 0.9145 |

There are 69 positive dev query–chunk pairs. Known-label macro P@5 ceilings are 0.43125 over 32 answerable needs and 0.43226 over the common 31. They are not corpus-wide ceilings. MAP averages AP over queries; AP divides by all known relevant chunks. nDCG uses graded gain 2^grade−1. Missing judgments are not treated as irrelevant.

[Confidence intervals](dev/means-confidence-intervals.csv) use 20,000 bootstrap samples of declared families, with query-weighted means. [Paired comparisons](dev/paired-comparisons.csv) use exact family-level sign flips and Holm within each metric's six pairs, plus conservative Holm across all 36 pairs. The common set has ten declared families; power and generalization remain limited.

For nDCG, reranking minus hybrid is +0.3110, individual 95% CI [0.2055, 0.3701], Holm-six p=0.02344 but Holm-36 p=0.14063. Hybrid minus BM25 is +0.0551, CI [−0.0502, 0.2327], Holm-six p=0.60547. Development is used for calibration: these are exploratory comparisons, not held-out superiority claims or evidence of equivalence.

## Calibration and frozen test

The 12 standalone BM25 and 36 hybrid configurations were scored only on the 32 answerable dev needs. [Full grid](dev/parameter-grid.csv):

| System | Selected dev candidate | Dev nDCG@10 | Baseline on the same 32 |
|---|---|---:|---:|
| Standalone BM25 | k1=0.9, b=0.5 | 0.5503 | 0.5386 |
| Hybrid | k1=0.9, b=0.3, RRF k=60 | 0.6325 | 0.6104 |

These select systems independently; different b values mean the test is not a fusion-only ablation on an identical lexical component. The test reranker uses top-30 candidates from the selected hybrid and returns ten. Dev reranking above used the baseline candidate list: no unmeasured tuned reranking improvement is claimed.

The [selection record](test/selection-record.json), [configuration](test/selected-config.json), [test membership](test/test-queries.json) and [pre-collection freeze](test/freeze-manifest.json) retain their exact original bytes. All 72 test rerankings completed; no parameter variants were collected on test. Its 3,201 A pairs and 782 B pairs across 16 needs are still ungraded. The B sample is 22.22% of test, two needs per API.

## Local runtime and monetary evidence

Dense retrieval is exact local cosine over 589 cached 768-dimensional document vectors, using text-embedding-3-small with L2 normalization. No automatic API/version filters were applied; relevance judgments enforce the question's scope. Query preparation uses frozen English texts, not runtime rewriting. Two reranker calls ran concurrently.

The [latency/cost files](test/latency-cost-summary.json) describe local retrieval and provider calls, not deployed Supabase latency. Embedding usage and provider-reported reranking cost are retained. Missing embedding prices, translation cost, infrastructure allocation and full monetary totals remain null, never zero. No generation, semantic citation check or end-to-end abstention was evaluated by these retrieval runs.

## Complete test annotation and analysis

Reconstruct separate, ungraded packets from the published corpus and compressed templates:

```sh
python evaluation/prospective-study-2026-12-04/review.py materialize-annotations --output artifacts/test-annotation-packets
```

Share only the relevant packet with each annotator. It contains question pages, chunk text and a CSV with blank grade/author/date cells. Annotators must not inspect rankings, reference answers, prior labels or the other person's labels. Preserve originals and calculate agreement before adjudication. See [the annotation policy](ANNOTATION.md).

Once complete:

```sh
python evaluation/prospective-study-2026-12-04/review.py analyze-test --a artifacts/test-annotation-packets/anotador-A/anotaciones-A-test.csv --b artifacts/test-annotation-packets/anotador-B/anotaciones-B-test.csv --output artifacts/prospective-test-results
```

The tool blocks on missing grades/authors/dates, changed pairs, unresolved disagreements or answerability conflicts. It does not change parameters or call providers. It outputs six metrics, family-aware intervals, paired tests, Holm, effects, strata and a Markdown comparison. A mode for assistant-proposed labels exists solely for explicitly exploratory work; it is not human validation. An additional test-process declaration must document independent blind work; dev confirmation does not substitute for it.

## Publication boundaries

The [publication manifest](publication-manifest.json) identifies these files. [source-map.json](source-map.json) maps paths embedded in the original local metadata to the curated publication. Gzip files preserve the original uncompressed bytes. The existing canonical corpus is reused from `artifacts/evaluation/selected-2026-11-29/corpus.json`; there are no repeated chunk folders or document vectors in this package.

`recorded-code/` preserves preparation, collectors, analytical code and tests for provenance. **Do not run recorded collectors to review results.** Some reference original local paths and intentionally require excluded embedding/provider caches. The portable review.py entry point handles publication paths and offline analysis separately, without rewriting the code hashes in the frozen configuration.

Credentials, `.env.local`, `*.private.json`, caches, ZIP packets, personal working notes, duplicate backups and intermediate drafts are excluded. Dev judgments and grading comments are intentionally included as research evidence. The application and its production defaults are unchanged. This package adds no final test scores, judge calibration or generation claims.
