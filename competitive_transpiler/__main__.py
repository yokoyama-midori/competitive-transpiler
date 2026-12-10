"""Command line: python -m competitive_transpiler input.py [-o output.cpp]"""

from __future__ import annotations

import argparse
import sys

from .compiler import (
    BOUNDS_CHECK_MODES, DEFAULT_BOUNDS_CHECK, DEFAULT_INT_OVERFLOW,
    INT_OVERFLOW_MODES, compile_file,
)
from .errors import CompileError, Diagnostics


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="competitive-transpiler", description="Transpile Python to C++")
    ap.add_argument("input", help="Input Python file")
    ap.add_argument("-o", "--output", help="Output C++ file (stdout by default)")
    ap.add_argument("--int-overflow", choices=INT_OVERFLOW_MODES, default=DEFAULT_INT_OVERFLOW,
                    help="Integer overflow: wrap around signed 64-bit (default), "
                         "raise OverflowError (check), or use arbitrary precision (promote).")
    ap.add_argument("--bounds-check", choices=BOUNDS_CHECK_MODES, default=DEFAULT_BOUNDS_CHECK,
                    help="Index bounds: out-of-range access has undefined behavior (off, default) "
                         "or raises IndexError (check).")
    ap.add_argument("--include-source", action="store_true",
                    help="Include the original Python source as comments at the top of the C++ output")
    ap.add_argument("--compact", action="store_true",
                    help="Minify the C++ output for size (shorter names and macros, no comments or indentation)")
    args = ap.parse_args(argv)

    diag = Diagnostics()
    try:
        cpp = compile_file(args.input, diag, int_overflow=args.int_overflow,
                           bounds_check=args.bounds_check, include_source=args.include_source, compact=args.compact)
    except CompileError as e:
        for lineno, msg in diag.warnings:
            print(f"{args.input}:{lineno}: warning: {msg}", file=sys.stderr)
        print(e.format(args.input), file=sys.stderr)
        return 2
    for lineno, msg in diag.warnings:
        print(f"{args.input}:{lineno}: warning: {msg}", file=sys.stderr)
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(cpp)
    else:
        sys.stdout.write(cpp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
