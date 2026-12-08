"""Build bench_cases.json from the verbose logs of a Library Checker verification run.

Usage:
    python3 tests/librarychecker/make_bench_cases.py <verbose log directory> [output path]

The directory holds the verbose-* artifacts of a run. For every problem, the
slowest AC cases are selected (three by default) so that bench measures the
cases where the generated C++ spends the most time. When a problem has fewer
than three AC cases, all of them are selected.

sum_of_multiplicative_function_large is excluded by default: its AC cases are
either below 0.2 seconds or above 18 seconds, so no useful middle-length case
exists and the heavy cases dominate the benchmark.

This script does not need competitive-verifier; it only parses its log lines:
    Verify: solutions/<problem>.py
    oj_test:<n>:<case>: AC, time: <seconds> sec, memory: <MB> MB
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

GROUP_RE = re.compile(r"Verify: solutions/(\w+)\.py")
CASE_RE = re.compile(
    r"oj_test:\d+:([\w.\-]+): \s*(?:\x1b\[\d+m)?(AC|TLE|RE|WA|MLE)(?:\x1b\[\d+m)?, time: ([\d.]+) sec")
DEFAULT_CASES = 3
# Its AC cases are either tiny or too heavy for the regular benchmark.
DEFAULT_EXCLUDES = ("sum_of_multiplicative_function_large",)


def parse_logs(root: Path) -> dict[str, dict[str, tuple[float, str]]]:
    """Return problem -> case -> (seconds, status). Later runs keep the slower measurement."""
    data: dict[str, dict[str, tuple[float, str]]] = {}
    for path in sorted(root.rglob("*.log")):
        problem: str | None = None
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            match = GROUP_RE.search(line)
            if match:
                problem = match.group(1)
                continue
            if problem is None:
                continue
            match = CASE_RE.search(line)
            if not match:
                continue
            case, status, seconds = match.group(1), match.group(2), float(match.group(3))
            cases = data.setdefault(problem, {})
            previous = cases.get(case)
            if previous is None or seconds > previous[0]:
                cases[case] = (seconds, status)
    return data


def select_cases(data: dict[str, dict[str, tuple[float, str]]], count: int,
                 excludes: set[str]) -> dict[str, list[str]]:
    """Pick the slowest AC cases of every problem that is not excluded."""
    selected: dict[str, list[str]] = {}
    for problem, cases in sorted(data.items()):
        if problem in excludes:
            print(f"除外: {problem}", file=sys.stderr)
            continue
        ac = sorted(((seconds, case) for case, (seconds, status) in cases.items()
                     if status == "AC"), reverse=True)
        if not ac:
            print(f"AC ケースがありません: {problem}", file=sys.stderr)
            continue
        selected[problem] = [case for _, case in ac[:count]]
    return selected


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Library Checker の verbose ログから、bench 用のケース表を作る")
    parser.add_argument("root", type=Path, help="verbose-* を展開したディレクトリ")
    parser.add_argument("output", type=Path, nargs="?",
                        default=Path(__file__).resolve().parent / "bench_cases.json",
                        help="出力する JSON（既定: bench_cases.json）")
    parser.add_argument("--cases", type=int, default=DEFAULT_CASES,
                        help=f"問題あたりのケース数（既定: {DEFAULT_CASES}）")
    parser.add_argument("--exclude", nargs="*", default=list(DEFAULT_EXCLUDES),
                        help="bench から除外する問題名")
    args = parser.parse_args()

    if args.cases <= 0:
        parser.error("--cases must be positive")
    data = parse_logs(args.root)
    if not data:
        print(f"ログから問題を見つけられませんでした: {args.root}", file=sys.stderr)
        return 1
    selected = select_cases(data, args.cases, set(args.exclude))
    if not selected:
        print("bench 用のケースを選べませんでした", file=sys.stderr)
        return 1
    args.output.write_text(json.dumps(selected, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                           encoding="utf-8")
    print(f"{len(selected)} 問、{sum(len(c) for c in selected.values())} ケースを書き出しました: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
