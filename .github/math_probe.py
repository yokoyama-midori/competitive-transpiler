"""Compare runtime calls against local CPython, using binary64 throughout."""

import collections
import math
import random
import struct
import subprocess
import sys
from pathlib import Path

sys.path[:0] = ["tests", "."]
import run_portability as p  # noqa: E402

SOURCE = r"""
#include <fstream>
#include <competitive_transpiler/runtime/math.h>
int main() {
  std::ifstream input("samples.bin", std::ios::binary);
  std::ofstream output("results.bin", std::ios::binary);
  double data[3];
  while (input.read(reinterpret_cast<char*>(data), sizeof data)) {
    double result[4] = {};
    try {
      result[0] = pyrt::MathPow(data[0], data[1]);
    } catch (const pyrt::PyException& e) {
      if (e.type != "ValueError") return 1;
      result[3] = 1;
    }
    result[1] = pyrt::MathErf(data[2]);
    result[2] = pyrt::MathErfc(data[2]);
    output.write(reinterpret_cast<char*>(result), sizeof result);
  }
  return output ? 0 : 2;
}
"""


def samples():
    rng = random.Random(1141)
    u = rng.uniform
    edge = [
        0.0,
        -0.0,
        1.0,
        -1.0,
        2.0,
        -2.0,
        0.5,
        -0.5,
        math.inf,
        -math.inf,
        math.nan,
        5e-324,
        1e-300,
        1e308,
        1024.0,
        -1075.0,
        27.0,
    ]
    for x in edge:
        for y in edge:
            yield x, y, x
    for i in range(1000000):
        if i < 600000:
            yield u(0.01, 10), u(-10, 10), u(-3, 3)
        elif i < 800000:
            yield u(-10, 10), rng.randint(-40, 40), u(-27.5, 27.5)
        elif i < 900000:
            yield 10 ** u(-305, 305), u(-1, 1), 10 ** u(-320, 300)
        else:
            yield 2.0, u(-1076, 1025), u(26, 28)


def bits(x):
    return struct.unpack("Q", struct.pack("d", x))[0]


def report():
    stats = [collections.Counter() for _ in range(3)]
    worst = [-1] * 3
    results = Path("results.bin").read_bytes()
    assert len(results) == 32 * len(data) // 24
    for i, ((x, y, z), (a, b, c, domain)) in enumerate(
        zip(
            struct.iter_unpack("ddd", data),
            struct.iter_unpack("dddd", results),
            strict=True,
        )
    ):
        try:
            ref = math.pow(x, y)
        except (ValueError, OverflowError) as error:
            ref = type(error).__name__
        for j, (r, t) in enumerate(
            (
                (ref, "ValueError" if domain else a),
                (math.erf(z), b),
                (math.erfc(z), c),
            )
        ):
            s = stats[j]
            if isinstance(r, str) or isinstance(t, str):
                kind = (
                    "same exception"
                    if r == t
                    else f"{r if isinstance(r, str) else 'number'} vs {t if isinstance(t, str) else 'number'}"
                )
            elif (r == t and (r != 0 or bits(r) == bits(t))) or (
                math.isnan(r) and math.isnan(t)
            ):
                kind = "same"
            elif not (math.isfinite(r) and math.isfinite(t)):
                kind = "nonfinite"
            elif r == t:
                kind = "zero sign"
            else:
                assert (r < 0) == (t < 0) or not (r and t)
                d = abs(bits(abs(r)) - bits(abs(t)))
                kind = "1 ulp" if d == 1 else "2-4 ulp" if d <= 4 else "5+ ulp"
                if d > worst[j]:
                    worst[j] = d
                    s["max case"] = str(((x, y) if j == 0 else z, r, t))
            s[kind] += 1
            if 289 <= i < 600289 and kind != "same":
                s["ordinary diff"] += 1
            if kind not in ("same", "same exception") and s[kind] == 1:
                print("first", j, kind, (x, y) if j == 0 else z, r, t)
    for j, name in enumerate(["pow", "erf", "erfc"]):
        print("RESULT", name, dict(stats[j]), "max ulp", worst[j])


print(sys.version)
data = b"".join(struct.pack("ddd", *s) for s in samples())
Path("samples.bin").write_bytes(data)
Path("probe.cpp").write_text(SOURCE)
flags, libs = p.PROFILES[sys.argv[1]]
for label, root, extra in [
    ("ucrtbase", ".", ["-lucrtbase"]),
    ("ucrt", ".", ["-lucrt"]),
]:
    print("VARIANT", label, flush=True)
    build = subprocess.run(
        [
            "g++",
            *flags,
            "-I" + root,
            "probe.cpp",
            "-o",
            "probe.exe",
            *extra,
            *libs,
        ],
    )
    if build.returncode:
        print("Link failed", label)
        continue
    imports = subprocess.check_output(
        ["objdump", "-p", "probe.exe"], text=True, errors="replace"
    )
    for line in imports.splitlines():
        if "DLL Name:" in line or line.split()[-1:] in (
            ["pow"],
            ["erf"],
            ["erfc"],
        ):
            print(line.strip())
    print(
        [
            symbol
            for symbol in subprocess.check_output(
                ["nm", "probe.exe"], text=True, errors="replace"
            ).splitlines()
            if symbol.endswith((" pow", " erf", " erfc"))
        ]
    )
    report_path = Path("probe.exe").resolve()
    subprocess.run([report_path], check=True)
    report()
