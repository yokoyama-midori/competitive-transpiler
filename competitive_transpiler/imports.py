"""Move imports inside functions or if statements to the top of the module (an AST rewrite).

Supported standard-library modules have no import side effects, so they behave the same wherever they are imported.
However, moving them makes the name visible module-wide, so do not move a name that is used elsewhere as a
variable, function, parameter, etc. (it remains a compile error).
"""

from __future__ import annotations

import ast

from .iowrap import rebinds_standard_stream
from .names import NameGen
from .scopes import bound_names, stmt_lists, walk_stmt_lists
from .stdlib import SUPPORTED_MODULES


def lower_static_import_calls(tree: ast.Module, gen: NameGen) -> ast.Module:
    """Resolve literal imports of supported modules through normal module aliases."""
    if ("__import__" in bound_names(tree, imports=True)
            or any(isinstance(n, ast.Attribute) and n.attr == "__import__"
                   and isinstance(n.ctx, (ast.Store, ast.Del)) for n in ast.walk(tree))):
        return tree
    aliases: dict[str, str] = {}

    class Lower(ast.NodeTransformer):
        def visit_Call(self, node: ast.Call) -> ast.AST:
            node = self.generic_visit(node)
            if (not isinstance(node.func, ast.Name) or node.func.id != "__import__"
                    or len(node.args) != 1 or node.keywords
                    or not isinstance(node.args[0], ast.Constant)
                    or not isinstance(node.args[0].value, str)
                    or node.args[0].value not in SUPPORTED_MODULES):
                return node
            module = node.args[0].value
            if module not in aliases:
                aliases[module] = gen.fresh("__imported_" + module.replace(".", "_"))
            return ast.copy_location(ast.Name(id=aliases[module], ctx=ast.Load()), node)

    tree = Lower().visit(tree)
    if aliases:
        imports = [ast.Import(names=[ast.alias(name=module, asname=alias)]) for module, alias in aliases.items()]
        tree.body = imports + tree.body
        ast.fix_missing_locations(tree)
    return tree


def hoist_imports(tree: ast.Module) -> ast.Module:
    nested: list[ast.stmt] = []
    top = {id(s) for s in tree.body}
    for _, _, sub in walk_stmt_lists(tree):
        if any(isinstance(s, (ast.Import, ast.ImportFrom)) and id(s) not in top for s in sub):
            nested += [s for s in sub if isinstance(s, (ast.Import, ast.ImportFrom)) and id(s) not in top]
    if not nested:
        return tree
    others = bound_names(tree, {id(s) for s in nested})
    movable = [s for s in nested if not (imported_names(s) & others) and not (
        isinstance(s, ast.ImportFrom) and (s.level or any(a.name == "*" for a in s.names)))]
    if not movable:
        return tree
    moved = {id(s) for s in movable}
    for _, _, sub in walk_stmt_lists(tree):
        kept = [s for s in sub if id(s) not in moved]
        if len(kept) != len(sub):
            sub[:] = kept or [ast.copy_location(ast.Pass(), sub[0])]
    seen: set[str] = set()
    unique: list[ast.stmt] = []
    for s in movable:
        key = ast.dump(s, include_attributes=False)
        if key not in seen:
            seen.add(key)
            unique.append(s)
    tree.body = unique + tree.body
    return tree


def imported_names(s: ast.stmt) -> set[str]:
    return {a.asname or a.name.split(".")[0] for a in s.names}  # type: ignore[attr-defined]


def is_module_attr(e: ast.expr, modules: set[str]) -> bool:
    """A chain of names starting with an imported module, such as `sys.stdin.readline`."""
    while isinstance(e, ast.Attribute):
        e = e.value
    return isinstance(e, ast.Name) and e.id in modules


def split_alias_tuple_assignments(tree: ast.Module, modules: set[str]) -> None:
    """Split tuple assignments containing aliases, such as `INF, ipt = 10, sys.stdin.readline`, into individual assignments.

    Split only when the result is unchanged (the left side is names only and none appears in the right side).
    After splitting, it has the form `ipt = sys.stdin.readline` and can be treated as a standard-library alias."""
    for _, _, sub in walk_stmt_lists(tree):
        out: list[ast.stmt] = []
        for s in sub:
            if (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Tuple)
                    and isinstance(s.value, ast.Tuple) and len(s.targets[0].elts) == len(s.value.elts)
                    and all(isinstance(x, ast.Name) for x in s.targets[0].elts)
                    and not any(isinstance(x, ast.Starred) for x in s.value.elts)
                    and any(is_module_attr(x, modules) for x in s.value.elts)):
                names = {x.id for x in s.targets[0].elts}  # type: ignore[attr-defined]
                used = {n.id for x in s.value.elts for n in ast.walk(x) if isinstance(n, ast.Name)}
                if len(names) == len(s.targets[0].elts) and not names & used:
                    for target, value in zip(s.targets[0].elts, s.value.elts):
                        out.append(ast.copy_location(ast.Assign(targets=[target], value=value), s))
                    continue
            out.append(s)
        sub[:] = out


