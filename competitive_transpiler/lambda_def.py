"""Rewrite lambda assignments with varargs, defaults, or keyword-only parameters to def (an AST rewrite).

`name = lambda params: expr` means the same as `def name(params): return expr`. The transpiler supports only positional
lambda parameters, while def parameters may include varargs, defaults, keyword-only parameters, and `**kwargs`. Therefore only
lambdas with such parameters are rewritten to def (lambdas with positional parameters stay as they are).

Targets are assignments to a single name at module level or inside a function (including if/for bodies). Class bodies are excluded (they become methods).
"""

from __future__ import annotations

import ast

from .scopes import stmt_lists


def needs_def(lam: ast.Lambda) -> bool:
    a = lam.args
    return bool(a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs or a.defaults or any(d is not None for d in a.kw_defaults))


def rewrite_lambda_assignments(tree: ast.Module) -> ast.Module:
    def block(body: list[ast.stmt]) -> None:
        for i, s in enumerate(body):
            if (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
                    and isinstance(s.value, ast.Lambda) and needs_def(s.value)):
                lam = s.value
                fn = ast.FunctionDef(name=s.targets[0].id, args=lam.args, body=[ast.copy_location(ast.Return(value=lam.body), lam)],
                                     decorator_list=[], returns=None, type_params=[])
                body[i] = ast.copy_location(fn, s)
                continue
            if isinstance(s, ast.ClassDef):  # class body statements are kept; only method bodies are processed
                for m in s.body:
                    if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        block(m.body)
                continue
            for sub in stmt_lists(s):
                block(sub)

    block(tree.body)
    ast.fix_missing_locations(tree)
    return tree
