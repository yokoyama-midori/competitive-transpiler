"""Simplify conditional standard-input assignments and remove unused io imports."""

from __future__ import annotations

import ast

from .scopes import name_loads


def is_stdin(e: ast.expr) -> bool:
    return (isinstance(e, ast.Attribute) and e.attr == "stdin" and isinstance(e.value, ast.Name)
            and e.value.id == "sys")


def rebinds_standard_stream(tree: ast.Module) -> bool:
    return any(isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store)
               and node.attr in ("stdin", "stdout") for node in ast.walk(tree))


class SetStdin(ast.NodeTransformer):
    def visit_Assign(self, node: ast.Assign) -> ast.AST:
        if len(node.targets) == 1 and is_stdin(node.targets[0]) and isinstance(node.value, ast.IfExp):
            # `sys.stdin = X if C else sys.stdin` (or `sys.stdin = sys.stdin if C else X`) is the same as `if C: sys.stdin = X` (`if not C: ...`)
            v = node.value
            for keep, new, test in ((v.orelse, v.body, v.test), (v.body, v.orelse, ast.UnaryOp(op=ast.Not(), operand=v.test))):
                if is_stdin(keep):
                    assign = ast.copy_location(ast.Assign(targets=node.targets, value=new), node)
                    return self.visit(ast.copy_location(ast.If(test=test, body=[assign], orelse=[]), node))
        return self.generic_visit(node)


def drop_unused_io_imports(tree: ast.Module) -> None:
    used = name_loads(tree.body)
    out: list[ast.stmt] = []
    for s in tree.body:
        if isinstance(s, ast.ImportFrom) and s.module == "io" and not s.level:
            s.names = [a for a in s.names if (a.asname or a.name) in used]
            if not s.names:
                continue
        elif isinstance(s, ast.Import):
            s.names = [a for a in s.names if not (a.name == "io" and (a.asname or "io") not in used)]
            if not s.names:
                continue
        out.append(s)
    tree.body = out or [ast.Pass()]


def rewrite_io(tree: ast.Module) -> ast.Module:
    if not any(isinstance(s, (ast.Import, ast.ImportFrom)) for s in tree.body):
        return tree
    tree = SetStdin().visit(tree)
    drop_unused_io_imports(tree)
    ast.fix_missing_locations(tree)
    return tree
