"""`with open(...) as f:` を、`f = open(...)` と `try`/`finally`（`f.close()`）に書き換える（AST の書き換え）。

`with` は、本体の前に `__enter__`、あとに（例外が起きても）`__exit__` を呼ぶ。ファイルオブジェクトの `__enter__` は自分自身を返し、`__exit__` は
`close` なので、次の形と同じ意味になる。

    with open(a) as f, open(b) as g:        f = open(a)
        本体                          →     try:
                                                g = open(b)
                                                try:
                                                    本体
                                                finally:
                                                    g.close()
                                            finally:
                                                f.close()

対象は、すべての項目が `open(...)` の呼び出しで、`as` の対象が名前（または省略）の `with` 文。`open` を、プログラムの中で定義し直している場合は、何もしない。
それ以外の `with`（`open` 以外の文脈管理）は、そのまま残し、従来どおり変換エラーにする。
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
    while changed:  # 入れ子の with は、外側から順に書き換える（書き換えた本体の中にも with が残る）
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
    """最初の項目を `名前 = open(...)` にして、残りの項目と本体を、try/finally の中に入れる。"""
    item, rest = s.items[0], s.items[1:]
    name = item.optional_vars.id if item.optional_vars is not None else names.fresh("__with_file")  # type: ignore[union-attr]
    body: list[ast.stmt] = [ast.copy_location(ast.With(items=rest, body=s.body), s)] if rest else s.body
    close = ast.Expr(value=ast.Call(func=ast.Attribute(value=ast.Name(id=name, ctx=ast.Load()), attr="close", ctx=ast.Load()),
                                    args=[], keywords=[]))
    assign = ast.Assign(targets=[ast.Name(id=name, ctx=ast.Store())], value=item.context_expr)
    try_ = ast.Try(body=body, handlers=[], orelse=[], finalbody=[close])
    return [ast.copy_location(n, s) for n in (assign, try_)]
