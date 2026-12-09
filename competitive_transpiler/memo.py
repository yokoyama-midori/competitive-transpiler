"""Rewrite `@lru_cache` / `@cache` to a function that memoizes results in a dict (an AST rewrite).

    @lru_cache(maxsize=None)
    def f(a, b): ...            ->     __memo_f = {}
                                       def __raw_f(a, b): ...          # the original body (recursive calls go through f)
                                       def f(a, b):
                                           __k = (a, b)
                                           if __k in __memo_f: return __memo_f[__k]
                                           __r = __raw_f(a, b)
                                           __memo_f[__k] = __r
                                           return __r

The cache size limit (maxsize) is ignored (for a pure function the output is unchanged). Supported targets are functions at
module level and nested functions whose parameters are positional with defaults only. Methods such as cache_clear are not supported.
"""

from __future__ import annotations

import ast
import copy

from .names import NameGen

DECORATORS = {"lru_cache", "cache"}


def is_cache_decorator(d: ast.expr, names: set[str], modules: set[str]) -> bool:
    if isinstance(d, ast.Call):
        d = d.func
    if isinstance(d, ast.Name):
        return d.id in names
    return (isinstance(d, ast.Attribute) and d.attr in DECORATORS and isinstance(d.value, ast.Name)
            and d.value.id in modules)


def memoize_decorators(tree: ast.Module, gen: NameGen | None = None) -> ast.Module:
    gen = gen or NameGen(tree)
    names: set[str] = set()  # names introduced by `from functools import lru_cache as c`
    modules: set[str] = set()  # name introduced by `import functools`
    for s in tree.body:
        if isinstance(s, ast.ImportFrom) and s.module == "functools":
            names |= {a.asname or a.name for a in s.names if a.name in DECORATORS}
        elif isinstance(s, ast.Import):
            modules |= {a.asname or a.name for a in s.names if a.name == "functools"}
    if not names and not modules:
        return tree
    memoize_scope(tree, names, modules, gen)
    return tree


def memoize_scope(scope: ast.Module | ast.FunctionDef | ast.AsyncFunctionDef, names: set[str],
                  modules: set[str], gen: NameGen) -> None:
    """Rewrite cache-decorated functions in this scope, descending into nested functions."""
    body: list[ast.stmt] = []
    for s in scope.body:
        if (isinstance(s, ast.FunctionDef) and len(s.decorator_list) == 1
                and is_cache_decorator(s.decorator_list[0], names, modules) and simple_params(s.args)):
            memoize_scope(s, names, modules, gen)  # nested functions in the original body first
            body += memoize(s, gen)
        else:
            memoize_nested(s, names, modules, gen)
            body.append(s)
    scope.body = body


def memoize_nested(node: ast.stmt, names: set[str], modules: set[str], gen: NameGen) -> None:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        memoize_scope(node, names, modules, gen)
    elif isinstance(node, ast.ClassDef):
        return  # decorators on classes and methods are handled by classes.py
    elif isinstance(node, (ast.If, ast.For, ast.While)):
        _memoize_bodies([node.body, node.orelse], names, modules, gen)
    elif isinstance(node, ast.With):
        _memoize_bodies([node.body], names, modules, gen)
    elif isinstance(node, ast.Try):
        _memoize_bodies([node.body, node.orelse, node.finalbody], names, modules, gen)
        for h in node.handlers:
            _memoize_bodies([h.body], names, modules, gen)


def _memoize_bodies(bodies: list[list[ast.stmt]], names: set[str], modules: set[str],
                    gen: NameGen) -> None:
    for body in bodies:
        scope = ast.Module(body=body, type_ignores=[])
        memoize_scope(scope, names, modules, gen)
        body[:] = scope.body


def simple_params(a: ast.arguments) -> bool:
    return not (a.vararg or a.kwarg or a.kwonlyargs)


def memoize(fn: ast.FunctionDef, gen: NameGen) -> list[ast.stmt]:
    name = fn.name
    memo, raw = gen.fresh(f"__memo_{name}"), gen.fresh(f"__raw_{name}")
    params = [x.arg for x in fn.args.posonlyargs + fn.args.args]
    key_name, result_name = gen.fresh("__k"), gen.fresh("__r")  # variables inside the wrapper (do not collide with parameter names)

    def load(n: str) -> ast.Name:
        return ast.Name(id=n, ctx=ast.Load())

    def store(n: str) -> ast.Name:
        return ast.Name(id=n, ctx=ast.Store())

    key = ast.Tuple(elts=[load(p) for p in params], ctx=ast.Load())
    wrapper_body: list[ast.stmt] = [
        ast.Assign(targets=[store(key_name)], value=key),
        ast.If(test=ast.Compare(left=load(key_name), ops=[ast.In()], comparators=[load(memo)]),
               body=[ast.Return(value=ast.Subscript(value=load(memo), slice=load(key_name), ctx=ast.Load()))],
               orelse=[]),
        ast.Assign(targets=[store(result_name)],
                   value=ast.Call(func=load(raw), args=[load(p) for p in params], keywords=[])),
        ast.Assign(targets=[ast.Subscript(value=load(memo), slice=load(key_name), ctx=ast.Store())], value=load(result_name)),
        ast.Return(value=load(result_name)),
    ]
    wrapper = ast.FunctionDef(name=name, args=copy.deepcopy(fn.args), body=wrapper_body, decorator_list=[],
                              returns=None, type_comment=None)
    raw_fn = ast.FunctionDef(name=raw, args=fn.args, body=fn.body, decorator_list=[], returns=fn.returns,
                             type_comment=None)
    memo_assign = ast.Assign(targets=[store(memo)], value=ast.Dict(keys=[], values=[]))
    out = [memo_assign, raw_fn, wrapper]
    for n in out:
        ast.copy_location(n, fn)
    for n in out:
        ast.fix_missing_locations(n)
        for sub in ast.walk(n):
            if not hasattr(sub, "lineno") or sub.lineno is None:
                ast.copy_location(sub, fn)
    return out
