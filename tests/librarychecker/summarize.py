"""run_verify.py が書いた summary.json（複数）を、1 つの Markdown の表にまとめる。

使い方:
    python3 tests/librarychecker/summarize.py <summary.json のあるディレクトリ> [出力する JSON のパス]

ディレクトリの下の、すべての summary*.json を読む（GitHub Actions では、各ジョブの成果物を並べたディレクトリ）。
標準出力に Markdown を出す。GITHUB_STEP_SUMMARY に追記する使い方を想定している。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path


def environments(root: Path) -> list[tuple[int, dict]]:
    """同じ内容の環境をまとめ、(ジョブ数, 環境) の一覧にする。"""
    groups: dict[str, int] = {}
    for path in sorted(root.rglob("environment*.json")):
        try:
            env = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        key = json.dumps(env, sort_keys=True, ensure_ascii=False)
        groups[key] = groups.get(key, 0) + 1
    return [(count, json.loads(key)) for key, count in groups.items()]


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 1
    root = Path(sys.argv[1])
    rows: list[dict] = []
    for path in sorted(root.rglob("summary*.json")):
        rows.extend(json.loads(path.read_text(encoding="utf-8")))
    rows.sort(key=lambda r: r["name"])
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")

    if not rows:
        print("## Library Checker の検証結果")
        print()
        print("**結果が 0 件です。** `verify` ジョブが、検証の前に失敗した可能性があります。`verify` ジョブのログと、成果物 `verbose-*` を確認してください。")
        return 1
    ok = [r for r in rows if r["status"] == "AC"]
    tle = [r for r in rows if r["status"] == "TLE"]
    ng = [r for r in rows if r["status"] not in ("AC", "TLE")]
    total_seconds = sum(r.get("seconds", 0) for r in rows)
    print("## Library Checker の検証結果")
    print()
    print(f"- 問題数: {len(rows)}")
    print(f"- AC: {len(ok)}")
    print(f"- 失敗: {len(ng)}")
    if tle:
        print(f"- 時間切れ: {len(tle)}")
    print(f"- 実行時間の合計（ジョブの並列を含まない）: {total_seconds / 3600:.2f} 時間")
    print()
    envs = environments(root)
    if envs:
        print("### 実行環境")
        print()
        print("| ジョブ数 | ランナー | 仮想マシン | CPU | vCPU | OS | g++ |")
        print("|---:|---|---|---|---:|---|---|")
        for count, env in envs:
            runner = env.get("provider") or "—"
            info = env.get("runner") or {}
            if info.get("image"):
                runner += f", {info['image']}"
            if info.get("image_version"):
                runner += f" ({info['image_version']})"
            cpu = env.get("cpu") or {}
            hardware = env.get("hardware") or {}
            vm = ", ".join(filter(None, (hardware.get("sys_vendor"), hardware.get("product_name")))) or "—"
            print(f"| {count} | {runner} | {vm} | {cpu.get('model') or '—'} | {cpu.get('logical_cpus') or '—'} "
                  f"| {env.get('os') or '—'} | {env.get('gcc') or '—'} |")
        print()
    if ng:
        print("### 失敗した問題")
        print()
        print("| 問題 | 結果 | 最大ケース |")
        print("|---|---|---|")
        for r in ng:
            print(f"| `{r['name']}` | {r['result']} | {r.get('slowest', '')} |")
        print()
    if tle:
        print("### 時間切れの問題")
        print()
        print("| 問題 | 結果 | 最大ケース |")
        print("|---|---|---|")
        for r in tle:
            print(f"| `{r['name']}` | {r['result']} | {r.get('slowest', '')} |")
        print()
    print("<details><summary>すべての問題</summary>")
    print()
    print("| 問題 | 結果 | 最大ケース | 時間（秒） |")
    print("|---|---|---|---|")
    for r in rows:
        print(f"| `{r['name']}` | {r['result']} | {r.get('slowest', '')} | {r.get('seconds', 0):.0f} |")
    print()
    print("</details>")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
