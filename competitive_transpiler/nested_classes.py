"""Move nested classes (`Outer.Inner`) to module level (an AST rewrite).

Rewrite references to `Outer.Inner` as `Inner` and move `class Inner` just before `class Outer`. Keep the name
(`Inner`) unchanged so that NamedTuple's display `Inner(x=1)` and `type(x).__name__` do not change. Move only when
all of the following hold (otherwise leave it as-is and still produce a compile error):
  - The outer class is at module level and its name is bound exactly once in the module.
  - The inner class has no decorator (a `@dataclass` display would become `Outer.Inner(...)`, changing the output).
  - The inner class's name is not bound anywhere else (class, function, variable, parameter, import).
  - Every `.Inner` attribute use is either `Outer.Inner` or a receiver of an `Outer` method (first argument,
    `self.Inner(...)`). The receiver form is moved only when no class inherits from `Outer` (a subclass could override `Inner`).
  - At the inner class's definition time (body, base classes), neither the outer class name nor names from the outer
    class body are read. (If a sibling class is a base, move the sibling first.)
Inside the outer class body, bare references such as `-> Inner` still resolve as module names after the move.
If the inner class contains further classes, repeat the move.
"""

from __future__ import annotations

import ast

from .scopes import class_definition_loads, module_binding_counts


def binds_name(tree: ast.Module, name: str, own: ast.ClassDef) -> bool:
    """Whether a statement or parameter other than own binds name."""
    for n in ast.walk(tree):
        if n is own:
            continue
        if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name:
            return True
        if isinstance(n, ast.Name) and n.id == name and not isinstance(n.ctx, ast.Load):
            return True
        if isinstance(n, ast.arg) and n.arg == name:
            return True
        if isinstance(n, (ast.Import, ast.ImportFrom)) and any((a.asname or a.name.split(".")[0]) == name for a in n.names):
            return True
        if isinstance(n, ast.ExceptHandler) and n.name == name:
            return True
    return False


def class_scope_names(outer: ast.ClassDef) -> set[str]:
    names: set[str] = set()
    for s in outer.body:
        if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(s.name)
        for n in ast.walk(s) if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else ():
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                names.add(n.id)
    return names


def method_receivers(outer: ast.ClassDef) -> dict[int, str]:
    """For methods of outer (excluding staticmethods): id of a receiver (first argument) attribute node -> receiver name."""
    out: dict[int, str] = {}
    for m in outer.body:
        if not isinstance(m, ast.FunctionDef) or not m.args.args:
            continue
        if any(isinstance(d, ast.Name) and d.id == "staticmethod" for d in m.decorator_list):
            continue
        recv = m.args.args[0].arg
        for n in ast.walk(m):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == recv:
                out[id(n)] = recv
    return out


def try_hoist(tree: ast.Module, index: int, outer: ast.ClassDef, inner: ast.ClassDef, counts) -> bool:
    if inner.decorator_list or counts[outer.name] != 1 or binds_name(tree, inner.name, inner):
        return False
    receivers = method_receivers(outer)  # node of a `.Inner` attribute -> receiver name of that method
    subclassed = any(isinstance(c, ast.ClassDef) and c is not outer
                     and any(isinstance(b, ast.Name) and b.id == outer.name for b in c.bases) for c in ast.walk(tree))
    attrs = [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr == inner.name]
    for a in attrs:
        if not (isinstance(a.value, ast.Name) and isinstance(a.ctx, ast.Load)):
            return False
        if a.value.id == outer.name:
            continue
        if subclassed or receivers.get(id(a)) != a.value.id:  # not the method-receiver form
            return False
    siblings = class_scope_names(outer) - {inner.name}
    if class_definition_loads(inner) & (siblings | {outer.name}):
        return False
    # rewrite (`Outer.Inner` -> `Inner`)
    class Rewrite(ast.NodeTransformer):
        def visit_Attribute(self, node: ast.Attribute) -> ast.AST:
            self.generic_visit(node)
            if node.attr == inner.name and isinstance(node.value, ast.Name):  # the checks above leave only Outer or a receiver
                return ast.copy_location(ast.Name(id=inner.name, ctx=node.ctx), node)
            return node

    Rewrite().visit(tree)
    outer.body.remove(inner)
    if not outer.body:
        outer.body.append(ast.copy_location(ast.Pass(), inner))
    tree.body.insert(index, inner)
    return True


def hoist_nested_classes(tree: ast.Module) -> ast.Module:
    changed = True
    while changed:
        changed = False
        counts = module_binding_counts(tree)
        for index, outer in enumerate(tree.body):
            if not isinstance(outer, ast.ClassDef):
                continue
            for inner in [s for s in outer.body if isinstance(s, ast.ClassDef)]:
                if try_hoist(tree, index, outer, inner, counts):
                    changed = True
                    break
            if changed:
                break
    ast.fix_missing_locations(tree)
    return tree
