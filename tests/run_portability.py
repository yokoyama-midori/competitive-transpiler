"""Compile standalone submissions and compare their output with CPython."""

import argparse
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

from competitive_transpiler.compiler import compile_source
from competitive_transpiler.errors import Diagnostics
from competitive_transpiler.runtime_lib import modules

FEATURES = Path(__file__).parent / "features"
# Windows CPython cannot store 2**62 in array('l') or format pre-1900
# dates with %y. Use Linux CPython for these portable runtime extensions.
LINUX_CASES = {"array/basic", "datetime/strftime", "datetime/sweep"}
CF = [
    "-Wall",
    "-Wextra",
    "-Wconversion",
    "-static",
    "-DONLINE_JUDGE",
    "-Wl,--stack=268435456",
]
PROFILES = {
    "cf20": (CF + ["-O2", "-std=c++20"], []),
    "cf23": (CF + ["-O2", "-std=c++23"], ["-lstdc++exp"]),
    "local": (["-O2", "-std=c++17"], []),
    "clang": (
        ["-std=c++17", "-Werror=c++11-narrowing", "-fno-caret-diagnostics"],
        [],
    ),
}
# Each case exercises a different part of the runtime. Keep both output formats.
CASES = [
    ("arith/basic", "int64", False),
    ("collections/deque_bfs", "int64", True),
    ("functions/nested_recursion", "int64", False),
    ("generators/yield_from", "int64", True),
    ("re/basic", "int64", False),
    ("bigint/bigint_large", "bigint", True),
    ("arith/int_limits", "int64", True),
    ("io/open_fd", "int64", False),
    ("io/fastio_boilerplate", "int64", True),
    ("os/fd_stdin", "bigint", False),
    ("os/portable_descriptors", "int64", False),
    ("alias/dict_alias", "int64", True),
    ("annotations/fills_empty", "int64", False),
    ("array/basic", "int64", False),
    ("array/bytearray_basic", "bigint", True),
    ("bigint/bigint_powmod", "bigint", False),
    ("bigint/bigint_bits", "bigint", True),
    ("bigint/bigint_convert", "bigint", False),
    ("builtins/abs_round_misc", "int64", False),
    ("bytes/int_bytes_promote", "bigint", True),
    ("bytes/stdin_buffer", "int64", False),
    ("bytes/stdin_readlines", "int64", True),
    ("classes/basic", "int64", True),
    ("collections/counter_ops", "bigint", False),
    ("compact/basic", "int64", True),
    ("compare/containers_eq", "int64", False),
    ("comps/generator_in_calls", "int64", True),
    ("control/break_continue_nested", "bigint", False),
    ("datetime/datetime_basic", "int64", True),
    ("datetime/format_and_misc", "int64", False),
    ("decimal/context_quantize", "bigint", True),
    ("dict/int_key_float_lookup", "int64", False),
    ("dicts/counting_patterns", "bigint", True),
    ("errors/index_list_get", "int64", False),
    ("errors/zero_int_floordiv", "bigint", True),
    ("eval_order/binop_operands", "int64", True),
    ("exceptions/generator_exceptions", "int64", False),
    ("exceptions/custom_classes", "int64", True),
    ("floats/repr_grid", "int64", False),
    ("floats/methods", "bigint", True),
    ("format/float_spec", "int64", False),
    ("format/int_spec", "bigint", True),
    ("fractions/aggregate", "bigint", True),
    ("functools/lru_cache_nested", "int64", False),
    ("imports/bisect_basic", "int64", True),
    ("infer/container_passing", "int64", False),
    ("io/bytesio_stdin_idiom", "int64", True),
    ("iter/adapter_state", "bigint", False),
    ("itertools/combinations", "int64", True),
    ("lambdas/map_filter", "int64", False),
    ("lists/append_extend_insert", "int64", True),
    ("lit/float_special", "int64", False),
    ("logic/bool_truth", "bigint", True),
    ("match/basic", "int64", False),
    ("math/modf_fsum_erfc", "int64", True),
    ("math/erfc", "int64", True),
    ("math/dist_hypot", "bigint", False),
    ("optional/dict_get_none", "int64", True),
    ("perf/recursion_depth", "int64", False),
    ("poly/hash_keys", "bigint", False),
    ("pprint/nesting", "int64", True),
    ("queue/bfs", "int64", False),
    ("random/getrandbits", "int64", True),
    ("random/sample_choices", "bigint", False),
    ("re/syntax_sweep", "int64", True),
    ("scope/comprehension_scope", "int64", False),
    ("sets/comparison", "bigint", True),
    ("splitting/branch_same_type", "int64", False),
    ("strings/slice_grid", "int64", True),
    ("tuples/as_keys", "bigint", False),
    ("typecheck/type_is", "int64", True),
    ("typical/bfs", "int64", False),
    ("union/library_values", "int64", True),
    ("walrus/basic", "bigint", False),
]


def compiler(profile):
    flags, _ = PROFILES[profile]
    if profile == "clang":
        return ["clang++", *flags]
    return ["g++", "-Werror=narrowing", *flags]


def build_command(profile):
    _, libs = PROFILES[profile]
    return [*compiler(profile), "solution.cpp", *libs, "-o", "solution.exe"]


def check_toolchain(profile):
    # Distinguish a broken toolchain from a failure in the generated runtime.
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp, "solution.cpp")
        src.write_text(
            '#include <iostream>\nint main() { std::cout << "ok"; }\n',
            encoding="ascii",
        )
        subprocess.run(build_command(profile), cwd=tmp, check=True, timeout=90)
        if (
            subprocess.check_output([str(src.with_suffix(".exe"))], timeout=10)
            != b"ok"
        ):
            raise RuntimeError("Compiler smoke test failed")
        print("Toolchain OK", flush=True)


