from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import digest


ROOT = Path(__file__).resolve().parents[1]
GOLDEN_LOG = ROOT / "examples" / "failed.log"
GOLDEN_JSON = ROOT / "examples" / "expected.json"


class ParseLogTests(unittest.TestCase):
    def test_a01_golden_log_matches_expected_data(self) -> None:
        expected = json.loads(GOLDEN_JSON.read_text(encoding="utf-8"))
        actual = digest.parse_log(GOLDEN_LOG.read_text(encoding="utf-8"))
        self.assertEqual(actual, expected)

    def test_a02_empty_log(self) -> None:
        self.assertEqual(
            digest.parse_log(""),
            {
                "total_lines": 0,
                "failure_count": 0,
                "unique_failure_count": 0,
                "exit_code": None,
                "failures": [],
            },
        )

    def test_a03_info_warnings_and_prose_are_not_failures(self) -> None:
        result = digest.parse_log(
            "INFO: error rate\nWARNING: caution\nEverything is OK"
        )
        self.assertEqual(result["failure_count"], 0)
        self.assertEqual(result["failures"], [])

    def test_a04_all_five_recognizers_include_fatal(self) -> None:
        result = digest.parse_log(
            "[ERROR] first\n"
            "##[error] second\n"
            "ERROR: third\n"
            "FATAL: fourth\n"
            "FAILED fifth\n"
            "sixth FAILED"
        )
        self.assertEqual(
            result["failures"],
            [
                {"kind": "error", "message": "first", "count": 1, "lines": [1]},
                {"kind": "error", "message": "second", "count": 1, "lines": [2]},
                {"kind": "error", "message": "third", "count": 1, "lines": [3]},
                {"kind": "error", "message": "fourth", "count": 1, "lines": [4]},
                {"kind": "failed", "message": "fifth", "count": 1, "lines": [5]},
                {"kind": "failed", "message": "sixth", "count": 1, "lines": [6]},
            ],
        )

    def test_a05_priority_selects_error_pattern_only(self) -> None:
        result = digest.parse_log("[ERROR] test_config FAILED")
        self.assertEqual(
            result["failures"],
            [
                {
                    "kind": "error",
                    "message": "test_config FAILED",
                    "count": 1,
                    "lines": [1],
                }
            ],
        )

    def test_a06_duplicates_group_and_first_seen_order_is_stable(self) -> None:
        result = digest.parse_log("ERROR: first\nERROR: second\nERROR: first")
        self.assertEqual(
            result["failures"],
            [
                {"kind": "error", "message": "first", "count": 2, "lines": [1, 3]},
                {"kind": "error", "message": "second", "count": 1, "lines": [2]},
            ],
        )
        self.assertEqual(result["failure_count"], 3)
        self.assertEqual(result["unique_failure_count"], 2)

    def test_a07_kind_case_and_internal_whitespace_are_distinct(self) -> None:
        result = digest.parse_log(
            "ERROR: Same message\nFAILED Same message\n"
            "ERROR: same message\nERROR: Same  message"
        )
        self.assertEqual(
            [(item["kind"], item["message"]) for item in result["failures"]],
            [
                ("error", "Same message"),
                ("failed", "Same message"),
                ("error", "same message"),
                ("error", "Same  message"),
            ],
        )

    def test_a08_ansi_and_outer_whitespace_are_normalized(self) -> None:
        result = digest.parse_log("\x1b[31m  [ERROR]  colored  \x1b[0m")
        self.assertEqual(
            result["failures"],
            [{"kind": "error", "message": "colored", "count": 1, "lines": [1]}],
        )

    def test_a09_crlf_blank_lines_and_missing_final_newline(self) -> None:
        result = digest.parse_log("INFO\r\n\r\nERROR: found\r\nFAILED final")
        self.assertEqual(result["total_lines"], 4)
        self.assertEqual(
            [item["lines"] for item in result["failures"]], [[3], [4]]
        )

    def test_a10_exit_code_patterns_choose_last_occurrence(self) -> None:
        self.assertIsNone(digest.parse_log("INFO: no status")["exit_code"])
        cases = {
            "Process completed with exit code 1": 1,
            "Process exited with code 0": 0,
            "Process exited with code -9": -9,
            "Process exited with code 2\nProcess completed with exit code 7": 7,
            "Process exited with code 2 and Process completed with exit code 8": 8,
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(digest.parse_log(text)["exit_code"], expected)

    def test_a11_nonzero_ci_exit_is_data_not_cli_failure(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            log_path = Path(directory) / "build.log"
            log_path.write_text("Process exited with code 9\n", encoding="utf-8")
            result = run_cli(str(log_path), "--format", "json")
        self.assertEqual(result.returncode, 0)
        parsed = json.loads(result.stdout)
        self.assertEqual(parsed["failure_count"], 0)
        self.assertEqual(parsed["exit_code"], 9)

    def test_a12_unicode_and_utf8_bom(self) -> None:
        message = "設定ファイルが見つかりません"
        self.assertEqual(
            digest.parse_log(f"ERROR: {message}")["failures"][0]["message"],
            message,
        )
        with tempfile.TemporaryDirectory() as directory:
            log_path = Path(directory) / "bom.log"
            log_path.write_bytes(("\ufeffERROR: " + message).encode("utf-8"))
            result = run_cli(str(log_path), "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["failures"][0]["message"], message)

    def test_a12_traditional_chinese_unicode_round_trip(self) -> None:
        message = "設定檔不存在，請確認路徑"
        with tempfile.TemporaryDirectory() as directory:
            log_path = Path(directory) / "traditional-chinese.log"
            log_path.write_text(f"ERROR: {message}\n", encoding="utf-8")
            result = run_cli(str(log_path), "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["failures"][0]["message"], message)

    def test_a13_default_markdown_has_required_summary_and_order(self) -> None:
        report = digest.render_markdown(
            digest.parse_log("ERROR: first\nFAILED second")
        )
        self.assertTrue(report.startswith("# CI Failure Digest\n"))
        self.assertIn("- Total lines: 2\n", report)
        self.assertIn("- Failure records: 2\n", report)
        self.assertIn("- Unique failures: 2\n", report)
        self.assertLess(report.index("## 1. error"), report.index("## 2. failed"))
        self.assertIn("Count: 1 | Lines: 1\n\n    first\n", report)

    def test_a14_markdown_special_characters_stay_in_code_block(self) -> None:
        message = "<script> # [link](https://example.invalid) `tick`"
        report = digest.render_markdown(digest.parse_log(f"ERROR: {message}"))
        self.assertIn(f"\n    {message}\n", report)
        self.assertNotIn(f"\n{message}\n", report)

    def test_a15_empty_markdown_uses_empty_message_and_unknown_exit(self) -> None:
        report = digest.render_markdown(digest.parse_log("INFO: clean"))
        self.assertIn("No matching failure records.", report)
        self.assertIn("- CI exit code: unknown\n", report)
        self.assertEqual(report.count("\n"), report.rstrip("\n").count("\n") + 1)

    def test_a21_deterministic_reports_across_repeated_runs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            log_path = Path(directory) / "log.txt"
            log_path.write_text("ERROR: stable\n", encoding="utf-8")
            first = run_cli(str(log_path), "--format", "json")
            second = run_cli(str(log_path), "--format", "json")
        self.assertEqual(first.returncode, 0)
        self.assertEqual(first.stdout.encode("utf-8"), second.stdout.encode("utf-8"))

    def test_a22_command_looking_messages_are_returned_as_data(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            marker = Path(directory) / "must-not-exist"
            log_path = Path(directory) / "log.txt"
            log_path.write_text(
                f"ERROR: touch {marker}\n", encoding="utf-8"
            )
            result = run_cli(str(log_path), "--format", "json")
            self.assertFalse(marker.exists())
        self.assertEqual(result.returncode, 0)
        self.assertIn(f"touch {marker}", json.loads(result.stdout)["failures"][0]["message"])


class CliTests(unittest.TestCase):
    def test_a01_json_cli_matches_golden_fixture(self) -> None:
        result = run_cli(str(GOLDEN_LOG), "--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), json.loads(GOLDEN_JSON.read_text()))

    def test_a13_cli_defaults_to_markdown(self) -> None:
        result = run_cli(str(GOLDEN_LOG))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("# CI Failure Digest\n"))
        self.assertEqual(result.stderr, "")

    def test_a16_output_file_has_one_lf_and_no_incidental_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            log_path = Path(directory) / "input.log"
            output_path = Path(directory) / "report.json"
            log_path.write_text("ERROR: written\n", encoding="utf-8")
            result = run_cli(
                str(log_path), "--format", "json", "--output", str(output_path)
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "")
            report_bytes = output_path.read_bytes()
            self.assertTrue(report_bytes.endswith(b"\n"))
            self.assertFalse(report_bytes.endswith(b"\n\n"))
            self.assertNotIn(b"\r\n", report_bytes)
            self.assertEqual(json.loads(report_bytes), digest.parse_log("ERROR: written\n"))
            self.assertEqual(
                {path.name for path in Path(directory).iterdir()},
                {"input.log", "report.json"},
            )

    def test_a17_missing_directory_and_invalid_utf8_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            missing_path = Path(directory) / "missing.log"
            folder_path = Path(directory) / "folder"
            folder_path.mkdir()
            invalid_path = Path(directory) / "invalid.log"
            invalid_path.write_bytes(b"\xff")
            for path in (missing_path, folder_path, invalid_path):
                with self.subTest(path=path):
                    result = run_cli(str(path))
                    self.assertEqual(result.returncode, 1)
                    self.assertIn("digest.py:", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertEqual(result.stdout, "")

    def test_a18_invalid_output_path_does_not_create_directories(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            log_path = Path(directory) / "input.log"
            absent_parent = Path(directory) / "missing" / "report.md"
            log_path.write_text("INFO: no failures\n", encoding="utf-8")
            result = run_cli(str(log_path), "--output", str(absent_parent))
            self.assertEqual(result.returncode, 1)
            self.assertIn("cannot write report", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse(absent_parent.parent.exists())

    def test_a19_input_output_aliases_are_refused(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "input.log"
            original = b"ERROR: preserve me\n"
            input_path.write_bytes(original)
            same_path = run_cli(str(input_path), "--output", str(input_path))
            self.assertEqual(same_path.returncode, 1)
            self.assertEqual(input_path.read_bytes(), original)
            alias_path = Path(directory) / "alias.log"
            try:
                os.link(input_path, alias_path)
            except (OSError, NotImplementedError) as error:
                self.skipTest(f"hard links are unavailable: {error}")
            hard_link = run_cli(str(input_path), "--output", str(alias_path))
            self.assertEqual(hard_link.returncode, 1)
            self.assertEqual(input_path.read_bytes(), original)

    def test_a19_symlink_output_alias_is_refused_when_supported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "input.log"
            original = b"ERROR: preserve me\n"
            input_path.write_bytes(original)
            symlink_path = Path(directory) / "symlink.log"
            try:
                symlink_path.symlink_to(input_path)
            except (OSError, NotImplementedError) as error:
                self.skipTest(f"symbolic links are unavailable: {error}")
            result = run_cli(str(input_path), "--output", str(symlink_path))
            self.assertEqual(result.returncode, 1)
            self.assertEqual(input_path.read_bytes(), original)

    def test_a20_argument_errors_and_help(self) -> None:
        missing = run_cli()
        unsupported = run_cli(str(GOLDEN_LOG), "--format", "xml")
        help_result = run_cli("--help")
        self.assertEqual(missing.returncode, 2)
        self.assertEqual(unsupported.returncode, 2)
        self.assertEqual(help_result.returncode, 0)
        self.assertIn("usage:", help_result.stdout)


def run_cli(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(ROOT / "digest.py"), *arguments],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


if __name__ == "__main__":
    unittest.main()
