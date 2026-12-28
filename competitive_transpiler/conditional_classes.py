"""Resolve module-level conditional definitions when their condition is constant."""

from __future__ import annotations

import ast

from .scopes import count_binds


def resolve_conditional_classes(tree: ast.Module) -> ast.Module:
    if not any(
        isinstance(stmt, ast.If)
        and any(
            isinstance(n, (ast.ClassDef, ast.FunctionDef))
            for n in ast.walk(stmt)
        )
        for stmt in tree.body
    ):
        return tree
    nodes = list(ast.walk(tree))
    has_match = any(isinstance(n, ast.Match) for n in nodes)
    constants: dict[str, object] = {}
    result: list[ast.stmt] = []
    unknown = object()

    def value(expr: ast.expr) -> object:
        if isinstance(expr, ast.Constant):
            return expr.value
        if isinstance(expr, ast.Name):
            return constants.get(expr.id, unknown)
        if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
            inner = value(expr.operand)
            return unknown if inner is unknown else not bool(inner)
        if isinstance(expr, ast.BoolOp):
            is_and = isinstance(expr.op, ast.And)
            last: object = True if is_and else False
            for item in expr.values:
                last = value(item)
                if last is unknown:
                    return unknown
                if bool(last) != is_and:
                    break
            return last
        if (
            isinstance(expr, ast.Compare)
            and len(expr.ops) == 1
            and isinstance(expr.ops[0], (ast.Eq, ast.NotEq))
        ):
            left = value(expr.left)
            right = value(expr.comparators[0])
            if left is unknown or right is unknown:
                return unknown
            equal = left == right
            return equal if isinstance(expr.ops[0], ast.Eq) else not equal
        return unknown

    def truth(expr: ast.expr) -> bool | None:
        result_value = value(expr)
        return None if result_value is unknown else bool(result_value)

    def append(stmt: ast.stmt) -> None:
        if isinstance(stmt, ast.If) and any(
            isinstance(n, (ast.ClassDef, ast.FunctionDef))
            for n in ast.walk(stmt)
        ):
            choice = truth(stmt.test)
            if choice is not None:
                for item in stmt.body if choice else stmt.orelse:
                    append(item)
                return
        result.append(stmt)
        if (
            isinstance(stmt, ast.Assign)
            and len(stmt.targets) == 1
            and isinstance(stmt.targets[0], ast.Name)
            and not has_match
        ):
            constant = value(stmt.value)
            if (
                isinstance(constant, (bool, int, float, str, bytes, type(None)))
                and count_binds(nodes, stmt.targets[0].id) == 1
            ):
                constants[stmt.targets[0].id] = constant

    for stmt in tree.body:
        append(stmt)
    tree.body = result
    return tree
