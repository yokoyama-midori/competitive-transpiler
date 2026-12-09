"""Reduce `try: import X ... except ImportError: ...` to the branch determined by importability (an AST rewrite).

CPython standard-library modules are importable (if the transpiler does not support one, it becomes a compile error
later). Others (pypyjit, tqdm, numpy, etc.) are assumed not to be installed and are treated as unimportable.
If all imports in the try body succeed, keep only the body (and else); if any fails, keep the except body.
"""

from __future__ import annotations

import ast

from .names import NameGen
from .scopes import stmt_lists
import importlib
import sys

IMPORT_ERRORS = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}


def stdlib_has(module: str, names: list[str]) -> bool:
    """Whether CPython's standard library has the module (and the name imported from it)."""
    if module.split(".")[0] not in sys.stdlib_module_names:
        return False
    if not names:
        return True
    try:
        mod = importlib.import_module(module)
    except Exception:
        return True  # a standard module that cannot be loaded here (e.g. tkinter); treat it as present
    return all(n == "*" or hasattr(mod, n) or _is_submodule(module, n) for n in names)


def _is_submodule(module: str, name: str) -> bool:
    try:
        importlib.import_module(f"{module}.{name}")
        return True
    except Exception:
        return False


def importable(s: ast.stmt) -> bool:
    """Whether the import succeeds in CPython. Standard libraries succeed (unsupported ones become compile errors later).
    Non-standard modules (numpy, tqdm, pypyjit, etc.) are assumed not to be installed and are treated as failing."""
    if isinstance(s, ast.Import):
        return all(stdlib_has(a.name, []) for a in s.names)
    assert isinstance(s, ast.ImportFrom)
    if s.level or s.module is None:
        return False
    return stdlib_has(s.module, [a.name for a in s.names])


def catches_import_error(h: ast.ExceptHandler) -> bool:
    if h.type is None:
        return True
    types = h.type.elts if isinstance(h.type, ast.Tuple) else [h.type]
    return any(isinstance(t, ast.Name) and t.id in IMPORT_ERRORS for t in types)


def resolve_try_imports(tree: ast.Module) -> ast.Module:
    def rewrite(stmts: list[ast.stmt]) -> list[ast.stmt]:
        out: list[ast.stmt] = []
        for s in stmts:
            for sub in stmt_lists(s):
                if sub:
                    sub[:] = rewrite(sub)
            if isinstance(s, ast.FunctionDef) or isinstance(s, ast.ClassDef):
                pass
            if (isinstance(s, ast.Try) and s.body and not s.handlers == [] and s.handlers
                    and any(isinstance(x, (ast.Import, ast.ImportFrom)) for x in s.body)
                    and all(catches_import_error(h) for h in s.handlers)):
                imports = [x for x in s.body if isinstance(x, (ast.Import, ast.ImportFrom))]
                if all(importable(x) for x in imports):
                    out += s.body + s.orelse + s.finalbody
                else:
                    out += s.handlers[0].body + s.finalbody
                continue
            out.append(s)
        return out or [ast.Pass()]

    tree.body = rewrite(tree.body)
    ast.fix_missing_locations(tree)
    return tree


def rename_handler_vars(tree: ast.Module, gen: NameGen | None = None) -> ast.Module:
    """Give the e in `except E as e:` a distinct name per except clause.

    Python deletes e when leaving the except body, so the same name can be reused for different exception types (`except A as e` and
    `except B as e`). Each name has a single type variable, so split the name per except clause."""
    gen = gen or NameGen(tree)

    def visit(node: ast.AST) -> None:
        for child in ast.iter_child_nodes(node):
            visit(child)  # inner excepts first (e in an inner except inside an outer body is already renamed)
        if isinstance(node, ast.ExceptHandler) and node.name:
            old, new = node.name, gen.fresh(f"{node.name}_exc")
            node.name = new
            for stmt in node.body:
                for n in ast.walk(stmt):
                    if isinstance(n, ast.Name) and n.id == old:
                        n.id = new

    visit(tree)
    return tree
