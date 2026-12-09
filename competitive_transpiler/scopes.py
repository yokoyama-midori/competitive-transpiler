"""Name analysis used by AST rewrite passes (all passes use this).

If each pass decided whether user code defines a name and where it is read, the handled syntax (`global`,
comprehension variables, `except ... as`, `with ... as`, the walrus operator, etc.) would differ, and one pass would
say "not defined" while another says "defined". All such decisions go through this module.

Binding constructs (which define a name): assignment and for targets, `with ... as`, `except ... as`, `def`, `class`,
parameters, imports, `global` and `nonlocal` declarations, the walrus operator (which binds the outer scope's name
even inside a comprehension), and `del`.
"""

from __future__ import annotations

import ast
from collections import Counter


def import_names(n: ast.Import | ast.ImportFrom) -> set[str]:
    return {(a.asname or a.name).split(".")[0] for a in n.names}


def bound_names(root: ast.AST, skip_ids: frozenset[int] | set[int] = frozenset(), imports: bool = False) -> set[str]:
    """Names bound somewhere under root (including nested scopes). Clauses in skip_ids are not counted.

    If imports=True, names introduced by imports are included."""
    names: set[str] = set()
    for n in ast.walk(root):
        if id(n) in skip_ids:
            continue
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            names.add(n.id)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(n.name)
        elif isinstance(n, ast.arg):
            names.add(n.arg)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            names.add(n.name)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            names |= set(n.names)
        elif imports and isinstance(n, (ast.Import, ast.ImportFrom)):
            names |= import_names(n)
    return names


def all_names(root: ast.AST) -> set[str]:
    """All names appearing under root (both bound and read). Used to check that new names do not collide."""
    return bound_names(root, imports=True) | {n.id for n in ast.walk(root) if isinstance(n, ast.Name)}


def name_loads(nodes: list[ast.stmt] | list[ast.AST]) -> set[str]:
    """Names read under nodes."""
    names: set[str] = set()
    for s in nodes:
        for n in ast.walk(s):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                names.add(n.id)
    return names


def global_names(tree: ast.AST) -> set[str]:
    """Names declared `global` somewhere."""
    return {n for node in ast.walk(tree) if isinstance(node, ast.Global) for n in node.names}


def count_binds(nodes: list[ast.AST], name: str) -> int:
    """The number of places under nodes (e.g. an `ast.walk` result) that bind name. Hard-to-count bindings (parameters, global, def, class, import, except)
    are counted as 2 so that they are excluded from the one-binding check."""
    n = 0
    for x in nodes:
        if isinstance(x, ast.Name) and x.id == name and isinstance(x.ctx, (ast.Store, ast.Del)):
            n += 1
        elif isinstance(x, ast.arg) and x.arg == name:
            n += 2
        elif isinstance(x, (ast.Global, ast.Nonlocal)) and name in x.names:
            n += 2
        elif isinstance(x, (ast.FunctionDef, ast.ClassDef)) and x.name == name:
            n += 2
        elif isinstance(x, (ast.Import, ast.ImportFrom)) and name in import_names(x):
            n += 2
        elif isinstance(x, ast.ExceptHandler) and x.name == name:
            n += 2
    return n


COMPOUND = (ast.If, ast.For, ast.While, ast.With, ast.Try)


def stmt_lists(node: ast.AST) -> list[list[ast.stmt]]:
    """Statement lists directly owned by node: body, orelse, finalbody, except bodies, and match case bodies (IfExp and Lambda bodies are expressions and are not included).

    Used by processing that recursively walks statement lists. Code that visits all nodes with `ast.walk` also visits ExceptHandler and match_case nodes,
    so use walk_stmt_lists (using this function would process except and case bodies twice)."""
    out = [sub for field in ("body", "orelse", "finalbody") if isinstance(sub := getattr(node, field, None), list)]
    out += [h.body for h in getattr(node, "handlers", [])]
    out += [c.body for c in getattr(node, "cases", [])]
    return out


def walk_stmt_lists(tree: ast.AST):
    """Return every statement list in tree as (owning node, field name, list), including except and case bodies."""
    for node in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            sub = getattr(node, field, None)
            if isinstance(sub, list):
                yield node, field, sub


def walrus_targets(stmt: ast.stmt) -> list[str]:
    """Names bound by `(x := ...)` in statement expressions (nested functions, lambdas, and classes are separate scopes)."""
    out: list[str] = []

    def walk(n: ast.AST) -> None:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            return
        if isinstance(n, ast.NamedExpr) and isinstance(n.target, ast.Name):
            out.append(n.target.id)
        for c in ast.iter_child_nodes(n):
            if not isinstance(c, ast.stmt):  # the caller walks nested statements
                walk(c)

    for c in ast.iter_child_nodes(stmt):
        if not isinstance(c, ast.stmt):
            walk(c)
    return out


def module_binding_counts(tree: ast.Module) -> Counter[str]:
    """The number of binding sites for names in module scope (outside functions and classes, including if/for/while/try/with bodies)."""
    count: Counter[str] = Counter()

    def targets(t: ast.AST) -> None:
        for n in ast.walk(t):
            if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):  # names merely read inside subscripts/attributes (f in a[f(0)] = ...) are not bindings
                count[n.id] += 1

    def walk(body: list[ast.stmt]) -> None:
        for s in body:
            for w in walrus_targets(s):
                count[w] += 1
            if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                count[s.name] += 1
            elif isinstance(s, ast.Assign):
                for t in s.targets:
                    targets(t)
            elif isinstance(s, (ast.AugAssign, ast.AnnAssign)):
                targets(s.target)
            elif isinstance(s, ast.For):
                targets(s.target)
            elif isinstance(s, ast.With):
                for item in s.items:
                    if item.optional_vars is not None:
                        targets(item.optional_vars)
            elif isinstance(s, (ast.Import, ast.ImportFrom)):
                for name in import_names(s):
                    count[name] += 1
            elif isinstance(s, ast.Global):
                for name in s.names:
                    count[name] += 1
            if isinstance(s, COMPOUND):
                for sub in stmt_lists(s):
                    walk(sub)
            if isinstance(s, ast.Try):
                for h in s.handlers:
                    if h.name:
                        count[h.name] += 1

    walk(tree.body)
    return count


def class_definition_loads(cls: ast.ClassDef) -> set[str]:
    """Names read by the class body (excluding method bodies), base classes, and decorators; evaluated when the class is defined."""
    names: set[str] = set()

    def walk(n: ast.AST) -> None:
        if isinstance(n, (ast.FunctionDef, ast.Lambda, ast.AsyncFunctionDef)):
            for d in getattr(n, "decorator_list", []):
                walk(d)
            args = n.args  # defaults are evaluated at definition time
            for d in list(args.defaults) + [x for x in args.kw_defaults if x is not None]:
                walk(d)
            return
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            names.add(n.id)
        for c in ast.iter_child_nodes(n):
            walk(c)

    for b in cls.bases:
        walk(b)
    for d in cls.decorator_list:
        walk(d)
    for s in cls.body:
        walk(s)
    return names
