"""solutions/*.py から、competitive-verifier の verify_files.json を作る。

解答の先頭付近の `# competitive-verifier: PROBLEM <URL>` から、問題の URL を読む。
コンパイル（変換と g++）は、解答ごとに 1 回だけ行われ、テストケースごとに、できた実行ファイルが呼ばれる。
生成物は、リポジトリの管理外（tmp/lc/）に置く。

使い方（このディレクトリで）:
  uv run python make_verify_json.py [解答の名前...]
"""
from __future__ import annotations

import json
import os
import re
import sys
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORK = ROOT / "tmp" / "lc"
CACHE = WORK / ".competitive-verifier" / "cache" / "library-checker-problems"
# このマシンは、Library Checker のジャッジより遅いため、制限時間を 2 倍にする。info.toml も timelimits.json にもなければ、10 秒にする
TLE_FACTOR = float(os.environ.get("LC_TLE_FACTOR", "2"))  # 環境変数 LC_TLE_FACTOR で変えられる
DEFAULT_TLE = float(os.environ.get("LC_DEFAULT_TLE", "10"))
ATTR = re.compile(r"#\s*competitive-verifier:\s*PROBLEM\s+(\S+)")


def time_limit(problem_url: str) -> float:
    """検証で使う制限時間（秒）。キャッシュにある info.toml の timelimit の TLE_FACTOR 倍。なければ DEFAULT_TLE。"""
    name = problem_url.rstrip("/").rsplit("/", 1)[-1]
    for info in CACHE.glob(f"*/{name}/info.toml"):
        limit = tomllib.loads(info.read_text(encoding="utf-8")).get("timelimit")
        if limit is not None:
            return limit * TLE_FACTOR
    # GitHub Actions では、検証を始める前に、キャッシュがない。同じ内容の timelimits.json（問題名 → timelimit）を使う
    limits = json.loads((HERE / "timelimits.json").read_text(encoding="utf-8"))
    if name in limits:
        return limits[name] * TLE_FACTOR
    return DEFAULT_TLE


def main(names: list[str]) -> int:
    files: dict[str, dict] = {}
    for src in sorted((HERE / "solutions").glob("*.py")):
        if names and src.stem not in names:
            continue
        m = ATTR.search("\n".join(src.read_text(encoding="utf-8").splitlines()[:5]))
        if not m:
            print(f"PROBLEM の行がありません: {src.name}", file=sys.stderr)
            continue
        build = WORK / "build" / src.stem
        rel = src.relative_to(HERE).as_posix()
        tle = time_limit(m.group(1))
        # competitive-verifier は、制限時間を超えると、実行を包む time コマンドだけを止め、実行ファイルを残す。
        # 残った実行ファイルが CPU を使い続けるため、timeout で、制限時間の 1 秒後に強制終了させる
        verification = {
            "type": "problem",
            "name": src.stem,
            "problem": m.group(1),
            "compile": ["bash", str(HERE / "build_competitive_transpiler.sh"), str(src), str(build)],
            "command": ["timeout", "-s", "KILL", str(tle + 1), str(build / "a.out")],
            "tle": tle,
        }
        if os.environ.get("LC_PYPY") == "1":
            del verification["compile"]
            verification["command"] = [
                "timeout", "-s", "KILL", str(tle + 1),
                "env", "PYTHONINTMAXSTRDIGITS=0", "pypy3", str(src),
            ]
        files[rel] = {"verification": [verification]}
    WORK.mkdir(parents=True, exist_ok=True)
    out = WORK / "verify_files.json"
    out.write_text(json.dumps({"files": files}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(files)} 件: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
