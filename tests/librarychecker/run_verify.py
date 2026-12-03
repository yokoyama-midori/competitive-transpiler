"""solutions/ の解答を検証し、進み具合を、問題ごとの短い行で表示する。

使い方（リポジトリのルートから）:
    uv run python tests/librarychecker/run_verify.py [問題名...]      # 問題名を省略すると、solutions/ の全件

標準出力には、問題ごとの開始と結果だけを出す。competitive-verifier の詳細な出力（-v）は、
build/lc/verbose/<日時>.log に、すべて保存する。失敗の原因を調べるときは、そちらを見る。

competitive-verifier は、.cache/lc/venv の仮想環境のものを使う。
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from environment import collect as collect_environment

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
WORK = ROOT / "build" / "lc"
VENV_BIN = ROOT / ".cache" / "lc" / "venv" / "bin"
ANSI = re.compile(r"\x1b\[[0-9;]*m")
# ローカルでは "Start group:Verify: ..."、GitHub Actions の中では "::group::Verify: ..." の形で出る
START = re.compile(r"(?:Start group:|::group::)Verify: solutions/(\w+)\.py")
ALL = re.compile(r"current_verification_files: (.*)")
CASE = re.compile(r"oj_test:\d+:(\S+): (AC|WA|RE|TLE|MLE)\b")
GEN = re.compile(r"\[INFO\] gen \S+ (\d+)cases")
SUCCESS = re.compile(r"oj_test:\d+:SUCCESS (\d+) cases")
FAILURE = re.compile(r"oj_test:\d+:FAILURE (.*?) cases?\b")
SLOWEST = re.compile(r"oj_test:\d+:slowest: ([\d.]+) sec  \(for (\S+)\)")
COMPILE_FAIL = re.compile(r"Failed to compile: solutions/(\w+)\.py")
SOURCE_ERROR = re.compile(r"\.py:\d+: error: (.*)")
PROGRESS_STEP = 10  # 判定中の表示は、この数のケースごと


def load_make_verify_json():
    spec = importlib.util.spec_from_file_location("make_verify_json", HERE / "make_verify_json.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fmt_seconds(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 60} 分 {sec % 60:02d} 秒" if sec >= 60 else f"{sec} 秒"


def say(text: str) -> None:
    print(f"{datetime.now():%H:%M:%S} {text}", flush=True)


def main(names: list[str]) -> int:
    make = load_make_verify_json()
    if make.main(names) != 0:
        return 1
    verbose_dir = WORK / "verbose"
    verbose_dir.mkdir(parents=True, exist_ok=True)
    verbose = verbose_dir / f"{datetime.now():%Y%m%d-%H%M%S}.log"
    env_path = f"{VENV_BIN}:" + os.environ["PATH"]
    cmd = [os.environ.get("LC_VERIFIER", "competitive-verifier"), "verify", "--verify-json", "verify_files.json", "-o", "result.json", "-v"]
    started = time.time()
    say(f"検証を開始します（詳細なログ: {verbose.relative_to(ROOT)}）")
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=WORK,
            env={**os.environ, "PATH": env_path, "COMPETITIVE_VERIFY_CONFIG_PATH": str(make.VERIFIER_CONFIG)},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            bufsize=1,
        )
    except OSError as e:
        say(f"エラー: {cmd[0]} を起動できません（{e}）。README の「準備」で、competitive-verifier を入れてください")
        return 1

    total = 0
    index = 0
    current = None
    t_current = started
    cases = 0
    gen_total = 0
    announced_phase = ""
    slowest = ""
    source_error = ""
    results: dict[str, str] = {}
    details: dict[str, dict] = {}
    with verbose.open("w", encoding="utf-8") as vf:
        for raw in proc.stdout:
            vf.write(raw)
            vf.flush()
            ln = ANSI.sub("", raw.rstrip("\n"))
            if m := ALL.search(ln):
                total = len(m.group(1).split())
                say(f"{total} 問を検証します")
            elif m := START.search(ln):
                current = m.group(1)
                index += 1
                t_current = time.time()
                cases = 0
                gen_total = 0
                announced_phase = ""
                slowest = ""
                source_error = ""
                say(f"[{index}/{total}] {current}: 開始")
            elif current is None:
                continue
            elif m := SOURCE_ERROR.search(ln):
                if not source_error:
                    source_error = m.group(1)
            elif m := GEN.search(ln):
                gen_total += int(m.group(1))
                if announced_phase != "gen":
                    announced_phase = "gen"
                    say(f"[{index}/{total}] {current}: テストケースを生成中")
            elif CASE.search(ln):
                cases += 1
                if announced_phase != "judge":
                    announced_phase = "judge"
                    say(f"[{index}/{total}] {current}: 判定中")
                if cases % PROGRESS_STEP == 0:
                    shown = f"{cases}/{gen_total}" if gen_total else str(cases)
                    say(f"[{index}/{total}] {current}: {shown} ケースを判定済み")
            elif m := SLOWEST.search(ln):
                slowest = f"最大 {float(m.group(1)):.1f} 秒（{m.group(2)}）"
            elif m := COMPILE_FAIL.search(ln):
                results[m.group(1)] = "変換またはビルドのエラー" + (f": {source_error}" if source_error else "")
                details[m.group(1)] = {"name": m.group(1), "status": "ERROR", "result": results[m.group(1)], "slowest": "", "seconds": time.time() - t_current}
                say(f"[{index}/{total}] {current}: {results[current]}（{fmt_seconds(time.time() - t_current)}）")
            elif m := SUCCESS.search(ln):
                results[current] = f"AC（{m.group(1)} ケース）"
                details[current] = {"name": current, "status": "AC", "result": results[current], "slowest": slowest, "seconds": time.time() - t_current}
                say(f"[{index}/{total}] {current}: {results[current]}、{slowest}（{fmt_seconds(time.time() - t_current)}）")
            elif m := FAILURE.search(ln):
                results[current] = m.group(1)
                details[current] = {"name": current, "status": "NG", "result": results[current], "slowest": slowest, "seconds": time.time() - t_current}
                say(f"[{index}/{total}] {current}: 失敗: {results[current]}、{slowest}（{fmt_seconds(time.time() - t_current)}）")
    code = proc.wait()
    summary_path = Path(os.environ.get("LC_SUMMARY", str(WORK / "summary.json")))
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(list(details.values()), ensure_ascii=False, indent=1), encoding="utf-8")
    environment_name = (summary_path.name.replace("summary", "environment", 1)
                        if "summary" in summary_path.name else f"environment-{summary_path.name}")
    environment_path = summary_path.with_name(environment_name)
    environment_path.write_text(json.dumps(collect_environment(), ensure_ascii=False, indent=1), encoding="utf-8")

    if total == 0 or len(results) < total or (code != 0 and not results):
        say(f"エラー: 検証が完了していません（{total} 問中 {len(results)} 問、終了コード {code}）。詳細なログの最後の 40 行:")
        tail = verbose.read_text(encoding="utf-8", errors="replace").splitlines()[-40:]
        for ln in tail:
            print("    " + ANSI.sub("", ln), flush=True)
        return 1

    ok = [n for n, r in results.items() if r.startswith("AC")]
    ng = [n for n, r in results.items() if not r.startswith("AC")]
    say(f"終了: {total} 問中 AC {len(ok)}、失敗 {len(ng)}（所要 {fmt_seconds(time.time() - started)}、終了コード {code}）")
    for n in ng:
        say(f"  失敗: {n}: {results[n]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
