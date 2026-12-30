#!/usr/bin/env python3
"""Regression tests for everyday asks and community-reported prompts."""
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import field_check as fc  # noqa: E402


def cli(*args):
    return subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "field_check.py")] + list(args),
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=ROOT)


class TestCommunityEdgeCases(unittest.TestCase):
    def test_reported_cases(self):
        with open(os.path.join(ROOT, "tests", "fixtures", "community_edge_cases.json"), encoding="utf-8") as f:
            cases = json.load(f)["cases"]
        self.assertTrue(cases)
        for case in cases:
            with self.subTest(prompt=case["prompt"]):
                prompt = case["prompt"]
                p = cli("diagnose", "--prompt", prompt, "--json")
                self.assertIn(p.returncode, (0, 1), p.stderr)
                r = json.loads(p.stdout)
                self.assertEqual(r.get("mode", "build"), case["expected_mode"])
                self.assertEqual(r["status"], case["expected_status"])
                self.assertEqual(p.returncode, 0 if case["expected_status"] == "ready" else 1)
                if case["expected_mode"] == "quick_ask":
                    self.assertEqual(r["score"], 100)
                    self.assertEqual(r["issues"], [])
                    self.assertEqual(r["note"], fc.QUICK_ASK_NOTE)
                else:
                    issues = fc.detect(prompt)
                    self.assertEqual([i["mode"] for i in r["issues"]], [k for k in fc.MODES if k in issues])
                    self.assertEqual(r["score"], fc.score(issues))

    def test_published_examples_unchanged(self):
        expected = (
            ("newcomer_vague.txt", 10, "needs_tightening", 1),
            ("stuck_loop.txt", 50, "needs_tightening", 1),
            ("avid_scoped.txt", 100, "ready", 0),
        )
        for name, score, status, code in expected:
            with self.subTest(example=name):
                p = cli("diagnose", "--file", os.path.join("examples", name), "--json")
                r = json.loads(p.stdout)
                self.assertEqual((r["score"], r["status"], p.returncode), (score, status, code))
                self.assertNotEqual(r.get("mode"), "quick_ask")

    def test_quick_ask_text_output(self):
        p = cli("diagnose", "--prompt", "find me a good burger spot near me tonight lol")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("mode: quick ask", p.stdout)
        self.assertIn("readiness score: 100/100", p.stdout)
        self.assertIn("status: READY", p.stdout)
        self.assertIn(fc.QUICK_ASK_NOTE, p.stdout)
        self.assertNotIn("rewritten scoped template", p.stdout)

    def test_long_and_multiline_asks_stay_strict(self):
        long_prompt = "what is the weather " + " ".join(["today"] * fc.QUICK_ASK_MAX_WORDS)
        for prompt in (long_prompt, "what is the weather today\nwhere can I get lunch"):
            with self.subTest(prompt=prompt):
                self.assertFalse(fc.is_quick_ask(prompt))
                self.assertEqual(fc.diagnose(prompt)["score"], fc.score(fc.detect(prompt)))

    def test_quick_ask_respects_level_flag(self):
        r = fc.diagnose("what time does Target close", "avid")
        self.assertEqual(r["level"], "avid")
        self.assertEqual(r["level_source"], "flag")
        self.assertEqual(r["status"], "ready")


if __name__ == "__main__":
    unittest.main()
