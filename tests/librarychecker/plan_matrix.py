"""GitHub Actions の matrix 用に、検証する問題を、ジョブごとの組に分ける。

使い方:
    python3 tests/librarychecker/plan_matrix.py [--chunks N | --size N] [問題名...]

問題名を省略すると、solutions/ の全件が対象になる。標準出力に、次の形の JSON を 1 行で出す。
    {"include": [{"id": 1, "problems": "aplusb lca ..."}, ...]}
The slowest problems get standalone jobs first. Remaining problems are assigned round-robin.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SOLUTIONS = Path(__file__).resolve().parent / "solutions"

# Problems that took more than three minutes of combined C++ and PyPy execution,
# in descending order.
SLOW_PROBLEMS = (
    "sum_of_multiplicative_function_large",
    "dirichlet_convolution_and_prefix_sums",
    "composition_of_formal_power_series_large",
    "convolution_mod_large",
)


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--chunks", type=int, help="ジョブの数")
    group.add_argument("--size", type=int, default=8, help="1 ジョブあたりの問題数（既定 8）")
    parser.add_argument("names", nargs="*", help="検証する問題名（省略すると全件）")
    args = parser.parse_args()

    available = sorted(p.stem for p in SOLUTIONS.glob("*.py"))
    if args.size <= 0 or (args.chunks is not None and args.chunks <= 0):
        parser.error("--size and --chunks must be positive")
    names = list(dict.fromkeys(args.names)) or available
    unknown = [n for n in names if n not in available]
    if unknown:
        print(f"solutions/ にない問題: {' '.join(unknown)}", file=sys.stderr)
        return 1
    if not names:
        print("検証する問題がありません", file=sys.stderr)
        return 1

    slow = [name for name in SLOW_PROBLEMS if name in names]
    if args.chunks is not None and len(names) > args.chunks:
        slow = slow[:args.chunks - 1]
    remaining = [name for name in names if name not in slow]
    groups = [[name] for name in slow]
    if remaining:
        chunks = (args.chunks - len(slow) if args.chunks is not None
                  else -(-len(remaining) // args.size))
        chunks = min(chunks, len(remaining))
        batches: list[list[str]] = [[] for _ in range(chunks)]
        for i, name in enumerate(remaining):
            batches[i % chunks].append(name)
        groups.extend(batches)
    include = [{"id": i + 1, "problems": " ".join(g)} for i, g in enumerate(groups)]
    print(json.dumps({"include": include}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
