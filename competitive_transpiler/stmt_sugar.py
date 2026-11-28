"""小さな構文の書き換え（AST）。

  - 文として書かれた条件式 `print(a) if c else print(b)` を、`if` 文にする。
  - 引数のない `list()`、`dict()` を、`[]`、`{}` にする（同じ名前を、ユーザーのコードが定義していないとき）。
  - `__debug__` を、`True`（-O なしの CPython と同じ）にする。
  - `zip(*x)` を、`__zip_star(x)`（行列の転置。結果は、要素の個数が実行時に決まるタプルの list）にする。
"""

from __future__ import annotations

import ast

from .scopes import bound_names


def ifexp_to_if(e: ast.IfExp) -> ast.If:
    def branch(x: ast.expr) -> list[ast.stmt]:
        if isinstance(x, ast.IfExp):
            return [ifexp_to_if(x)]
        if isinstance(x, ast.Constant) and x.value is None:
            return []
        return [ast.copy_location(ast.Expr(value=x), x)]

    node = ast.If(test=e.test, body=branch(e.body) or [ast.Pass()], orelse=branch(e.orelse))
    return ast.copy_location(node, e)


def sugar(tree: ast.Module) -> ast.Module:
    bound = bound_names(tree, imports=True)

    def fix_body(body: list[ast.stmt]) -> list[ast.stmt]:
        out: list[ast.stmt] = []
        for s in body:
            if isinstance(s, ast.Expr) and isinstance(s.value, ast.IfExp):
                out.append(ifexp_to_if(s.value))
            else:
                out.append(s)
        return out

    class V(ast.NodeTransformer):
        def generic_visit(self, node: ast.AST) -> ast.AST:
            for field in ("body", "orelse", "finalbody"):
                sub = getattr(node, field, None)
                if isinstance(sub, list) and sub and isinstance(sub[0], ast.stmt):
                    setattr(node, field, fix_body(sub))
            return super().generic_visit(node)

        def visit_Name(self, node: ast.Name) -> ast.AST:
            # __debug__ は、python を -O なしで起動すると True（変換器は、-O なしの CPython と同じ動作にする）
            if node.id == "__debug__" and isinstance(node.ctx, ast.Load) and "__debug__" not in bound:
                return ast.copy_location(ast.Constant(value=True), node)
            return node

        def visit_Call(self, node: ast.Call) -> ast.AST:
            self.generic_visit(node)
            f = node.func
            if isinstance(f, ast.Name) and f.id not in bound:
                if (f.id in ("set", "list", "dict") and len(node.args) == 1 and not node.keywords
                        and isinstance(node.args[0], (ast.List, ast.Tuple, ast.Set, ast.Dict))
                        and not (getattr(node.args[0], "elts", None) or getattr(node.args[0], "keys", None))):
                    node = ast.copy_location(ast.Call(func=f, args=[], keywords=[]), node)  # `set([])` は `set()` と同じ（空の入れ物から作る）
                if f.id in ("list", "dict") and not node.args and not node.keywords:
                    return ast.copy_location(ast.List(elts=[], ctx=ast.Load()) if f.id == "list"
                                             else ast.Dict(keys=[], values=[]), node)
                if (f.id == "enumerate" and len(node.args) == 1 and not isinstance(node.args[0], ast.Starred)
                        and len(node.keywords) == 1 and node.keywords[0].arg == "start"):
                    # enumerate(x, start=k) は、enumerate(x, k) と同じ
                    return ast.copy_location(ast.Call(func=f, args=[node.args[0], node.keywords[0].value], keywords=[]), node)
                if (f.id == "zip" and len(node.args) == 1 and isinstance(node.args[0], ast.Starred)
                        and not node.keywords):
                    return ast.copy_location(
                        ast.Call(func=ast.Name(id="__zip_star", ctx=ast.Load()), args=[node.args[0].value], keywords=[]),
                        node)
            return node

    tree.body = fix_body(tree.body)
    tree = V().visit(tree)
    ast.fix_missing_locations(tree)
    return tree
