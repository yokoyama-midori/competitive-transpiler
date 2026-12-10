"""Compilation entry point: Python source to C++ source."""

from __future__ import annotations

import ast
from pathlib import Path

from . import provenance
from .codegen import CodeGen
from .errors import CompileError, Diagnostics
from .infer import Infer
from .passes import run_passes


INT_OVERFLOW_MODES = ("check", "wrap", "promote")
BOUNDS_CHECK_MODES = ("check", "off")
DEFAULT_INT_OVERFLOW = "wrap"
DEFAULT_BOUNDS_CHECK = "off"


def compile_source(src: str, filename: str = "<source>", diag: Diagnostics | None = None,
                   embed_runtime: bool = True, int_overflow: str = DEFAULT_INT_OVERFLOW, bounds_check: str = DEFAULT_BOUNDS_CHECK,
                   *, include_source: bool = False, compact: bool = False) -> str:
    """bounds_check: index bounds checking. "check" raises IndexError out of range;
    "off" does not check (negative indices still count from the end).
    int_overflow: handling of integer operations beyond 64 bits. "check" raises
    OverflowError, "wrap" wraps around as two's complement without checking, and
    "promote" makes Python ints arbitrary-precision (the Int class)."""
    if int_overflow not in INT_OVERFLOW_MODES:
        raise ValueError(f"int_overflow must be one of {INT_OVERFLOW_MODES}: {int_overflow}")
    if bounds_check not in BOUNDS_CHECK_MODES:
        raise ValueError(f"bounds_check must be one of {BOUNDS_CHECK_MODES}: {bounds_check}")
    diag = diag if diag is not None else Diagnostics()
    if int_overflow == "promote":
        diag.warn("--int-overflow=promote: integers become arbitrary-precision, but arithmetic on small "
                  "integers is slower than with check. datetime, decimal, pprint, re, and Fraction terminate "
                  "with OverflowError when they receive an integer that does not fit in 64 bits")
    try:
        tree = ast.parse(src, filename)
    except SyntaxError as e:
        raise CompileError(f"syntax error: {e.msg}", e.lineno) from e
    # The program is the main script: give it the usual module dunders.
    prelude = ast.parse(f'__name__ = "__main__"\n__file__ = {str(filename)!r}\n')
    tree.body[0:0] = prelude.body
    tree, facts = run_passes(tree)  # AST rewrites (passes.py)
    inf = Infer(tree, diag, facts)
    inf.int_overflow = int_overflow
    inf.run()
    try:
        cpp = CodeGen(inf, diag, embed_runtime, int_overflow, bounds_check, compact=compact).generate()
    except ValueError as e:  # type inference could not determine the expression type (not convertible to C++)
        raise CompileError(f"an expression has no type: {e}") from e

    header = provenance.header(int_overflow, bounds_check, include_source)
    return header + (source_comment(src) if include_source else "\n") + cpp


def source_comment(src: str) -> str:
    lines = src.replace("\r\n", "\n").replace("\r", "\n").removesuffix("\n").split("\n")
    comments = ["//", "// ==================== BEGIN ORIGINAL PYTHON CODE ====================", "//"]
    for line in lines:
        # Prevent C++ line splicing, including when the compiler enables trigraphs.
        suffix = " //" if line.rstrip().endswith(("\\", "??/")) else ""
        comments.append(f"// {line}{suffix}" if line else "//")
    comments.extend(("//", "// ===================== END ORIGINAL PYTHON CODE ====================="))
    return "\n".join(comments) + "\n\n"


def compile_file(path: str | Path, diag: Diagnostics | None = None, embed_runtime: bool = True,
                 int_overflow: str = DEFAULT_INT_OVERFLOW, bounds_check: str = DEFAULT_BOUNDS_CHECK, *,
                 include_source: bool = False, compact: bool = False) -> str:
    p = Path(path)
    return compile_source(p.read_text(encoding="utf-8"), str(p), diag, embed_runtime,
                          int_overflow, bounds_check, include_source=include_source, compact=compact)
