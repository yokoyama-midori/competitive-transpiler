"""`typing.cast(型, 値)` を、値に置き換える。`isinstance` の第 2 引数の `typing.List` などを、`list` などに置き換える（AST の書き換え）。

`cast` は、型検査器への指示で、実行時には何もせず、値をそのまま返す。型の引数は評価されるが、型の式は副作用を持たない。
`from typing import cast`（別名を含む）と、`typing.cast(...)`（`import typing as t` の別名を含む）の、2 つの引数の呼び出しを対象にする。
`cast` を、ほかの形（関数の値として渡すなど）で使うときは、そのまま残す。
"""

from __future__ import annotations

import ast

from .scopes import walk_stmt_lists


def rewrite_typing_cast(tree: ast.Module) -> ast.Module:
    names: set[str] = set()  # `from typing import cast` で持ち込んだ名前
    modules: set[str] = set()  # `import typing` の名前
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
    if names:  # 使われなくなった cast の import を取り除く
        still = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id in names}
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module == "typing" and not n.level:
                n.names = [a for a in n.names if not (a.name == "cast" and (a.asname or a.name) not in still)] or n.names[:0]
        # 空になった import は、typing の import を残さなくてよいので、Pass にする
        for _, _, sub in walk_stmt_lists(tree):
            for i, s in enumerate(sub):
                if isinstance(s, ast.ImportFrom) and s.module == "typing" and not s.names:
                    sub[i] = ast.copy_location(ast.Pass(), s)
    ast.fix_missing_locations(tree)
    return tree



# isinstance の第 2 引数に使える typing の別名（添字なし）と、同じ意味の組み込みの型
ISINSTANCE_ALIASES = {"List": "list", "Tuple": "tuple", "Dict": "dict", "Set": "set"}


def rewrite_typing_isinstance(tree: ast.Module) -> ast.Module:
    """`isinstance(x, List)`（`from typing import List`、`typing.List`）を、`isinstance(x, list)` にする（Dict、Set、Tuple も同じ）。

    第 2 引数は、別名の名前か、その名前の tuple。組み込みの名前（`list` など）が、プログラムの中で束縛されているときは、何もしない。
    """
    names: dict[str, str] = {}  # `from typing import List [as L]` で持ち込んだ名前 -> 組み込みの型の名前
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
