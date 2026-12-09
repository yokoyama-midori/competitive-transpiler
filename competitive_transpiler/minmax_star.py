"""Rewrite max/min with starred arguments to the one-iterable form (an AST rewrite).

    max(a, *b, key=f)  ->  max([a, *b], key=f)

With a starred argument the number of positional arguments is decided at runtime. Built-in max/min treat one argument as
an iterable and two or more arguments as values, so collecting the values into a list gives the same result.
"""

from __future__ import annotations

import ast

NAMES = ("max", "min")


def _shadowed(tree: ast.Module) -> bool:
    """Check conservatively whether max/min are used as non-builtin names."""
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
