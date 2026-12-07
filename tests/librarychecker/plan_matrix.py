"""Plan the GitHub Actions matrix for the Library Checker verification.

Usage:
    python3 tests/librarychecker/plan_matrix.py [--chunks N] [--timings PATH] [problem...]

Without problem names, every file under solutions/ is verified. The problems
are split into at most MAX_SHARDS groups: problems are scheduled in descending
order of their measured duration and assigned to the group with the smallest
total duration, which keeps the groups balanced.

Durations are read from timings.json next to this file. summarize.py generates
that file from the summary-*.json artifacts of a previous run. Problems without
a measured duration fall back to a default weight, and the problems that are
known to be slow get a larger fallback weight.

The output is one line of JSON:
    {"include": [{"id": 1, "problems": "aplusb lca ..."}, ...]}
"""
from __future__ import annotations

import argparse
import heapq
import json
import math
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOLUTIONS = HERE / "solutions"
DEFAULT_TIMINGS = HERE / "timings.json"

# Matches max-parallel in .github/workflows/librarychecker.yml. More groups
# than this only queue, so they add setup cost without lowering the wall time.
MAX_SHARDS = 20

# Fallback weights in seconds, used when timings.json has no entry for a problem.
DEFAULT_SECONDS = 30.0
SLOW_SECONDS = 180.0
# Problems that took more than three minutes of combined C++ and PyPy execution.
SLOW_PROBLEMS = frozenset({
    "sum_of_multiplicative_function_large",
    "dirichlet_convolution_and_prefix_sums",
    "composition_of_formal_power_series_large",
    "convolution_mod_large",
})


def load_timings(path: Path) -> dict[str, float]:
    """Read a problem name to seconds map. Missing files are allowed."""
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ValueError(f"タイミングを読めません: {path}: {e}") from e
    if not isinstance(data, dict):
        raise ValueError(f"タイミングは、問題名をキーにした JSON オブジェクトにしてください: {path}")
    timings: dict[str, float] = {}
    for name, seconds in data.items():
        if (not isinstance(name, str) or isinstance(seconds, bool)
                or not isinstance(seconds, (int, float))
                or not math.isfinite(seconds) or seconds <= 0):
            raise ValueError(f"タイミングの値が不正です（正の秒数にしてください）: {path}: {name!r}: {seconds!r}")
        timings[name] = float(seconds)
    return timings


def problem_weights(names: list[str], timings: dict[str, float]) -> dict[str, float]:
    """Return the weight of every problem, filling in the fallback values."""
    known = [timings[name] for name in names if name in timings]
    fallback = statistics.median(known) if known else DEFAULT_SECONDS
    weights: dict[str, float] = {}
    for name in names:
        if name in timings:
            weights[name] = timings[name]
        elif name in SLOW_PROBLEMS:
            weights[name] = max(fallback, SLOW_SECONDS)
        else:
            weights[name] = fallback
    return weights


def split(names: list[str], shards: int, weights: dict[str, float]) -> list[list[str]]:
    """LPT: assign the slowest remaining problem to the least loaded group."""
    groups: list[list[str]] = [[] for _ in range(shards)]
    heap = [(0.0, i) for i in range(shards)]
    heapq.heapify(heap)
    for name in sorted(names, key=lambda n: (-weights[n], n)):
        load, i = heapq.heappop(heap)
        groups[i].append(name)
        heapq.heappush(heap, (load + weights[name], i))
    for group in groups:
        group.sort(key=lambda n: (-weights[n], n))
    return groups


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Library Checker の検証を、時間が均等になるようにジョブへ分ける")
    parser.add_argument("--chunks", type=int,
                        help=f"ジョブの数（既定は min(問題数, {MAX_SHARDS})）")
    parser.add_argument("--timings", type=Path, default=DEFAULT_TIMINGS,
                        help=f"問題ごとの秒数の JSON（既定: {DEFAULT_TIMINGS.name}）")
    parser.add_argument("names", nargs="*", help="検証する問題名（省略すると全件）")
    args = parser.parse_args()

    if args.chunks is not None and args.chunks <= 0:
        parser.error("--chunks must be positive")

    available = sorted(p.stem for p in SOLUTIONS.glob("*.py"))
    names = list(dict.fromkeys(args.names)) or available
    unknown = [n for n in names if n not in available]
    if unknown:
        print(f"solutions/ にない問題: {' '.join(unknown)}", file=sys.stderr)
        return 1
    if not names:
        print("検証する問題がありません", file=sys.stderr)
        return 1

    try:
        timings = load_timings(args.timings)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1

    shards = min(len(names), args.chunks if args.chunks is not None else MAX_SHARDS)
    groups = split(names, shards, problem_weights(names, timings))
    include = [{"id": i + 1, "problems": " ".join(g)} for i, g in enumerate(groups) if g]
    print(json.dumps({"include": include}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
