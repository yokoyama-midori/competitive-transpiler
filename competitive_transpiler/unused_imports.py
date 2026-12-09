"""Remove unused standard-library imports (an AST rewrite).

Some programs import a standard-library module that the transpiler does not support (gc, threading, inspect, etc.) but never use it.
Standard-library imports have no side effects such as printing (except those in NO_DROP below), so removing an unused import
does not change behavior, and the program can then be transpiled.

"Unused" means the bound name never appears anywhere in the program (reads, deletes, global/nonlocal declarations).
Imports of supported modules (SUPPORTED_MODULES, IGNORED_MODULES) are kept, except that `from M import name` for an
unsupported name (e.g. `from collections import OrderedDict`) is removed if unused (only when CPython has that name).
`from M import *` is also kept.
"""

from __future__ import annotations

import ast
import sys

from .scopes import walk_stmt_lists
from .stdlib import IGNORED_MODULES, SUPPORTED_MODULES, is_known
from .tryimport import stdlib_has

# modules that produce output or affect the environment merely by being imported (or whose import may fail here)
NO_DROP = {"this", "antigravity", "__hello__", "__phello__", "tkinter", "turtle", "turtledemo", "idlelib", "webbrowser",
           "readline", "site", "sitecustomize", "usercustomize"}


def droppable(module: str) -> bool:
    top = module.split(".")[0]
    return (top in sys.stdlib_module_names and top not in NO_DROP
            and module not in SUPPORTED_MODULES and module not in IGNORED_MODULES)


def referenced_names(tree: ast.Module) -> set[str]:
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    for n in ast.walk(tree):
        if isinstance(n, (ast.Global, ast.Nonlocal)):
            names.update(n.names)
    return names


def drop_unused_imports(tree: ast.Module) -> ast.Module:
    used = referenced_names(tree)
    for _, _, sub in walk_stmt_lists(tree):
        for i, s in enumerate(sub):
            if isinstance(s, ast.Import):
                keep = [a for a in s.names if not droppable(a.name) or (a.asname or a.name.split(".")[0]) in used]
            elif isinstance(s, ast.ImportFrom) and not s.level and s.module is not None and droppable(s.module):
                keep = [a for a in s.names if a.name == "*" or (a.asname or a.name) in used]
            elif (isinstance(s, ast.ImportFrom) and not s.level and s.module in SUPPORTED_MODULES
                  and s.module.split(".")[0] in sys.stdlib_module_names):
                keep = [a for a in s.names if a.name == "*" or (a.asname or a.name) in used or is_known(f"{s.module}.{a.name}")
                        or not stdlib_has(s.module, [a.name])]
            else:
                continue
            if len(keep) == len(s.names):
                continue
            if keep:
                s.names = keep
            else:
                sub[i] = ast.copy_location(ast.Pass(), s)
    return tree
