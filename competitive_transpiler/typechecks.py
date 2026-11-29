"""`type(x)` の比較の、書き換え（AST）。

`type(x) is T`、`type(x) == T`、`type(x) is not T`、`type(x) != T`（T の側が左でもよい）を、`__type_is(x, T)`（と、その `not`）にする。
Only comparisons against statically named classes use this narrowing pass.
isinstance と違い、型が完全に一致するときだけ真になる（`type(True) is int` は偽、派生クラスの値は、基底クラスでは偽）。
ユーザーが `type` という名前を定義しているときは、書き換えない。
"""

from __future__ import annotations

import ast

from .scopes import bound_names


def is_type_call(e: ast.expr) -> bool:
    return (isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id == "type"
            and len(e.args) == 1 and not e.keywords and not isinstance(e.args[0], ast.Starred))


class Rewrite(ast.NodeTransformer):
    def __init__(self, known_types: set[str]) -> None:
        self.known_types = known_types

    def is_known_type(self, node: ast.expr) -> bool:
        return isinstance(node, ast.Name) and node.id in self.known_types

    def visit_Compare(self, node: ast.Compare) -> ast.AST:
        self.generic_visit(node)
        if len(node.ops) != 1 or not isinstance(node.ops[0], (ast.Is, ast.Eq, ast.IsNot, ast.NotEq)):
            return node
        left, right = node.left, node.comparators[0]
        if is_type_call(left) and self.is_known_type(right):
            subject, target = left.args[0], right  # type: ignore[attr-defined]
        elif is_type_call(right) and self.is_known_type(left):
            subject, target = right.args[0], left  # type: ignore[attr-defined]
        else:
            return node
        call = ast.Call(func=ast.Name(id="__type_is", ctx=ast.Load()), args=[subject, target], keywords=[])
        ast.copy_location(call, node)
        if isinstance(node.ops[0], (ast.IsNot, ast.NotEq)):
            return ast.copy_location(ast.UnaryOp(op=ast.Not(), operand=call), node)
        return call


def rewrite_type_checks(tree: ast.Module) -> ast.Module:
    if "type" in bound_names(tree, imports=True):
        return tree
    if not any(is_type_call(n) for n in ast.walk(tree)):
        return tree
    names = {"int", "float", "str", "bool", "list", "dict", "set", "tuple", "bytes"}
    names.update(node.name for node in tree.body if isinstance(node, ast.ClassDef))
    tree = Rewrite(names).visit(tree)
    ast.fix_missing_locations(tree)
    return tree
