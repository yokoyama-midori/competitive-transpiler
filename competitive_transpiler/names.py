"""構文木の書き換えのパスが、新しい名前を作るときの、名前の生成（衝突を避ける）。

書き換えのパスは、一時変数（`__bm_f`、`__default_f_x` など）を作る。固定の書式で作ると、ユーザーの名前や、ほかのパスが作る名前と
衝突して、エラーなしで、CPython と異なる動作になる。そのため、最初に、構文木のすべての名前を集め、新しい名前は、必ず
`NameGen.fresh` で作る（使われていない名前を返し、その名前を使用済みにする）。

内部の目印として使う名前（`__nn`、`__zip_star`、`__set_stdin`）は、ユーザーのコードで使われていると、変換エラーにする。
"""

from __future__ import annotations

import ast

from .errors import CompileError
from .scopes import all_names

# 構文木の中で、あとの処理（型推論とコード生成）に、名前で伝える内部の目印（生成する関数の名前）: 名前 -> (意味、作るパス、読む場所)。
# ユーザーのコードが、同じ名前を使うと、取り違えるので、使えない（NameGen が、変換エラーにする）。
MARKERS: dict[str, tuple[str, str, str]] = {
    "__nn": ("None でないと分かっている値を取り出す", "optional.narrow_none_checks", "infer の bi___nn と、codegen の cg_builtin"),
    "__zip_star": ("zip(*x)（列ごとのタプルの list）", "stmt_sugar.sugar", "infer.native の builtins.zip_star（stdlib.GENERIC）"),
    "__dec_set_prec": ("getcontext().prec = n（Decimal の精度）", "decctx.rewrite_decimal_context", "infer.native の decimal.set_prec（libs/decimal_lib.py）"),
    "__dec_set_rounding": ("getcontext().rounding = r（Decimal の丸め）", "decctx.rewrite_decimal_context", "infer.native の decimal.set_rounding（libs/decimal_lib.py）"),
    "__type_is": ("type(x) is T の比較（型が完全に一致するか）", "typechecks.rewrite_type_checks", "infer の bi___type_is と、codegen の type_is_code"),
    "__set_stdin": ("sys.stdin = io.StringIO(x)（標準入力を文字列に差し替える）", "iowrap.rewrite_io", "infer.native の sys.set_stdin（stdlib.FUNCS）"),
    "__set_stdin_file": ("sys.stdin = open(...)、sys.stdin = f（標準入力をファイルの残りに差し替える）", "iowrap.rewrite_io", "infer.native の sys.set_stdin_file（libs/file_lib.py）"),
}
RESERVED = set(MARKERS)


class NameGen:
    def __init__(self, tree: ast.AST) -> None:
        self.used = all_names(tree)
        clash = sorted(self.used & RESERVED)
        if clash:
            raise CompileError(f"名前 {clash[0]} は、変換器が内部で使うので、使えません")

    def fresh(self, base: str) -> str:
        """base を、そのまま（使われていなければ）か、`_2`、`_3` を付けて、使われていない名前にして返す。"""
        name, i = base, 1
        while name in self.used:
            i += 1
            name = f"{base}_{i}"
        self.used.add(name)
        return name
