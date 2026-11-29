"""Measure the official max_00 case with four generated C++ variants on one runner."""
import json
import os
from pathlib import Path
import resource
import statistics
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from competitive_transpiler import compile_file

NAME = "sum_of_multiplicative_function_large"
# Official max.cpp at aecfa5165ff4cfc0cbbcf1312078f126c0775d8b, seed 0.
INPUT = b"1\n10000000000000 192279222 156648748\n"
EXPECTED = b"114263957"


def instrument(source, markers, stamp, report):
    for marker, label in markers:
        if source.count(marker) != 1:
            raise ValueError(f"Expected exactly one occurrence of {marker!r}")
        source = source.replace(marker, (report(label) if label else "") + stamp + marker)
    return source


def main():
    source = Path(__file__).parent / "solutions" / f"{NAME}.py"
    summary = Path(os.environ["LC_SUMMARY"])
    work = summary.parent / "profile"
    work.mkdir(parents=True, exist_ok=True)
    commands = {}
    original = compile_file(source, int_overflow="wrap", bounds_check="off")
    old_mod = "if (r != 0 && ((r < 0) != (b < 0))) r += b;"
    assert original.count(old_mod) == 1
    for name, force_inline, simplify_mod in (
        ("baseline", False, False),
        ("inline_big_g", True, False),
        ("mod_sign", False, True),
        ("combined", True, True),
    ):
        code = original
        if force_inline:
            assert code.count("rt::Int big_g(rt::Int v)") == 2
            code = code.replace("rt::Int big_g(rt::Int v)",
                                "__attribute__((always_inline)) inline rt::Int big_g(rt::Int v)")
        if simplify_mod:
            code = code.replace(old_mod, "if (b > 0 ? r < 0 : r > 0) r += b;")
        cpp = work / f"{name}.cpp"
        exe = work / name
        cpp.write_text("#include <chrono>\n" + instrument(code, (
            ("            c_lo = rt::Mul", None), ("            g_lo = rt::Mul", "sieve"),
            ("            ans = rt::MakeList", "tables"), ("            rt::Append(out", "dfs"),
        ), "            stamp = std::chrono::steady_clock::now();\n",
           lambda phase: f'            std::cerr << "{phase} " << std::chrono::duration<double>(std::chrono::steady_clock::now()-stamp).count() << "\\n";\n'
        ).replace("            stamp =", "            auto stamp =", 1))
        subprocess.run(["g++", "-std=c++17", "-O2", "-w", cpp, "-o", exe], check=True)
        commands[name] = [exe]

    results = {name: [] for name in commands}
    order = tuple(commands)
    orders = [order, order[::-1], order[2:] + order[:2]]
    for order in orders:
        for name in order:
            cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
            stamp = time.perf_counter()
            run = subprocess.run(commands[name], input=INPUT, capture_output=True,
                                 check=True, timeout=180)
            wall = time.perf_counter() - stamp
            after = resource.getrusage(resource.RUSAGE_CHILDREN)
            if run.stdout.strip() != EXPECTED:
                raise ValueError(f"{name}: unexpected output {run.stdout!r}")
            phases = {key: float(value) for key, value in
                      (line.split() for line in run.stderr.decode().splitlines())}
            row = {"wall": wall, "cpu": after.ru_utime - cpu.ru_utime
                   + after.ru_stime - cpu.ru_stime, **phases}
            results[name].append(row)
            print(name, row, flush=True)
    medians = {name: {key: statistics.median(row[key] for row in rows)
                      for key in rows[0]} for name, rows in results.items()}
    print(json.dumps(medians, indent=2), flush=True)
    verbose = summary.parent / "verbose"
    verbose.mkdir(exist_ok=True)
    (verbose / "profile.json").write_text(json.dumps(
        {"case": "max_00", "samples": results, "medians": medians}, indent=2))
    summary.write_text(json.dumps([
        {"name": name, "status": "AC", "result": "max_00 matched",
         "slowest": f"Median {row['wall']:.2f} s", "seconds": row["wall"]}
        for name, row in medians.items()
    ]))


if __name__ == "__main__":
    main()
