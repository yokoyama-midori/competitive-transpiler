"""使われない標準ライブラリの import を取り除く（AST の書き換え）。

変換器が対応していない標準ライブラリ（`gc`、`threading`、`inspect` など）を、インポートだけして、一度も使わないプログラムがある。
標準ライブラリのインポートは、画面への出力などの副作用を持たないので（下の NO_DROP を除く）、使われない import を取り除いても、
動作は変わらない。取り除けば、そのプログラムは、変換できる。

「使われない」は、インポートで束縛される名前が、プログラムのどこにも、名前として現れない（読み出し、削除、global と nonlocal の宣言）ことをいう。
対応しているモジュール（SUPPORTED_MODULES、IGNORED_MODULES）の import は、そのまま残す。ただし、`from M import 名前` の、
対応していない名前（`from collections import OrderedDict` など）は、使われなければ取り除く（CPython に、その名前があるときだけ）。
`from M import *` も残す。
"""

from __future__ import annotations

import ast
import sys

from .scopes import walk_stmt_lists
from .stdlib import IGNORED_MODULES, SUPPORTED_MODULES, is_known
from .tryimport import stdlib_has

# インポートだけで、出力や、環境への働きかけがある（または、この環境で、インポートが失敗し得る）モジュール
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
