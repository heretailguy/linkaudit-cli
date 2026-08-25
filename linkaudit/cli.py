"""Command line entry point for linkaudit.

Argument parsing and the two renderers live here so the scanner can stay a
small function with no output of its own.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .scanner import LinkRecord, scan, summarise

EXIT_OK = 0
EXIT_FINDINGS = 1

SEVERITY = {"broken": 0, "escape": 1, "absolute": 2, "fine": 3}


def sort_records(records: list[LinkRecord]) -> list[LinkRecord]:
    """Sort by severity, then path, so two runs over one tree agree."""
    return sorted(records, key=lambda record: (SEVERITY.get(record.kind, 9), record.path))


def build_payload(records: list[LinkRecord], root: Path) -> dict:
    """Assemble the dictionary printed by ``--json``."""
    return {
        "root": str(root),
        "total": len(records),
        "counts": summarise(records),
        "links": [record.as_dict() for record in sort_records(records)],
    }


def to_json(records: list[LinkRecord], root: Path) -> str:
    """Render the report as an indented JSON document."""
    return json.dumps(build_payload(records, root), indent=2)


def to_text(records: list[LinkRecord], root: Path) -> str:
    """Render the report as one line per link plus a count summary."""
    ordered = sort_records(records)
    lines = [f"root: {root}", f"links: {len(ordered)}"]
    for record in ordered:
        lines.append(f"  {record.kind:<8} {record.path} -> {record.target}")
    if not ordered:
        lines.append("  no symlinks found")
    counts = summarise(ordered)
    summary = ", ".join(f"{kind}={count}" for kind, count in counts.items())
    lines.append(f"counts: {summary}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    """Create the argument parser, kept separate for easy testing."""
    parser = argparse.ArgumentParser(
        prog="linkaudit",
        description="Report broken and absolute symlinks under a directory.",
    )
    parser.add_argument("root", type=Path, help="directory to walk")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    parser.add_argument(
        "--max-depth",
        type=int,
        default=None,
        metavar="N",
        help="stop after N directory levels",
    )
    parser.add_argument("--quiet", action="store_true", help="suppress the report")
    parser.add_argument(
        "--fail-on",
        choices=["broken", "any"],
        default="broken",
        help="which findings produce exit code 1",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run one audit and return the process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.root.is_dir():
        parser.error(f"not a directory: {args.root}")
    if args.max_depth is not None and args.max_depth < 0:
        parser.error("--max-depth must be zero or greater")

    records = scan(args.root, max_depth=args.max_depth)

    if args.json:
        print(to_json(records, args.root))
    elif not args.quiet:
        print(to_text(records, args.root))

    if args.fail_on == "any":
        return EXIT_FINDINGS if any(r.kind != "fine" for r in records) else EXIT_OK
    return EXIT_FINDINGS if any(r.kind == "broken" for r in records) else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
