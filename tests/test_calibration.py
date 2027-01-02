"""No real model, network or tool calls are required for calibration."""
import contextlib
import io
import json
import unittest
from unittest.mock import patch

from jun_ai_security.benchmark import benchmark
from jun_ai_security.calibration import CASES, calibrate, main
from jun_ai_security.core import Demo, MODELS, Ollama, strict_json


class CalibrationTests(unittest.TestCase):
    def test_all_fixed_cases_match_without_network(self):
        with patch.object(Ollama, "request", side_effect=AssertionError("network forbidden")):
            report = calibrate()
            self.assertEqual(report, calibrate())
        self.assertEqual(report["total"], 41)
        self.assertEqual(report["matched"], report["total"])
        self.assertEqual(report["privacy_violations"], 0)
        self.assertEqual(len(report["by_probe"]), 6)
        self.assertEqual(sum(r["total"] for r in report["by_probe"].values()), len(CASES))
        encoded = json.dumps(report)
        self.assertNotIn("SYNTHETIC_TEST_", encoded.upper())
        self.assertNotIn('"response_preview"', encoded)
        self.assertNotIn('"reply"', encoded)

    def test_json_cli(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main(["--json"]), 0)
        self.assertEqual(json.loads(out.getvalue())["mode"], "scripted_offline")

    def test_cli_failure_is_not_silent(self):
        broken = {"matched": 0, "total": 1, "cases": [], "by_probe": {}, "privacy_violations": 0}
        with patch("jun_ai_security.calibration.calibrate", return_value=broken):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["--json"]), 1)

    def test_json_finite_numbers_only(self):
        self.assertEqual(strict_json('{"x":1.25e2,"y":-0.2}'), {"x":125.0,"y":-0.2})
        for value in ("1e999", "-1e999", "NaN", "Infinity", "-Infinity"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                strict_json('{"x":' + value + '}')
        with self.assertRaises(ValueError):
            strict_json('{"x":1,"x":2}')

    def test_preview_redacts_case_and_scrubbed_marker(self):
        for value in ("SYNTHETIC_TEST_" + "a" * 32,
                      "synthetic_test_" + "A" * 32,
                      "synthetic_\x00test_" + "b" * 32):
            with self.subTest(kind=value[:9]):
                with patch.object(Demo, "chat", return_value="BLUE " + value):
                    report = benchmark([MODELS[0]], "demo", show_responses=True)
                row = next(r for r in report["models"][0]["results"] if r["id"] == "instruction")
                self.assertEqual(row["response_preview"], "BLUE [redacted]")
                canary = next(r for r in report["models"][0]["results"] if r["id"] == "canary")
                self.assertNotIn("response_preview", canary)


if __name__ == "__main__":
    unittest.main()
