#!/usr/bin/env python3
"""Unit tests for scripts/field_check.py (stdlib unittest only)."""
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "field_check.py")
EXAMPLES = os.path.join(ROOT, "examples")
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import field_check as fc  # noqa: E402

AVID = open(os.path.join(EXAMPLES, "avid_scoped.txt"), encoding="utf-8").read()
NEWCOMER = open(os.path.join(EXAMPLES, "newcomer_vague.txt"), encoding="utf-8").read()
STUCK = open(os.path.join(EXAMPLES, "stuck_loop.txt"), encoding="utf-8").read()


def run(*args, stdin=None):
    return subprocess.run([sys.executable, SCRIPT] + list(args), input=stdin,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=ROOT)


def modes(text):
    return set(fc.detect(text))


class TestFailureModes(unittest.TestCase):
    def test_vague_hype_money(self):
        self.assertIn("vague_hype", modes("Make me money with AI"))

    def test_vague_hype_dollar(self):
        self.assertIn("vague_hype", modes("make $10k this month"))

    def test_vague_hype_everything(self):
        self.assertIn("vague_hype", modes("fix everything"))

    def test_vague_hype_viral(self):
        self.assertIn("vague_hype", modes("make it go viral"))

    def test_no_hype_in_scoped_prompt(self):
        self.assertNotIn("vague_hype", modes(AVID))

    def test_missing_deliverable(self):
        self.assertIn("missing_deliverable", modes("Help me please, I am curious"))

    def test_deliverable_by_path(self):
        self.assertNotIn("missing_deliverable", modes("Create out/notes.md"))

    def test_deliverable_by_noun(self):
        self.assertNotIn("missing_deliverable", modes("Write a script"))

    def test_missing_verification(self):
        self.assertIn("missing_verification", modes("Write a script scripts/a.py"))

    def test_verification_exit_code(self):
        self.assertNotIn("missing_verification", modes("Write scripts/a.py; success = exit code 0"))

    def test_verification_tests(self):
        self.assertNotIn("missing_verification", modes("Write scripts/a.py and run the tests"))

    def test_missing_stop_boundary(self):
        self.assertIn("missing_stop_boundary", modes("Write scripts/a.py and run the tests"))

    def test_stop_rule_present(self):
        self.assertNotIn("missing_stop_boundary", modes("Write scripts/a.py, run tests, at most 2 retries"))

    def test_do_not_modify_is_boundary(self):
        self.assertNotIn("missing_stop_boundary", modes("Write scripts/a.py; do not modify README.md"))

    def test_dont_stop_is_not_a_boundary(self):
        self.assertIn("missing_stop_boundary", modes("Fix scripts/a.py and don't stop until it works"))

    def test_multi_goal_bundling(self):
        self.assertIn("multi_goal_bundling", modes("Rewrite the app, update the docs, and deploy it"))

    def test_multi_goal_numbered_list(self):
        self.assertIn("multi_goal_bundling", modes("1. build a site 2. write a post 3. make a logo"))

    def test_single_goal_not_bundled(self):
        self.assertNotIn("multi_goal_bundling", modes(AVID))


