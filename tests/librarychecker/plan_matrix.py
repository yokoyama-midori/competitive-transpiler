"""GitHub Actions の matrix 用に、検証する問題を、ジョブごとの組に分ける。

使い方:
    python3 tests/librarychecker/plan_matrix.py [--chunks N | --size N] [問題名...]

問題名を省略すると、solutions/ の全件が対象になる。標準出力に、次の形の JSON を 1 行で出す。
    {"include": [{"id": 1, "problems": "aplusb lca ..."}, ...]}
問題は、名前順に、ジョブへ順に割り当てる（ラウンドロビン）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SOLUTIONS = Path(__file__).resolve().parent / "solutions"


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--chunks", type=int, help="ジョブの数")
    group.add_argument("--size", type=int, default=8, help="1 ジョブあたりの問題数（既定 8）")
    parser.add_argument("names", nargs="*", help="検証する問題名（省略すると全件）")
    args = parser.parse_args()

    available = sorted(p.stem for p in SOLUTIONS.glob("*.py"))
    names = args.names or available
    unknown = [n for n in names if n not in available]
    if unknown:
        print(f"solutions/ にない問題: {' '.join(unknown)}", file=sys.stderr)
        return 1
    if not names:
        print("検証する問題がありません", file=sys.stderr)
        return 1

    chunks = args.chunks if args.chunks else max(1, -(-len(names) // args.size))
    chunks = min(chunks, len(names))
    groups: list[list[str]] = [[] for _ in range(chunks)]
    for i, name in enumerate(names):
        groups[i % chunks].append(name)
    include = [{"id": i + 1, "problems": " ".join(g)} for i, g in enumerate(groups)]
    print(json.dumps({"include": include}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
