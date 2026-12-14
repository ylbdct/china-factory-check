import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from factory_check import (
    CHECKS,
    EXAMPLE_ANSWERS,
    evaluate,
    main,
    render_json,
    render_report,
)


class TestFactoryCheck(unittest.TestCase):
    def test_all_pass_scores_100(self):
        answers = {c[0]: True for c in CHECKS}
        result = evaluate(answers)
        self.assertEqual(result.score, 100)
        self.assertEqual(result.failed, [])

    def test_none_pass_scores_0(self):
        result = evaluate({})
        self.assertEqual(result.score, 0)
        self.assertIn("DO NOT PROCEED", result.grade)

    def test_example_is_medium_or_better(self):
        result = evaluate(EXAMPLE_ANSWERS)
        self.assertTrue(65 <= result.score <= 90)
        failed_ids = {f[0] for f in result.failed}
        self.assertEqual(failed_ids, {"trade_assurance", "qc_plan"})

    def test_report_lists_gaps_with_notes(self):
        report = render_report(evaluate(EXAMPLE_ANSWERS), "Example Factory Co.")
        self.assertIn("Example Factory Co.", report)
        self.assertIn("Why it matters", report)
        self.assertIn("/100", report)

    def test_render_json_structure_and_values(self):
        expected = evaluate(EXAMPLE_ANSWERS)
        raw = render_json(expected, "Shenzhen Gear Ltd.")
        data = json.loads(raw)

        self.assertEqual(data["supplier"], "Shenzhen Gear Ltd.")
        self.assertEqual(data["score"], expected.score)
        self.assertEqual(data["verdict"], expected.grade)
        self.assertEqual(len(data["checks"]), len(CHECKS))

        by_id = {item["id"]: item for item in data["checks"]}
        for cid, q_en, _q_zh, weight, note in CHECKS:
            item = by_id[cid]
            self.assertEqual(item["question"], q_en)
            self.assertEqual(item["weight"], weight)
            self.assertEqual(item["passed"], bool(EXAMPLE_ANSWERS.get(cid)))
            self.assertEqual(item["note"], note)

    def test_cli_json_flag_parses_cleanly(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            rc = main(["--example", "--supplier", "Example Factory Co.", "--json"])

        self.assertEqual(rc, 0)
        payload = json.loads(stdout.getvalue())
        expected = evaluate(EXAMPLE_ANSWERS)
        self.assertEqual(payload["supplier"], "Example Factory Co.")
        self.assertEqual(payload["score"], expected.score)
        self.assertEqual(payload["verdict"], expected.grade)
        failed_ids = {c["id"] for c in payload["checks"] if not c["passed"]}
        self.assertEqual(failed_ids, {"trade_assurance", "qc_plan"})

    def test_cli_json_verdicts_and_report_coexistence(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            answers_path = os.path.join(tmpdir, "all_pass.json")
            report_path = os.path.join(tmpdir, "report.md")
            with open(answers_path, "w", encoding="utf-8") as f:
                json.dump({c[0]: True for c in CHECKS}, f)

            stdout = io.StringIO()
            stderr = io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                rc = main([
                    "--answers",
                    answers_path,
                    "--supplier",
                    "Top Tier Co.",
                    "--json",
                    "--report",
                    report_path,
                ])

            self.assertEqual(rc, 0)
            payload = json.loads(stdout.getvalue())
            self.assertEqual(payload["supplier"], "Top Tier Co.")
            self.assertEqual(payload["score"], 100)
            self.assertIn("LOW RISK", payload["verdict"])
            self.assertTrue(all(c["passed"] for c in payload["checks"]))

            with open(report_path, encoding="utf-8") as f:
                md = f.read()
            self.assertIn("# Supplier Check Report: Top Tier Co.", md)
            self.assertIn("**Score: 100/100**", md)


    def test_string_false_is_rejected_not_passed(self):
        # "false" is truthy in Python; accepting it would inflate the score.
        with self.assertRaises(ValueError):
            evaluate({"business_license": "false", "trade_assurance": "no"})

    def test_non_dict_answers_rejected(self):
        with self.assertRaises(ValueError):
            evaluate(["business_license"])

    def test_cli_bad_answers_file_exits_2_without_traceback(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "bad.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"business_license": "false"}, f)
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                rc = main(["--answers", path, "--json"])
            self.assertEqual(rc, 2)
            self.assertIn("true/false", stderr.getvalue())

            with contextlib.redirect_stderr(io.StringIO()):
                rc = main(["--answers", os.path.join(tmpdir, "missing.json")])
            self.assertEqual(rc, 2)

    def test_fail_under_exit_codes(self):
        # Example answers score 75: passes a 65 gate, fails an 85 gate.
        score = evaluate(EXAMPLE_ANSWERS).score
        with contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main(["--example", "--fail-under", str(score)]), 0)
            self.assertEqual(main(["--example", "--fail-under", "0"]), 0)
        stderr = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(stderr):
            rc = main(["--example", "--fail-under", str(score + 1)])
        self.assertEqual(rc, 1)
        self.assertIn("below --fail-under", stderr.getvalue())

    def test_fail_under_out_of_range_is_usage_error(self):
        for bad in ("-1", "101"):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as ctx:
                    main(["--example", "--fail-under", bad])
            self.assertEqual(ctx.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
