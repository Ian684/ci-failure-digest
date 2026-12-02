"""Extract explicit failure records from a local CI log."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import TypedDict


class Failure(TypedDict):
    kind: str
    message: str
    count: int
    lines: list[int]


class Digest(TypedDict):
    total_lines: int
    failure_count: int
    unique_failure_count: int
    exit_code: int | None
    failures: list[Failure]


ANSI_CSI_RE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
EXIT_CODE_RE = re.compile(
    r"\bProcess (?:completed with exit code|exited with code)\s+(-?\d+)(?!\w)",
    re.IGNORECASE,
)
FAILURE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("error", re.compile(r"^\[ERROR\]\s*(.+)$", re.IGNORECASE)),
    ("error", re.compile(r"^##\[error\]\s*(.+)$", re.IGNORECASE)),
    ("error", re.compile(r"^(?:ERROR|FATAL)\s*:\s*(.+)$", re.IGNORECASE)),
    ("failed", re.compile(r"^FAILED\s+(.+)$", re.IGNORECASE)),
    ("failed", re.compile(r"^(.+?)\s+FAILED$", re.IGNORECASE)),
)


def parse_log(text: str) -> Digest:
    """Return grouped failure records and the final recognizable CI exit code."""
    if text.startswith("\ufeff"):
        text = text[1:]

    groups: dict[tuple[str, str], Failure] = {}
    failure_count = 0
    exit_code: int | None = None
    lines = text.splitlines()

    for line_number, raw_line in enumerate(lines, start=1):
        line = ANSI_CSI_RE.sub("", raw_line).strip()

        for match in EXIT_CODE_RE.finditer(line):
            try:
                exit_code = int(match.group(1))
            except ValueError:
                # Python may reject extremely long integer strings; ignore those records.
                continue

        for kind, pattern in FAILURE_PATTERNS:
            match = pattern.fullmatch(line)
            if match is None:
                continue
            message = match.group(1).strip()
            if message:
                failure_count += 1
                key = (kind, message)
                if key not in groups:
                    groups[key] = {
                        "kind": kind,
                        "message": message,
                        "count": 0,
                        "lines": [],
                    }
                groups[key]["count"] += 1
                groups[key]["lines"].append(line_number)
            break

    failures = list(groups.values())
    return {
        "total_lines": len(lines),
        "failure_count": failure_count,
        "unique_failure_count": len(failures),
        "exit_code": exit_code,
        "failures": failures,
    }


def render_json(digest: Digest) -> str:
    """Serialize a digest as deterministic, human-readable JSON."""
    return json.dumps(digest, ensure_ascii=False, indent=2) + "\n"


def render_markdown(digest: Digest) -> str:
    """Render a digest without placing log data outside an indented code block."""
    exit_code = (
        str(digest["exit_code"]) if digest["exit_code"] is not None else "unknown"
    )
    report = [
        "# CI Failure Digest",
        "",
        f"- Total lines: {digest['total_lines']}",
        f"- Failure records: {digest['failure_count']}",
        f"- Unique failures: {digest['unique_failure_count']}",
        f"- CI exit code: {exit_code}",
        "",
    ]

    if not digest["failures"]:
        report.append("No matching failure records.")
    else:
        for number, failure in enumerate(digest["failures"], start=1):
            report.extend(
                [
                    f"## {number}. {failure['kind']}",
                    "",
                    f"Count: {failure['count']} | Lines: "
                    + ", ".join(str(line) for line in failure["lines"]),
                    "",
                    f"    {failure['message']}",
                    "",
                ]
            )

    return "\n".join(report).rstrip("\n") + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Extract and group explicit failure records from a local CI log."
    )
    parser.add_argument("input", help="path to a local UTF-8 text log")
    parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="report format (default: markdown)",
    )
    parser.add_argument("--output", help="write the report to this file instead of stdout")
    return parser


def paths_alias(input_path: str, output_path: str) -> bool:
    """Return whether two paths identify the same file, including hard links."""
    if os.path.normcase(os.path.abspath(input_path)) == os.path.normcase(
        os.path.abspath(output_path)
    ):
        return True
    try:
        return os.path.samefile(input_path, output_path)
    except (OSError, ValueError):
        return False


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        with open(args.input, "r", encoding="utf-8-sig") as input_file:
            text = input_file.read()
    except (OSError, UnicodeError, ValueError) as error:
        print(f"digest.py: cannot read input: {error}", file=sys.stderr)
        return 1

    if args.output is not None and paths_alias(args.input, args.output):
        print("digest.py: input and output must not refer to the same file", file=sys.stderr)
        return 1

    digest = parse_log(text)
    report = render_json(digest) if args.format == "json" else render_markdown(digest)
    if args.output is None:
        try:
            sys.stdout.buffer.write(report.encode("utf-8"))
        except (OSError, UnicodeError) as error:
            print(f"digest.py: cannot write report: {error}", file=sys.stderr)
            return 1
        return 0

    try:
        with open(args.output, "w", encoding="utf-8", newline="\n") as output_file:
            output_file.write(report)
    except (OSError, UnicodeError, ValueError) as error:
        print(f"digest.py: cannot write report: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
