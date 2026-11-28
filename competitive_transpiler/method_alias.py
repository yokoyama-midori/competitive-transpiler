"""class 本体の `別名 = メソッド名` を、そのメソッドの複製（別名の `def`）に書き換える（AST）。

Python では、`__repr__ = __str__` は、`__str__` の関数オブジェクトを、名前 `__repr__` にも束縛する。変換器は、class 本体の代入として、
メソッドの別名を扱えないので、前に定義された同じ名前のメソッドを複製し、別名で定義し直す（本体は同じなので、動作は同じ）。
別名と同じ名前のメソッドが、すでに class 本体にあるとき、別名の右辺が、前に定義されたメソッドでないときは、書き換えない。
"""

from __future__ import annotations

import ast
import copy


def alias_class_methods(tree: ast.Module) -> ast.Module:
    for cls in [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
        defined: dict[str, ast.FunctionDef] = {}
        body: list[ast.stmt] = []
        names = {s.name for s in cls.body if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))}
        for s in cls.body:
            if isinstance(s, ast.FunctionDef):
                defined[s.name] = s
            elif (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
                  and isinstance(s.value, ast.Name) and s.value.id in defined and s.targets[0].id not in names):
                alias = copy.deepcopy(defined[s.value.id])
                alias.name = s.targets[0].id
                ast.copy_location(alias, s)
                defined[alias.name] = alias
                names.add(alias.name)
                body.append(alias)
                continue
            body.append(s)
        cls.body = body
    return tree
