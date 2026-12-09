"""Rewrite functions defined more than once at module level (AST).

In Python, `def f(...)` and `f = lambda ...` assign a function to the name f when executed. Written twice, the
second execution replaces f with a different function. Which function is called depends on whether the call site
is after which definition (a call inside a function uses the f current at call time).

The rewrite has two stages (targets are undecorated module-level `def` and `name = lambda ...` definitions of the
same name):
  1. If there is no statement that can call the function (`Call`) and no read of the name before the next definition,
     the earlier definition is overwritten unread; remove it (dead-code elimination, which also collapses identical duplicates).
  2. If two or more definitions remain, give each a distinct function name (`f_v1`, `f_v2`, ...) and place
     `f = f_v1` immediately after. f becomes a variable holding a function, and calls use its current value
     (late binding, as in Python). Definitions with incompatible parameter or return types are a compile error.
If the name is never read anywhere in the program (no `Name` load), no definition is called, so all are removed.
If the name is bound by other statements too (assignment, import, class, etc.), do not rewrite.
"""

from __future__ import annotations

import ast

from .names import NameGen
from .scopes import module_binding_counts


def definition_name(s: ast.stmt) -> str | None:
    if isinstance(s, ast.FunctionDef) and not s.decorator_list:
        return s.name
    if (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
            and isinstance(s.value, ast.Lambda)):
        return s.targets[0].id
    return None


def may_read(stmts: list[ast.AST], name: str) -> bool:
    """Whether the function named name may be read while stmts execute (a `Call` that can call a function or a read of name)."""
    for st in stmts:
        for n in ast.walk(st):
            if isinstance(n, ast.Call) or (isinstance(n, ast.Name) and n.id == name):
                return True
    return False


def evaluated_at_definition(s: ast.stmt) -> list[ast.AST]:
    """Expressions evaluated when the definition executes (defaults)."""
    if isinstance(s, ast.FunctionDef):
        return [s.args]
    if isinstance(s, ast.Assign) and isinstance(s.value, ast.Lambda):
        return [s.value.args]
    return []


def rewrite_redefined_functions(tree: ast.Module, gen: NameGen) -> ast.Module:
    positions: dict[str, list[int]] = {}
    for i, s in enumerate(tree.body):
        name = definition_name(s)
        if name is not None:
            positions.setdefault(name, []).append(i)
    counts = module_binding_counts(tree)
    targets = {n: p for n, p in positions.items() if len(p) >= 2 and counts[n] == len(p)}
    if not targets:
        return tree
    loaded = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Store)}
    remove: set[int] = set()
    rename: dict[int, tuple[str, int]] = {}  # statement position -> (name, definition index)
    for name, pos in targets.items():
        if name not in loaded:  # never read anywhere: no definition is called
            remove.update(pos)
            continue
        kept: list[int] = []
        for k, i in enumerate(pos):
            if k + 1 < len(pos):
                nxt = pos[k + 1]
                between = list(tree.body[i + 1:nxt]) + evaluated_at_definition(tree.body[nxt])
                if not may_read(between, name):
                    remove.add(i)  # overwritten without ever being read
                    continue
            kept.append(i)
        if len(kept) >= 2:
            for k, i in enumerate(kept, 1):
                rename[i] = (name, k)
    out: list[ast.stmt] = []
    for i, s in enumerate(tree.body):
        if i in remove:
            continue
        if i not in rename:
            out.append(s)
            continue
        name, k = rename[i]
        fresh = gen.fresh(f"{name}_v{k}")
        if isinstance(s, ast.FunctionDef):
            s.name = fresh
            fd: ast.stmt = s
        else:
            lam = s.value  # type: ignore[attr-defined]
            fd = ast.FunctionDef(name=fresh, args=lam.args, body=[ast.copy_location(ast.Return(value=lam.body), s)],
                                 decorator_list=[], returns=None, type_comment=None)
            ast.copy_location(fd, s)
        assign = ast.Assign(targets=[ast.Name(id=name, ctx=ast.Store())], value=ast.Name(id=fresh, ctx=ast.Load()))
        ast.copy_location(assign, s)
        out.extend([fd, assign])
    tree.body = out
    ast.fix_missing_locations(tree)
    return tree
