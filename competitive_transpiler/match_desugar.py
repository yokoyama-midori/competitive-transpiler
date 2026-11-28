"""`match` 文の、if 文への書き換え（AST）。

`match 式:` の各 `case` を、`if`、`elif` の連なりにする。式は、1 回だけ評価する（名前と定数でなければ、一時変数に入れる）。
対応するパターン:
  - リテラル（数、文字列、`-1` など）と、`Color.RED` のような値: `式 == 値`
  - `None`: `式 is None`。`True` と `False`: 型が bool で、値が等しい（`1` と `0` には一致しない）
  - `A | B | C`: or
  - `_`（何にでも一致する）、`name`（何にでも一致して、name に束縛する）、`パターン as name`
  - `case パターン if 条件:`
sequence パターン（`[a, b]`）、mapping パターン、クラスパターンは、未対応（変換エラー）。
"""

from __future__ import annotations

import ast

from .errors import CompileError
from .names import NameGen


def pattern_test(pat: ast.pattern, subject, binds: list[str]) -> ast.expr | None:
    """パターンが一致する条件の式（常に一致するなら None）。束縛する名前は binds に足す。"""
    if isinstance(pat, ast.MatchValue):
        return ast.Compare(left=subject(), ops=[ast.Eq()], comparators=[pat.value])
    if isinstance(pat, ast.MatchSingleton):
        if pat.value is None:
            return ast.Compare(left=subject(), ops=[ast.Is()], comparators=[ast.Constant(value=None)])
        # True と False は、`is` の比較（1 や 0 には一致しない）。型が bool で、値が等しいことを調べる
        is_bool = ast.Call(func=ast.Name(id="__type_is", ctx=ast.Load()), args=[subject(), ast.Name(id="bool", ctx=ast.Load())], keywords=[])
        return ast.BoolOp(op=ast.And(), values=[is_bool, ast.Compare(left=subject(), ops=[ast.Eq()], comparators=[ast.Constant(value=pat.value)])])
    if isinstance(pat, ast.MatchOr):
        tests = []
        for p in pat.patterns:
            inner: list[str] = []
            t = pattern_test(p, subject, inner)
            if inner:
                raise CompileError("match 文の | パターンの中の名前の束縛は未対応です", pat.lineno)
            if t is None:
                return None  # どれかが常に一致する
            tests.append(t)
        return tests[0] if len(tests) == 1 else ast.BoolOp(op=ast.Or(), values=tests)
    if isinstance(pat, ast.MatchAs):
        if pat.name is not None:
            binds.append(pat.name)
        if pat.pattern is None:
            return None
        return pattern_test(pat.pattern, subject, binds)
    raise CompileError(f"match 文の {type(pat).__name__} は未対応です（リテラル、値、|、_、名前、as のみ）", getattr(pat, "lineno", None))


def convert(node: ast.Match, gen: NameGen) -> list[ast.stmt]:
    pre: list[ast.stmt] = []
    subj = node.subject
    if isinstance(subj, (ast.Name, ast.Constant)):
        def subject() -> ast.expr:
            return ast.copy_location(ast.Name(id=subj.id, ctx=ast.Load()), subj) if isinstance(subj, ast.Name) else ast.Constant(value=subj.value)
    else:
        tmp = gen.fresh("_match")
        pre.append(ast.copy_location(ast.Assign(targets=[ast.Name(id=tmp, ctx=ast.Store())], value=subj), node))

        def subject() -> ast.expr:
            return ast.Name(id=tmp, ctx=ast.Load())

    chain: list[ast.stmt] = []
    for case in reversed(node.cases):
        binds: list[str] = []
        cond = pattern_test(case.pattern, subject, binds)
        guard = case.guard
        if binds and guard is not None:
            # Python は、パターンが一致したら、if の条件の前に、名前を束縛する（条件が偽でも、束縛は残る）。
            # `(名前 := 式, True)[1]` を、条件の途中に入れて、同じ順序にする。
            bind_tests = [ast.Subscript(value=ast.Tuple(elts=[ast.NamedExpr(target=ast.Name(id=n, ctx=ast.Store()), value=subject()),
                                                                ast.Constant(value=True)], ctx=ast.Load()),
                                        slice=ast.Constant(value=1), ctx=ast.Load()) for n in binds]
            body = list(case.body)
            tests = [t for t in [cond, *bind_tests, guard] if t is not None]
        else:
            body = [ast.copy_location(ast.Assign(targets=[ast.Name(id=n, ctx=ast.Store())], value=subject()), node)
                    for n in binds] + list(case.body)
            tests = [t for t in (cond, guard) if t is not None]
        if not tests:
            chain = body  # 常に一致する case（_ か名前）。あとの case は、到達できない
            continue
        test = tests[0] if len(tests) == 1 else ast.BoolOp(op=ast.And(), values=tests)
        chain = [ast.copy_location(ast.If(test=test, body=body, orelse=chain), case.pattern)]
    return pre + chain


class Desugar(ast.NodeTransformer):
    def __init__(self, gen: NameGen) -> None:
        self.gen = gen

    def visit_Match(self, node: ast.Match) -> list[ast.stmt]:
        self.generic_visit(node)  # case の本体の中の match を、先に書き換える
        return convert(node, self.gen)


def desugar_match(tree: ast.Module, gen: NameGen) -> ast.Module:
    if not any(isinstance(n, ast.Match) for n in ast.walk(tree)):
        return tree
    tree = Desugar(gen).visit(tree)
    ast.fix_missing_locations(tree)
    return tree