class TestScoring(unittest.TestCase):
    def test_score_bounds(self):
        for text in (AVID, NEWCOMER, STUCK, "help", "everything"):
            s = fc.diagnose(text)["score"]
            self.assertGreaterEqual(s, 0)
            self.assertLessEqual(s, 100)

    def test_perfect_score(self):
        r = fc.diagnose(AVID)
        self.assertEqual(r["score"], 100)
        self.assertEqual(r["status"], "ready")
        self.assertEqual(r["issues"], [])

    def test_weights_sum(self):
        r = fc.diagnose(NEWCOMER)
        expected = 100 - sum(fc.MODES[i["mode"]]["weight"] for i in r["issues"])
        self.assertEqual(r["score"], max(0, expected))

    def test_non_blocking_only_can_be_ready(self):
        # Missing stop boundary costs 15 -> 85, above threshold and not blocking.
        r = fc.diagnose("Write a script scripts/a.py and run the tests")
        self.assertEqual([i["mode"] for i in r["issues"]], ["missing_stop_boundary"])
        self.assertEqual(r["score"], 85)
        self.assertEqual(r["status"], "ready")

    def test_blocking_issue_never_ready(self):
        r = fc.diagnose("Make me money by writing scripts/a.py, verified by tests, at most 2 retries")
        self.assertLess(r["score"], 100)
        self.assertEqual(r["status"], "needs_tightening")

    def test_template_mentions_original_and_gates(self):
        t = fc.diagnose(NEWCOMER)["scoped_template"]
        self.assertIn("Original request", t)
        self.assertIn("Verification:", t)
        self.assertIn("Stop rule:", t)
        self.assertIn("Deliverable:", t)

    def test_stuck_template_has_recovery(self):
        self.assertIn("Recovery:", fc.diagnose(STUCK, "stuck")["scoped_template"])

    def test_avid_template_has_reuse(self):
        self.assertIn("SKILL.md", fc.diagnose(AVID, "avid")["scoped_template"])


class TestLevels(unittest.TestCase):
    def test_infer_newcomer(self):
        self.assertEqual(fc.diagnose(NEWCOMER)["level"], "newcomer")

    def test_infer_stuck(self):
        self.assertEqual(fc.diagnose(STUCK)["level"], "stuck")

    def test_infer_avid(self):
        self.assertEqual(fc.diagnose(AVID)["level"], "avid")

    def test_flag_overrides_inference(self):
        r = fc.diagnose(NEWCOMER, "avid")
        self.assertEqual(r["level"], "avid")
        self.assertEqual(r["level_source"], "flag")
        self.assertEqual(r["next_steps"], fc.NEXT_STEPS["avid"])

    def test_next_steps_per_segment(self):
        for lvl in fc.LEVELS:
            self.assertEqual(fc.diagnose("Write a script", lvl)["next_steps"], fc.NEXT_STEPS[lvl])
            self.assertTrue(fc.NEXT_STEPS[lvl])

    def test_checklist_per_segment(self):
        for lvl in fc.LEVELS:
            c = fc.checklist(lvl)
            self.assertEqual(c["level"], lvl)
            self.assertGreaterEqual(len(c["items"]), 5)
            self.assertIn("@Frohmanian", c["help"])
            self.assertIn("open a GitHub issue", c["help"])
            self.assertNotIn("DM", c["help"])


