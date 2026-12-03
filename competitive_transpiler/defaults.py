"""引数の既定値を、定義時に 1 回だけ評価する形に直す（AST の書き換え）。

Python は、`def f(a, b=[])` の既定値 `[]` を、def を実行するときに 1 回だけ評価し、その同じオブジェクトを、
既定値を使うすべての呼び出しで共有する（`b.append(...)` は、次の呼び出しから見える）。
定数でない既定値の式を、def の直前に置く代入 `__default_f_b = []` に出し、既定値は、その変数の参照にする。
変数は、モジュール直下の変数なので、値は 1 つだけで、すべての呼び出しで共有される。
対象は、モジュール直下の関数と、クラスのメソッドです。
"""

from __future__ import annotations

import ast

from .ast_utils import is_const_expr
from .names import NameGen


def hoist_defaults(tree: ast.Module, names: NameGen | None = None) -> ast.Module:
    names = names or NameGen(tree)
    body: list[ast.stmt] = []
    for stmt in tree.body:
        if isinstance(stmt, ast.FunctionDef):
            body += hoist(stmt, stmt.name, names)
        elif isinstance(stmt, ast.ClassDef):
            for m in stmt.body:
                if isinstance(m, ast.FunctionDef):
                    body += hoist(m, f"{stmt.name}_{m.name}", names)
        body.append(stmt)
    tree.body = body
    return tree


def hoist(fn: ast.FunctionDef, prefix: str, names: NameGen) -> list[ast.stmt]:
    out: list[ast.stmt] = []
    a = fn.args
    positional = a.posonlyargs + a.args
    pairs = list(zip(positional[len(positional) - len(a.defaults):], range(len(a.defaults)))) if a.defaults else []
    for arg, i in pairs:
        a.defaults[i] = hoist_one(a.defaults[i], names.fresh(f"__default_{prefix}_{arg.arg}"), out)
    for arg, i in zip(a.kwonlyargs, range(len(a.kw_defaults))):
        if a.kw_defaults[i] is not None:
            a.kw_defaults[i] = hoist_one(a.kw_defaults[i], names.fresh(f"__default_{prefix}_{arg.arg}"), out)
    return out


def hoist_one(d: ast.expr, name: str, out: list[ast.stmt]) -> ast.expr:
    if is_const_expr(d):
        return d
    assign = ast.Assign(targets=[ast.Name(id=name, ctx=ast.Store())], value=d)
    ast.copy_location(assign, d)
    ast.copy_location(assign.targets[0], d)
    ast.fix_missing_locations(assign)
    out.append(assign)
    ref = ast.Name(id=name, ctx=ast.Load())
    ast.copy_location(ref, d)
    return ref
