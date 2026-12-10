"""Rewrite remaining function decorators to assignments (an AST rewrite).

    @deco
    def f(...): ...        ->     def __orig_f(...): ...
                                  f = deco(__orig_f)

Cache decorators (@lru_cache/@cache) are already rewritten by memoize_decorators. Methods keep their
decorators (classes.py decides the method kind from them); class decorators are handled (rejected) there too.
"""

from __future__ import annotations

import ast

from .names import NameGen


def desugar_decorators(tree: ast.Module, gen: NameGen | None = None) -> ast.Module:
    gen = gen or NameGen(tree)
    tree.body = _walk_list(tree.body, gen)
    return tree


def _walk_list(body: list[ast.stmt], gen: NameGen) -> list[ast.stmt]:
    out: list[ast.stmt] = []
    for s in body:
        _walk_stmt(s, gen)
        if isinstance(s, ast.FunctionDef) and s.decorator_list:
            out += _desugar_one(s, gen)
        else:
            out.append(s)
    return out


def _walk_stmt(s: ast.stmt, gen: NameGen) -> None:
    if isinstance(s, ast.ClassDef):
        for m in s.body:
            if isinstance(m, ast.FunctionDef):
                m.body = _walk_list(m.body, gen)  # methods keep decorators; nested defs inside them are rewritten
            else:
                _walk_stmt(m, gen)
    elif isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
        s.body = _walk_list(s.body, gen)
    elif isinstance(s, (ast.If, ast.For, ast.While)):
        s.body = _walk_list(s.body, gen)
        s.orelse = _walk_list(s.orelse, gen)
    elif isinstance(s, ast.Try):
        s.body = _walk_list(s.body, gen)
        for h in s.handlers:
            h.body = _walk_list(h.body, gen)
        s.orelse = _walk_list(s.orelse, gen)
        s.finalbody = _walk_list(s.finalbody, gen)
    elif isinstance(s, ast.With):
        s.body = _walk_list(s.body, gen)


def _desugar_one(s: ast.FunctionDef, gen: NameGen) -> list[ast.stmt]:
    orig = gen.fresh(f"__orig_{s.name}")
    result: ast.expr = ast.Name(id=orig, ctx=ast.Load())
    ast.copy_location(result, s)
    for d in reversed(s.decorator_list):  # the top decorator applies last
        call = ast.Call(func=d, args=[result], keywords=[])
        ast.copy_location(call, s)
        result = call
    target = ast.Name(id=s.name, ctx=ast.Store())
    ast.copy_location(target, s)
    assign = ast.Assign(targets=[target], value=result)
    ast.copy_location(assign, s)
    s.decorator_list = []
    s.name = orig
    return [s, assign]
