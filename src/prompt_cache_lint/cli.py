"""CLI entrypoint for prompt-cache-lint (CA-1..CA-4, stdlib-only)."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any, Sequence

from prompt_cache_lint import __version__
from prompt_cache_lint.axioms import (
    SCHEMA_VERSION,
    evaluate_bundle,
    evaluate_ca3,
    format_benchmark,
    format_report,
    run_benchmark,
)

_BUNDLE_KEYS = frozenset(
    {
        "static_prefix",
        "prefix_a",
        "prefix_b",
        "tools",
        "tools_a",
        "tools_b",
        "blocks",
        "sections",
        "prompt",
        "text",
    }
)


def _evaluate_file(path: Path) -> dict[str, Any]:
    """Evaluate a single prompt or JSON schema/bundle file for CA-1..CA-4."""
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            res = evaluate_ca3(raw)
            violations = [asdict(v) for v in res.violations]
            return {
                "schema": SCHEMA_VERSION,
                "file": str(path),
                "passed": res.passed,
                "axioms_evaluated": ["CA-3"],
                "violation_count": len(violations),
                "axioms": {
                    "CA-3": {
                        "passed": res.passed,
                        "metrics": res.metrics,
                        "violations": violations,
                    }
                },
                "violations": violations,
            }
        if isinstance(parsed, dict) and any(k in parsed for k in _BUNDLE_KEYS):
            report = evaluate_bundle(parsed)
            report["file"] = str(path)
            return report
        raise ValueError(
            f"{path}: JSON file must be a tool-schema array or a CA-1..CA-4 bundle object"
        )

    report = evaluate_bundle({"text": raw})
    report["file"] = str(path)
    return report


def _aggregate_file_reports(reports: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Combine per-file reports into one deterministic summary object."""
    all_violations: list[dict[str, Any]] = []
    axioms_evaluated: set[str] = set()
    for rep in reports:
        axioms_evaluated.update(rep.get("axioms_evaluated", []))
        file_label = rep.get("file", "")
        for v in rep.get("violations", []):
            entry = dict(v)
            if file_label:
                entry["file"] = file_label
            all_violations.append(entry)
    return {
        "schema": SCHEMA_VERSION,
        "passed": all(rep["passed"] for rep in reports),
        "files_checked": len(reports),
        "axioms_evaluated": sorted(axioms_evaluated),
        "violation_count": len(all_violations),
        "files": list(reports),
        "violations": all_violations,
    }


def _format_multi_file_report(report: dict[str, Any]) -> str:
    lines = [
        f"prompt-cache-lint ({report['schema']}): passed={report['passed']} "
        f"files={report['files_checked']} axioms={','.join(report['axioms_evaluated'])} "
        f"violations={report['violation_count']}"
    ]
    for v in report["violations"]:
        prefix = f"{v['file']}: " if v.get("file") else ""
        off = f" @{v['offset']}" if v.get("offset") is not None else ""
        lines.append(f"  {prefix}[{v['axiom']}/{v['kind']}]{off}: {v['detail']}")
    return "\n".join(lines)


HELP_EPILOG = (
    "Docs and updates: https://github.com/CaskeyCoding/prompt-cache-lint "
    "(star on GitHub to bookmark releases)"
)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="prompt-cache-lint",
        description="Zero-dependency deterministic linter for LLM prompt-cache prefix stability (CA-1..CA-4).",
        epilog=HELP_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument(
        "files",
        nargs="*",
        type=Path,
        help="prompt text/markdown files, canonical tool-schema JSON arrays, or CA-1..CA-4 bundle JSON files",
    )
    ap.add_argument("--bundle", type=Path, default=None, help="JSON bundle covering CA-1..CA-4")
    ap.add_argument("--prefix-a", type=Path, default=None, help="first rendered prompt prefix file")
    ap.add_argument(
        "--prefix-b",
        type=Path,
        default=None,
        help="second rendered prompt prefix file for CA-2",
    )
    ap.add_argument(
        "--tools-a",
        type=Path,
        default=None,
        help="first JSON tool schema array file for CA-3",
    )
    ap.add_argument(
        "--tools-b",
        type=Path,
        default=None,
        help="second JSON tool schema array file for CA-3",
    )
    ap.add_argument(
        "--benchmark",
        action="store_true",
        help="run the 28-scenario CA-1..CA-4 benchmark",
    )
    ap.add_argument("--json", action="store_true", dest="json_stdout", help="emit JSON to stdout")
    ap.add_argument(
        "--strict",
        action="store_true",
        help="exit 1 on violations or benchmark misses",
    )
    ap.add_argument(
        "--version",
        action="version",
        version=f"prompt-cache-lint {__version__}",
    )
    return ap


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.benchmark:
            rep = run_benchmark()
            if args.json_stdout:
                sys.stdout.write(json.dumps(rep, indent=2, sort_keys=True) + "\n")
            else:
                print(format_benchmark(rep))
            if args.strict and (
                rep["false_negatives"] > 0
                or rep["false_positives"] > 0
                or rep["scenarios_passed"] < rep["scenarios_total"]
            ):
                return 1
            return 0

        has_flag_inputs = any(
            x is not None
            for x in (args.bundle, args.prefix_a, args.prefix_b, args.tools_a, args.tools_b)
        )
        if args.files and has_flag_inputs:
            print(
                "prompt-cache-lint ERROR: pass either positional files or --bundle/--prefix-a/--tools-a flags, not both",
                file=sys.stderr,
            )
            return 2

        if args.files:
            per_file = [_evaluate_file(p) for p in args.files]
            if len(per_file) == 1:
                report = per_file[0]
                if args.json_stdout:
                    sys.stdout.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
                else:
                    print(format_report(report))
            else:
                report = _aggregate_file_reports(per_file)
                if args.json_stdout:
                    sys.stdout.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
                else:
                    print(_format_multi_file_report(report))
            if args.strict and not report["passed"]:
                return 1
            return 0

        bundle: dict[str, Any] = {}
        if args.bundle is not None:
            loaded = json.loads(args.bundle.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict):
                raise ValueError("--bundle must contain a JSON object")
            bundle.update(loaded)
        if args.prefix_a is not None:
            text_a = args.prefix_a.read_text(encoding="utf-8")
            bundle["prefix_a"] = text_a
            bundle.setdefault("text", text_a)
        if args.prefix_b is not None:
            bundle["prefix_b"] = args.prefix_b.read_text(encoding="utf-8")
        if args.tools_a is not None:
            bundle["tools_a"] = args.tools_a.read_text(encoding="utf-8")
        if args.tools_b is not None:
            bundle["tools_b"] = args.tools_b.read_text(encoding="utf-8")

        if not bundle:
            print(
                "prompt-cache-lint ERROR: provide positional files, --benchmark, --bundle, --prefix-a, or --tools-a",
                file=sys.stderr,
            )
            return 2

        report = evaluate_bundle(bundle)
    except (OSError, ValueError) as exc:
        print(f"prompt-cache-lint ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json_stdout:
        sys.stdout.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
    else:
        print(format_report(report))

    if args.strict and not report["passed"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
