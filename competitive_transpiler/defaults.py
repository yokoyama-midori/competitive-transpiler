"""Rewrite parameter defaults so they are evaluated once at definition time (an AST rewrite).

Python evaluates the default `[]` in `def f(a, b=[])` once when the def executes, and every call that uses the default
shares that same object (`b.append(...)` is visible to the next call).
A non-constant default expression is moved to an assignment `__default_f_b = []` before the def, and the default refers to that variable.
The variable is at module level, so there is one value shared by all calls.
Supported targets are functions at module level and class methods.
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