def hoist_aliases(tree: ast.Module) -> ast.Module:
    """Move aliases of standard-library functions such as `input = sys.stdin.readline` inside functions to module level.

    Move only when every assignment to the name is an alias of the same expression (`x = module.name`).
    Tuple assignments containing aliases (`a, ipt = 1, sys.stdin.readline`) are split into individual assignments first."""
    modules: set[str] = set()
    for s in tree.body:
        if isinstance(s, ast.Import):
            modules |= {a.asname or a.name.split(".")[0] for a in s.names}
        elif isinstance(s, ast.ImportFrom) and not s.level:  # an imported name such as stdin in `from sys import stdin`
            modules |= {a.asname or a.name for a in s.names if a.name != "*"}
    split_alias_tuple_assignments(tree, modules)
    dynamic_streams = rebinds_standard_stream(tree)
    stream_aliases = {
        alias.asname or alias.name for stmt in tree.body
        if isinstance(stmt, ast.ImportFrom) and stmt.module == "sys" and not stmt.level
        for alias in stmt.names if alias.name in ("stdin", "stdout")
    }
    top = {id(s) for s in tree.body}
    groups: dict[str, list[tuple[ast.AST, ast.Assign]]] = {}
    for node, _, sub in walk_stmt_lists(tree):
        for s in sub:
            if (isinstance(s, ast.Assign) and id(s) not in top and len(s.targets) == 1
                    and isinstance(s.targets[0], ast.Name) and is_module_attr(s.value, modules)):
                if dynamic_streams and any(
                    (isinstance(part, ast.Attribute) and part.attr in ("stdin", "stdout"))
                    or (isinstance(part, ast.Name) and part.id in stream_aliases)
                    for part in ast.walk(s.value)
                ):
                    continue
                groups.setdefault(s.targets[0].id, []).append((node, s))
    movable: list[ast.Assign] = []
    for name, items in groups.items():
        skip = {id(s) for _, s in items}
        if name in bound_names(tree, skip | {id(s.targets[0]) for _, s in items}):
            continue  # used in another way
        if len({ast.dump(s.value, include_attributes=False) for _, s in items}) != 1:
            continue
        movable.append(items[0][1])
        for parent, s in items:
            for sub in stmt_lists(parent):
                if s in sub:
                    sub.remove(s)
                    if not sub:
                        sub.append(ast.copy_location(ast.Pass(), s))
    if movable:
        imports = [s for s in tree.body if isinstance(s, (ast.Import, ast.ImportFrom))]
        rest = [s for s in tree.body if not isinstance(s, (ast.Import, ast.ImportFrom))]
        tree.body = imports + movable + rest
    return tree


def eliminate_builtin_aliases(tree: ast.Module, builtins: set[str]) -> ast.Module:
    """Remove aliases of built-ins such as `trange = range` at module level and rewrite references to the built-in name.

    Only when this is the sole assignment to the name (the builtin is not overwritten with another value)."""
    aliases: dict[str, str] = {}
    stmts: dict[str, ast.stmt] = {}
    for s in tree.body:
        if (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
                and isinstance(s.value, ast.Name) and s.value.id in builtins and s.targets[0].id != s.value.id):
            aliases[s.targets[0].id] = s.value.id
            stmts[s.targets[0].id] = s
    for name in list(aliases):
        others = bound_names(tree, {id(stmts[name]), id(stmts[name].targets[0])})  # type: ignore[attr-defined]
        if name in others or any(isinstance(t, ast.Name) and t.id == name and t is not stmts[name].targets[0]  # type: ignore[attr-defined]
                                 and isinstance(t.ctx, ast.Store) for t in ast.walk(tree)):
            del aliases[name]
    if not aliases:
        return tree

    class Rename(ast.NodeTransformer):
        def visit_Name(self, node: ast.Name) -> ast.AST:
            if node.id in aliases and isinstance(node.ctx, ast.Load):
                return ast.copy_location(ast.Name(id=aliases[node.id], ctx=ast.Load()), node)
            return node

    tree = Rename().visit(tree)
    drop = {id(stmts[n]) for n in aliases}
    tree.body = [s for s in tree.body if id(s) not in drop]
    return tree
