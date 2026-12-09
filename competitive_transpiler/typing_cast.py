"""Replace `typing.cast(type, value)` with the value and typing aliases in `isinstance` (e.g. `typing.List`) with `list`, etc. (an AST rewrite).

`cast` is a type-checker directive that does nothing at runtime and returns the value as-is. The type argument is
evaluated, but type expressions have no side effects.
Targets are two-argument calls `from typing import cast` (including aliases) and `typing.cast(...)` (including
`import typing as t`). Other uses of cast (e.g. passing it as a function value) are left as-is.
"""

from __future__ import annotations

import ast

from .scopes import walk_stmt_lists


def rewrite_typing_cast(tree: ast.Module) -> ast.Module:
    names: set[str] = set()  # names introduced by `from typing import cast`
    modules: set[str] = set()  # name introduced by `import typing`
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module == "typing" and not n.level:
            names |= {a.asname or a.name for a in n.names if a.name == "cast"}
        elif isinstance(n, ast.Import):
            modules |= {a.asname or a.name for a in n.names if a.name == "typing"}
    if not names and not modules:
        return tree

    class V(ast.NodeTransformer):
        def visit_Call(self, node: ast.Call) -> ast.AST:
            self.generic_visit(node)
            f = node.func
            is_cast = (isinstance(f, ast.Name) and f.id in names) or (
                isinstance(f, ast.Attribute) and f.attr == "cast" and isinstance(f.value, ast.Name) and f.value.id in modules)
            if is_cast and len(node.args) == 2 and not node.keywords and not any(isinstance(a, ast.Starred) for a in node.args):
                return node.args[1]
            return node

    V().visit(tree)
    if names:  # remove an unused cast import
        still = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id in names}
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module == "typing" and not n.level:
                n.names = [a for a in n.names if not (a.name == "cast" and (a.asname or a.name) not in still)] or n.names[:0]
        # an emptied import becomes Pass, so the typing import need not remain
        for _, _, sub in walk_stmt_lists(tree):
            for i, s in enumerate(sub):
                if isinstance(s, ast.ImportFrom) and s.module == "typing" and not s.names:
                    sub[i] = ast.copy_location(ast.Pass(), s)
    ast.fix_missing_locations(tree)
    return tree



# typing aliases usable as the second isinstance argument (without subscript) and the equivalent built-in types
ISINSTANCE_ALIASES = {"List": "list", "Tuple": "tuple", "Dict": "dict", "Set": "set"}


def rewrite_typing_isinstance(tree: ast.Module) -> ast.Module:
    """Rewrite `isinstance(x, List)` (`from typing import List`, `typing.List`) to `isinstance(x, list)` (also Dict, Set, Tuple).

    The second argument may be an alias name or a tuple of such names. Do nothing when a built-in name (e.g. `list`) is bound in the program."""
    names: dict[str, str] = {}  # name from `from typing import List [as L]` -> built-in type name
    modules: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module == "typing" and not n.level:
            names.update({a.asname or a.name: ISINSTANCE_ALIASES[a.name] for a in n.names if a.name in ISINSTANCE_ALIASES})
        elif isinstance(n, ast.Import):
            modules |= {a.asname or a.name for a in n.names if a.name == "typing"}
    if not names and not modules:
        return tree
    bound = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}

    def builtin_of(e: ast.expr) -> ast.expr | None:
        if isinstance(e, ast.Name) and e.id in names and names[e.id] not in bound:
            return ast.copy_location(ast.Name(id=names[e.id], ctx=ast.Load()), e)
        if (isinstance(e, ast.Attribute) and e.attr in ISINSTANCE_ALIASES and isinstance(e.value, ast.Name)
                and e.value.id in modules and ISINSTANCE_ALIASES[e.attr] not in bound):
            return ast.copy_location(ast.Name(id=ISINSTANCE_ALIASES[e.attr], ctx=ast.Load()), e)
        return None

    for n in ast.walk(tree):
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "isinstance"
                and len(n.args) == 2 and not n.keywords):
            second = n.args[1]
            if isinstance(second, ast.Tuple):
                second.elts = [builtin_of(x) or x for x in second.elts]
            else:
                n.args[1] = builtin_of(second) or second
    return tree
