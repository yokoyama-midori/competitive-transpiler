"""`try: import X ... except ImportError: ...` を、インポートできるかどうかで決まる側だけにする（AST の書き換え）。

CPython の標準ライブラリのモジュールは、インポートできる（変換器が未対応なら、そのあと変換エラーになる）。
それ以外（pypyjit、tqdm、numpy など）は、入っていない前提で、インポートできないものとして扱う。
try の本体の import がすべてできるなら、本体（と else）だけを残し、できないものがあれば、except の本体を残す。
"""

from __future__ import annotations

import ast

from .names import NameGen
from .scopes import stmt_lists
import importlib
import sys

IMPORT_ERRORS = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}


def stdlib_has(module: str, names: list[str]) -> bool:
    """CPython の標準ライブラリに、そのモジュール（と、from で取り出す名前）があるか。"""
    if module.split(".")[0] not in sys.stdlib_module_names:
        return False
    if not names:
        return True
    try:
        mod = importlib.import_module(module)
    except Exception:
        return True  # 標準のモジュールだが、この環境では読み込めない（tkinter など）。あるものとして扱う
    return all(n == "*" or hasattr(mod, n) or _is_submodule(module, n) for n in names)


def _is_submodule(module: str, name: str) -> bool:
    try:
        importlib.import_module(f"{module}.{name}")
        return True
    except Exception:
        return False


def importable(s: ast.stmt) -> bool:
    """CPython で、その import が成功するか。標準ライブラリは成功する（変換器が未対応なら、そのあと変換エラーになる）。
    標準でないモジュール（numpy、tqdm、pypyjit など）は、入っていない前提で、成功しないものとして扱う。"""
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
    """`except E as e:` の e を、except ごとに別の名前にする。

    Python は、except の本体を出ると e を消すので、同じ名前を、別の型の例外に何度も使える（`except A as e` と
    `except B as e`）。型を決める変数は、名前ごとに 1 つなので、except ごとに名前を分ける。
    """
    gen = gen or NameGen(tree)

    def visit(node: ast.AST) -> None:
        for child in ast.iter_child_nodes(node):
            visit(child)  # 内側の except を先に（外側の本体の中の、内側の except の e は、すでに別の名前になっている）
        if isinstance(node, ast.ExceptHandler) and node.name:
            old, new = node.name, gen.fresh(f"{node.name}_exc")
            node.name = new
            for stmt in node.body:
                for n in ast.walk(stmt):
                    if isinstance(n, ast.Name) and n.id == old:
                        n.id = new

    visit(tree)
    return tree
