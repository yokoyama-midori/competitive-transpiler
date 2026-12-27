"""Compilation entry point: Python source to C++ source."""

from __future__ import annotations

import ast
import symtable
from pathlib import Path

from . import provenance
from .analysis import AnalysisResult
from .codegen import CodeGen
from .errors import CompileError, Diagnostics
from .infer import Infer
from .passes import run_passes

MODULE_DUNDERS = ("__name__", "__file__")


def _require_bool(name: str, value: object) -> bool:
    if not isinstance(value, bool):
        raise TypeError(f"{name} must be a bool, not {type(value).__name__}")
    return value


def module_dunder_references(src: str, filename: str) -> set[str]:
    """Module dunders that user code reads as globals.

    Assignments and parameters of the same name inside functions shadow the
    module dunder, so they do not count as references.
    """
    if not any(name in src for name in MODULE_DUNDERS):
        return set()
    used: set[str] = set()

    def walk(table: symtable.SymbolTable) -> None:
        for symbol in table.get_symbols():
            name = symbol.get_name()
            if (
                name not in MODULE_DUNDERS
                # Augmented assignments read the old value but are classified as assignments.
                or not (symbol.is_referenced() or symbol.is_assigned())
                or symbol.is_free()
            ):
                continue
            if table.get_type() == "module" or symbol.is_global():
                used.add(name)
        for child in table.get_children():
            walk(child)

    walk(symtable.symtable(src, filename, "exec"))
    return used


def compile_source(
    src: str,
    filename: str = "<source>",
    diag: Diagnostics | None = None,
    *,
    bigint: bool = False,
    bounds_check: bool = False,
    compact: bool = False,
) -> str:
    """Compile Python source into a standalone C++ program.

    By default, all integer values, including intermediate results, are assumed
    to fit in signed 64 bits; wraparound is not guaranteed, and out-of-range
    index access has undefined behavior (negative indices still count from the
    end).

    bigint: use arbitrary-precision integers (the Int class) instead of signed
    64-bit integers. bounds_check: raise IndexError for out-of-range indices
    instead of leaving them unchecked. compact: minify the generated C++.
    """
    bigint = _require_bool("bigint", bigint)
    bounds_check = _require_bool("bounds_check", bounds_check)
    compact = _require_bool("compact", compact)
    diag = diag if diag is not None else Diagnostics()
    if bigint:
        diag.warn(
            "--bigint: integers become arbitrary-precision, but arithmetic is "
            "slower than with 64-bit integers. datetime, decimal, pprint, re, "
            "and Fraction terminate with OverflowError when they receive an "
            "integer that does not fit in 64 bits"
        )
    try:
        tree = ast.parse(src, filename)
        dunders = module_dunder_references(src, filename)
    except SyntaxError as e:
        raise CompileError(f"syntax error: {e.msg}", e.lineno) from e
    # The program is the main script: give it the usual module dunders that
    # user code reads.
    prelude = [
        assignment
        for name, assignment in (
            ("__name__", '__name__ = "__main__"'),
            ("__file__", f"__file__ = {str(filename)!r}"),
        )
        if name in dunders
    ]
    if prelude:
        tree.body[0:0] = ast.parse("\n".join(prelude) + "\n").body
    tree, facts = run_passes(tree)  # AST rewrites (passes.py)
    inf = Infer(tree, diag, facts)
    inf.bigint = bigint
    inf.run()
    analysis = AnalysisResult.seal(inf)
    try:
        cpp = CodeGen(
            analysis,
            diag,
            bigint=bigint,
            bounds_check=bounds_check,
            compact=compact,
        ).generate()
    except ValueError as e:  # type inference could not determine the expression type (not convertible to C++)
        raise CompileError(f"an expression has no type: {e}") from e

    header = provenance.header(bigint, bounds_check, compact=compact)
    return header + source_comment(src) + cpp


def source_comment(src: str) -> str:
    lines = (
        src.replace("\r\n", "\n")
        .replace("\r", "\n")
        .removesuffix("\n")
        .split("\n")
    )
    comments = [
        "//",
        "// ==================== BEGIN ORIGINAL PYTHON CODE ====================",
        "//",
    ]
    for line in lines:
        # Prevent C++ line splicing, including when the compiler enables trigraphs.
        suffix = " //" if line.rstrip().endswith(("\\", "??/")) else ""
        comments.append(f"// {line}{suffix}" if line else "//")
    comments.extend(
        (
            "//",
            "// ===================== END ORIGINAL PYTHON CODE =====================",
        )
    )
    return "\n".join(comments) + "\n\n"


def compile_file(
    path: str | Path,
    diag: Diagnostics | None = None,
    *,
    bigint: bool = False,
    bounds_check: bool = False,
    compact: bool = False,
) -> str:
    p = Path(path)
    return compile_source(
        p.read_text(encoding="utf-8"),
        str(p),
        diag,
        bigint=bigint,
        bounds_check=bounds_check,
        compact=compact,
    )
