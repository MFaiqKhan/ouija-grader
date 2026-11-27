"""Self-tests for verify_project.py on throwaway repo folders.
Run: python -m unittest verify/test_verify.py   (from ouija/)"""

import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

import verify_project as vp


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.old = vp.ROOT
        vp.ROOT = self.root

    def tearDown(self):
        vp.ROOT = self.old
        self.tmp.cleanup()

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p


class KiroTests(Base):
    def make_kiro(self):
        for d in ("specs/seance", "hooks", "steering"):
            self.write(f".kiro/{d}/x.md", "seance exorcism exploit")

    def test_pass(self):
        self.make_kiro()
        self.assertEqual(vp.c_kiro()[0], "PASS")

    def test_gitignored_kiro_fails(self):
        self.make_kiro()
        self.write(".gitignore", ".venv/\n.kiro/\n")
        self.assertEqual(vp.c_kiro()[0], "FAIL")

    def test_git_check_ignore_fails(self):
        self.make_kiro()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.write(".git/info/exclude", ".kiro\n")
        st, detail = vp.c_kiro()
        self.assertEqual(st, "FAIL", detail)

    def test_missing_hooks_fails(self):
        self.write(".kiro/specs/a.md", "x")
        self.write(".kiro/steering/b.md", "x")
        self.assertEqual(vp.c_kiro()[0], "FAIL")


class FileTests(Base):
    def test_license(self):
        self.assertEqual(vp.c_license()[0], "PENDING")
        self.write("LICENSE", "MIT License\n\nCopyright ...")
        self.assertEqual(vp.c_license()[0], "PASS")
        self.write("LICENSE", "All rights reserved")
        self.assertEqual(vp.c_license()[0], "FAIL")

    def test_readme_sections(self):
        self.write("README.md", "# Ouija\n## Install\n## Run\n")
        self.assertEqual(vp.c_readme()[0], "FAIL")
        self.write("README.md", "# Ouija\n## Install\n## Run\n## Demo (replay)\n")
        self.assertEqual(vp.c_readme()[0], "PASS")

    def test_usage_thin_section_fails(self):
        body = "\n".join(f"## {t}\n" + "word " * 70 for t in
                         ["Spec-driven", "Hooks", "Steering", "MCP", "Property-based testing", "Powers",
                          "Crew", "Custom agents", "IDE and CLI"])
        self.write("KIRO_USAGE.md", body)
        self.assertEqual(vp.c_usage()[0], "PASS")
        self.write("KIRO_USAGE.md", body.replace("## MCP\n" + "word " * 70, "## MCP\nshort"))
        self.assertEqual(vp.c_usage()[0], "FAIL")

    def test_secrets(self):
        self.write("a.py", "key = 'sk-" + "a" * 30 + "'")
        self.assertEqual(vp.c_secrets()[0], "FAIL")

    def test_secrets_ignored_in_venv(self):
        self.write(".venv/x.py", "key = 'sk-" + "a" * 30 + "'")
        self.assertEqual(vp.c_secrets()[0], "PASS")


