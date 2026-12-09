"""Rewrite `match` statements to if statements (AST).

Turn each `case` of `match expr:` into a chain of `if`/`elif`. The expression is evaluated once (if it is not a
name or constant, store it in a temporary).
Supported patterns:
  - Literals (numbers, strings, `-1`, etc.) and values such as `Color.RED`: `expr == value`.
  - `None`: `expr is None`. `True` and `False`: the type is bool and the value is equal (they do not match 1 and 0).
  - `A | B | C`: or.
  - `_` (matches anything), `name` (matches anything and binds name), and `pattern as name`.
  - `case pattern if condition:`.
Sequence patterns (`[a, b]`), mapping patterns, and class patterns are not supported (compile error).
"""

from __future__ import annotations

import ast

from .errors import CompileError
from .names import NameGen


def pattern_test(pat: ast.pattern, subject, binds: list[str]) -> ast.expr | None:
    """An expression that is true when the pattern matches (None if it always matches). Names to bind are added to binds."""
    if isinstance(pat, ast.MatchValue):
        return ast.Compare(left=subject(), ops=[ast.Eq()], comparators=[pat.value])
    if isinstance(pat, ast.MatchSingleton):
        if pat.value is None:
            return ast.Compare(left=subject(), ops=[ast.Is()], comparators=[ast.Constant(value=None)])
        # True and False use `is` (they do not match 1 or 0); check that the type is bool and the value is equal
        is_bool = ast.Call(func=ast.Name(id="__type_is", ctx=ast.Load()), args=[subject(), ast.Name(id="bool", ctx=ast.Load())], keywords=[])
        return ast.BoolOp(op=ast.And(), values=[is_bool, ast.Compare(left=subject(), ops=[ast.Eq()], comparators=[ast.Constant(value=pat.value)])])
    if isinstance(pat, ast.MatchOr):
        tests = []
        for p in pat.patterns:
            inner: list[str] = []
            t = pattern_test(p, subject, inner)
            if inner:
                raise CompileError("name binding inside a match | pattern is not supported", pat.lineno)
            if t is None:
                return None  # one alternative always matches
            tests.append(t)
        return tests[0] if len(tests) == 1 else ast.BoolOp(op=ast.Or(), values=tests)
    if isinstance(pat, ast.MatchAs):
        if pat.name is not None:
            binds.append(pat.name)
        if pat.pattern is None:
            return None
        return pattern_test(pat.pattern, subject, binds)
    raise CompileError(f"match statement pattern {type(pat).__name__} is not supported (only literals, values, |, _, names, and as)", getattr(pat, "lineno", None))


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
            # Python binds names after a pattern matches, before the if condition (the binding remains even if the condition is false).
            # Insert `(name := expr, True)[1]` into the condition to preserve that order.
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
            chain = body  # a case that always matches (_ or a name); later cases are unreachable
            continue
        test = tests[0] if len(tests) == 1 else ast.BoolOp(op=ast.And(), values=tests)
        chain = [ast.copy_location(ast.If(test=test, body=body, orelse=chain), case.pattern)]
    return pre + chain


class Desugar(ast.NodeTransformer):
    def __init__(self, gen: NameGen) -> None:
        self.gen = gen

    def visit_Match(self, node: ast.Match) -> list[ast.stmt]:
        self.generic_visit(node)  # rewrite match statements inside case bodies first
        return convert(node, self.gen)


def desugar_match(tree: ast.Module, gen: NameGen) -> ast.Module:
    if not any(isinstance(n, ast.Match) for n in ast.walk(tree)):
        return tree
    tree = Desugar(gen).visit(tree)
    ast.fix_missing_locations(tree)
    return tree
