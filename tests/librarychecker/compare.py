"""Summarize paired Library Checker measurements from matrix artifacts."""
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import median


def main(root):
    statuses = Counter()
    results = []
    for cpp_path in sorted(root.rglob("cpp.json")):
        cpp = json.loads(cpp_path.read_text())["files"]
        pypy = json.loads(cpp_path.with_name("pypy.json").read_text())["files"]
        if cpp.keys() != pypy.keys():
            raise ValueError(f"Different solutions in {cpp_path.parent}")
        for name, cpp_file in cpp.items():
            py_file = pypy[name]
            left, = cpp_file["verifications"]
            right, = py_file["verifications"]
            cpp_tests = {test["name"]: test for test in left.get("testcases", [])}
            py_tests = {test["name"]: test for test in right.get("testcases", [])}
            if cpp_tests and py_tests and (
                cpp_tests.keys() != py_tests.keys()
                or cpp_file["testdata_hash"] != py_file["testdata_hash"]
            ):
                raise ValueError(f"Different test data for {name}")
            for case in cpp_tests.keys() | py_tests.keys():
                statuses[cpp_tests.get(case, {}).get("status", "—"),
                         py_tests.get(case, {}).get("status", "—")] += 1
            pairs = [(test["elapsed"], py_tests[case]["elapsed"])
                     for case, test in cpp_tests.items()
                     if test["status"] == "AC" and case in py_tests
                     and py_tests[case]["status"] == "AC"]
            results.append((Path(name).stem, left["status"], right["status"], pairs))

    if not results:
        raise ValueError("No comparison artifacts")
    print(f"### PyPy comparison ({len(results)} solutions)")
    print()
    print("| C++ verdict | PyPy verdict | Cases |")
    print("|---|---|---:|")
    for (cpp, pypy), count in sorted(statuses.items()):
        print(f"| {cpp} | {pypy} | {count} |")
    print()
    comparable = [(sum(c for c, _ in pairs), sum(p for _, p in pairs))
                  for _, _, _, pairs in results if pairs]
    comparable = [(c, p) for c, p in comparable if c > 0 and p > 0]
    if comparable:
        ratios = [p / c for c, p in comparable]
        print(f"C++ faster on {sum(r > 1 for r in ratios)}/{len(ratios)} solutions "
              f"with shared AC cases. Median per-solution PyPy / C++: {median(ratios):.2f}x. "
              f"Ratio of total time on shared AC cases: "
              f"{sum(p for _, p in comparable) / sum(c for c, _ in comparable):.2f}x.")
    print()
    print("<details><summary>Per-solution results</summary>\n")
    print("| Solution | C++ | PyPy | Shared AC | C++ (s) | PyPy (s) | PyPy / C++ |")
    print("|---|---|---|---:|---:|---:|---:|")
    for name, cpp, pypy, pairs in sorted(results):
        c = sum(c for c, _ in pairs)
        p = sum(p for _, p in pairs)
        ratio = f"{p / c:.2f}x" if c else "—"
        print(f"| {name} | {cpp} | {pypy} | {len(pairs)} | {c:.3f} | {p:.3f} | {ratio} |")
    print("\n</details>")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
