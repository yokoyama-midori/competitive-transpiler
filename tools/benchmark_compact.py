"""Measure compact generation on fixed, unmodified Library Checker sources.

This is a size/time benchmark, not a source-size assertion in Features.
Compiler verification uses only the small inputs in the benchmark manifest.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package-root", type=Path, default=ROOT)
    parser.add_argument("--manifest", type=Path, default=ROOT / "tools/compact_benchmarks.json")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--compiler", action="append", default=[])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    sys.path.insert(0, str(args.package_root.resolve()))
    compiler = importlib.import_module("competitive_transpiler.compiler")
    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    report = {"package_root": str(args.package_root.resolve()),
              "python": sys.version, "options": manifest["options"], "cases": []}
    options = manifest["options"]
    for case in manifest["cases"]:
        source_path = ROOT / case["source"]
        data = source_path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != case["sha256"]:
            raise ValueError(f"benchmark source changed: {case['source']}")
        source = data.decode("utf-8")
        row = {"name": case["name"], "source": case["source"], "sha256": digest,
               "lines": len(source.splitlines())}
        print(f"Measuring {case['name']}", file=sys.stderr, flush=True)
        try:
            normal = compiler.compile_source(source, filename="main.py", compact=False, **options)
            compiler.compile_source(source, filename="main.py", compact=True, **options)
            samples = []
            cpu_samples = []
            outputs = []
            for _ in range(args.repeats):
                start = time.perf_counter()
                cpu_start = time.process_time()
                cpp = compiler.compile_source(source, filename="main.py", compact=True, **options)
                samples.append((time.perf_counter() - start) * 1000)
                cpu_samples.append((time.process_time() - cpu_start) * 1000)
                outputs.append(cpp)
            if any(text != outputs[0] for text in outputs[1:]):
                raise ValueError("compact output is nondeterministic")
            row.update(normal_bytes=len(normal.encode("utf-8")),
                       compact_bytes=len(cpp.encode("utf-8")),
                       median_ms=statistics.median(samples), samples_ms=samples,
                       median_cpu_ms=statistics.median(cpu_samples), samples_cpu_ms=cpu_samples)
            if args.compiler:
                row["verification"] = verify(source, cpp, case["stdin"], args.compiler)
        except Exception as error:
            row["error"] = f"{type(error).__name__}: {error}"
        report["cases"].append(row)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return 1 if any("error" in row for row in report["cases"]) else 0


def verify(source: str, cpp: str, stdin: str, compilers: list[str]) -> dict:
    reference = subprocess.run([sys.executable, "-c", source], input=stdin,
                               capture_output=True, text=True, timeout=30)
    results = {}
    with tempfile.TemporaryDirectory(prefix="compact-benchmark-") as directory:
        root = Path(directory)
        path = root / "main.cpp"
        path.write_text(cpp, encoding="utf-8")
        for index, command in enumerate(compilers):
            executable = root / f"main-{index}"
            built = subprocess.run([command, "-std=c++17", "-O0", str(path), "-o", str(executable)],
                                   capture_output=True, text=True, timeout=180)
            result = {"compile_exit": built.returncode, "diagnostics": built.stderr[:4000]}
            if built.returncode == 0:
                actual = subprocess.run([str(executable)], input=stdin,
                                        capture_output=True, text=True, timeout=30)
                result.update(run_exit=actual.returncode, stdout=actual.stdout,
                              matches_cpython=(actual.returncode == reference.returncode
                                               and actual.stdout == reference.stdout
                                               and actual.stderr == reference.stderr))
            results[command] = result
    return results


if __name__ == "__main__":
    raise SystemExit(main())
