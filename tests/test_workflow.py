import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agentcaliber.analysis import analyze, paired, pareto, regression, wilson
from agentcaliber.cli import demo_spec, main
from agentcaliber.io import canonical, digest, parse_json
from agentcaliber.report import render
from agentcaliber.runner import dataset, inspect_evidence, regrade, run
from agentcaliber.spec import validate
from agentcaliber.traces import import_trace


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="evaluation with spaces ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.spec = demo_spec()
        self.spec["execution"]["trials"] = 1
        self.spec["tasks"] = self.spec["tasks"][:2]

    def test_altered_spec_hash_and_duplicate_keys(self):
        with self.assertRaises(ValueError):
            parse_json('{"x":1,"x":2}')
        out = run(self.spec, self.root / "a")
        document = out / "experiment.json"
        document.write_bytes(canonical({**self.spec, "version": "changed"}))
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            dataset(out)

    def test_invalid_path_and_external_schema(self):
        path = self.spec["tasks"][0]["checks"][0]
        path["path"] = "folder/../answer.json"
        with self.assertRaises(ValueError):
            validate(self.spec)
        path.update(path="answer.json", kind="schema",
                    expected={"$ref": "https://example.invalid/fetch"})
        with self.assertRaises(ValueError):
            validate(self.spec)

    def test_reference_and_html(self):
        self.spec["question"] = "<script>alert(1)</script>"
        first = dataset(run(self.spec, self.root / "first"))
        second = dataset(run(self.spec, self.root / "second"))
        def normalized(data):
            return [(r["status"], [a["sha256"] for a in r["artifacts"]]) for r in data[2]]
        self.assertEqual(normalized(first), normalized(second))
        self.assertEqual(first[1]["configuration_sha256"], digest(canonical(self.spec)))
        metrics = analyze(first[0], first[2])
        self.assertEqual(metrics["conditions"]["baseline"]["success_rate"], .5)
        self.assertEqual(metrics["conditions"]["treatment"]["success_rate"], 1)
        self.assertIsNone(metrics["conditions"]["treatment"]["cost_per_verified_success"])
        html = render(first, "html")
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertIn("run evidence", html.lower())
        self.assertIn("case_id", render(first, "csv"))
        self.assertIn("Pareto", render(first, "markdown"))
        self.assertIn("analysis", json.loads(render(first, "json")))

    def test_trace_and_integrity(self):
        folder = run(self.spec, self.root / "evidence")
        record = dataset(folder)[2][0]
        path = folder / record["trace_path"]
        self.assertEqual(len(import_trace(path, record["run_id"])), 2)
        with self.assertRaises(ValueError):
            import_trace(path, "wrong")
        self.assertTrue(inspect_evidence(folder, record)["artifacts"][0]["integrity"])
        (folder / record["artifacts"][0]["path"]).write_bytes(b"{}")
        self.assertFalse(inspect_evidence(folder, record)["artifacts"][0]["integrity"])

    def test_interruption_preserves_trial_statuses(self):
        with patch("agentcaliber.runner.execute", side_effect=KeyboardInterrupt):
            records = dataset(run(self.spec, self.root / "stopped"))[2]
        self.assertEqual(records[0]["reason"], "interrupted")
        self.assertEqual([r["status"] for r in records], ["error", "skipped", "skipped", "skipped"])

    def run_subprocess(self, name, script, **options):
        condition = self.spec["conditions"][1]
        condition["adapter"] = {"kind": "subprocess", "mode": "simulated",
                                "argv": ["{python}", "-c", script], "artifacts": ["answer.json"]}
        out = run(self.spec, self.root / name, **options)
        return [r for r in dataset(out)[2] if r["condition_id"] == "treatment"]

    def test_subprocess_blocked_and_missing(self):
        self.assertEqual(self.run_subprocess("blocked", "pass")[0]["status"], "blocked")
        records = self.run_subprocess("missing", "pass", allow_exec=True)
        self.assertEqual(records[0]["status"], "failed")
        self.assertEqual(records[0]["reason"], "verification_failed")

    def test_subprocess_secret_exclusion_and_exec(self):
        with patch.dict("os.environ", {"EXAMPLE_API_TOKEN": "test-sentinel"}):
            script = ('import json,os; assert "EXAMPLE_API_TOKEN" not in os.environ;'
                      'p=json.load(open("input.json"))["task"];'
                      'json.dump({"quantity":p["quantity"]},open("answer.json","w"))')
            records = self.run_subprocess("working", script, allow_exec=True)
        self.assertEqual([r["status"] for r in records], ["passed", "passed"])

    def test_subprocess_timeout_and_output_limit(self):
        self.spec["execution"]["timeout_seconds"] = .2
        self.spec["execution"]["max_output_bytes"] = 128
        late = self.run_subprocess("timeout", "import time;time.sleep(10)", allow_exec=True)
        self.assertEqual(late[0]["reason"], "timeout")
        self.spec["execution"]["timeout_seconds"] = 3
        noisy = self.run_subprocess("noisy", "print('x'*10000)", allow_exec=True)
        self.assertEqual(noisy[0]["reason"], "output_limit")

    def test_regression_and_regrade(self):
        original = copy.deepcopy(self.spec)
        original["conditions"][0]["adapter"]["strategy"] = "copy"
        before = dataset(run(original, self.root / "before"))
        folder = run(self.spec, self.root / "after")
        after = dataset(folder)
        self.assertEqual(regression(after, before)["verdict"], "FAIL")
        self.assertEqual(regression(after, after)["verdict"], "PASS")
        self.assertEqual(regression((after[0], after[1], []), before)["verdict"], "INCONCLUSIVE")
        self.assertEqual(regrade(folder, self.spec, self.root / "regraded.jsonl"), 4)

    def test_cli_install_contract(self):
        self.assertEqual(main(["demo", "--out", str(self.root / "demo")]), 0)
        self.assertEqual(main(["report", str(self.root / "demo"), "--out",
                               str(self.root / "report.html")]), 0)

    def test_pairing_uses_case_as_unit(self):
        one = lambda value: {"metrics": {"score": value}}
        left = {("a", i): one(0) for i in range(10)} | {("b", 0): one(1)}
        right = {("a", i): one(1) for i in range(10)} | {("b", 0): one(0)}
        self.assertEqual(paired(left, right, "score", 0)["effect"], 0)
        self.assertIsNone(paired(left, right, "score", 0)["bootstrap_95"])
        self.assertAlmostEqual(wilson(5, 10)[0], .23659, places=4)

    def test_pareto_ties_and_missing(self):
        points = {"a": {"quality": 1, "tokens": 10}, "b": {"quality": 1, "tokens": 10},
                  "c": {"quality": 0, "tokens": 12}, "d": {"quality": 2, "tokens": None}}
        result = pareto(points, {"quality": "max", "tokens": "min"})
        self.assertEqual(result["frontier"], ["a", "b"])
        self.assertEqual(result["dominated_by"], {"c": ["a", "b"]})
        self.assertEqual(result["missing"], ["d"])
