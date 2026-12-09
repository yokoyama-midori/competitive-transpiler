"""Rewrite operator.itemgetter(...) to a lambda (an AST rewrite).

    itemgetter(0)        -> lambda x: x[0]
    itemgetter(0, 1)     -> lambda x: (x[0], x[1])

Only constant indices (int or str) are supported. If the itemgetter assignment is unused, a later drop_unused_lambdas removes it.
"""

from __future__ import annotations

import ast

from .errors import CompileError
from .names import NameGen


def lower_itemgetter(tree: ast.Module, gen: NameGen | None = None) -> ast.Module:
    gen = gen or NameGen(tree)
    names: set[str] = set()  # names introduced by `from operator import itemgetter as get`
    modules: set[str] = set()  # name introduced by `import operator`
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "operator":
            names |= {a.asname or a.name for a in node.names if a.name == "itemgetter"}
        elif isinstance(node, ast.Import):
            modules |= {a.asname or a.name for a in node.names if a.name == "operator"}
    if not names and not modules:
        return tree

    def is_itemgetter(f: ast.expr) -> bool:
        if isinstance(f, ast.Name):
            return f.id in names
        return (isinstance(f, ast.Attribute) and f.attr == "itemgetter"
                and isinstance(f.value, ast.Name) and f.value.id in modules)

    def index(param: str, value: ast.expr) -> ast.Subscript:
        return ast.Subscript(value=ast.Name(id=param, ctx=ast.Load()), slice=value, ctx=ast.Load())

    class Lower(ast.NodeTransformer):
        def visit_Call(self, node: ast.Call) -> ast.expr:
            self.generic_visit(node)
            if not is_itemgetter(node.func):
                return node
            if node.keywords or any(isinstance(a, ast.Starred) for a in node.args):
                raise CompileError("operator.itemgetter does not support keyword or starred arguments", node.lineno)
            for a in node.args:
                if not (isinstance(a, ast.Constant) and isinstance(a.value, (int, str))):
                    raise CompileError("operator.itemgetter indices must be int or str constants", node.lineno)
            param = gen.fresh("x")
            items = [index(param, a) for a in node.args]
            body: ast.expr = items[0] if len(items) == 1 else ast.Tuple(elts=items, ctx=ast.Load())
            lam = ast.Lambda(args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=param)], vararg=None,
                                                kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[]),
                             body=body)
            return ast.copy_location(lam, node)

    return ast.fix_missing_locations(Lower().visit(tree))