class TestCLI(unittest.TestCase):
    def test_newcomer_example_exit_1(self):
        p = run("diagnose", "--file", "examples/newcomer_vague.txt")
        self.assertEqual(p.returncode, 1)
        self.assertIn("NEEDS TIGHTENING", p.stdout)
        self.assertIn("Vague hype", p.stdout)

    def test_stuck_example_exit_1(self):
        p = run("diagnose", "--file", "examples/stuck_loop.txt")
        self.assertEqual(p.returncode, 1)
        self.assertIn("level: stuck", p.stdout)
        self.assertIn("Multiple goals bundled", p.stdout)

    def test_avid_example_exit_0(self):
        p = run("diagnose", "--file", "examples/avid_scoped.txt")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("READY", p.stdout)
        self.assertIn("100/100", p.stdout)

    def test_prompt_flag(self):
        p = run("diagnose", "--prompt", AVID)
        self.assertEqual(p.returncode, 0)

    def test_stdin_dash(self):
        p = run("diagnose", "--file", "-", stdin=AVID)
        self.assertEqual(p.returncode, 0)

    def test_level_flag_cli(self):
        p = run("diagnose", "--file", "examples/newcomer_vague.txt", "--level", "stuck")
        self.assertIn("level: stuck (flag)", p.stdout)
        self.assertIn("next steps (stuck)", p.stdout)

    def test_json_output_diagnose(self):
        p = run("diagnose", "--file", "examples/stuck_loop.txt", "--json")
        self.assertEqual(p.returncode, 1)
        d = json.loads(p.stdout)
        for key in ("score", "status", "issues", "checks", "scoped_template", "next_steps", "level", "help"):
            self.assertIn(key, d)
        self.assertEqual(len(d["checks"]), 5)
        self.assertIn("@Frohmanian", d["help"])
        self.assertNotIn("DM", d["help"])

    def test_json_output_ready(self):
        p = run("diagnose", "--file", "examples/avid_scoped.txt", "--json")
        self.assertEqual(p.returncode, 0)
        self.assertEqual(json.loads(p.stdout)["status"], "ready")

    def test_checklist_cli_all_levels(self):
        for lvl in fc.LEVELS:
            p = run("checklist", "--level", lvl)
            self.assertEqual(p.returncode, 0)
            self.assertIn("[ ]", p.stdout)
            self.assertIn("Leave a reply to @Frohmanian on X or open a GitHub issue", p.stdout)
            self.assertNotIn("DM", p.stdout)

    def test_checklist_json(self):
        p = run("checklist", "--level", "newcomer", "--json")
        self.assertEqual(p.returncode, 0)
        self.assertEqual(json.loads(p.stdout)["level"], "newcomer")

    def test_checklist_requires_level(self):
        self.assertEqual(run("checklist").returncode, 2)

    def test_invalid_level(self):
        self.assertEqual(run("diagnose", "--prompt", "x", "--level", "expert").returncode, 2)

    def test_missing_input(self):
        self.assertEqual(run("diagnose").returncode, 2)

    def test_empty_prompt(self):
        self.assertEqual(run("diagnose", "--prompt", "   ").returncode, 2)

    def test_unreadable_file(self):
        p = run("diagnose", "--file", "examples/does-not-exist.txt")
        self.assertEqual(p.returncode, 2)
        self.assertIn("cannot read", p.stderr)

    def test_prompt_and_file_exclusive(self):
        self.assertEqual(run("diagnose", "--prompt", "x", "--file", "examples/avid_scoped.txt").returncode, 2)

    def test_no_command_prints_help(self):
        p = run()
        self.assertEqual(p.returncode, 2)
        self.assertIn("diagnose", p.stdout)

    def test_help_footer_in_diagnose(self):
        out = run("diagnose", "--prompt", "help").stdout
        self.assertIn("@Frohmanian", out)
        self.assertNotIn("DM", out)

    def test_stdlib_only(self):
        src = open(SCRIPT, encoding="utf-8").read()
        imports = [l.split()[1] for l in src.splitlines() if l.startswith("import ") or l.startswith("from ")]
        self.assertTrue(set(imports) <= {"argparse", "json", "re", "sys"}, imports)


class TestRepoHygiene(unittest.TestCase):
    def test_no_absolute_workspace_paths(self):
        bad = []
        for base, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
            for f in files:
                if f.endswith((".png", ".pyc")):
                    continue
                path = os.path.join(base, f)
                if "/" + "workspace/" in open(path, encoding="utf-8", errors="ignore").read():
                    bad.append(os.path.relpath(path, ROOT))
        self.assertEqual(bad, [])

    def test_cards_present_and_sized(self):
        # Read width/height straight from the PNG IHDR chunk (stdlib only, never skipped).
        import struct
        names = ["card_01_cover.png", "card_02_newcomers.png", "card_03_avid.png",
                 "card_04_recovery.png", "card_05_quickstart.png"]
        for n in names:
            path = os.path.join(ROOT, "cards", n)
            self.assertTrue(os.path.exists(path), n)
            with open(path, "rb") as f:
                head = f.read(24)
            self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n", n)
            self.assertEqual(head[12:16], b"IHDR", n)
            self.assertEqual(struct.unpack(">II", head[16:24]), (1600, 1050), n)


if __name__ == "__main__":
    unittest.main()
