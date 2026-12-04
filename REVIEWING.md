# Reviewing CAMARA Knowledge

Read [the one-page research summary](evaluation/EXECUTIVE_SUMMARY.md) first. The application guide is in English; dated research reports are preserved in Spanish. This guide separates a missing reviewer dependency, a failed check, and an unvalidated scientific claim.

For the latest critique, read the [A–H evidence map and follow-up measurements](evaluation/followup-2026-12-04/README.md) next. It adds an expanded-pool audit, 24 reranker repetitions, 30 generated answers including a full-API baseline, and three controlled follow-up dialogues. Human test judgments and judge calibration remain pending; the [status file](evaluation/followup-2026-12-04/status.json) states each remaining gap.

## Verify without a Supabase account or provider keys

Use Python 3.12 and Node 22.14–24. From a clean checkout, on POSIX systems:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements-lock.txt
.venv/bin/python -m scripts.verify_research
.venv/bin/python evaluation/prospective-study-2026-12-04/review.py verify
.venv/bin/python -m unittest discover -s evaluation/prospective-study-2026-12-04 -p test_review.py
.venv/bin/python -m scripts.audit_pooling --verify evaluation/followup-2026-12-04/pooling.json
.venv/bin/python -m scripts.evaluate_followup --output evaluation/followup-2026-12-04 --verify
.venv/bin/python -m scripts.report_followup --directory evaluation/followup-2026-12-04
.venv/bin/python -m unittest tests_python.test_parameter_sweep tests_python.test_ir_understanding tests_python.test_rag_pipeline_study tests_python.test_methodology_statistics tests_python.test_recompute_evaluation tests_python.test_stopword_evaluation
npm ci
npm test
```

`verify_research` is read-only and exits nonzero on missing/changed frozen files, metric drift, changed denominators or N/A mismatches. Its JSON reports hashes and all six metrics for four archived conditions (320 method/query pairs). Changes to the three navigation/support files `.gitignore`, `README.md` and `evaluation/README.md` are reported separately: the publication manifest identifies the earlier release, not every subsequent documentation revision.

This command does not need pytest, credentials, provider caches or an active database. It does not rerun retrieval or LLMs and cannot establish human correctness of the labels. Passing it means the frozen artifacts and metric calculations are consistent.

For the complete product Python suite, including the RAGAS/DeepEval adapters:

```sh
.venv/bin/python -m pip install --require-hashes -r requirements-lock.txt
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest
```

If pytest is absent in a review environment, install the declared dependencies or report that the Python check was not executed. Optional adapter dependencies may cause skips in a minimal environment; inspect the test runner's summary. The CI workflow installs the full dependencies. Browser regressions additionally require Chromium; see [README verification](README.md#verification).

The hashed lock includes transitive dependencies and is tested on Python 3.12. The reported eight service failures reproduce with OpenTelemetry API/SDK 1.46.0 and FastAPI 0.165.0; the locked 1.46.1 combination passes the affected tests. Passing in an older, already-installed environment would not refute that clean-install failure.

## Current prospective study

The [prospective package](evaluation/prospective-study-2026-12-04/README.md) contains the 120-need bilingual bank, user-confirmed independent human dev annotations, the metadata authorship correction, six dev metrics with intervals, the 48-cell sweep, and the frozen test with 72 raw runs. Test annotation and final test scores remain pending. Its portable verifier uses the existing corpus and compressed data; no credentials, vectors or provider calls are required. Recorded collection sources are for provenance, not the review entry point.

The historical verifier still covers the earlier 20-query study. Its labels retain their assistant origin; do not relabel those old results as human-annotated because a later study has human judgments. The later authorship/independence declarations are distinct records rather than backdated edits of old numeric evidence.

The repository records the user's declaration of two independent human annotators; it does not independently authenticate their identities or the annotation procedure. Kappa=1.00 on 377 overlapping pairs establishes agreement in those files, not independence or label correctness. Direct confirmation of who annotated, whether they saw the other labels or AI suggestions, and how they used the guide remains for the actual annotators to provide. Correcting an author identifier supplies no additional independent evidence.

## Trace each question to evidence

| Review question                       | Current implementation                                                                                                    | Experiment or limitation                                                                                                                                   |
| ------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Are BM25 parameters configurable?     | Constants in `supabase/migrations/202611110001_knowledge.sql`; RRF/tokenizer contract in `config/retrieval-contract.json` | [12 BM25 / 36 hybrid configurations](evaluation/parameter-sweep-2026-12-03/README.md); optima are candidates, not deployed defaults                        |
| Does the tokenizer split identifiers? | `src/lib/bm25-query.ts`, `scripts/camara/corpus.py`, SQL tokenizer                                                        | [Factorial lexical experiment](evaluation/ir-understanding-2026-12-03/tokenization-summary.csv); expansion/stemming are experimental                       |
| Is HNSW actually used?                | `ck_search_dense` lets PostgreSQL choose the plan                                                                         | [59 SQL cases and ANN probes](evaluation/ir-understanding-2026-12-03/README.md); not proof of every authenticated HTTP plan                                |
| Are ranking metrics correct?          | `src/lib/evaluation-metrics.ts`, `scripts/camara/metrics.py` and shared fixtures                                          | [Recomputed metrics](evaluation/six-metrics-2026-11-30/); relevance validity is a separate question                                                        |
| Were qrels independently annotated?   | Historical assistant labels are retained; new dev labels have user-confirmed human provenance                             | [Prospective annotation record](evaluation/prospective-study-2026-12-04/README.md); dev double annotation covers 8/40 needs, not test                      |
| Is there a sealed test?               | The historical 20 remain dev; a later 72-query test was frozen before collection                                          | [Test freeze and pending labels](evaluation/prospective-study-2026-12-04/test/freeze-manifest.json); final test quality remains unmeasured                 |
| Are citations semantically verified?  | `CitationFilter` checks numeric source indices; follow-up has 60 automatically assessed line/index pairs                  | [Human citation worksheet](evaluation/followup-2026-12-04/citation-review.csv); the judge is uncalibrated and human precision is pending                   |
| Is the reranker worth its cost?       | Four methods are selectable; reranking has a hybrid fallback                                                              | [Measured long-context comparison](evaluation/followup-2026-12-04/README.md); component costs/latency are local, full cost and user utility remain unknown |
| Are access controls tested?           | Dated RLS migrations, server-only writer, `tests/database.test.ts`                                                        | Local PGlite roles are tested; this does not audit a deployed Supabase instance                                                                            |

## Keep these distinctions when reviewing

- Standalone BM25's selected b=0.5 differs from the joint hybrid optimum b=0.3. A tuple assembled from different experiments is not a validated optimum.
- ANN Recall@50 measures overlap with exact neighbors; relevance Recall@k uses qrels. ef_search=200 did not yield perfect ANN recall for every filter scope.
- The 59 actual-default SQL plans in `evaluation/ir-understanding-2026-12-03/live-function-plans.json` used exact search. Forcing HNSW with ef_search=40 gave ANN Recall@50 of 0.5510 without API filters, 0.5874 with an API filter and 0.4396 with API/version filters. This supports the review concern if an index plan is used; it does not show current default retrieval lost those neighbors.
- Report reranker failures and method coverage. Excluding fallback from successful-reranking metrics alone can create selection bias; use common query sets for paired comparisons.
- Two evaluation frameworks using gpt-4o-mini are not two independent judge models. A high reranker score suggests the need for independent annotation, not proof that circularity caused the score.
- Default pytest collection is the product suite. The six archived research modules above run separately; both paths are exercised in CI.
- The reranker contributes no exclusively positive pair to the expanded dev pool. Its nine positives exclusive among the four top-10 lists were already supplied by other pool sources; this is not proof of exhaustive judgments or absence of bias.
- The follow-up abstention judge labels some explicit negative-capability answers as non-abstentions. Its 50% negative-candidate rate is an uncalibrated classification, not a validated assistant failure rate.

## What remains to establish the final result

The new study selected BM25 0.9/0.5 and hybrid 0.9/0.3/RRF 60 using dev only. Test reranking uses the selected hybrid's candidates. These are per-system settings, so the comparison is not a fusion-only ablation. Production defaults are unchanged.

Test now needs its own blind labels, double annotation on at least 20% (the fixed B sample covers 16/72 needs), agreement before adjudication, and documented absence review for negative cases. Human bank review and dev annotation do not fill those test labels. Translate/evidence checks, complete pooling and human correctness are separate claims.

The portable analyzer rejects missing grades, altered evidence pairs, unresolved disagreements and answerability conflicts. It produces six metrics, family-aware intervals, paired tests, Holm, effects and descriptive strata when valid labels exist. It has an explicitly exploratory assistant-proposed-label mode; that does not close the independent human validation requirement. The new dev follow-up measures reranker variance and automated generation support; repeated generation variance, human citation precision, calibrated judges and deployed multi-turn chat evaluation remain pending. The controlled dialogues exercise model stages with an oracle API filter, not authentication, HTTP persistence or streaming.

The [historical publication scope](evaluation/PUBLICATION.md) and [prospective publication scope](evaluation/prospective-study-2026-12-04/PUBLICATION.md) identify excluded material and replay boundaries. Do not run recorded collectors, use --collect, change database state or invoke paid providers merely to review. Verification and metric reconstruction are offline; use a new output directory for derived analyses.
