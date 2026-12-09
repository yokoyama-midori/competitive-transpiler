"""Remove assignments `name = lambda ...` that are never read (an AST rewrite).

A statement creating a lambda has no side effects if it has no defaults. If the name is never read in the program
(no `Name` load), the assignment does not affect the result. Assignments inside functions or if statements are also
targets (the transpiler cannot determine the type of the uncalled lambda body and cannot emit it as a function-valued
variable).
  - Removing one lambda may make another unread, so repeat until no change.
  - `name = lambda ...` in a class body becomes a method and is read as an attribute, so it is not targeted.
  - Names appearing in `global`, `nonlocal`, or `del` are not targeted.
  - Tuple assignments of only lambdas, such as `a, b = lambda: 1, lambda: 2`, are first split into individual
    assignments (the order of lambda creation does not affect the result).
"""

from __future__ import annotations

import ast

from .scopes import stmt_lists, walk_stmt_lists


def removable(s: ast.stmt) -> str | None:
    if (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
            and isinstance(s.value, ast.Lambda)):
        a = s.value.args
        if not a.defaults and not any(d is not None for d in a.kw_defaults):
            return s.targets[0].id
    return None


def split_lambda_tuples(tree: ast.Module) -> None:
    """Split `a, b = lambda ..., lambda ...` (distinct target names; lambdas without defaults) into individual assignments."""
    for _, _, sub in walk_stmt_lists(tree):
        out: list[ast.stmt] = []
        for s in sub:
            if (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Tuple)
                    and isinstance(s.value, ast.Tuple) and len(s.targets[0].elts) == len(s.value.elts)
                    and all(isinstance(x, ast.Name) for x in s.targets[0].elts)
                    and len({x.id for x in s.targets[0].elts}) == len(s.targets[0].elts)  # type: ignore[attr-defined]
                    and all(isinstance(x, ast.Lambda) and removable(ast.Assign(targets=[ast.Name(id="_")], value=x))
                            for x in s.value.elts)):
                out += [ast.copy_location(ast.Assign(targets=[tg], value=v), s)
                        for tg, v in zip(s.targets[0].elts, s.value.elts)]
            else:
                out.append(s)
        sub[:] = out


def used_names(tree: ast.Module) -> set[str]:
    used: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Store):
            used.add(n.id)  # Load and Del
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            used.update(n.names)
    return used


def sweep(body: list[ast.stmt], used: set[str], in_class: bool) -> bool:
    """Remove unread lambda assignments from body (and nested statements). Return True if anything was removed."""
    changed = False
    for i, s in enumerate(body):
        name = None if in_class else removable(s)
        if name is not None and name not in used:
            body[i] = ast.copy_location(ast.Pass(), s)
            changed = True
            continue
        if isinstance(s, ast.ClassDef):
            changed |= sweep(s.body, used, True)
            continue
        inner = False if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)) else in_class  # method bodies are local
        for sub in stmt_lists(s):
            changed |= sweep(sub, used, inner)
    return changed


def drop_unused_lambdas(tree: ast.Module) -> ast.Module:
    split_lambda_tuples(tree)
    while sweep(tree.body, used_names(tree), False):
        pass
    return tree
