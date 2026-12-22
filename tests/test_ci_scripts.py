from __future__ import annotations

from contextlib import redirect_stdout
import io
import unittest
from unittest.mock import patch

from scripts.bind_pr_evidence import actual_changes
from scripts.extract_pr_evidence import extract
from scripts.verify_reviewers import verify


class CiHelperTests(unittest.TestCase):
    def test_extract_uses_latest_prguard_comment(self) -> None:
        comments = [
            {"author": {"login": "one"}, "body": "```prguard\n{\"rule_version\": \"old\"}\n```"},
            {"author": {"login": "two"}, "body": "说明\n```prguard\n{\"rule_version\": \"new\"}\n```"},
        ]
        result = extract(comments)
        self.assertEqual(result["rule_version"], "new")
        self.assertEqual(result["source_comment_author"], "two")

    def test_extract_rejects_missing_evidence(self) -> None:
        with self.assertRaises(ValueError):
            extract([{"body": "没有结构化证据"}])

    def test_github_approval_must_match_user_and_commit(self) -> None:
        evidence = {
            "target_commit": "a" * 40,
            "human_review": {"decision": "approved", "reviewer": "reviewer"},
        }
        reviews = [
            {
                "author": {"login": "reviewer"},
                "state": "APPROVED",
                "commit": {"oid": "a" * 40},
            }
        ]
        with redirect_stdout(io.StringIO()):
            verify(evidence, reviews)
        reviews[0]["commit"]["oid"] = "b" * 40
        with self.assertRaises(ValueError):
            verify(evidence, reviews)

    def test_no_human_claim_needs_no_github_review_lookup(self) -> None:
        verify({"target_commit": "a" * 40, "human_review": None}, [])

    @patch("scripts.bind_pr_evidence.subprocess.run")
    def test_numstat_is_converted_to_actual_changes(self, run) -> None:
        run.return_value.returncode = 0
        run.return_value.stdout = "10\t2\tsrc/a.py\n3\t0\tdocs/b.md\n"
        run.return_value.stderr = ""
        self.assertEqual(
            actual_changes("a" * 40, "b" * 40),
            [
                {"file": "src/a.py", "added": 10, "deleted": 2},
                {"file": "docs/b.md", "added": 3, "deleted": 0},
            ],
        )


if __name__ == "__main__":
    unittest.main()
