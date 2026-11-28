"""構文木の書き換えのパスが使う、名前の解析（すべてのパスが、ここを使う）。

「その名前を、ユーザーのコードが定義しているか」「どこで読まれているか」の判定を、パスごとに別々に書くと、扱う構文（`global`、
内包表記の変数、`except ... as`、`with ... as`、セイウチ演算子など）が食い違い、あるパスは「定義していない」、別のパスは「している」と
判定する。判定は、すべてこのモジュールの関数で行う。

束縛する構文（名前を定義するもの）: 代入と for の対象、`with ... as`、`except ... as`、`def`、`class`、引数、import、`global` と
`nonlocal` の宣言、セイウチ演算子（内包表記の中でも、外側のスコープの名前を束縛する）、`del`。
"""

from __future__ import annotations

import ast
from collections import Counter


def import_names(n: ast.Import | ast.ImportFrom) -> set[str]:
    return {(a.asname or a.name).split(".")[0] for a in n.names}


def bound_names(root: ast.AST, skip_ids: frozenset[int] | set[int] = frozenset(), imports: bool = False) -> set[str]:
    """root の下（入れ子のスコープも含む）のどこかで、名前を束縛している箇所の名前。skip_ids の節は、数えない。

    imports=True なら、import が持ち込む名前も含める。
    """
    names: set[str] = set()
    for n in ast.walk(root):
        if id(n) in skip_ids:
            continue
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            names.add(n.id)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(n.name)
        elif isinstance(n, ast.arg):
            names.add(n.arg)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            names.add(n.name)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            names |= set(n.names)
        elif imports and isinstance(n, (ast.Import, ast.ImportFrom)):
            names |= import_names(n)
    return names


def all_names(root: ast.AST) -> set[str]:
    """root に現れるすべての名前（束縛するものと、読むもの）。新しい名前が、衝突しないように調べるときに使う。"""
    return bound_names(root, imports=True) | {n.id for n in ast.walk(root) if isinstance(n, ast.Name)}


def name_loads(nodes: list[ast.stmt] | list[ast.AST]) -> set[str]:
    """nodes の下で読まれている名前。"""
    names: set[str] = set()
    for s in nodes:
        for n in ast.walk(s):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
                names.add(n.id)
    return names


def global_names(tree: ast.AST) -> set[str]:
    """どこかで `global` と宣言されている名前。"""
    return {n for node in ast.walk(tree) if isinstance(node, ast.Global) for n in node.names}


def count_binds(nodes: list[ast.AST], name: str) -> int:
    """nodes（`ast.walk` の結果など）で、name を束縛する箇所の数。数えにくい束縛（引数、global、def、class、import、except）は、
    2 と数える（1 回だけ束縛される、という判定の対象から外すため）。"""
    n = 0
    for x in nodes:
        if isinstance(x, ast.Name) and x.id == name and isinstance(x.ctx, (ast.Store, ast.Del)):
            n += 1
        elif isinstance(x, ast.arg) and x.arg == name:
            n += 2
        elif isinstance(x, (ast.Global, ast.Nonlocal)) and name in x.names:
            n += 2
        elif isinstance(x, (ast.FunctionDef, ast.ClassDef)) and x.name == name:
            n += 2
        elif isinstance(x, (ast.Import, ast.ImportFrom)) and name in import_names(x):
            n += 2
        elif isinstance(x, ast.ExceptHandler) and x.name == name:
            n += 2
    return n


COMPOUND = (ast.If, ast.For, ast.While, ast.With, ast.Try)


def stmt_lists(node: ast.AST) -> list[list[ast.stmt]]:
    """node が直接持つ文の並び: body、orelse、finalbody、except の本体、match の case の本体（IfExp、Lambda の body は、式なので含まない）。

    文の並びを、再帰でたどる処理が使う。`ast.walk` で全ノードを訪れる処理は、ExceptHandler と match_case のノードも訪れるので、
    `walk_stmt_lists` を使う（この関数を使うと、except と case の本体を 2 回処理する）。
    """
    out = [sub for field in ("body", "orelse", "finalbody") if isinstance(sub := getattr(node, field, None), list)]
    out += [h.body for h in getattr(node, "handlers", [])]
    out += [c.body for c in getattr(node, "cases", [])]
    return out


def walk_stmt_lists(tree: ast.AST):
    """tree の中のすべての文の並びを、(それを持つノード、フィールド名、並び) で返す（except と case の本体を含む）。"""
    for node in ast.walk(tree):
        for field in ("body", "orelse", "finalbody"):
            sub = getattr(node, field, None)
            if isinstance(sub, list):
                yield node, field, sub


def walrus_targets(stmt: ast.stmt) -> list[str]:
    """文の式の中の `(x := ...)` が束縛する名前（入れ子の関数、lambda、クラスの中は、別のスコープ）。"""
    out: list[str] = []

    def walk(n: ast.AST) -> None:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            return
        if isinstance(n, ast.NamedExpr) and isinstance(n.target, ast.Name):
            out.append(n.target.id)
        for c in ast.iter_child_nodes(n):
            if not isinstance(c, ast.stmt):  # 入れ子の文は、呼び出し側が歩く
                walk(c)

    for c in ast.iter_child_nodes(stmt):
        if not isinstance(c, ast.stmt):
            walk(c)
    return out


def module_binding_counts(tree: ast.Module) -> Counter[str]:
    """モジュールのスコープ（関数とクラスの外。`if`、`for`、`while`、`try`、`with` の中は含む）で、名前を束縛する箇所の数。"""
    count: Counter[str] = Counter()

    def targets(t: ast.AST) -> None:
        for n in ast.walk(t):
            if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):  # 添字や属性の中で、読むだけの名前（a[f(0)] = ... の f）は、束縛ではない
                count[n.id] += 1

    def walk(body: list[ast.stmt]) -> None:
        for s in body:
            for w in walrus_targets(s):
                count[w] += 1
            if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                count[s.name] += 1
            elif isinstance(s, ast.Assign):
                for t in s.targets:
                    targets(t)
            elif isinstance(s, (ast.AugAssign, ast.AnnAssign)):
                targets(s.target)
            elif isinstance(s, ast.For):
                targets(s.target)
            elif isinstance(s, ast.With):
                for item in s.items:
                    if item.optional_vars is not None:
                        targets(item.optional_vars)
            elif isinstance(s, (ast.Import, ast.ImportFrom)):
                for name in import_names(s):
                    count[name] += 1
            elif isinstance(s, ast.Global):
                for name in s.names:
                    count[name] += 1
            if isinstance(s, COMPOUND):
                for sub in stmt_lists(s):
                    walk(sub)
            if isinstance(s, ast.Try):
                for h in s.handlers:
                    if h.name:
                        count[h.name] += 1

    walk(tree.body)
    return count


def class_definition_loads(cls: ast.ClassDef) -> set[str]:
    """クラス本体（メソッドの中を除く）、基底クラス、デコレータが読む名前。クラスの定義の時点で、評価される。"""
    names: set[str] = set()

    def walk(n: ast.AST) -> None:
        if isinstance(n, (ast.FunctionDef, ast.Lambda, ast.AsyncFunctionDef)):
            for d in getattr(n, "decorator_list", []):
                walk(d)
            args = n.args  # 既定値は、定義の時点で評価される
            for d in list(args.defaults) + [x for x in args.kw_defaults if x is not None]:
                walk(d)
            return
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            names.add(n.id)
        for c in ast.iter_child_nodes(n):
            walk(c)

    for b in cls.bases:
        walk(b)
    for d in cls.decorator_list:
        walk(d)
    for s in cls.body:
        walk(s)
    return names
