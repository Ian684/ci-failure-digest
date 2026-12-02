<!-- banner:start -->
<p align="center"><img src="docs/images/banner.png" alt="ci-failure-digest" width="100%"></p>
<!-- banner:end -->

# CI Failure Digest

CI Failure Digest is a deterministic, offline Python 3.10+ command-line tool
that extracts and groups explicitly recognizable failure records from a local
UTF-8 CI text log. It uses only the Python standard library. Detection is
heuristic: a report is not proof that a build passed or failed.

<!-- glance:start -->
## At a glance

![ci-failure-digest terminal demo](docs/images/demo.gif)

### Quick start

```sh
git clone https://github.com/Ian684/ci-failure-digest.git
cd ci-failure-digest
python digest.py examples/failed.log
python digest.py examples/failed.log --format json
```

### Architecture

![ci-failure-digest architecture](docs/images/architecture.svg)

### Example results

![Occurrences per unique failure in `examples/failed.log`.](docs/images/results.svg)

*Occurrences per unique failure in `examples/failed.log`. Generated from the tool's own output on the bundled examples.*

<!-- glance:end -->

## Usage

```sh
python digest.py examples/failed.log
python digest.py examples/failed.log --format json
python digest.py examples/failed.log --format markdown --output report.md
```

The default format is Markdown. JSON is selected explicitly; the output file
extension never changes the format. Successful reports are written to stdout,
or to `--output` with no stdout output. Existing output files may be overwritten,
but parent directories are not created. The tool refuses to overwrite the input
file, including through a symlink or hard link.

The JSON report contains `total_lines`, `failure_count`,
`unique_failure_count`, `exit_code`, and `failures`. Each failure has a `kind`,
`message`, `count`, and ordered physical `lines`. Groups preserve their first
occurrence, and messages are grouped by exact, case-sensitive equality.

The parser recognizes `[ERROR] ...`, `##[error] ...`, `ERROR: ...`,
`FATAL: ...`, `FAILED ...`, and `... FAILED` lines, case-insensitively. ANSI
CSI color/control sequences and leading/trailing whitespace are removed before
matching. It also reports the final `Process completed with exit code N` or
`Process exited with code N` value as data; that value does not determine the
CLI process exit status.

## Errors and limitations

Missing, unreadable, non-file, or non-UTF-8 inputs and unwritable output paths
produce a diagnostic on stderr and exit with status 1. Invalid command-line
syntax exits with status 2; `--help` exits with status 0. A successful report
exits with status 0 even when the log contains failures.

The tool reads one local file into memory. It does not access CI providers,
network services, or other files based on log contents. It does not infer root
causes, recognize arbitrary log formats, redact secrets, or promise complete
failure detection. Matching messages can contain sensitive data; review and
redact reports before sharing them. Do not treat log contents as instructions.

## Development and verification

Run the standard-library test suite and syntax compilation with:

```sh
python -m unittest discover -s tests -v
python -m compileall -q digest.py tests
python digest.py examples/failed.log --format json
python digest.py examples/failed.log --format markdown
```

GitHub Actions runs the unit tests on Ubuntu and Windows with Python 3.10 and
3.13.

## License

This project is distributed under the MIT License. See [LICENSE](LICENSE).
Copyright (c) 2026 Ian684.
