# Acceptance criteria

Use standard-library `unittest`. Tests must be deterministic, offline, independent of the host repository state and work across Windows and Linux. Temporary files should live in `tempfile.TemporaryDirectory`; run CLI subprocesses using `sys.executable`. Use the supplied golden fixtures without editing them.

## Required cases

| ID | Case | Required assertion |
|---|---|---|
| A01 | Golden log | `parse_log` and JSON CLI output equal `examples/expected.json` as data |
| A02 | Empty log | 0 lines, zero counts, null exit code, empty array |
| A03 | Info/warnings/ordinary prose | No false positives for `INFO: error rate`, `WARNING: caution`, `Everything is OK` |
| A04 | Five recognizers | All five SPEC patterns match with expected kind and captured text (include FATAL as well) |
| A05 | Priority | `[ERROR] test_config FAILED` gives only one error with exact message |
| A06 | Duplicate and ordering | Same exact message/kind groups, correct physical lines, stable first-seen ordering |
| A07 | Distinct groups | Different kind, case or internal whitespace remains distinct |
| A08 | ANSI and whitespace | CSI colored `[ERROR]` line matches; leading/trailing whitespace removed |
| A09 | CRLF, blanks, no last newline | Physical line numbers and total are correct |
| A10 | Exit codes | Absent -> null; both phrase styles, 0, negative and multiple matches -> last |
| A11 | Nonzero CI exit without matched failures | Zero counts; detected code retained; CLI exits 0 |
| A12 | Unicode and BOM | UTF-8 Chinese message round-trips; BOM-prefixed file parsed correctly |
| A13 | Default Markdown | Required header, counts, group order, lines and message code block |
| A14 | Markdown special characters | Message containing `<script>`, `#`, `[link](https://example.invalid)` and backticks remains in indented code block |
| A15 | No failure Markdown | `No matching failure records.` and `unknown` exit code if absent |
| A16 | `--output` | Valid JSON file, exactly one trailing LF, empty stdout; no incidental file writes |
| A17 | Missing/directory/invalid UTF-8 input | Exit 1, stderr diagnostic, no report or traceback |
| A18 | Invalid output path | Exit 1; no traceback; no directory creation |
| A19 | Same input and output | Exit 1; input bytes preserved; test hard link where available, skip only unsupported link creation |
| A20 | Argument errors and help | Missing input, unsupported format -> 2; help -> 0 |
| A21 | Determinism | Identical arguments/input yield byte-identical reports across repeated runs on same system |
| A22 | Untrusted contents | Command-looking messages are returned as data; do not execute or create files mentioned in logs |

Use additional tests for any discovered edge cases. Do not aim for a numerical coverage percentage without a measured coverage tool; report actual test results. Tests may combine related cases, but every ID must be mapped to a test name in the implementation report.

## Final gates
- All required tests pass locally, or report precisely which tests are blocked and why.
- Example JSON matches expected data. Markdown output matches required structure.
- Python syntax compilation passes.
- CI workflow configured for Python 3.10/3.13 on Linux and Windows; remote execution status reported separately.
- README accurately describes actual implemented features, CLI, limitations, reproduction and license status.
- No third-party runtime/test dependencies, unrelated files, secrets, unverified claims, or implementation stubs remain.
