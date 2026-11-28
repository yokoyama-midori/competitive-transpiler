"""可変長引数、既定値、キーワード専用引数を持つ lambda の代入を、def に書き換える（AST の書き換え）。

`名前 = lambda 引数: 式` は、`def 名前(引数): return 式` と同じ意味である（名前に束縛される関数が、同じ引数と本体を持つ）。変換器は、lambda の
引数を、位置引数のみ扱うが、def の引数は、可変長引数、既定値、キーワード専用引数、`**kwargs` を扱える。そのため、lambda の引数に、これらがあるものだけを、
def にする（位置引数だけの lambda は、そのまま）。

対象は、モジュール直下、関数の中（if や for の中を含む）の、名前 1 つへの代入。クラス本体の中は、対象にしない（メソッドになるため）。
"""

from __future__ import annotations

import ast

from .scopes import stmt_lists


def needs_def(lam: ast.Lambda) -> bool:
    a = lam.args
    return bool(a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs or a.defaults or any(d is not None for d in a.kw_defaults))


def rewrite_lambda_assignments(tree: ast.Module) -> ast.Module:
    def block(body: list[ast.stmt]) -> None:
        for i, s in enumerate(body):
            if (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
                    and isinstance(s.value, ast.Lambda) and needs_def(s.value)):
                lam = s.value
                fn = ast.FunctionDef(name=s.targets[0].id, args=lam.args, body=[ast.copy_location(ast.Return(value=lam.body), lam)],
                                     decorator_list=[], returns=None, type_params=[])
                body[i] = ast.copy_location(fn, s)
                continue
            if isinstance(s, ast.ClassDef):  # クラス本体の文は、そのまま。メソッドの本体だけ処理する
                for m in s.body:
                    if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        block(m.body)
                continue
            for sub in stmt_lists(s):
                block(sub)

    block(tree.body)
    ast.fix_missing_locations(tree)
    return tree