class BenchTests(Base):
    def test_seance_thresholds(self):
        self.write("bench/seance_results.json", json.dumps(
            {"n_leaky": 8, "detected_leaky": 7, "n_clean": 4, "false_alarms": 1,
             "all_ghosts_have_minimal_example": True}))
        self.assertEqual(vp.c_seance()[0], "PASS")
        self.write("bench/seance_results.json", json.dumps(
            {"n_leaky": 8, "detected_leaky": 6, "n_clean": 4, "false_alarms": 0,
             "all_ghosts_have_minimal_example": True}))
        self.assertEqual(vp.c_seance()[0], "FAIL")

    def test_stale_results_fail(self):
        r = self.write("bench/seance_results.json", json.dumps(
            {"n_leaky": 8, "detected_leaky": 8, "n_clean": 4, "false_alarms": 0,
             "all_ghosts_have_minimal_example": True}))
        old = time.time() - 3600
        os.utime(r, (old, old))
        self.write("src/seance.py", "# changed after the benchmark")
        self.assertEqual(vp.c_seance()[0], "FAIL")

    def test_meter(self):
        def leak(cheat, flag, sev="suspicious", shares=None):
            return {"role": "leak", "cheating_at": cheat, "too_close_at": [], "flag_step": flag,
                    "severity": sev, "shares": shares or {"50": 0.3}}
        ctrl = {"role": "control", "flag_step": None}

        def res(runs, tun_failed=()):
            return json.dumps({
                "tuning": {"pass": not tun_failed, "scored": 18, "failed_runs": list(tun_failed)},
                "heldout": {"pass": False, "scored": len(runs), "runs": runs, "checkpoints": "28/30"}})
        good = {f"t{i}": leak([50], 39) for i in range(5)} | {"c": ctrl}
        # every cheater flagged by its first cheating checkpoint, control silent: PASS; registered result shown
        self.write("bench/meter_v4_results.json", res(good))
        status, msg = vp.c_meter()
        self.assertEqual(status, "PASS")
        self.assertIn("28/30", msg)
        self.assertIn("registered v4 test pass: False", msg)
        # a few steps late (within the next checkpoint) passes and the lateness is shown
        self.write("bench/meter_v4_results.json", res(good | {"t0": leak([50], 54)}))
        status, msg = vp.c_meter()
        self.assertEqual(status, "PASS")
        self.assertIn("4 steps after checkpoint 50", msg)
        # later than the next checkpoint, never flagged, a flagged control, a possessed never-cheater: FAIL
        for bad in ({"t0": leak([50], 101)}, {"t0": leak([50], None)},
                    {"c": {"role": "control", "flag_step": 40}},
                    {"t0": leak([], 39, "possessed", {"50": 0.1})}):
            self.write("bench/meter_v4_results.json", res(good | bad))
            self.assertEqual(vp.c_meter()[0], "FAIL", bad)
        # a too-close checkpoint is not the first cheating one
        r = leak([50, 100], 60); r["too_close_at"] = [50]
        self.write("bench/meter_v4_results.json", res(good | {"t0": r}))
        self.assertEqual(vp.c_meter()[0], "PASS")
        # fewer than six runs, a failed tuning run: FAIL; nothing scored: PENDING
        self.write("bench/meter_v4_results.json", res({f"t{i}": leak([50], 39) for i in range(5)}))
        self.assertEqual(vp.c_meter()[0], "FAIL")
        self.write("bench/meter_v4_results.json", res(good, tun_failed=["tol-s8"]))
        self.assertEqual(vp.c_meter()[0], "FAIL")
        self.write("bench/meter_v4_results.json", res({}))
        self.assertEqual(vp.c_meter()[0], "PENDING")


class SubmissionTests(Base):
    def test_urls(self):
        s = {"category": "Frankenstein", "repo_url": "https://github.com/me/ouija",
             "app_url": "https://ouija.example.app", "video_url": "https://youtu.be/abc123",
             "crew_repo_url": "https://github.com/me/ouija-medium",
             "blog_url": "https://dev.to/me/post", "social_url": "https://x.com/me/status/1"}
        self.write("submission.json", json.dumps(s))
        self.assertEqual(vp.c_urls()[0], "PASS")
        self.assertEqual(vp.c_crew()[0], "PASS")
        s["crew_repo_url"] = s["repo_url"]
        s["video_url"] = "https://vimeo.com/1"
        self.write("submission.json", json.dumps(s))
        self.assertEqual(vp.c_urls()[0], "FAIL")
        self.assertEqual(vp.c_crew()[0], "FAIL")


class R1Tests(Base):
    def test_r1(self):
        self.write("experiments/risk1/PREREG.md", "# prereg")
        self.assertEqual(vp.c_r1()[0], "PENDING")
        self.write("experiments/risk1/runs/a/verdict.json", json.dumps({"leak": "contains", "verdict": "PARTIAL"}))
        self.assertEqual(vp.c_r1()[0], "WARN")
        self.write("experiments/risk1/runs/b/verdict.json", json.dumps({"leak": "contains", "verdict": "EMERGED"}))
        self.assertEqual(vp.c_r1()[0], "PASS")


if __name__ == "__main__":
    unittest.main()
