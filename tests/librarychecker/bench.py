"""Benchmark generated C++ on selected Library Checker cases.

Usage:
    python3 tests/librarychecker/bench.py [options] [problem...]

For every problem, bench_cases.json lists the cases to measure. The cases are
generated from the Library Checker problem sources (only these cases, not the
whole test set), the current and baseline transpilers build the solutions, and
the two binaries run in alternating pairs. Outputs are discarded: correctness
is covered by the Library Checker verification workflow.

The benchmark alternates the two binaries in every pair so that a slow drift on
the runner affects both equally. For each case it reports the median ratio
baseline / current (greater than 1 means current is faster); the overall ratio
is the geometric mean of the case ratios.

Summarize the per-job results with:
    python3 tests/librarychecker/bench.py --summarize <directory with summary-*.json>
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from environment import collect as collect_environment

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SOLUTIONS = HERE / "solutions"
DEFAULT_CASES = HERE / "bench_cases.json"
BUILD_SCRIPT = HERE / "build_competitive_transpiler.sh"
DEFAULT_BUILD = ROOT / "build" / "bench"
CXX = os.environ.get("CXX", "g++")
CASE_RE = re.compile(r"(.+)_(\d+)$")


def case_ratio(case: dict) -> float | None:
    """Return baseline/current for a case, recomputing it from the medians."""
    current = case.get("current_median")
    baseline = case.get("baseline_median")
    if (isinstance(current, (int, float)) and not isinstance(current, bool)
            and isinstance(baseline, (int, float)) and not isinstance(baseline, bool)
            and current > 0):
        return baseline / current
    return case.get("ratio")


@dataclass
class ProblemResult:
    name: str
    cases: list[dict] = field(default_factory=list)
    error: str = ""

    @property
    def ratio(self) -> float | None:
        """Median baseline/current speedup over comparable cases (>1 is faster)."""
        ratios = [ratio for case in self.cases if (ratio := case_ratio(case)) is not None]
        return statistics.median(ratios) if ratios else None


def load_cases(path: Path) -> dict[str, list[str]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise ValueError(f"ケース表を読めません: {path}: {e}") from e
    if not isinstance(data, dict) or not all(
            isinstance(k, str) and isinstance(v, list) and all(isinstance(c, str) for c in v)
            for k, v in data.items()):
        raise ValueError(f"ケース表の形式が不正です: {path}（問題名 -> ケース名の配列）")
    return data


def find_problem_dir(lc_root: Path, problem: str) -> Path:
    matches = list(lc_root.glob(f"**/{problem}/info.toml"))
    if len(matches) != 1:
        raise RuntimeError(f"Library Checker の問題が1つに定まりません: {problem}（{len(matches)} 件）")
    return matches[0].parent


def raise_stack_limit() -> None:
    """Let generators recurse deeply, like competitive-verifier does."""
    if sys.platform in ("win32", "darwin"):
        return
    import resource

    try:
        _, hard = resource.getrlimit(resource.RLIMIT_STACK)
        resource.setrlimit(resource.RLIMIT_STACK, (hard, hard))
    except (OSError, ValueError):
        pass


def run_checked(command: list[str], **kwargs: object) -> subprocess.CompletedProcess:
    """Run a command and keep its stderr in the error message on failure."""
    try:
        return subprocess.run(command, check=True, capture_output=True, text=True, **kwargs)
    except subprocess.CalledProcessError as e:
        detail = ((e.stderr or "") + (e.stdout or "")).strip()
        raise RuntimeError(f"コマンドが失敗しました（終了コード {e.returncode}）: {' '.join(command)}\n{detail[-800:]}") from e


def param_line(key: str, value: object) -> str:
    if isinstance(value, bool):
        raise RuntimeError(f"params の bool は未対応です: {key}")
    if isinstance(value, int):
        return f"#define {key} (long long){value}"
    if isinstance(value, float):
        return f"#define {key} {value}"
    if isinstance(value, str):
        return f'#define {key} "{value}"'
    raise RuntimeError(f"params の型が未対応です: {key}: {type(value).__name__}")


def prepare_problem(problem_dir: Path, dest: Path, lc_root: Path) -> tuple[Path, Path]:
    """Copy the problem sources and generate params.h. Returns (src, common)."""
    src = dest / "src"
    if src.exists():
        shutil.rmtree(src)
    # Generators may include headers from the problem root (../base.hpp, hpp/).
    # Generated test data is not needed here, so skip in/ and out/.
    shutil.copytree(problem_dir, src, ignore=shutil.ignore_patterns("in", "out"))
    info = tomllib.loads((problem_dir / "info.toml").read_text(encoding="utf-8"))
    params = info.get("params") or {}
    (src / "params.h").write_text(
        "".join(param_line(key, value) + "\n" for key, value in params.items()), encoding="utf-8")
    return src, lc_root / "common"


def compile_gen(src: Path, common: Path, stem: str, dest: Path, timeout: float) -> Path:
    exe = dest / "gen" / stem
    if exe.exists():
        return exe
    exe.parent.mkdir(parents=True, exist_ok=True)
    source = src / "gen" / f"{stem}.cpp"
    if not source.exists():
        raise RuntimeError(f"生成器がありません: {source}")
    run_checked([CXX, "-O2", "-std=c++17", "-w", "-I", str(src), "-I", str(common),
                 str(source), "-o", str(exe)], timeout=timeout)
    return exe


def generate_case(src: Path, common: Path, case: str, dest: Path, timeout: float) -> Path:
    """Materialize one case input from a static .in or a generator."""
    out = dest / "cases" / f"{case}.in"
    if out.exists() and out.stat().st_size > 0:
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    static = src / "gen" / f"{case}.in"
    if static.exists():
        shutil.copyfile(static, out)
        return out
    match = CASE_RE.match(case)
    if not match:
        raise RuntimeError(f"ケース名から生成器と seed を決められません: {case}")
    stem, seed = match.group(1), match.group(2)
    exe = compile_gen(src, common, stem, dest, timeout)
    # Write to a temporary file so a crashed generator does not leave a
    # truncated input that later runs would accept.
    tmp = out.with_name(out.name + ".tmp")
    with tmp.open("wb") as f:
        try:
            subprocess.run([str(exe), seed], stdout=f, stderr=subprocess.DEVNULL,
                           check=True, timeout=timeout)
        except subprocess.CalledProcessError as e:
            raise RuntimeError(f"生成器が失敗しました（終了コード {e.returncode}）: {exe} {seed}") from e
    tmp.replace(out)
    return out


def build_solution(problem: str, dest: Path, transpiler_root: Path, timeout: float) -> Path:
    """Transpile and compile one solution with the given transpiler root."""
    source = f"tests/librarychecker/solutions/{problem}.py"
    env = {**os.environ, "LC_TRANSPILER_ROOT": str(transpiler_root)}
    run_checked(["bash", str(BUILD_SCRIPT), source, str(dest)],
                cwd=ROOT, env=env, timeout=timeout)
    binary = dest / "a.out"
    if not binary.exists():
        raise RuntimeError(f"ビルド結果がありません: {binary}")
    return binary


def run_once(binary: Path, case_input: Path, timeout: float) -> float:
    """Run the binary on one input and return the wall time in seconds."""
    with case_input.open("rb") as f:
        started = time.perf_counter()
        proc = subprocess.run([str(binary)], stdin=f, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, timeout=timeout)
        elapsed = time.perf_counter() - started
    if proc.returncode != 0:
        raise RuntimeError(f"終了コード {proc.returncode}: {binary.name}")
    return elapsed


def measure(binary: Path, case_input: Path, pairs: int, timeout: float) -> list[float]:
    run_once(binary, case_input, timeout)  # warm the file cache and the CPU
    return [run_once(binary, case_input, timeout) for _ in range(pairs)]


def run_pypy(command: str, solution: Path, case_input: Path, timeout: float) -> float:
    """Run the Python solution with PyPy on one input and return the wall time."""
    env = {**os.environ, "PYTHONINTMAXSTRDIGITS": "0"}
    with case_input.open("rb") as f:
        started = time.perf_counter()
        proc = subprocess.run([command, str(solution)], cwd=ROOT, env=env, stdin=f,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=timeout)
        elapsed = time.perf_counter() - started
    if proc.returncode != 0:
        raise RuntimeError(f"終了コード {proc.returncode}: {command}")
    return elapsed


def measure_pypy(command: str, solution: Path, case_input: Path, pairs: int,
                 timeout: float) -> list[float]:
    run_pypy(command, solution, case_input, timeout)  # warm the file cache
    return [run_pypy(command, solution, case_input, timeout) for _ in range(pairs)]


def bench_problem(problem: str, cases: list[str], args: argparse.Namespace) -> ProblemResult:
    result = ProblemResult(problem)
    try:
        problem_dir = find_problem_dir(args.lc_root, problem)
        info = tomllib.loads((problem_dir / "info.toml").read_text(encoding="utf-8"))
        timeout = (args.timeout if args.timeout > 0
                   else max(10.0, float(info.get("timelimit", 10.0)) * 1.5))
        work = args.build_dir / problem
        src, common = prepare_problem(problem_dir, work, args.lc_root)
        current = build_solution(problem, work / "current", ROOT, args.build_timeout)
        baseline = build_solution(problem, work / "baseline", args.baseline_root, args.build_timeout)
        for case in cases:
            try:
                case_input = generate_case(src, common, case, work, args.gen_timeout)
                current_times = measure(current, case_input, args.pairs, timeout)
                baseline_times = measure(baseline, case_input, args.pairs, timeout)
                current_median = statistics.median(current_times)
                baseline_median = statistics.median(baseline_times)
                ratio = baseline_median / current_median if current_median > 0 else math.inf
                entry = {
                    "name": case,
                    "current": current_times,
                    "baseline": baseline_times,
                    "current_median": current_median,
                    "baseline_median": baseline_median,
                    "ratio": ratio,
                }
                if args.pypy:
                    try:
                        pypy_times = measure_pypy(args.pypy_cmd, SOLUTIONS / f"{problem}.py",
                                                  case_input, args.pairs, timeout)
                        entry["pypy"] = pypy_times
                        entry["pypy_median"] = statistics.median(pypy_times)
                    except subprocess.TimeoutExpired:
                        entry["pypy"] = []
                        entry["pypy_median"] = None
                        entry["pypy_error"] = f"timeout（{timeout:g} 秒）"
                    except (OSError, RuntimeError) as e:
                        entry["pypy"] = []
                        entry["pypy_median"] = None
                        entry["pypy_error"] = f"{type(e).__name__}: {e}"
                result.cases.append(entry)
            except subprocess.TimeoutExpired:
                result.cases.append({"name": case, "error": f"timeout（{timeout:g} 秒）"})
            except (OSError, RuntimeError, ValueError) as e:
                result.cases.append({"name": case, "error": f"{type(e).__name__}: {e}"})
    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError) as e:
        result.error = f"{type(e).__name__}: {e}"
    return result


def geometric_mean(values: list[float]) -> float | None:
    positive = [v for v in values if isinstance(v, (int, float)) and v > 0 and math.isfinite(v)]
    if not positive:
        return None
    return math.exp(sum(math.log(v) for v in positive) / len(positive))


def summarize(root: Path) -> int:
    results: list[ProblemResult] = []
    errors: list[str] = []
    environments: dict[str, int] = {}
    for path in sorted(root.rglob("summary-*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for item in data.get("results", []):
            result = ProblemResult(item["name"], item.get("cases", []), item.get("error", ""))
            results.append(result)
        environment = data.get("environment")
        if isinstance(environment, dict):
            key = json.dumps(environment, sort_keys=True, ensure_ascii=False)
            environments[key] = environments.get(key, 0) + 1
        errors.extend(data.get("errors", []))
    if not environments:
        for path in sorted(root.rglob("environment*.json")):
            try:
                environment = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            key = json.dumps(environment, sort_keys=True, ensure_ascii=False)
            environments[key] = environments.get(key, 0) + 1
    if not results:
        print("bench の結果がありません", file=sys.stderr)
        return 1
    ratios = [ratio for r in results for case in r.cases
              if (ratio := case_ratio(case)) is not None]
    overall = geometric_mean(ratios)
    print("## Library Checker bench")
    print()
    print(f"- 問題数: {len(results)}")
    print(f"- 比較したケース数: {len(ratios)}")
    if overall is not None:
        print(f"- 全体の比（baseline / current、ケース比の幾何平均、>1 で高速化）: **{overall:.2f}x**")
    case_errors = [(r.name, c) for r in results for c in r.cases if c.get("error")]
    if errors:
        print(f"- エラー: {len(errors)}")
    if case_errors:
        print(f"- ケースのエラー: {len(case_errors)}")
    print()
    if environments:
        print("### 実行環境")
        print()
        print("| ジョブ数 | ランナー | 仮想マシン | CPU | vCPU | OS | g++ |")
        print("|---:|---|---|---|---:|---|---|")
        for key, count in sorted(environments.items(), key=lambda item: item[1], reverse=True):
            environment = json.loads(key)
            runner = environment.get("provider") or "—"
            info = environment.get("runner") or {}
            if info.get("image"):
                runner += f", {info['image']}"
            if info.get("image_version"):
                runner += f" ({info['image_version']})"
            cpu = environment.get("cpu") or {}
            hardware = environment.get("hardware") or {}
            vm = ", ".join(filter(None, (hardware.get("sys_vendor"), hardware.get("product_name")))) or "—"
            print(f"| {count} | {runner} | {vm} | {cpu.get('model') or '—'} "
                  f"| {cpu.get('logical_cpus') or '—'} | {environment.get('os') or '—'} "
                  f"| {environment.get('gcc') or '—'} |")
        print()
    rows = [r for r in results if r.ratio is not None]
    rows.sort(key=lambda r: r.ratio)
    print("### 問題ごとの比（baseline / current、比の小さい順）")
    print()
    print("| 問題 | 比 | ケース数 |")
    print("|---|---:|---:|")
    for result in rows:
        comparable = sum(1 for c in result.cases if case_ratio(c) is not None)
        print(f"| `{result.name}` | {result.ratio:.2f}x | {comparable} |")
    print()
    failed = [r for r in results if r.error]
    if failed:
        print("### エラーになった問題")
        print()
        print("| 問題 | エラー |")
        print("|---|---|")
        for result in failed[:30]:
            print(f"| `{result.name}` | {result.error} |")
    if case_errors:
        print("### エラーになったケース")
        print()
        print("| 問題 | ケース | エラー |")
        print("|---|---|---|")
        for problem, case in case_errors[:30]:
            print(f"| `{problem}` | `{case['name']}` | {case['error']} |")
    return 0 if not failed else 1


def write_summary(path: Path, results: list[ProblemResult], errors: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        environment = collect_environment()
    except Exception:
        environment = {}
    path.write_text(json.dumps({
        "environment": environment,
        "results": [{
            "name": r.name,
            "cases": r.cases,
            "error": r.error,
        } for r in results],
        "errors": errors,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Library Checker の生成 C++ を、選んだケースで current と baseline 比較する")
    parser.add_argument("problems", nargs="*", help="対象の問題名（省略するとケース表の全件）")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES,
                        help=f"問題ごとのケース表（既定: {DEFAULT_CASES.name}）")
    parser.add_argument("--baseline-root", type=Path,
                        help="比較対象の変換器のルート（--summarize 以外では必須）")
    parser.add_argument("--lc-root", type=Path,
                        help="library-checker-problems のルート（--summarize 以外では必須）")
    parser.add_argument("--build-dir", type=Path, default=DEFAULT_BUILD)
    parser.add_argument("--pairs", type=int, default=3)
    parser.add_argument("--timeout", type=float, default=0.0,
                        help="1回の実行のタイムアウト秒（0 なら問題の制限時間×1.5）")
    parser.add_argument("--gen-timeout", type=float, default=120.0, help="生成器のタイムアウト秒")
    parser.add_argument("--build-timeout", type=float, default=300.0, help="変換とビルドのタイムアウト秒")
    parser.add_argument("--pypy", action="store_true", help="同じケースを PyPy でも測る")
    parser.add_argument("--pypy-cmd", default="pypy3", help="PyPy のコマンド（既定: pypy3）")
    parser.add_argument("--summary", type=Path, help="結果の JSON を書き出すパス")
    parser.add_argument("--summarize", type=Path, help="summary-*.json を集計するディレクトリ")
    args = parser.parse_args()

    if args.summarize is not None:
        return summarize(args.summarize)
    if args.baseline_root is None or args.lc_root is None:
        parser.error("--baseline-root と --lc-root が必要です")
    if args.pairs <= 0:
        parser.error("--pairs must be positive")
    if not args.baseline_root.is_dir():
        parser.error(f"--baseline-root がありません: {args.baseline_root}")
    if not args.lc_root.is_dir():
        parser.error(f"--lc-root がありません: {args.lc_root}")
    if args.pypy and shutil.which(args.pypy_cmd) is None:
        parser.error(f"PyPy が見つかりません: {args.pypy_cmd}")

    raise_stack_limit()
    try:
        cases = load_cases(args.cases)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    problems = list(dict.fromkeys(args.problems)) or sorted(cases)
    unknown = [p for p in problems if p not in cases]
    if unknown:
        print(f"ケース表にない問題: {' '.join(unknown)}", file=sys.stderr)
        return 1
    missing = [p for p in problems if not (SOLUTIONS / f"{p}.py").exists()]
    if missing:
        print(f"solutions/ にない問題: {' '.join(missing)}", file=sys.stderr)
        return 1

    args.build_dir.mkdir(parents=True, exist_ok=True)
    results: list[ProblemResult] = []
    for problem in problems:
        print(f"[{len(results) + 1}/{len(problems)}] {problem}", flush=True)
        result = bench_problem(problem, cases[problem], args)
        if result.error:
            print(f"  エラー: {result.error}", flush=True)
        elif result.ratio is None:
            print(f"  比較できません（{len(result.cases)} ケース）", flush=True)
        else:
            print(f"  比 {result.ratio:.2f}x（{len(result.cases)} ケース）", flush=True)
        results.append(result)

    if args.summary:
        write_summary(args.summary, results, [f"{r.name}: {r.error}" for r in results if r.error])
    ratios = [ratio for r in results for case in r.cases
              if (ratio := case_ratio(case)) is not None]
    overall = geometric_mean(ratios)
    print(f"全体の比: {overall:.2f}x" if overall is not None else "比較できたケースがありません")
    return 0 if all(not r.error for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
