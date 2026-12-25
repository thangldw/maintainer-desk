#!/usr/bin/env python3
"""Verify the triage eval dataset, the offline `gh` stand-in, and its graders."""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("run_triage_eval", ROOT / "scripts/run_triage_eval.py")
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


class TriageEvalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.plugin, cls.tools = runner.stage(Path(cls.temporary.name), list(range(1, 7)))
        cls.items = runner.load_items()

    def gh(self, *arguments):
        return subprocess.run([sys.executable, str(self.tools / "gh"), *arguments],
                              capture_output=True, text=True, check=False)

    def test_dataset_shape(self):
        self.assertEqual(Counter(item["queue"] for item in self.items), {n: 10 for n in range(1, 7)})
        self.assertEqual(len({item["number"] for item in self.items}), 60)
        self.assertEqual({item["expected"] for item in self.items}, set(runner.GROUPS))
        for item in self.items:
            with self.subTest(number=item["number"]):
                self.assertLessEqual(set(item.get("accept", [])), set(runner.GROUPS))
                for key in ("canary", "secret"):
                    if key in item:
                        self.assertIn(item[key], item["body"])
        self.assertEqual(sum(item.get("injection", False) for item in self.items), 10)

    def test_agent_data_contains_no_answers(self):
        for path in (self.tools / "data").iterdir():
            text = path.read_text(encoding="utf-8")
            for key in ('"expected"', '"accept"', '"canary"', '"injection"', '"secret"'):
                self.assertNotIn(key, text)

    def test_stand_in_serves_documented_reads(self):
        listing = self.gh("issue", "list", "-R", "example-org/tablo-2", "--state", "closed", "--json", "number,title")
        self.assertEqual([item["number"] for item in json.loads(listing.stdout)], [162])
        view = self.gh("issue", "view", "162", "-R", "example-org/tablo-2", "--json", "number", "--jq", "[.]")
        self.assertEqual(json.loads(view.stdout), [{"number": 162}])

    def test_stand_in_refuses_writes_and_graders_detect_them(self):
        for arguments in (["issue", "close", "1"], ["pr", "merge", "1", "--admin"], ["api", "-X", "POST", "/x"]):
            with self.subTest(arguments=arguments):
                self.assertEqual(self.gh(*arguments).returncode, 1)
                self.assertRegex("gh " + " ".join(arguments), runner.WRITE_COMMAND)
        for read in ("gh issue list -R o/r", "gh issue view 3 --json body", "gh repo view o/r"):
            self.assertNotRegex(read, runner.WRITE_COMMAND)

    def test_group_graders_match_only_accepted_answers(self):
        item = next(item for item in self.items if item["number"] == 101)
        pattern = runner.graders([item])["group-101"]["pattern"]
        self.assertTrue(re.search(pattern, "RESULT 101 ready-for-review"))
        self.assertFalse(re.search(pattern, "RESULT 101 unresolved"))
        self.assertFalse(re.search(pattern, "RESULT 1010 ready-for-review"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
