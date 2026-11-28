"""`f(*式)` の、式が副作用を持ちうるとき（map、内包表記、関数の呼び出しなど）、式を、一時変数への代入に直す（AST）。

型推論は、`f(*値)` を、値の要素を添字で複数回取り出す呼び出しとして扱う（値が名前、属性、添字のときだけ）。式を、そのまま複数回
評価すると、副作用が複数回起こるので、先に 1 回だけ評価して、一時変数に入れる。
式の評価の順序が変わらないとき（その文の中で、式より前に評価される部分に、関数の呼び出しがないとき）だけ、書き換える。
対象の文: 式文、代入、return、if の条件、for の反復する式（while の条件は、毎回評価するので除く）。lambda と内包表記の中は、除く。
"""

from __future__ import annotations

import ast

from .names import NameGen
from .scopes import walk_stmt_lists

IMPURE = (ast.Call, ast.NamedExpr, ast.Await, ast.Yield, ast.YieldFrom)


def is_simple(e: ast.expr) -> bool:
    """副作用がなく、何度評価してもよい式（添字で複数回取り出す対象にできる）。"""
    if isinstance(e, (ast.Name, ast.Constant)):
        return True
    if isinstance(e, (ast.Attribute, ast.Subscript)):
        return is_simple(e.value) and (isinstance(e, ast.Attribute) or is_simple(e.slice))
    return isinstance(e, (ast.List, ast.Tuple)) and all(isinstance(x, ast.Constant) for x in e.elts)


def children(n: ast.AST) -> list[ast.AST]:
    """n の子を、Python の評価の順序で返す。"""
    if isinstance(n, ast.Assign):
        return [n.value] + list(n.targets)
    if isinstance(n, ast.AugAssign):
        return [n.target, n.value]
    if isinstance(n, ast.AnnAssign):
        return ([n.value] if n.value is not None else []) + [n.target]
    if isinstance(n, ast.Call):
        return [n.func] + list(n.args) + [k.value for k in n.keywords]
    return list(ast.iter_child_nodes(n))


def header_exprs(s: ast.stmt) -> list[ast.AST]:
    """文 s のうち、s の前に一時変数の代入を置いても、評価の回数が変わらない部分（式）。"""
    if isinstance(s, (ast.Expr, ast.Return)):
        return [s.value] if s.value is not None else []
    if isinstance(s, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
        return [s]
    if isinstance(s, ast.If):
        return [s.test]
    if isinstance(s, ast.For):
        return [s.iter]
    return []


def find_star_calls(root: ast.AST) -> list[ast.Starred]:
    """root の中の、星付きの引数（最後の位置引数で、式が単純でないもの）。lambda と内包表記の中は、除く。"""
    found: list[ast.Starred] = []

    def visit(n: ast.AST) -> None:
        if isinstance(n, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            return
        if isinstance(n, ast.Call) and n.args and isinstance(n.args[-1], ast.Starred) and not is_simple(n.args[-1].value):
            found.append(n.args[-1])
        for c in children(n):
            visit(c)

    visit(root)
    return found


def prefix_is_pure(roots: list[ast.AST], target: ast.AST) -> bool:
    """roots を評価する順序で、target の評価が始まる前に、関数の呼び出しなどが、完了していないか。"""
    state = {"found": False, "impure": False}

    def visit(n: ast.AST) -> None:
        if n is target:
            state["found"] = True
            return
        for c in children(n):
            visit(c)
            if state["found"]:
                return
        if isinstance(n, IMPURE):
            state["impure"] = True

    for r in roots:
        visit(r)
        if state["found"]:
            break
    return state["found"] and not state["impure"]


def hoist_star_args(tree: ast.Module, gen: NameGen) -> ast.Module:
    def fix(body: list[ast.stmt]) -> list[ast.stmt]:
        out: list[ast.stmt] = []
        for s in body:
            roots = header_exprs(s)
            for r in roots:
                for star in find_star_calls(r):
                    if prefix_is_pure(roots, star.value):
                        name = gen.fresh("__star")
                        out.append(ast.copy_location(
                            ast.Assign(targets=[ast.copy_location(ast.Name(id=name, ctx=ast.Store()), s)], value=star.value), s))
                        star.value = ast.copy_location(ast.Name(id=name, ctx=ast.Load()), s)
            out.append(s)
        return out

    for node, field, sub in walk_stmt_lists(tree):  # except と case の本体も、ExceptHandler と match_case のノードとして含まれる
        if sub and isinstance(sub[0], ast.stmt):
            setattr(node, field, fix(sub))
    ast.fix_missing_locations(tree)
    return tree
