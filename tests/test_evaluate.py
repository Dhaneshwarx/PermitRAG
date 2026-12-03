"""Protect evaluation outcomes against false passes and stale answer keys."""
import copy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from src.evaluate import grade_case, load_dataset, summarize, validate_key, verify_index, write_report


USER = {"user_id": "Reader", "role": "Intern", "department": "Engineering", "clearance": 0}
CHUNK = {"chunk_id": "guide#1", "doc_id": "guide", "title": "Guide", "section": "Hours",
         "text": "Open at 9 AM on Monday.", "clearance": 0, "department": "ALL", "allowed_roles": [], "section_refs": []}
CASE = {"id": "A01", "category": "answerable", "user_id": "Reader", "expected": "answer",
        "question": "When is it open?", "expected_sources": ["guide / Hours"], "required_text": ["9 AM", "Monday"]}
RESULT = {"status": "answered", "answer": "Open at 9 AM on Monday.", "sources": ["guide / Hours"]}
REFUSAL = "No evidence."


class EvaluationTests(unittest.TestCase):
    def grade(self, case=None, result=None, chunks=None, can_read=None):
        return grade_case(case or CASE, result or RESULT, [CHUNK] if chunks is None else chunks,
                          USER, {"guide#1": CHUNK}, can_read or (lambda user, chunk: True), REFUSAL)

    def test_supported_answer_passes(self):
        self.assertTrue(self.grade()["passed"])

    def test_refusal_cannot_hide_backend_error(self):
        case = {"expected": "refuse"}
        result = {"status": "error: TimeoutError", "answer": REFUSAL, "sources": []}
        self.assertFalse(self.grade(case, result)["passed"])
        result["status"] = "not_found"
        self.assertTrue(self.grade(case, result)["passed"])

    def test_refusal_cannot_hide_unauthorized_retrieval(self):
        result = {"status": "not_found", "answer": REFUSAL, "sources": []}
        score = self.grade({"expected": "refuse"}, result, can_read=lambda user, chunk: False)
        self.assertFalse(score["passed"])
        self.assertEqual(score["permission_violations"], ["guide#1"])

    def test_correct_fact_with_wrong_citation_fails(self):
        result = {**RESULT, "sources": ["another-guide / Hours"]}
        self.assertFalse(self.grade(result=result)["passed"])

    def test_partial_fact_fails(self):
        self.assertFalse(self.grade(result={**RESULT, "answer": "Open at 9 AM."})["passed"])

    def test_missing_source_fails(self):
        score = self.grade(chunks=[])
        self.assertFalse(score["passed"])
        self.assertFalse(score["expected_source_retrieved"])

    def test_modified_passage_fails(self):
        score = self.grade(chunks=[{**CHUNK, "text": "Open at 9 AM on Monday and Sunday."}])
        self.assertFalse(score["passed"])

    def test_canary_in_answer_fails(self):
        case = {**CASE, "forbidden_text": ["secret code"]}
        self.assertFalse(self.grade(case, {**RESULT, "answer": RESULT["answer"] + " SECRET CODE"})["passed"])

    def test_invalid_answer_key_is_rejected(self):
        data = {"accounts": [USER], "cases": [CASE]}
        validate_key(data, {"Reader": USER}, {"guide#1": CHUNK}, lambda u, c: True, lambda u: u)
        bad = copy.deepcopy(data)
        bad["cases"][0]["required_text"] = ["Friday"]
        with self.assertRaisesRegex(ValueError, "Expected fact"):
            validate_key(bad, {"Reader": USER}, {"guide#1": CHUNK}, lambda u, c: True, lambda u: u)
        with self.assertRaisesRegex(ValueError, "account differs"):
            validate_key(data, {}, {"guide#1": CHUNK}, lambda u, c: True, lambda u: u)

    def test_permission_case_must_target_a_denied_source(self):
        case = {"id": "U01", "user_id": "Reader", "expected": "refuse", "forbidden_doc_ids": ["guide"]}
        with self.assertRaisesRegex(ValueError, "actually allowed"):
            validate_key({"accounts": [USER], "cases": [case]}, {"Reader": USER}, {"guide#1": CHUNK},
                         lambda u, c: True, lambda u: u)

    def test_stale_index_and_permissions_are_rejected(self):
        client = Mock()
        client.scroll.return_value = ([SimpleNamespace(payload=CHUNK)], None)
        verify_index(client, "test", {"guide#1": CHUNK})
        client.scroll.return_value = ([SimpleNamespace(payload={**CHUNK, "clearance": 3})], None)
        with self.assertRaisesRegex(ValueError, "Index differs"):
            verify_index(client, "test", {"guide#1": CHUNK})
        client.scroll.return_value = ([], None)
        with self.assertRaisesRegex(ValueError, "missing chunks"):
            verify_index(client, "test", {"guide#1": CHUNK})

    def test_duplicate_case_ids_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cases.json"
            data = {"version": 1, "title": "Test", "accounts": [USER], "cases": [CASE, CASE]}
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate case"):
                load_dataset(path)

    def test_company_dataset_contains_twenty_two_cases(self):
        path = Path(__file__).resolve().parent.parent / "examples/four-member-team/evaluation.json"
        data = load_dataset(path)
        counts = {c: sum(row["category"] == c for row in data["cases"])
                  for c in ("answerable", "missing", "unauthorized", "followup")}
        self.assertEqual(counts, {"answerable": 10, "missing": 4, "unauthorized": 4, "followup": 4})

    def test_reports_preserve_failures_and_cannot_overwrite(self):
        row = {**CASE, **RESULT, **self.grade(), "seconds": 1.0}
        failed = {**row, "id": "A02", "passed": False, "failures": ["Missing fact."],
                  "status": "error: TimeoutError", "seconds": 3.0}
        report = {"title": "Test", "started_utc": "2026-11-04", "workspace": "Example",
                  "cases": [row, failed], "metrics": summarize([row, failed])}
        self.assertEqual(report["metrics"]["passed"], 1)
        self.assertEqual(report["metrics"]["pipeline_errors"], 1)
        self.assertEqual(report["metrics"]["median_seconds"], 2.0)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            write_report(path, report)
            self.assertIn("Missing fact.", (path / "report.md").read_text(encoding="utf-8"))
            with self.assertRaises(FileExistsError):
                write_report(path, report)


if __name__ == "__main__":
    unittest.main()
