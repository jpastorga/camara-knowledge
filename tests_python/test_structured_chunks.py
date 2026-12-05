"""Synthetic regression cases for structured evidence boundaries."""

import unittest
import yaml
from scripts.camara.structured_chunks import structured_chunks


class StructuredChunkBoundaryTests(unittest.TestCase):
    def test_escaped_pointers_and_lists_retain_every_value(self):
        values = ["first " * 100, "second " * 100]
        chunks = structured_chunks(
            "Example", {}, "schema", "/schema", {"a/b~c": values}, max_chars=300
        )
        parts = {}
        for chunk in chunks:
            self.assertLessEqual(len(chunk["content"]), 300)
            document = yaml.safe_load(chunk["content"])
            self.assertTrue(document["section_path"].startswith("/schema/a~1b~0c/"))
            index = int(document["section_path"].split("/")[-1])
            parts.setdefault(index, []).append(
                (document["text_part"], document["data"])
            )
        self.assertEqual(
            ["".join(text for _, text in sorted(parts[index])) for index in range(2)],
            values,
        )

    def test_no_room_for_text_or_scalar_fails_explicitly(self):
        for value in ["evidence", 123]:
            with (
                self.subTest(value=value),
                self.assertRaisesRegex(ValueError, "no room"),
            ):
                structured_chunks(
                    "Example",
                    {"context": "x" * 100},
                    "schema",
                    "/schema",
                    value,
                    max_chars=20,
                )

    def test_oversized_constraints_remain_recoverable_evidence(self):
        required = ["field_" + str(index) for index in range(200)]
        value = {
            "type": "object",
            "required": required,
            "properties": {"child": {"description": "details " * 1000}},
        }
        chunks = structured_chunks(
            "Example", {}, "schema", "/schema", value, max_chars=500
        )
        recovered = []
        for chunk in chunks:
            document = yaml.safe_load(chunk["content"])
            self.assertLessEqual(len(chunk["content"]), 500)
            if document["section_path"].startswith("/schema/required/"):
                recovered.append(
                    (int(document["section_path"].rsplit("/", 1)[1]), document["data"])
                )
        self.assertEqual([text for _, text in sorted(recovered)], required)
