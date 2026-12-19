"""Rewrite operator.itemgetter(...) and operator.attrgetter(...) to lambdas (AST rewrites).

    itemgetter(0)        -> lambda x: x[0]
    itemgetter(0, 1)     -> lambda x: (x[0], x[1])
    attrgetter("a")      -> lambda x: x.a
    attrgetter("a.b")    -> lambda x: x.a.b
    attrgetter("a", "b") -> lambda x: (x.a, x.b)

Only constant item indices (int or str) and constant attribute names (str) are supported. If the getter assignment
is unused, a later drop_unused_lambdas removes it.
"""

from __future__ import annotations

import ast
import keyword

from .errors import CompileError
from .names import NameGen


def _operator_imports(tree: ast.Module, name: str) -> tuple[set[str], set[str]]:
    names: set[str] = set()
    modules: set[str] = set()  # names introduced by `import operator as alias`
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "operator":
            for a in node.names:
                if a.name == "*":
                    names.add(name)
                elif a.name == name:
                    names.add(a.asname or a.name)
        elif isinstance(node, ast.Import):
            modules |= {
                a.asname or a.name for a in node.names if a.name == "operator"
            }
    return names, modules


def _is_operator_func(
    f: ast.expr, name: str, names: set[str], modules: set[str]
) -> bool:
    if isinstance(f, ast.Name):
        return f.id in names
    return (
        isinstance(f, ast.Attribute)
        and f.attr == name
        and isinstance(f.value, ast.Name)
        and f.value.id in modules
    )


def _getter_lambda(
    param: str, items: list[ast.expr], node: ast.expr
) -> ast.Lambda:
    body: ast.expr = (
        items[0] if len(items) == 1 else ast.Tuple(elts=items, ctx=ast.Load())
    )
    lam = ast.Lambda(
        args=ast.arguments(
            posonlyargs=[],
            args=[ast.arg(arg=param)],
            vararg=None,
            kwonlyargs=[],
            kw_defaults=[],
            kwarg=None,
            defaults=[],
        ),
        body=body,
    )
    return ast.copy_location(lam, node)


def lower_itemgetter(
    tree: ast.Module, gen: NameGen | None = None
) -> ast.Module:
    gen = gen or NameGen(tree)
    names, modules = _operator_imports(tree, "itemgetter")
    if not names and not modules:
        return tree

    def is_itemgetter(f: ast.expr) -> bool:
        return _is_operator_func(f, "itemgetter", names, modules)

    def index(param: str, value: ast.expr) -> ast.Subscript:
        return ast.Subscript(
            value=ast.Name(id=param, ctx=ast.Load()),
            slice=value,
            ctx=ast.Load(),
        )

    class Lower(ast.NodeTransformer):
        def visit_Call(self, node: ast.Call) -> ast.expr:
            self.generic_visit(node)
            if not is_itemgetter(node.func):
                return node
            if node.keywords or any(
                isinstance(a, ast.Starred) for a in node.args
            ):
                raise CompileError(
                    "operator.itemgetter does not support keyword or starred arguments",
                    node.lineno,
                )
            for a in node.args:
                if not (
                    isinstance(a, ast.Constant)
                    and isinstance(a.value, (int, str))
                ):
                    raise CompileError(
                        "operator.itemgetter indices must be int or str constants",
                        node.lineno,
                    )
            param = gen.fresh("x")
            items: list[ast.expr] = [index(param, a) for a in node.args]
            return _getter_lambda(param, items, node)

    return ast.fix_missing_locations(Lower().visit(tree))


def lower_attrgetter(
    tree: ast.Module, gen: NameGen | None = None
) -> ast.Module:
    """Rewrite operator.attrgetter(...) calls to lambdas."""
    gen = gen or NameGen(tree)
    names, modules = _operator_imports(tree, "attrgetter")
    if not names and not modules:
        return tree

    def is_attrgetter(f: ast.expr) -> bool:
        return _is_operator_func(f, "attrgetter", names, modules)

    def attribute(param: str, path: str, lineno: int) -> ast.expr:
        node: ast.expr = ast.Name(id=param, ctx=ast.Load())
        for part in path.split("."):
            if not part.isidentifier() or keyword.iskeyword(part):
                raise CompileError(
                    "operator.attrgetter attribute names must be identifiers",
                    lineno,
                )
            node = ast.Attribute(value=node, attr=part, ctx=ast.Load())
        return node

    class Lower(ast.NodeTransformer):
        def visit_Call(self, node: ast.Call) -> ast.expr:
            self.generic_visit(node)
            if not is_attrgetter(node.func):
                return node
            if node.keywords or any(
                isinstance(a, ast.Starred) for a in node.args
            ):
                raise CompileError(
                    "operator.attrgetter does not support keyword or starred arguments",
                    node.lineno,
                )
            if not node.args:
                raise CompileError(
                    "operator.attrgetter requires at least one attribute",
                    node.lineno,
                )
            param = gen.fresh("x")
            items: list[ast.expr] = []
            for a in node.args:
                if not (
                    isinstance(a, ast.Constant) and isinstance(a.value, str)
                ):
                    raise CompileError(
                        "operator.attrgetter attributes must be str constants",
                        node.lineno,
                    )
                items.append(attribute(param, a.value, node.lineno))
            return _getter_lambda(param, items, node)

    return ast.fix_missing_locations(Lower().visit(tree))
