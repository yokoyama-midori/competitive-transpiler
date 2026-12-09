"""Rewrite generator expressions that need lazy evaluation to generator function calls (an AST rewrite).

Type inference evaluates a generator expression eagerly as a list, like a list comprehension. CPython computes one
element at a time when it is consumed, so results differ when element computation has side effects, or when the
consumer mutates the source data of the elements.

Rewrite `(expr for var in iterable if cond)` to the following function and call.

      def __genexpr(__it):
          for var in __it:
              if cond:
                  yield expr
      __genexpr(iterable)
The first iterable is evaluated when the generator is created (as in CPython). Other iterables and conditions are
evaluated when elements are consumed.

Positions that are rewritten (generator expressions elsewhere are left as-is; eager consumers that immediately take
everything, such as sum, min, and list, produce the same result either way):
  - assignments to a name (`g = (...)`) and the right side of an annotated assignment
  - return values
  - the iterable of a for statement
  - arguments of zip, map, filter, enumerate, iter, and user-defined functions
Generator expressions inside comprehensions, lambdas, or class bodies are not rewritten because their variables
would no longer be visible. Expressions containing `:=`, yield, or await are also not rewritten.

The rewritten function is placed before the top-level statement containing the position, in the enclosing function
(or module). A generator expression inside a generator expression goes into the rewritten function's body, so the
rewrite repeats from the outside in.
"""

from __future__ import annotations

import ast

from .names import NameGen

LAZY_CALLEES = {"zip", "map", "filter", "enumerate", "iter"}
SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)


def lowerable(g: ast.GeneratorExp) -> bool:
    if any(c.is_async for c in g.generators):
        return False
    return not any(isinstance(n, (ast.NamedExpr, ast.Yield, ast.YieldFrom, ast.Await)) for n in ast.walk(g))


class Lowerer:
    def __init__(self, tree: ast.Module, names: NameGen) -> None:
        self.names = names
        self.changed = False
        self.pending: list[ast.stmt] = []  # functions to place before the statement being processed
        self.user_funcs: set[str] = set()
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self.user_funcs.add(n.name)
            elif isinstance(n, ast.Assign) and isinstance(n.value, ast.Lambda):
                self.user_funcs |= {t.id for t in n.targets if isinstance(t, ast.Name)}

    # ------------------------------------------------------------ statements
    def block(self, body: list[ast.stmt]) -> None:
        """Process each top-level statement of a function (or module), placing needed functions before it."""
        out: list[ast.stmt] = []
        for s in body:
            self.pending = []
            self.stmt(s)
            out += self.pending
            out.append(s)
        body[:] = out

    def stmt(self, s: ast.stmt) -> None:
        if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
            saved = self.pending
            self.block(s.body)  # function bodies are processed as a separate scope
            self.pending = saved
            return
        if isinstance(s, ast.ClassDef):
            for m in s.body:  # keep class-body statements; process only method bodies
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.stmt(m)
            return
        lazy_fields: set[str] = set()
        if isinstance(s, ast.Assign) and all(isinstance(t, ast.Name) for t in s.targets):
            lazy_fields.add("value")
        elif isinstance(s, (ast.AnnAssign, ast.Return)):
            lazy_fields.add("value")
        elif isinstance(s, ast.For):
            lazy_fields.add("iter")
        for field, value in ast.iter_fields(s):
            if isinstance(value, list):
                for i, v in enumerate(value):
                    if isinstance(v, ast.stmt):
                        self.stmt(v)
                    elif isinstance(v, ast.expr):
                        value[i] = self.expr(v, False)
                    elif isinstance(v, ast.AST):  # with items, except clauses, etc.
                        self.generic(v)
            elif isinstance(value, ast.expr):
                setattr(s, field, self.expr(value, field in lazy_fields))
            elif isinstance(value, ast.AST):
                self.generic(value)

    def generic(self, n: ast.AST) -> None:
        """Process a clause that is neither a statement nor an expression (except, with item, match case)."""
        for field, value in ast.iter_fields(n):
            if isinstance(value, list):
                for i, v in enumerate(value):
                    if isinstance(v, ast.stmt):
                        self.stmt(v)
                    elif isinstance(v, ast.expr):
                        value[i] = self.expr(v, False)
                    elif isinstance(v, ast.AST):
                        self.generic(v)
            elif isinstance(value, ast.expr):
                setattr(n, field, self.expr(value, False))
            elif isinstance(value, ast.AST):
                self.generic(value)

    # ------------------------------------------------------------ expressions
    def expr(self, e: ast.expr, lazy: bool) -> ast.expr:
        if isinstance(e, ast.GeneratorExp):
            if lazy and lowerable(e):
                return self.lower(e)
            return e  # process the inside after it enters the rewritten function body (leave it as-is if kept)
        if isinstance(e, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp)):
            return e
        if isinstance(e, ast.Call):
            callee_lazy = isinstance(e.func, ast.Name) and (e.func.id in LAZY_CALLEES or e.func.id in self.user_funcs)
            e.func = self.expr(e.func, False)
            e.args = [self.expr(a, callee_lazy) for a in e.args]
            for k in e.keywords:
                k.value = self.expr(k.value, callee_lazy)
            return e
        for field, value in ast.iter_fields(e):
            if isinstance(value, list):
                value[:] = [self.expr(v, False) if isinstance(v, ast.expr) else v for v in value]
            elif isinstance(value, ast.expr):
                setattr(e, field, self.expr(value, False))
        return e

    def lower(self, g: ast.GeneratorExp) -> ast.expr:
        fname = self.names.fresh("__genexpr")
        param = self.names.fresh("__it")
        body: list[ast.stmt] = [ast.Expr(value=ast.Yield(value=g.elt))]
        for i in range(len(g.generators) - 1, -1, -1):
            gen = g.generators[i]
            for cond in reversed(gen.ifs):
                body = [ast.If(test=cond, body=body, orelse=[])]
            src: ast.expr = ast.Name(id=param, ctx=ast.Load()) if i == 0 else gen.iter
            body = [ast.For(target=gen.target, iter=src, body=body, orelse=[])]
        fn = ast.FunctionDef(
            name=fname,
            args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=param)], kwonlyargs=[], kw_defaults=[], defaults=[]),
            body=body, decorator_list=[], returns=None, type_params=[])
        ast.copy_location(fn, g)
        ast.fix_missing_locations(fn)
        self.pending.append(fn)
        self.changed = True
        call = ast.Call(func=ast.Name(id=fname, ctx=ast.Load()), args=[g.generators[0].iter], keywords=[])
        return ast.copy_location(call, g)


def lower_generator_expressions(tree: ast.Module, names: NameGen) -> ast.Module:
    for _ in range(10):
        lw = Lowerer(tree, names)
        lw.block(tree.body)
        if not lw.changed:
            break
    ast.fix_missing_locations(tree)
    return tree
