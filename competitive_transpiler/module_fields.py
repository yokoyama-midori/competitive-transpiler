"""Lower instance fields that only alias an imported module.

A FastIO implementation sometimes writes `self.os = os` and later
`self.os.read(...)`. The field is never used as a value: it only selects
module attributes. Replace those attribute bases with the module itself and
remove the assignment, so the ordinary module path resolution applies.

Only fields used exclusively as `self.<field>.<attribute>` are lowered.
Any other use keeps the program unchanged.
"""

from __future__ import annotations

import ast


def lower_module_fields(tree: ast.Module) -> ast.Module:
    modules: dict[str, str] = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.Import):
            for alias in stmt.names:
                modules[alias.asname or alias.name.split(".", 1)[0]] = alias.name

    if not modules:
        return tree

    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        methods = [x for x in node.body if isinstance(x, ast.FunctionDef)]
        aliases: dict[str, str] = {}
        assignments: list[ast.Assign] = []
        for method in methods:
            for stmt in ast.walk(method):
                if not (isinstance(stmt, ast.Assign) and len(stmt.targets) == 1):
                    continue
                target = stmt.targets[0]
                if not (isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name)
                        and target.value.id == "self" and isinstance(stmt.value, ast.Name)
                        and stmt.value.id in modules):
                    continue
                aliases[target.attr] = stmt.value.id
                assignments.append(stmt)

        if not aliases:
            continue
        skip = set()
        for method in methods:
            for base in ast.walk(method):
                if not (isinstance(base, ast.Attribute) and isinstance(base.value, ast.Name)
                        and base.value.id == "self" and base.attr in aliases):
                    continue
                if any(base is a.targets[0] for a in assignments):
                    continue
                parent_is_attr = any(isinstance(p, ast.Attribute) and p.value is base for p in ast.walk(method))
                if not parent_is_attr:
                    skip.add(base.attr)

        for field in set(aliases) - skip:
            alias = aliases[field]
            for method in methods:
                for parent in ast.walk(method):
                    for child_field, value in ast.iter_fields(parent):
                        if isinstance(value, list):
                            for i, child in enumerate(value):
                                if _is_module_base(child, field):
                                    value[i] = ast.copy_location(ast.Name(id=alias, ctx=ast.Load()), child)
                        elif _is_module_base(value, field):
                            setattr(parent, child_field, ast.copy_location(ast.Name(id=alias, ctx=ast.Load()), value))
            for stmt in assignments:
                if isinstance(stmt.targets[0], ast.Attribute) and stmt.targets[0].attr == field:
                    _remove_assignments(node, stmt)
    return tree


def _is_module_base(node, field: str) -> bool:
    return (isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load) and isinstance(node.value, ast.Name)
            and node.value.id == "self" and node.attr == field)


def _remove_assignments(cls: ast.ClassDef, target: ast.Assign) -> None:
    for method in (x for x in cls.body if isinstance(x, ast.FunctionDef)):
        for parent in ast.walk(method):
            for field, value in ast.iter_fields(parent):
                if isinstance(value, list) and target in value:
                    value.remove(target)
                    if not value and hasattr(parent, "body"):
                        parent.body = [ast.copy_location(ast.Pass(), target)]  # type: ignore[attr-defined]
                    return
