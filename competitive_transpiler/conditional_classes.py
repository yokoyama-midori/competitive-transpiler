"""Resolve module-level conditional class definitions when their condition is constant."""

from __future__ import annotations

import ast
from .scopes import count_binds


def resolve_conditional_classes(tree: ast.Module) -> ast.Module:
    nodes = list(ast.walk(tree))
    has_match = any(isinstance(n, ast.Match) for n in nodes)
    constants: dict[str, bool] = {}
    result: list[ast.stmt] = []

    def truth(expr: ast.expr) -> bool | None:
        if isinstance(expr, ast.Constant) and type(expr.value) is bool:
            return expr.value
        if isinstance(expr, ast.Name):
            return constants.get(expr.id)
        if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
            value = truth(expr.operand)
            return None if value is None else not value
        return None

    def append(stmt: ast.stmt) -> None:
        if isinstance(stmt, ast.If) and any(isinstance(n, ast.ClassDef) for n in ast.walk(stmt)):
            choice = truth(stmt.test)
            if choice is not None:
                for item in stmt.body if choice else stmt.orelse:
                    append(item)
                return
        result.append(stmt)
        if (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1
                and isinstance(stmt.targets[0], ast.Name) and isinstance(stmt.value, ast.Constant)
                and type(stmt.value.value) is bool and not has_match
                and count_binds(nodes, stmt.targets[0].id) == 1):
            constants[stmt.targets[0].id] = stmt.value.value

    for stmt in tree.body:
        append(stmt)
    tree.body = result
    return tree
