"""spec-evidence command line: ``check``, ``report``, ``identities``, and ``propose``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from spec_evidence.check import check_feature
from spec_evidence.identities import check_identities
from spec_evidence.report import DEFAULT_ARTIFACTS_DIR, build_report

SUITES_HELP = "optional suite recipe YAML; without it, tests are collected from the repo root"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="spec-evidence")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="statically validate spec IDs and trace mappings")
    check.add_argument("feature", nargs="+")
    check.add_argument("--suites", type=Path, default=None, help=SUITES_HELP)

    report = sub.add_parser("report", help="merge mappings with CI results into evidence states")
    report.add_argument("feature")
    report.add_argument("--commit", default="HEAD", help="commit the evidence must belong to")
    report.add_argument(
        "--artifacts-dir", type=Path, default=None,
        help=f"CI result artifacts (default: {DEFAULT_ARTIFACTS_DIR})",
    )
    report.add_argument("--suites", type=Path, default=None, help=SUITES_HELP)

    identities = sub.add_parser(
        "identities",
        help="check specs carry keyed requirements and resolvable ID references",
    )
    identities.add_argument("feature", nargs="+")

    propose = sub.add_parser(
        "propose", help="generate a candidate trace.yaml from the feature docs"
    )
    propose.add_argument("feature")
    propose.add_argument("--write", type=Path, default=None, help="output file (default: stdout)")
    propose.add_argument(
        "--force",
        action="store_true",
        help="overwrite an existing --write target (default: refuse)",
    )
    propose.add_argument("--suites", type=Path, default=None, help=SUITES_HELP)

    args = parser.parse_args(argv)
    try:
        if args.command == "check":
            failed = False
            for feature in args.feature:
                result = check_feature(
                    args.repo_root, feature, suites_config=args.suites
                )
                for problem in result.problems:
                    print(f"FAIL {problem}", file=sys.stderr)
                    failed = True
                print(f"{feature}: {'PASS' if result.ok else 'FAIL'}")
            return 1 if failed else 0
        if args.command == "identities":
            failed = False
            for rep in check_identities(args.repo_root, args.feature):
                for warning in rep.warnings:
                    print(f"WARN {warning}", file=sys.stderr)
                for problem in rep.problems:
                    print(f"FAIL {problem}", file=sys.stderr)
                    failed = True
                print(
                    f"{rep.feature}: "
                    f"{'PASS' if not rep.problems else 'FAIL'} "
                    f"({rep.requirement_count} keyed requirements)"
                )
            return 1 if failed else 0
        if args.command == "report":
            trace = build_report(
                args.repo_root, args.feature, args.commit,
                artifacts_dir=args.artifacts_dir, suites_config=args.suites,
            )
            for outcome in trace.outcomes:
                print(f"{outcome.requirement_id:<12} {outcome.state.value:<8} {outcome.detail}")
            print(f"summary: {trace.summary()}")
            return 0
        if args.command == "propose":
            from spec_evidence.propose import propose_mapping, render_proposal

            proposal = propose_mapping(
                Path(args.repo_root), args.feature, suites=args.suites,
            )
            text = render_proposal(proposal)
            if args.write:
                target = Path(args.write)
                # A hook may reach this command, so it must never discard a
                # reviewed mapping. Overwriting takes a deliberate --force.
                if target.exists() and not args.force:
                    print(
                        f"error: {target} exists; review it, then pass --force to overwrite",
                        file=sys.stderr,
                    )
                    return 2
                target.write_text(text, encoding="utf-8")
                print(f"proposal written to {target}")
            else:
                print(text, end="")
            return 0
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    parser.error(f"unknown command {args.command!r}")
