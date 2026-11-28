"""decimal の、小さな書き換え（AST）。

  - `getcontext().prec = n` は、`__dec_set_prec(n)` の呼び出しにする。書かれたとおりの意味（以降の Decimal の演算が、
    n 桁で丸められる）である。`getcontext().rounding = r` は、`__dec_set_rounding(r)` にする。
  - 書き換えた結果、使われなくなった `from decimal import getcontext` の名前は、取り除く。
`getcontext()` の値を変数に入れる形などは、書き換えない（変換エラーになる）。
"""

from __future__ import annotations

import ast

from .scopes import name_loads

TARGETS = {"prec": "__dec_set_prec", "rounding": "__dec_set_rounding"}


def getcontext_names(tree: ast.Module) -> tuple[set[str], set[str]]:
    """(getcontext を指す名前, decimal モジュールを指す名前)。"""
    funcs: set[str] = set()
    mods: set[str] = set()
    for s in ast.walk(tree):
        if isinstance(s, ast.ImportFrom) and s.module == "decimal" and not s.level:
            for a in s.names:
                if a.name == "getcontext":
                    funcs.add(a.asname or a.name)
                elif a.name == "*":
                    funcs.add("getcontext")
        elif isinstance(s, ast.Import):
            for a in s.names:
                if a.name == "decimal":
                    mods.add(a.asname or "decimal")
    return funcs, mods


class SetContext(ast.NodeTransformer):
    def __init__(self, funcs: set[str], mods: set[str]) -> None:
        self.funcs = funcs
        self.mods = mods

    def is_getcontext(self, e: ast.expr) -> bool:
        if not isinstance(e, ast.Call) or e.args or e.keywords:
            return False
        f = e.func
        return ((isinstance(f, ast.Name) and f.id in self.funcs)
                or (isinstance(f, ast.Attribute) and f.attr == "getcontext" and isinstance(f.value, ast.Name)
                    and f.value.id in self.mods))

    def visit_Assign(self, node: ast.Assign) -> ast.AST:
        self.generic_visit(node)
        if len(node.targets) == 1:
            t = node.targets[0]
            if isinstance(t, ast.Attribute) and t.attr in TARGETS and self.is_getcontext(t.value):
                call = ast.Call(func=ast.Name(id=TARGETS[t.attr], ctx=ast.Load()), args=[node.value], keywords=[])
                return ast.copy_location(ast.Expr(value=call), node)
        return node


def rewrite_decimal_context(tree: ast.Module) -> ast.Module:
    funcs, mods = getcontext_names(tree)
    if not funcs and not mods:
        return tree
    tree = SetContext(funcs, mods).visit(tree)
    used = name_loads(tree.body)
    for node in ast.walk(tree):  # 関数の中の import も、同じように扱う
        body = getattr(node, "body", None)
        if not isinstance(body, list):
            continue
        out: list[ast.stmt] = []
        for s in body:
            if isinstance(s, ast.ImportFrom) and s.module == "decimal" and not s.level:
                s.names = [a for a in s.names if a.name != "getcontext" or (a.asname or a.name) in used]
                if not s.names:
                    continue
            out.append(s)
        node.body = out or [ast.Pass()]
    ast.fix_missing_locations(tree)
    return tree
