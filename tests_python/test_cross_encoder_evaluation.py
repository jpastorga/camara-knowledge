import tempfile
import unittest
from pathlib import Path
from scripts import evaluate_cross_encoder as study


class CrossEncoderEvaluationTests(unittest.TestCase):
    def setUp(self):
        self.queries = [
            {
                "id": "a",
                "split": "dev",
                "answerability_proposal": True,
                "family_id": "f1",
                "query_en": "a?",
                "query_es": "¿a?",
            },
            {
                "id": "b",
                "split": "dev",
                "answerability_proposal": True,
                "family_id": "f2",
                "query_en": "b?",
                "query_es": "¿b?",
            },
            {
                "id": "n",
                "split": "dev",
                "answerability_proposal": False,
                "family_id": "f3",
                "query_en": "n?",
                "query_es": "¿n?",
            },
        ]
        self.runs = {}
        for q in self.queries:
            ranking = [{"id": "x", "score": 1}, {"id": "y", "score": 0.5}]
            self.runs[q["id"]] = {
                "bm25": ranking,
                "semantic": ranking,
                "hybrid": ranking,
                "rerank": {"ranking": ranking, "applied": True},
            }
        self.labels = {"a": {"x": 2, "y": 0}, "b": {"x": 2}, "n": {"x": 0, "y": 0}}
        self.records = {
            q["id"]: {
                "ranking": ["x", "y"],
                "applied": True,
                "elapsed_ms": 10,
                "usage": {"truncated_pairs": []},
                "error": None,
            }
            for q in self.queries
        }

    def test_unknowns_are_not_zero_and_all_methods_share_the_same_subset(self):
        result, rows, missing = study.analyze(
            self.queries, self.runs, self.labels, self.records
        )
        self.assertEqual(result["answerable_queries"], 2)
        self.assertEqual(result["fully_judged_queries"], 1)
        self.assertFalse(result["full_sample_comparison_available"])
        self.assertEqual(result["missing_top10_pairs"], 1)
        self.assertEqual(missing, {("b", "y")})
        self.assertEqual(len(result["comparison"]), 5)
        for method in result["comparison"]:
            self.assertEqual(method["queries"], 1)
            self.assertEqual(method["ndcg_at_10"], 1)
        incomplete = next(
            r for r in rows if r["query_id"] == "b" and r["method"] == "cross_encoder"
        )
        self.assertIsNone(incomplete["ndcg_at_10"])

    def test_failure_uses_hybrid_instead_of_excluding_the_query(self):
        self.labels["b"]["y"] = 0
        self.records["b"] = {
            "ranking": ["x", "y"],
            "applied": False,
            "elapsed_ms": 5,
            "usage": None,
            "error": "inference failed",
        }
        self.runs["b"]["rerank"] = {"ranking": [], "applied": False}
        result, _, _ = study.analyze(self.queries, self.runs, self.labels, self.records)
        self.assertTrue(result["full_sample_comparison_available"])
        self.assertEqual(result["answerable_fallbacks"], 1)
        self.assertEqual(result["fully_judged_queries"], 2)
        for method in result["comparison"]:
            self.assertEqual(method["queries"], 2)
            self.assertEqual(method["ndcg_at_10"], 1)

    def test_cross_encoder_only_unknown_does_not_leave_baselines_on_larger_sample(self):
        candidates = ["x", "y"] + [f"z{i}" for i in range(9)]
        self.runs["b"]["hybrid"] = [
            {"id": cid, "score": 1 / (i + 1)} for i, cid in enumerate(candidates)
        ]
        self.runs["b"]["bm25"] = [{"id": "y", "score": 1}, {"id": "x", "score": 0.5}]
        self.labels["b"] = {cid: (2 if cid == "x" else 0) for cid in candidates[:10]}
        self.records["b"]["ranking"] = ["z8"] + candidates[:9]
        result, rows, missing = study.analyze(
            self.queries, self.runs, self.labels, self.records
        )
        self.assertEqual(missing, {("b", "z8")})
        for method in result["comparison"]:
            self.assertEqual(method["queries"], 1)
            self.assertEqual(method["ndcg_at_10"], 1)
        excluded_baseline = next(
            r for r in rows if r["query_id"] == "b" and r["method"] == "bm25"
        )
        self.assertAlmostEqual(excluded_baseline["ndcg_at_10"], 0.6309297535714575)

    def test_invalid_rankings_are_rejected_not_scored(self):
        for ranking in [["x", "x"], ["unknown"], []]:
            with self.subTest(ranking=ranking):
                self.records["a"]["ranking"] = ranking
                with self.assertRaises(ValueError):
                    study.analyze(self.queries, self.runs, self.labels, self.records)

    def test_negative_needs_do_not_enter_ranking_means(self):
        result, rows, missing = study.analyze(
            self.queries, self.runs, self.labels, self.records
        )
        self.assertEqual(result["negative_queries"], 1)
        self.assertEqual(len(rows), 10)
        self.assertFalse(any(r["query_id"] == "n" for r in rows))

    def test_blind_packet_has_blank_labels_and_refuses_overwrite(self):
        corpus = {
            "y": {
                "id": "y",
                "content": "field: value",
                "title": "YAML",
                "source_url": "https://example.com/spec",
            }
        }
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "packet"
            study.annotation_packet(output, {("b", "y")}, self.queries, corpus)
            import csv

            with (output / "judgments.csv").open() as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["grade"], "")
            self.assertEqual(rows[0]["annotator"], "")
            self.assertEqual(rows[0]["reviewed_at"], "")
            self.assertNotIn("method", rows[0])
            self.assertNotIn("score", rows[0])
            self.assertEqual(
                (output / rows[0]["chunk_file"]).read_text(), "field: value"
            )
            with self.assertRaises(ValueError):
                study.annotation_packet(output, {("b", "y")}, self.queries, corpus)

    def test_incomplete_collection_cannot_be_reported_as_full_sample(self):
        del self.records["b"]
        with self.assertRaises(ValueError):
            study.analyze(self.queries, self.runs, self.labels, self.records)

    def test_resume_rejects_changed_inference_runtime(self):
        from unittest.mock import patch

        with patch.object(study, "runtime_versions", return_value={"torch": "new"}):
            with self.assertRaises(ValueError):
                study.check_runtime({"versions": {"torch": "old"}, "torch_threads": 4})

    def test_protocol_accepts_cuda_without_changing_model_or_precision_budget(self):
        queries, _, _ = study.inputs()
        protocol = {
            "input_sha256": study.input_hashes(),
            "model": {**study.MODEL, "device": "cuda"},
            "split": "dev",
            "query_ids": [q["id"] for q in queries],
        }
        study.check_protocol(protocol)
        protocol["model"]["max_length"] = 512
        with self.assertRaises(ValueError):
            study.check_protocol(protocol)

    def test_resume_rejects_different_gpu_hardware(self):
        from unittest.mock import patch

        with patch.object(study, "runtime_versions", return_value={"torch": "same"}):
            with self.assertRaises(ValueError):
                study.check_runtime(
                    {
                        "versions": {"torch": "same"},
                        "torch_threads": 4,
                        "hardware": {"gpu_name": "GPU A"},
                    },
                    hardware={"gpu_name": "GPU B"},
                )

    def test_sealed_report_replays_without_models_and_rejects_tampering(self):
        import contextlib
        import io

        queries, runs, _ = study.inputs()
        protocol = {
            "input_sha256": study.input_hashes(),
            "model": study.MODEL,
            "split": "dev",
            "query_ids": [q["id"] for q in queries],
        }
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            study.save(output / "protocol.json", protocol)
            records = {}
            for q in queries:
                candidates = study.candidate_ids(runs[q["id"]])
                scores = list(range(10, 0, -1))
                records[q["id"]] = {
                    "query_id": q["id"],
                    "candidate_ids": candidates,
                    "ranking": candidates[:10],
                    "scores": scores,
                    "applied": True,
                    "error": None,
                    "elapsed_ms": 10,
                    "usage": {
                        **study.MODEL,
                        "candidate_count": len(candidates),
                        "truncated_pairs": [],
                        "results": [
                            {"index": i, "relevance_score": s}
                            for i, s in enumerate(scores)
                        ],
                    },
                }
            study.save(
                output / "records.json",
                {
                    "protocol_sha256": study.sha(output / "protocol.json"),
                    "warmups": [],
                    "records": records,
                },
            )
            with contextlib.redirect_stdout(io.StringIO()):
                study.report(output)
                study.report(output, verify=True)
            result = study.read(output / "summary.json")
            self.assertEqual(result["fully_judged_queries"], 32)
            ce = next(r for r in result["comparison"] if r["method"] == "cross_encoder")
            self.assertAlmostEqual(ce["ndcg_at_10"], 0.610405, places=6)
            (output / "per-query.csv").write_text("tampered")
            with self.assertRaises(ValueError):
                study.report(output, verify=True)


if __name__ == "__main__":
    unittest.main()
