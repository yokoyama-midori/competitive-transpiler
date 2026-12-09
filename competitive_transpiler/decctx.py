"""Rewrite supported Decimal context assignments as runtime setter calls.

The right-hand side of a chained assignment is evaluated once, and targets are
assigned in their original order. Context values used directly remain unsupported.
"""

from __future__ import annotations

import ast

from .scopes import name_loads

TARGETS = {"prec": "__dec_set_prec", "rounding": "__dec_set_rounding",
           "Emax": "__dec_set_emax", "Emin": "__dec_set_emin"}


def getcontext_names(tree: ast.Module) -> tuple[set[str], set[str]]:
    """(The name referring to getcontext, the name referring to the decimal module)."""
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
    def __init__(self, funcs: set[str], mods: set[str], used: set[str]) -> None:
        self.funcs = funcs
        self.mods = mods
        self.used = used
        self.counter = 0

    def is_getcontext(self, e: ast.expr) -> bool:
        if not isinstance(e, ast.Call) or e.args or e.keywords:
            return False
        f = e.func
        return ((isinstance(f, ast.Name) and f.id in self.funcs)
                or (isinstance(f, ast.Attribute) and f.attr == "getcontext" and isinstance(f.value, ast.Name)
                    and f.value.id in self.mods))

    def visit_Assign(self, node: ast.Assign) -> ast.AST | list[ast.stmt]:
        self.generic_visit(node)

        def setter(t: ast.expr) -> str | None:
            if isinstance(t, ast.Attribute) and t.attr in TARGETS and self.is_getcontext(t.value):
                return TARGETS[t.attr]
            return None

        if not any(setter(t) for t in node.targets):
            return node
        if len(node.targets) == 1:
            call = ast.Call(func=ast.Name(id=setter(node.targets[0]), ctx=ast.Load()),
                            args=[node.value], keywords=[])
            return ast.copy_location(ast.Expr(value=call), node)
        while True:
            name = f"__dec_context_value_{self.counter}"
            self.counter += 1
            if name not in self.used:
                self.used.add(name)
                break
        result: list[ast.stmt] = [ast.copy_location(
            ast.Assign(targets=[ast.Name(id=name, ctx=ast.Store())], value=node.value), node)]
        for target in node.targets:
            value = ast.Name(id=name, ctx=ast.Load())
            fn = setter(target)
            if fn:
                stmt = ast.Expr(value=ast.Call(func=ast.Name(id=fn, ctx=ast.Load()), args=[value], keywords=[]))
            else:
                stmt = ast.Assign(targets=[target], value=value)
            result.append(ast.copy_location(stmt, node))
        return result


def rewrite_decimal_context(tree: ast.Module) -> ast.Module:
    funcs, mods = getcontext_names(tree)
    if not funcs and not mods:
        return tree
    used_names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    used_names.update(n.arg for n in ast.walk(tree) if isinstance(n, ast.arg))
    used_names.update(n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)))
    tree = SetContext(funcs, mods, used_names).visit(tree)
    used = name_loads(tree.body)
    for node in ast.walk(tree):  # imports inside functions are handled the same way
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
