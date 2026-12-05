#!/usr/bin/env python3
import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location("verify", pathlib.Path(__file__).with_name("verify-coverage-source.py"))
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)

class CoverageSourceTest(unittest.TestCase):
    def setUp(self):
        self.repo = "owner/hidden-nx"
        self.data = dict(id=123, workflow_id=verify.WORKFLOW_ID,
                         name=verify.WORKFLOW_NAME, head_branch=verify.BRANCH,
                         head_repository={"full_name": self.repo},
                         repository={"full_name": self.repo}, event="push",
                         status="completed", conclusion="success", head_sha="a"*40)

    def test_good(self):
        self.assertEqual(verify.verify(self.data, self.repo, "123"), "a"*40)

    def test_reject_other_runs(self):
        for key, value in [("id", 124), ("workflow_id", 1), ("name", "other"),
                           ("head_branch", "other"), ("head_repository", {"full_name": "fork/repo"}),
                           ("repository", None), ("event", "pull_request"),
                           ("status", "in_progress"), ("conclusion", "failure"),
                           ("head_sha", "bad")]:
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    verify.verify(dict(self.data, **{key: value}), self.repo, "123")

    def test_reject_non_numeric_id(self):
        for value in ("", "123/other", "abc"):
            with self.assertRaises(ValueError):
                verify.verify(self.data, self.repo, value)

if __name__ == "__main__":
    unittest.main()
