"""`io` まわりの、小さな書き換え（AST）。

  - デバッグ用の `sys.stdin = io.StringIO(文字列)`（標準入力を、文字列に差し替える）は、`__set_stdin(文字列)` の
    呼び出しにする。書かれたとおりの意味（以降の標準入力の読み取りが、その文字列から読む）である。
  - 使われない `import io`、`from io import ...` は、取り除く（標準ライブラリの import には、観測できる副作用がない）。
"""

from __future__ import annotations

import ast

from .scopes import name_loads


def is_stringio(e: ast.expr, names: set[str]) -> bool:
    f = e.func if isinstance(e, ast.Call) else None
    return (f is not None and len(e.args) == 1 and not e.keywords  # type: ignore[union-attr]
            and ((isinstance(f, ast.Name) and f.id in names)
                 or (isinstance(f, ast.Attribute) and f.attr == "StringIO" and isinstance(f.value, ast.Name)
                     and f.value.id == "io")))


def is_stdin(e: ast.expr) -> bool:
    return (isinstance(e, ast.Attribute) and e.attr == "stdin" and isinstance(e.value, ast.Name)
            and e.value.id == "sys")


class SetStdin(ast.NodeTransformer):
    """`sys.stdin = io.StringIO(x)` を `__set_stdin(x)` にする。"""

    def __init__(self, names: set[str]) -> None:
        self.names = names

    def visit_Assign(self, node: ast.Assign) -> ast.AST:
        if len(node.targets) == 1 and is_stdin(node.targets[0]) and isinstance(node.value, ast.IfExp):
            # `sys.stdin = X if C else sys.stdin`（`sys.stdin = sys.stdin if C else X`）は、`if C: sys.stdin = X`（`if not C: ...`）と同じ
            v = node.value
            for keep, new, test in ((v.orelse, v.body, v.test), (v.body, v.orelse, ast.UnaryOp(op=ast.Not(), operand=v.test))):
                if is_stdin(keep):
                    assign = ast.copy_location(ast.Assign(targets=node.targets, value=new), node)
                    return self.visit(ast.copy_location(ast.If(test=test, body=[assign], orelse=[]), node))
        if len(node.targets) == 1 and is_stdin(node.targets[0]):
            if is_stringio(node.value, self.names):
                call = ast.Call(func=ast.Name(id="__set_stdin", ctx=ast.Load()), args=[node.value.args[0]],  # type: ignore[attr-defined]
                                keywords=[])
                return ast.copy_location(ast.Expr(value=call), node)
            v = node.value
            if (isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == "open") or (
                    isinstance(v, ast.Name) and v.id not in ("sys",)):  # sys.stdin = open(...)、sys.stdin = f（f はファイルオブジェクト）
                call = ast.Call(func=ast.Name(id="__set_stdin_file", ctx=ast.Load()), args=[v], keywords=[])
                return ast.copy_location(ast.Expr(value=call), node)
        return node


def drop_unused_io_imports(tree: ast.Module) -> None:
    used = name_loads(tree.body)
    out: list[ast.stmt] = []
    for s in tree.body:
        if isinstance(s, ast.ImportFrom) and s.module == "io" and not s.level:
            s.names = [a for a in s.names if (a.asname or a.name) in used]
            if not s.names:
                continue
        elif isinstance(s, ast.Import):
            s.names = [a for a in s.names if not (a.name == "io" and (a.asname or "io") not in used)]
            if not s.names:
                continue
        out.append(s)
    tree.body = out or [ast.Pass()]


def rewrite_io(tree: ast.Module) -> ast.Module:
    if not any(isinstance(s, (ast.Import, ast.ImportFrom)) for s in tree.body):
        return tree
    stringio_names = {(a.asname or a.name) for s in tree.body if isinstance(s, ast.ImportFrom) and s.module == "io"
                      for a in s.names if a.name == "StringIO"}
    tree = SetStdin(stringio_names).visit(tree)
    drop_unused_io_imports(tree)
    ast.fix_missing_locations(tree)
    return tree
