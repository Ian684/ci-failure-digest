# CI Failure Digest — MVP specification (v0.1)

## Goal
Turn a local text log into a compact report of explicitly recognizable CI failures. No CI provider integration, root-cause analysis or automatic repair. Detection is heuristic, not proof that a build passed or failed.

## Interface

```
python digest.py INPUT [--format {markdown,json}] [--output PATH]
```

- `INPUT`: path to a local UTF-8 text file (UTF-8 BOM accepted). Any extension. Reject missing paths, directories, invalid UTF-8 and read errors. Do not accept stdin or URLs.
- `--format`: defaults to `markdown`; JSON is selected explicitly. Format is never inferred from extension.
- `--output`: write UTF-8 report with LF line endings to a file instead of stdout. Existing non-input output files may be overwritten; do not create missing parent directories. Refuse input/output aliasing (same path, symlink or existing hard link to input). On success with `--output`, stdout is empty.
- Report ends in exactly one newline. Diagnostic errors go to stderr, not the report. No traceback for anticipated I/O or decoding errors.
- Exit 0 for successful report generation even if failures are found. Exit 1 for file/encoding/output errors (including input-output aliasing), 2 for invalid CLI syntax (argparse). `--help` exits 0. The original CI exit code is data, not the tool's exit status.

## Parser contract
`parse_log(text: str) -> dict` returns the schema below. CLI strips a UTF-8 BOM through decoding; the function may also strip one leading BOM. Use `text.splitlines()` to count physical lines; trailing newline does not create an additional line. Empty string has zero lines. For each line, remove ANSI CSI sequences matching `\x1b\[[0-?]*[ -/]*[@-~]`, then strip leading/trailing whitespace. No other terminal control formats are recognized.

### Failure recognition
After normalization, apply these patterns in order, case-insensitively, and record at most one failure per line. `message` is the stripped capture, preserving original case and internal whitespace. Ignore captures that become empty.

| Pattern (Python regex, full line unless otherwise noted) | Kind | Capture |
|---|---|---|
| `^\[ERROR\]\s*(.+)$` | error | group 1 |
| `^##\[error\]\s*(.+)$` | error | group 1 |
| `^(?:ERROR|FATAL)\s*:\s*(.+)$` | error | group 1 |
| `^FAILED\s+(.+)$` | failed | group 1 |
| `^(.+?)\s+FAILED$` | failed | group 1 |

For other lines, do nothing. A line such as `[ERROR] test_config FAILED` is classified as `error` with message `test_config FAILED` due to priority. Warnings, plain sentences containing the word error, traceback continuation lines and unrelated text do not match unless they satisfy a pattern above. Timestamps/prefixes are not removed; timestamp-prefixed failure lines may be missed.

Group by `(kind, message)` with exact case-sensitive message equality. Preserve group order by first occurrence; list line numbers in ascending order. Duplicate error messages under different kinds are distinct. `failure_count` counts matched physical lines; `unique_failure_count` counts groups.

### CI exit code
Independently search normalized lines for either pattern below (case-insensitive, integer followed by no ASCII word character):

- `\bProcess (?:completed with exit code|exited with code)\s+(-?\d+)(?!\w)`

Use the final matching occurrence in file order (last match on a single line, if multiple); otherwise `null`. Exit-code lines do not themselves create a failure record unless they match a failure pattern. Nonzero exit code alone is allowed with zero extracted failures. Python's normal integer parsing applies; excessively large malformed numeric values may be treated as unsupported input data (do not crash on them).

### JSON schema
Emit precisely these keys; no path, time, platform or nondeterministic metadata. UTF-8 text, human-readable indentation (2 spaces), `ensure_ascii=False`.

```json
{
  "total_lines": 8,
  "failure_count": 4,
  "unique_failure_count": 3,
  "exit_code": 1,
  "failures": [
    {"kind": "error", "message": "test_config FAILED", "count": 1, "lines": [3]},
    {"kind": "error", "message": "FileNotFoundError: config.json", "count": 2, "lines": [4, 5]},
    {"kind": "failed", "message": "tests/test_cli.py::test_help", "count": 1, "lines": [6]}
  ]
}
```

This example is the supplied golden fixture. Empty failures produce an empty array, counts zero, and exit code null unless found in the log.

### Markdown contract
Use the following human-readable format. Put each message in an indented code block (four spaces) so log strings cannot inject Markdown headings, links, HTML or fences. Never interpolate untrusted text outside the code block. Report order is identical to JSON. Do not add any raw log lines beyond matched messages. The zero-failure report uses `No matching failure records.` in place of the numbered sections.

```markdown
# CI Failure Digest

- Total lines: 8
- Failure records: 4
- Unique failures: 3
- CI exit code: 1

## 1. error

Count: 1 | Lines: 3

    test_config FAILED
```

Continue with `## 2. error`, etc. Join physical line numbers with comma-space. Render a missing exit code as `unknown`. The report contains no assessment of actual build status.

## Non-goals and documented limitations
No GitHub API, downloads, AI, dashboards, configuration files, arbitrary log format recognition, automatic redaction, root-cause inference or performance claims. Read the file into memory; intended for ordinary local logs, not unbounded streams. The output can retain secrets in matching messages. Users must review/redact sensitive material before sharing. Do not promise security scanning or detection completeness.
