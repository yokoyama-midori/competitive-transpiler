"""Measure warm compilation and check standalone C++ against CPython.

Run from the project root on trusted, deterministic, no-input scripts:
    uv run python tools/measure_pipeline.py tests/features/builtins/print_forms.py
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
import tracemalloc
from collections import Counter
from collections.abc import Callable
from contextlib import ExitStack
from pathlib import Path
from typing import Any
from unittest.mock import patch

from competitive_transpiler import codegen, compiler, provenance

FLAGS = ["-std=c++17", "-O2"]


def profile(convert: Callable[[], str], expected: str) -> dict[str, int]:
    """Instrument just one conversion; do not include this in total time."""
    ns: Counter[str] = Counter()
    rounds = 0

    def instrument(owner: Any, name: str, label: str) -> None:
        original = getattr(owner, name)

        def timed(*args: Any, **kwargs: Any) -> Any:
            nonlocal rounds
            key = label
            if name == "analyze_all":
                if args[0].final:
                    key = "final"
                else:
                    rounds += 1
                    key = f"round_{rounds}"
            start = time.perf_counter_ns()
            result = original(*args, **kwargs)
            ns[key] += time.perf_counter_ns() - start
            return result

        stack.enter_context(patch.object(owner, name, timed))

    with ExitStack() as stack:
        instrument(compiler, "run_passes", "passes")
        instrument(compiler.Infer, "run", "infer")
        instrument(compiler.Infer, "analyze_all", "analyze_all")
        instrument(codegen.CodeGen, "generate", "generate")
        instrument(codegen, "select", "runtime")
        instrument(codegen, "runtime_text", "runtime")
        instrument(codegen, "golf_stream", "compact")
        if convert() != expected:
            raise RuntimeError("Instrumented conversion changed the output")
    ns["generate"] -= ns["runtime"] + ns["compact"]
    return {**ns, "rounds": rounds}


def changes(convert: Callable[[], str], expected: str) -> list[dict[str, int]]:
    """Count changes separately so snapshots don't inflate inference timings."""
    analyze = compiler.Infer.analyze_all
    trace = []

    def snapshot(inf: compiler.Infer) -> dict[str, dict]:
        scopes = [inf.module_scope, *(f.scope for f in inf.func_order)]
        return {
            "variables": {
                id(v): v.raw
                for scope in scopes
                if scope is not None
                for v in scope.all_vars()
            },
            "functions": {
                id(f): (f.called, tuple(v.raw for v in f.params), f.ret_raw)
                for f in inf.func_order
            },
        }

    def inspect_round(inf: compiler.Infer) -> None:
        if inf.final:
            analyze(inf)
            return
        before = snapshot(inf)
        analyze(inf)
        counts = {}
        for key, current in snapshot(inf).items():
            prior = before[key]
            counts[key] = len(current)
            counts[f"changed_{key}"] = sum(
                current.get(k) != prior.get(k)
                for k in current.keys() | prior.keys()
            )
        trace.append(counts)

    with patch.object(compiler.Infer, "analyze_all", inspect_round):
        if convert() != expected:
            raise RuntimeError("Inference tracing changed the output")
    return trace


def samples(values: list[int]) -> dict[str, float]:
    median = statistics.median(values)
    mad = statistics.median(abs(x - median) for x in values)
    return {"median_ms": round(median / 1e6, 4), "mad_ms": round(mad / 1e6, 4)}


def execute(command: list[str]) -> bytes:
    return subprocess.run(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        check=True,
        timeout=30,
    ).stdout


def measure(path: Path, compact: bool, repeat: int, cxx: str) -> dict:
    src = path.read_text(encoding="utf-8")

    def convert() -> str:
        return compiler.compile_source(src, str(path), compact=compact)

    cpp = convert()
    elapsed = []
    for _ in range(repeat):
        gc.collect()
        start = time.perf_counter_ns()
        result = convert()
        elapsed.append(time.perf_counter_ns() - start)
        if result != cpp:
            raise RuntimeError(f"Unstable C++ output for {path}")
    phases = []
    for _ in range(repeat):
        gc.collect()
        phases.append(profile(convert, cpp))
    trace = changes(convert, cpp)
    if any(p["rounds"] != len(trace) for p in phases):
        raise RuntimeError(f"Unstable inference round count for {path}")
    gc.collect()
    tracemalloc.start()
    try:
        convert()
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()

    expected = execute([sys.executable, str(path)])
    runtime = []
    with tempfile.TemporaryDirectory() as tmp:
        exe = str(Path(tmp) / "example")
        subprocess.run(
            [cxx, *FLAGS, "-x", "c++", "-", "-o", exe],
            input=cpp.encode(),
            check=True,
            timeout=120,
        )
        for i in range(repeat + 1):
            start = time.perf_counter_ns()
            actual = execute([exe])
            duration = time.perf_counter_ns() - start
            if actual != expected:
                raise RuntimeError(f"Output differs from CPython for {path}")
            if i:
                runtime.append(duration)

    normalized = cpp.replace(
        f"{provenance.REPO_URL}/tree/{provenance.commit()}\n",
        f"{provenance.REPO_URL}/tree/REVISION\n",
        1,
    )
    return {
        "path": str(path),
        "compact": compact,
        "source_sha256": hashlib.sha256(src.encode()).hexdigest(),
        "cpp_sha256": hashlib.sha256(normalized.encode()).hexdigest(),
        "stdout_sha256": hashlib.sha256(expected).hexdigest(),
        "cpp_bytes": len(cpp.encode()),
        "peak_python_bytes": peak,
        "compile": samples(elapsed),
        "execute": samples(runtime),
        "rounds": [p["rounds"] for p in phases],
        "changes_by_round": trace,
        "phases": {
            key: samples([p[key] for p in phases])
            for key in phases[0]
            if key != "rounds"
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", type=Path, nargs="+")
    parser.add_argument("--repeat", type=int, default=7)
    args = parser.parse_args()
    if args.repeat < 1:
        parser.error("--repeat must be positive")
    cxx = os.environ.get("CXX", "g++")
    report = {
        "revision": execute(["git", "rev-parse", "HEAD"]).decode().strip(),
        "changes": execute(
            ["git", "status", "--short", "--", "competitive_transpiler"]
        ).decode(),
        "python": sys.version,
        "platform": platform.platform(),
        "cxx": execute([cxx, "--version"]).decode().splitlines()[0],
        "flags": FLAGS,
        "hash_seed": os.environ.get("PYTHONHASHSEED", "random"),
        "bigint": False,
        "bounds_check": False,
        "repeat": args.repeat,
        "cases": [
            measure(path, compact, args.repeat, cxx)
            for path in args.paths
            for compact in (False, True)
        ],
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
