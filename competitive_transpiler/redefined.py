"""同じ名前の関数が、モジュール直下で、2 回以上定義されているときの、書き換え（AST）。

Python の `def f(...)` と `f = lambda ...` は、実行されたときに、名前 f へ関数を代入する文である。2 回書くと、2 回目の実行で、f が別の関数に
差し替わる。f を呼ぶ位置が、どちらの定義のあとかで、呼ばれる関数が変わる（関数の中から f を呼ぶときは、呼んだ時点の f になる）。

書き換えは、2 段階で行う（対象は、モジュール直下の、デコレータのない `def` と、`名前 = lambda ...` の、同じ名前の定義）。
  1. 次の定義までの間に、関数を呼べる文（`Call`）も、その名前の読み取りもなければ、前の定義は、一度も読まれずに上書きされる。
     その定義を取り除く（デッドコードの除去。内容が同じ重複も、ここで 1 つになる）。
  2. 残った定義が 2 つ以上なら、定義ごとに別の名前の関数（`f_v1`、`f_v2`）にし、直後に `f = f_v1` の代入を置く。
     f は、関数を値に持つ変数になり、呼び出しは、その時点の値を使う（Python と同じ遅い束縛）。引数と戻り値の型が合わない定義は、変換エラーになる。
名前が、プログラム全体で、一度も読まれない（`Name` の読み取りがどこにもない）ときは、どの定義も呼ばれないので、すべて取り除く。
名前が、ほかの文でも束縛されているとき（代入、import、class など）は、書き換えない。
"""

from __future__ import annotations

import ast

from .names import NameGen
from .scopes import module_binding_counts


def definition_name(s: ast.stmt) -> str | None:
    if isinstance(s, ast.FunctionDef) and not s.decorator_list:
        return s.name
    if (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
            and isinstance(s.value, ast.Lambda)):
        return s.targets[0].id
    return None


def may_read(stmts: list[ast.AST], name: str) -> bool:
    """stmts の実行中に、name の関数が読まれ得るか（関数を呼べる `Call` か、name の読み取りが、あるか）。"""
    for st in stmts:
        for n in ast.walk(st):
            if isinstance(n, ast.Call) or (isinstance(n, ast.Name) and n.id == name):
                return True
    return False


def evaluated_at_definition(s: ast.stmt) -> list[ast.AST]:
    """定義を実行するときに評価される式（既定値）。"""
    if isinstance(s, ast.FunctionDef):
        return [s.args]
    if isinstance(s, ast.Assign) and isinstance(s.value, ast.Lambda):
        return [s.value.args]
    return []


def rewrite_redefined_functions(tree: ast.Module, gen: NameGen) -> ast.Module:
    positions: dict[str, list[int]] = {}
    for i, s in enumerate(tree.body):
        name = definition_name(s)
        if name is not None:
            positions.setdefault(name, []).append(i)
    counts = module_binding_counts(tree)
    targets = {n: p for n, p in positions.items() if len(p) >= 2 and counts[n] == len(p)}
    if not targets:
        return tree
    loaded = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Store)}
    remove: set[int] = set()
    rename: dict[int, tuple[str, int]] = {}  # 文の位置 -> (名前, 何番目の定義か)
    for name, pos in targets.items():
        if name not in loaded:  # プログラム全体で、一度も読まれない名前: どの定義も、呼ばれない
            remove.update(pos)
            continue
        kept: list[int] = []
        for k, i in enumerate(pos):
            if k + 1 < len(pos):
                nxt = pos[k + 1]
                between = list(tree.body[i + 1:nxt]) + evaluated_at_definition(tree.body[nxt])
                if not may_read(between, name):
                    remove.add(i)  # 一度も読まれずに、上書きされる
                    continue
            kept.append(i)
        if len(kept) >= 2:
            for k, i in enumerate(kept, 1):
                rename[i] = (name, k)
    out: list[ast.stmt] = []
    for i, s in enumerate(tree.body):
        if i in remove:
            continue
        if i not in rename:
            out.append(s)
            continue
        name, k = rename[i]
        fresh = gen.fresh(f"{name}_v{k}")
        if isinstance(s, ast.FunctionDef):
            s.name = fresh
            fd: ast.stmt = s
        else:
            lam = s.value  # type: ignore[attr-defined]
            fd = ast.FunctionDef(name=fresh, args=lam.args, body=[ast.copy_location(ast.Return(value=lam.body), s)],
                                 decorator_list=[], returns=None, type_comment=None)
            ast.copy_location(fd, s)
        assign = ast.Assign(targets=[ast.Name(id=name, ctx=ast.Store())], value=ast.Name(id=fresh, ctx=ast.Load()))
        ast.copy_location(assign, s)
        out.extend([fd, assign])
    tree.body = out
    ast.fix_missing_locations(tree)
    return tree
