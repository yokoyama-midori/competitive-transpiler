"""max / min の星付き引数を、反復可能な 1 引数の形に書き換える（AST の書き換え）。

    max(a, *b, key=f)  ->  max([a, *b], key=f)

星付きの引数があると、位置引数の個数が実行時に決まる。組み込みの max / min は、1 引数なら反復可能な値、
2 引数以上なら値の並びとして扱うので、値を list にまとめれば同じ結果になる。
"""

from __future__ import annotations

import ast

NAMES = ("max", "min")


def _shadowed(tree: ast.Module) -> bool:
    """max / min が、組み込み以外の名前として使われていないか（保守的に調べる）。"""
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in NAMES and isinstance(node.ctx, (ast.Store, ast.Del)):
            return True
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name in NAMES:
            return True
        if isinstance(node, ast.arg) and node.arg in NAMES:
            return True
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for a in node.names:
                if (a.asname or a.name) in NAMES:
                    return True
    return False


def lower_star_minmax(tree: ast.Module) -> ast.Module:
    if _shadowed(tree):
        return tree

    class Lower(ast.NodeTransformer):
        def visit_Call(self, node: ast.Call) -> ast.expr:
            self.generic_visit(node)
            if (isinstance(node.func, ast.Name) and node.func.id in NAMES
                    and any(isinstance(a, ast.Starred) for a in node.args)):
                node.args = [ast.copy_location(ast.List(elts=list(node.args), ctx=ast.Load()), node)]
            return node

    return ast.fix_missing_locations(Lower().visit(tree))
