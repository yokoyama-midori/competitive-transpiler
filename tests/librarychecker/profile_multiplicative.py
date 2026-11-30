"""Measure the official max_00 case with five configurations on one runner."""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import statistics
import subprocess
import sys
import tarfile
import time
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from competitive_transpiler import compile_file

NAME = "sum_of_multiplicative_function_large"
# Official max.cpp at aecfa5165ff4cfc0cbbcf1312078f126c0775d8b, seed 0.
INPUT = b"1\n10000000000000 192279222 156648748\n"
EXPECTED = b"114263957"
URL = "https://downloads.python.org/pypy/pypy3.11-v8.0.1-linux64.tar.gz"
SHA256 = "706965bcf372752ba69dafd59d860e51bc2fadbb0f8a47cec3426125d7058ceb"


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
    archive = work / "pypy.tar.gz"
    with urllib.request.urlopen(URL, timeout=45) as reply:
        data = reply.read()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Unexpected PyPy archive checksum")
    archive.write_bytes(data)
    subprocess.run(["tar", "-xzf", archive, "-C", work], check=True)
    pypy = work / "pypy3.11-v8.0.1-linux64" / "bin" / "pypy3"
    subprocess.run([pypy, "--version"], check=True)

    py = work / "profile.py"
    py.write_text("from time import perf_counter\n" + instrument(source.read_text(), (
        ("    c_lo = [0]", None), ("    g_lo = [0]", "sieve"),
        ("    ans = [(", "tables"), ("    out.append(", "dfs"),
    ), "    stamp = perf_counter()\n",
       lambda name: f"    print('{name}', perf_counter() - stamp, file=sys.stderr)\n"))
    commands = {"PyPy": [pypy, py]}
    for name, ref in (
        ("Generated C++ main", "63eb8bf982c17c0518dddc0a92d5439c58c3a85b"),
        ("Generated C++ before parameter borrowing", "727222187db841f40cc03a0fc2e6ad7ffbc1b3c1"),
        ("Generated C++ after parameter borrowing", None),
    ):
        tag = ref[:7] if ref else "current"
        cpp = work / f"{tag}.cpp"
        exe = work / tag
        if ref:
            if subprocess.run(["git", "cat-file", "-e", ref], capture_output=True).returncode:
                subprocess.run(["git", "fetch", "--no-tags", "--depth=1", "origin", ref], check=True)
            checkout = work / f"src-{tag}"
            checkout.mkdir()
            tree = subprocess.check_output(["git", "archive", ref, "competitive_transpiler"])
            with tarfile.open(fileobj=io.BytesIO(tree)) as staged:
                staged.extractall(checkout, filter="data")
            code = subprocess.check_output([
                sys.executable, "-m", "competitive_transpiler", str(source.resolve()),
                "--int-overflow=wrap", "--bounds-check=off",
            ], cwd=checkout, text=True)
        else:
            code = compile_file(source, int_overflow="wrap", bounds_check="off")
        cpp.write_text("#include <chrono>\n" + instrument(code, (
            ("            c_lo = rt::Mul", None), ("            g_lo = rt::Mul", "sieve"),
            ("            ans = rt::MakeList", "tables"), ("            rt::Append(out", "dfs"),
        ), "            stamp = std::chrono::steady_clock::now();\n",
           lambda phase: f'            std::cerr << "{phase} " << std::chrono::duration<double>(std::chrono::steady_clock::now()-stamp).count() << "\\n";\n'
        ).replace("            stamp =", "            auto stamp =", 1))
        subprocess.run(["g++", "-std=c++17", "-O2", "-w", cpp, "-o", exe], check=True)
        commands[name] = [exe]

    hand = Path(__file__).with_name("profile_multiplicative_hand.cpp")
    exe = work / "hand"
    subprocess.run(["g++", "-std=c++17", "-O2", "-w", hand, "-o", exe], check=True)
    commands["Handwritten C++"] = [exe]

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
