# Published research evidence

This publication adds the 225 research files selected for review to the application repository. Start with [the research index](README.md) and [the consolidated report](research-delivery-2026-12-03/README.md). The application commit immediately before publication is `c25cb866d5a995fcacd3487a405918a5cf7f97ab`.

The historical experiment covers 20 questions (16 with known relevant chunks and four without an answer) on snapshot `cd6092c2-ccf0-592a-aeeb-12962fade770`: eight APIs, 41 API/version combinations and 589 chunks. Parameter selection and ablations reused this development set. The proposed expanded query bank is a draft; independent human judgments, test sealing, judge calibration and manual citation review remain pending.

## Publication scope and provenance

[publication-manifest.json](publication-manifest.json) lists delivered paths and SHA-256 hashes. This publication does not rerun historical experiments or turn the current application commit into the commit of an earlier experiment. Historical execution metadata and numeric artifacts remain unchanged. Statements such as “local”, “not published” or “publication pending” inside dated study reports describe their state when written; this page records the subsequent publication. The research index has been updated for the current publication.

The selected corpus and original retrieval runs are included under `artifacts/evaluation/selected-2026-11-29/`. Earlier failed stopword runs, provider response caches, document embedding caches, credentials, private notes and the local review packager are excluded. References to earlier retry directories in the v4 execution metadata preserve provenance; those earlier directories are not delivered.

## Offline verification

From the repository root, install the research dependencies in a Python 3.12+ virtual environment:

```sh
python -m pip install -r requirements-research.txt
python -m unittest tests_python.test_parameter_sweep tests_python.test_ir_understanding tests_python.test_rag_pipeline_study tests_python.test_methodology_statistics tests_python.test_recompute_evaluation tests_python.test_stopword_evaluation
python -m scripts.recompute_evaluation --directory evaluation/selected-2026-11-29-en --output artifacts/recomputed-en
```

The regressions and metric recalculation use frozen local inputs and make no provider calls. Product tests retain their separate default pytest collection. Optional generation/judge runs additionally require `requirements-ragas.txt` and provider configuration.

Provider and embedding caches are deliberately not included. Recalculation of archived metrics is supported; a fully offline replay of every LLM/embedding ablation is not. Do not run `--collect` or provider experiment scripts merely to inspect results: they can make billable calls. Preserve historical files and use a new output directory when creating another experiment.
