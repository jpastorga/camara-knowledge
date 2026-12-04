# Curated publication scope

This release adds a reproducible prospective-study package, keeping the historical evidence intact. Source artifacts were copied byte-for-byte or deterministically gzip-compressed; the short query CSV exports scientific fields while omitting assistant/personal working-note columns. Full bilingual query texts and the source/query membership remain in queries.json.

The metadata correction from assistant identifiers to humano-A/humano-B and the later independence declaration are retained as user-declared provenance. Earlier wrong metadata is represented by original hashes and the correction record, without uploading duplicate backup spreadsheets. No grades, dates or grading comments were changed by that correction.

The dev analytical snapshot was produced before independence confirmation. Its historical pending fields remain unchanged; the later event and current-annotation-status.json document the current declared state. The test freeze occurred after confirmation and before any test query embedding or retrieval collection.

Original recorded code is provided for inspection, not as the review entry point. Frozen metadata refers to the local paths used during execution. source-map.json maps them to their published counterparts, and review.py verifies their original uncompressed hashes. The canonical corpus already published by the repository is reused. Recorded document-vector fingerprints are included; vectors and provider caches are not.

The reviewed scope excludes credentials, private caches, files named *.private.json, the local source packager, presentation/PDF, ZIPs, duplicated chunk directories, author-metadata backup CSVs, personal analysis notes and intermediate query-bank revisions. Dev annotation spreadsheets and comments are explicitly part of the scientific evidence approved for this publication.

The original collections remain local under artifacts/. No provider call is necessary for verification, development metric reconstruction, recreating blank test packets or analyzing completed test labels. A complete offline replay of original embedding/LLM calls is not claimed. Eight proposed answerable test cases were excluded for evidence gaps, 56 remain proposed answerable, and 16 are negative candidates. Test labels, final test metrics, generation/citation/abstention evaluation and judge calibration are not complete.
