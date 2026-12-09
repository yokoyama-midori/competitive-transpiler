"""Rewrite `alias = method_name` in a class body to a copy of the method (a `def` named alias) (AST).

In Python, `__repr__ = __str__` binds the function object of `__str__` to the name `__repr__` as well. The transpiler cannot
handle method aliases as class-body assignments, so it copies the previously defined method under the alias (same body, same behavior).
It does not rewrite when the alias name already has a method in the class body, or when the right side is not a previously defined method.
"""

from __future__ import annotations

import ast
import copy


def alias_class_methods(tree: ast.Module) -> ast.Module:
    for cls in [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
        defined: dict[str, ast.FunctionDef] = {}
        body: list[ast.stmt] = []
        names = {s.name for s in cls.body if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for s in cls.body:
            if isinstance(s, ast.FunctionDef):
                defined[s.name] = s
            elif (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
                  and isinstance(s.value, ast.Name) and s.value.id in defined and s.targets[0].id not in names):
                alias = copy.deepcopy(defined[s.value.id])
                alias.name = s.targets[0].id
                ast.copy_location(alias, s)
                defined[alias.name] = alias
                names.add(alias.name)
                body.append(alias)
                continue
            body.append(s)
        cls.body = body
    return tree
