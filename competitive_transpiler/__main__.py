"""Command line: `python -m competitive_transpiler input.py [-o output.cpp]`."""

from __future__ import annotations

import argparse
import sys

from .compiler import compile_file
from .errors import CompileError, Diagnostics


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="competitive-transpiler", description="Transpile Python to C++"
    )
    ap.add_argument("input", help="Input Python file")
    ap.add_argument(
        "-o", "--output", help="Output C++ file (stdout by default)"
    )
    ap.add_argument(
        "--bigint",
        action="store_true",
        help="Use arbitrary-precision integers instead of signed 64-bit integers "
        "(default: all integer results, including intermediates, must fit in "
        "signed 64 bits; wraparound is not guaranteed)",
    )
    ap.add_argument(
        "--bounds-check",
        action="store_true",
        help="Check index bounds and raise IndexError for out-of-range access "
        "(default: out-of-range access has undefined behavior)",
    )
    ap.add_argument(
        "--compact",
        action="store_true",
        help="Minify the C++ output for size (shorter names and macros, no comments or indentation)",
    )
    args = ap.parse_args(argv)

    diag = Diagnostics()

    def show_warnings() -> None:
        for lineno, msg in diag.warnings:
            location = (
                args.input if lineno is None else f"{args.input}:{lineno}"
            )
            print(f"{location}: warning: {msg}", file=sys.stderr)

    try:
        cpp = compile_file(
            args.input,
            diag,
            bigint=args.bigint,
            bounds_check=args.bounds_check,
            compact=args.compact,
        )
    except CompileError as e:
        show_warnings()
        print(e.format(args.input), file=sys.stderr)
        return 2
    show_warnings()
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(cpp)
    else:
        sys.stdout.write(cpp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
