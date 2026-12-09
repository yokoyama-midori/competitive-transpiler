"""Rewrite `with open(...) as f:` to `f = open(...)` and `try`/`finally` (`f.close()`) (an AST rewrite).

`with` calls `__enter__` before the body and `__exit__` after it (even on exceptions). A file object's `__enter__`
returns itself and `__exit__` closes it, so the meaning is the same as the following form.

    with open(a) as f, open(b) as g:        f = open(a)
        body                          →     try:
                                                g = open(b)
                                                try:
                                                    body
                                                finally:
                                                    g.close()
                                            finally:
                                                f.close()

Targets are `with` statements whose items are all `open(...)` calls with a name (or no `as` target). Do nothing if
`open` is redefined in the program. Other `with` statements (context managers other than open) are left as-is and
still produce a compile error.
"""

from __future__ import annotations

import ast

from .names import NameGen
from .scopes import walk_stmt_lists


def is_open_call(e: ast.expr) -> bool:
    return isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id == "open"


def rewrite_with_open(tree: ast.Module, names: NameGen) -> ast.Module:
    if any(isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == "open"
           or isinstance(n, ast.Name) and n.id == "open" and isinstance(n.ctx, ast.Store)
           or isinstance(n, ast.arg) and n.arg == "open" for n in ast.walk(tree)):
        return tree
    changed = True
    while changed:  # rewrite nested with statements outside-in (the rewritten body may still contain with)
        changed = False
        for _, _, sub in walk_stmt_lists(tree):
            for i, s in enumerate(sub):
                if isinstance(s, ast.With) and s.items and all(
                        is_open_call(it.context_expr) and (it.optional_vars is None or isinstance(it.optional_vars, ast.Name))
                        for it in s.items):
                    sub[i:i + 1] = lower(s, names)
                    changed = True
                    break
            if changed:
                break
    ast.fix_missing_locations(tree)
    return tree


def lower(s: ast.With, names: NameGen) -> list[ast.stmt]:
    """Rewrite the first item as `name = open(...)` and put the remaining items and body inside try/finally."""
    item, rest = s.items[0], s.items[1:]
    name = item.optional_vars.id if item.optional_vars is not None else names.fresh("__with_file")  # type: ignore[union-attr]
    body: list[ast.stmt] = [ast.copy_location(ast.With(items=rest, body=s.body), s)] if rest else s.body
    close = ast.Expr(value=ast.Call(func=ast.Attribute(value=ast.Name(id=name, ctx=ast.Load()), attr="close", ctx=ast.Load()),
                                    args=[], keywords=[]))
    assign = ast.Assign(targets=[ast.Name(id=name, ctx=ast.Store())], value=item.context_expr)
    try_ = ast.Try(body=body, handlers=[], orelse=[], finalbody=[close])
    return [ast.copy_location(n, s) for n in (assign, try_)]