def check_headers(profile):
    # Include from the repository root: adding runtime/ to the system search
    # path would shadow the MinGW CRT's <io.h> with the runtime's own io.h.
    source = "".join(
        f'#include "competitive_transpiler/runtime/{module.name}.h"\n'
        for module in modules()
        if module.name not in {"bigint", "int_promote"}
    )
    ok = True
    for mode, defines in [
        ("int64", []),
        ("bigint", ["-DCOMPETITIVE_TRANSPILER_INT_PROMOTE"]),
    ]:
        log = Path("build/portability", profile, f"headers-{mode}.log")
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("wb") as output:
            result = subprocess.run(
                [
                    *compiler(profile),
                    *defines,
                    "-fsyntax-only",
                    "-x",
                    "c++",
                    "-",
                ],
                input=source.encode(),
                stderr=output,
                timeout=180,
            )
        if result.returncode:
            ok = False
            print(f"FAIL headers ({mode})")
            for line in log.read_text(errors="replace").splitlines():
                if "error:" in line:
                    print(line)
        else:
            print(f"PASS headers ({mode})")
    return ok


def feature_cases():
    from run_tests import bigint_of, compact_of, is_pending, rel_name

    return [
        (
            rel_name(path),
            "bigint" if bigint_of(path) else "int64",
            compact_of(path),
        )
        for path in sorted(FEATURES.rglob("*.py"))
        if not is_pending(path)
    ]


def run_case(profile, case, mode, compact):
    src = (FEATURES / case).with_suffix(".py")
    directory = Path("build/portability", profile, case).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    cpp = directory / "solution.cpp"
    exe = directory / "solution.exe"
    with (directory / "run.log").open("w", encoding="utf-8") as log:

        def run(args, data=b"", timeout=60, *, compiling=False):
            print(*args, file=log, flush=True)
            result = subprocess.run(
                args,
                cwd=directory,
                input=data,
                capture_output=True,
                timeout=timeout,
            )
            print(result.stderr.decode(errors="replace"), file=log, flush=True)
            if compiling:
                result.check_returncode()
            return result

        try:
            data = src.with_suffix(".in")
            stdin = (
                data.read_bytes().replace(b"\r\n", b"\n")
                if data.exists()
                else b""
            )
            if profile.startswith("cf"):
                stdin = stdin.replace(b"\n", b"\r\n")
            if case in LINUX_CASES and profile.startswith("cf"):
                reference = Path("build/lp64", case + ".txt").read_bytes()
                expected = subprocess.CompletedProcess([], 0, reference, b"")
            else:
                expected = run(
                    [sys.executable, "-X", "utf8", str(src.resolve())], stdin
                )
            # Explicit sys.exit(n) is part of the Features contract. Compare
            # the exact status below, including nonzero user exit codes.
            code = compile_source(
                src.read_text(encoding="utf-8"),
                src.name,
                Diagnostics(),
                bigint=mode == "bigint",
                bounds_check=True,
                compact=compact,
            )
            cpp.write_text(code, encoding="utf-8", newline="\n")
            run(build_command(profile), timeout=180, compiling=True)
            actual = run([str(exe)], stdin)
            (directory / "expected.txt").write_bytes(expected.stdout)
            (directory / "actual.txt").write_bytes(actual.stdout)
            if actual.returncode != expected.returncode:
                raise ValueError(
                    f"Exit code {actual.returncode}, expected {expected.returncode}"
                )
            if (
                expected.returncode
                and actual.stderr.splitlines()[-1:]
                != expected.stderr.splitlines()[-1:]
            ):
                raise ValueError("Exception differs from CPython")
            if actual.stdout.replace(b"\r\n", b"\n") != expected.stdout.replace(
                b"\r\n", b"\n"
            ):
                raise ValueError("Output differs from CPython")
        except Exception as error:
            traceback.print_exc(file=log)
            print(f"FAIL {case}: {error}", flush=True)
            log.flush()
            diagnostics = (directory / "run.log").read_text(
                encoding="utf-8", errors="replace"
            )
            print(
                "\n".join(
                    line
                    for line in diagnostics.splitlines()
                    if "error:" in line
                )[:1200]
            )
            return False
    print(f"PASS {case}", flush=True)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=[*PROFILES, "lp64"])
    parser.add_argument("--shard", type=int, default=1)
    parser.add_argument(
        "--full", action="store_true", help="Run all non-pending Features"
    )
    parser.add_argument("--shards", type=int, default=1)
    args = parser.parse_args()
    if args.profile == "lp64":
        for case in LINUX_CASES:
            dest = Path("build/lp64", case + ".txt")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(
                subprocess.check_output(
                    [sys.executable, FEATURES / (case + ".py")], timeout=60
                )
            )
        return 0
    suite = feature_cases() if args.full else CASES
    # MinGW and Windows CPython use different libm implementations for erfc.
    if args.profile.startswith("cf"):
        suite = [case for case in suite if case[0] != "math/erfc"]
    if not 1 <= args.shard <= args.shards <= len(suite):
        parser.error("Expected 1 <= shard <= shards <= number of cases")
    cases = suite[args.shard - 1 :: args.shards]
    check_toolchain(args.profile)
    headers_ok = args.shard != 1 or check_headers(args.profile)
    passed = sum(run_case(args.profile, *case) for case in cases)
    print(f"{args.profile}: {passed}/{len(cases)} passed")
    return int(not headers_ok or passed != len(cases))


if __name__ == "__main__":
    sys.exit(main())
