"""変換の入口: Python のソース → C++ のソース。"""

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
                   *, include_source: bool = False) -> str:
    """bounds_check: 添字の範囲の検査。check は、範囲外で IndexError、off は、検査しない（負の添字は、末尾からの位置のまま）。
    int_overflow: 64 ビットを超える整数演算の扱い。check は OverflowError で終了、wrap は検査せず 2 の補数で折り返す、
    promote は、Python の int を、任意の大きさの整数（Int のクラス）にする。"""
    if int_overflow not in INT_OVERFLOW_MODES:
        raise ValueError(f"int_overflow は {INT_OVERFLOW_MODES} のどれかです: {int_overflow}")
    if bounds_check not in BOUNDS_CHECK_MODES:
        raise ValueError(f"bounds_check は {BOUNDS_CHECK_MODES} のどちらかです: {bounds_check}")
    diag = diag if diag is not None else Diagnostics()
    if int_overflow == "promote":
        diag.warn("--int-overflow=promote: 整数は、任意の大きさになりますが、小さい整数の演算も、check より遅くなります。"
                  "datetime、decimal、pprint、re、Fraction は、64 ビットを超える整数を受けると OverflowError で終了します")
    try:
        tree = ast.parse(src, filename)
    except SyntaxError as e:
        raise CompileError(f"構文エラー: {e.msg}", e.lineno) from e
    # The program is the main script: give it the usual module dunders.
    prelude = ast.parse(f'__name__ = "__main__"\n__file__ = {str(filename)!r}\n')
    tree.body[0:0] = prelude.body
    tree, facts = run_passes(tree)  # 構文木の書き換え（passes.py）
    inf = Infer(tree, diag, facts)
    inf.int_overflow = int_overflow
    inf.run()
    try:
        cpp = CodeGen(inf, diag, embed_runtime, int_overflow, bounds_check).generate()
    except ValueError as e:  # 型推論が、式の型を決められなかった（C++ の型にできない型）
        raise CompileError(f"型を決められない式があります: {e}") from e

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
                 int_overflow: str = DEFAULT_INT_OVERFLOW, bounds_check: str = DEFAULT_BOUNDS_CHECK, *, include_source: bool = False) -> str:
    p = Path(path)
    return compile_source(p.read_text(encoding="utf-8"), str(p), diag, embed_runtime,
                          int_overflow, bounds_check, include_source=include_source)
