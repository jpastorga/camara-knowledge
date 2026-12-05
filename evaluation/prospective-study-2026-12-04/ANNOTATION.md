# Annotation policy

The question is the target, not the retrieval method. Apply any API/version restriction explicitly requested by the question. Incompatible versions are 0 even if their text is similar.

- **0:** no useful evidence for a requested component; repeated metadata alone is insufficient.
- **1:** partial useful evidence, including an example that confirms only part of a rule.
- **2:** direct evidence for at least one requested component. A multi-component question may have several grade-2 chunks supporting different components.

Blank means unjudged and must not become 0. Preserve stable annotator identifiers and timezone-qualified dates. Record uncertainty in comments; do not infer complete absence from a retrieved pool. Additional relevant chunks can be proposed by ID/source and should be incorporated for both annotators without revealing prior grades.

A reviews the full pool. B independently reviews all candidates of the prespecified sample. Work separately without retrieval methods, ranks, scores, reference answers, model-origin notes or the other annotator's labels. Keep originals, calculate weighted kappa and confusion before discussion, then document adjudicator/date/reason for each resolution.

The sample unit is the information need, not each chunk as an independent question. Preserve paraphrase/version dependencies in family-aware uncertainty estimates. Similar topic or a shared large chunk alone does not prove identical information needs.

An answerable proposal without a judged positive, or a negative proposal with a positive, requires a documented answerability review. Do not silently remove these cases to improve the average. Known relevant judgments are incomplete corpus judgments: report pooling limits, unjudged coverage and N/A conventions.

Negative retrieval results do not by themselves measure whether a generator abstains. Human bank review, relevance annotation, answer correctness, citation support and LLM-judge calibration are distinct tasks.
