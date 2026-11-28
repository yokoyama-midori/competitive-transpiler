"""どこからも読まれない `名前 = lambda ...` の代入を取り除く（AST の書き換え）。

lambda を作る文は、既定値を持たなければ、副作用がない。その名前を、プログラム全体で一度も読まなければ（`Name` の Load がなければ）、代入は、
実行結果に影響しない。関数の中や、`if` の中の代入も、対象にする（変換器は、呼ばれない lambda の本体の型を決められず、関数の値の変数として
出力できないため）。
  - 取り除くと、別の lambda が読まれなくなることがあるので、変わらなくなるまで繰り返す。
  - クラス本体の `名前 = lambda ...` は、メソッドになり、属性として読まれるので、対象にしない。
  - `global`、`nonlocal`、`del` に現れる名前は、対象にしない。
  - `a, b = lambda: 1, lambda: 2` のような、lambda だけのタプルの代入は、先に、1 つずつの代入に分ける（lambda を作る順序は、結果に影響しない）。
"""

from __future__ import annotations

import ast

from .scopes import stmt_lists, walk_stmt_lists


def removable(s: ast.stmt) -> str | None:
    if (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
            and isinstance(s.value, ast.Lambda)):
        a = s.value.args
        if not a.defaults and not any(d is not None for d in a.kw_defaults):
            return s.targets[0].id
    return None


def split_lambda_tuples(tree: ast.Module) -> None:
    """`a, b = lambda ..., lambda ...`（左辺は、重複しない名前。lambda は、既定値なし）を、1 つずつの代入に分ける。"""
    for _, _, sub in walk_stmt_lists(tree):
        out: list[ast.stmt] = []
        for s in sub:
            if (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Tuple)
                    and isinstance(s.value, ast.Tuple) and len(s.targets[0].elts) == len(s.value.elts)
                    and all(isinstance(x, ast.Name) for x in s.targets[0].elts)
                    and len({x.id for x in s.targets[0].elts}) == len(s.targets[0].elts)  # type: ignore[attr-defined]
                    and all(isinstance(x, ast.Lambda) and removable(ast.Assign(targets=[ast.Name(id="_")], value=x))
                            for x in s.value.elts)):
                out += [ast.copy_location(ast.Assign(targets=[tg], value=v), s)
                        for tg, v in zip(s.targets[0].elts, s.value.elts)]
            else:
                out.append(s)
        sub[:] = out


def used_names(tree: ast.Module) -> set[str]:
    used: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Store):
            used.add(n.id)  # Load と Del
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            used.update(n.names)
    return used


def sweep(body: list[ast.stmt], used: set[str], in_class: bool) -> bool:
    """body（と、その中の文）から、読まれない lambda の代入を取り除く。取り除いたら True。"""
    changed = False
    for i, s in enumerate(body):
        name = None if in_class else removable(s)
        if name is not None and name not in used:
            body[i] = ast.copy_location(ast.Pass(), s)
            changed = True
            continue
        if isinstance(s, ast.ClassDef):
            changed |= sweep(s.body, used, True)
            continue
        inner = False if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)) else in_class  # メソッドの本体は、ローカル
        for sub in stmt_lists(s):
            changed |= sweep(sub, used, inner)
    return changed


def drop_unused_lambdas(tree: ast.Module) -> ast.Module:
    split_lambda_tuples(tree)
    while sweep(tree.body, used_names(tree), False):
        pass
    return tree
