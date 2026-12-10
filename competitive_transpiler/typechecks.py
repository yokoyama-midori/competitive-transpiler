"""Rewrite comparisons of `type(x)` (AST).

Rewrite `type(x) is T`, `type(x) == T`, `type(x) is not T`, and `type(x) != T` (with T on either side) to `__type_is(x, T)` (and its negation).
Only comparisons against statically named classes use this narrowing pass.
Unlike isinstance, this is true only for an exact type match (`type(True) is int` is false, and a derived-class value is false for its base).
The rewrite is skipped when the user defines a name `type`.
"""

from __future__ import annotations

import ast

from .scopes import bound_names


def is_type_call(e: ast.expr) -> bool:
    return (isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id == "type"
            and len(e.args) == 1 and not e.keywords and not isinstance(e.args[0], ast.Starred))


class Rewrite(ast.NodeTransformer):
    def __init__(self, known_types: set[str], allow_type: bool, allow_class: bool) -> None:
        self.known_types = known_types
        self.allow_type = allow_type
        self.allow_class = allow_class

    def is_known_type(self, node: ast.expr) -> bool:
        return isinstance(node, ast.Name) and node.id in self.known_types

    def subject(self, node: ast.expr) -> ast.expr | None:
        if self.allow_type and is_type_call(node):
            return node.args[0]  # type: ignore[attr-defined]
        if self.allow_class and isinstance(node, ast.Attribute) and node.attr == "__class__":
            return node.value
        return None

    def visit_Compare(self, node: ast.Compare) -> ast.AST:
        self.generic_visit(node)
        if len(node.ops) != 1 or not isinstance(node.ops[0], (ast.Is, ast.Eq, ast.IsNot, ast.NotEq)):
            return node
        left, right = node.left, node.comparators[0]
        if self.subject(left) is not None and self.is_known_type(right):
            subject, target = self.subject(left), right
        elif self.subject(right) is not None and self.is_known_type(left):
            subject, target = self.subject(right), left
        else:
            return node
        call = ast.Call(func=ast.Name(id="__type_is", ctx=ast.Load()), args=[subject, target], keywords=[])
        ast.copy_location(call, node)
        if isinstance(node.ops[0], (ast.IsNot, ast.NotEq)):
            return ast.copy_location(ast.UnaryOp(op=ast.Not(), operand=call), node)
        return call


def rewrite_type_checks(tree: ast.Module) -> ast.Module:
    allow_type = "type" not in bound_names(tree, imports=True)
    allow_class = not any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "__class__"
                          or isinstance(n, ast.Name) and n.id == "__class__" and isinstance(n.ctx, (ast.Store, ast.Del))
                          or isinstance(n, ast.Attribute) and n.attr == "__class__" and isinstance(n.ctx, (ast.Store, ast.Del))
                          for n in ast.walk(tree))
    if not any((allow_type and is_type_call(n)) or (allow_class and isinstance(n, ast.Attribute) and n.attr == "__class__")
               for n in ast.walk(tree)):
        return tree
    names = {"int", "float", "str", "bool", "list", "dict", "set", "tuple", "bytes", "slice", "GeneratorType", "FunctionType"}
    names.update(node.name for node in tree.body if isinstance(node, ast.ClassDef))
    tree = Rewrite(names, allow_type, allow_class).visit(tree)
    ast.fix_missing_locations(tree)
    return tree
