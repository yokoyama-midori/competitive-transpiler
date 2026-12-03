"""Shared predicates for Python syntax trees."""

import ast


def is_const_expr(e: ast.expr) -> bool:
    """Return whether an expression is constant for default-argument handling."""
    if isinstance(e, ast.Constant):
        return True
    if isinstance(e, ast.Name) and e.id.startswith("__default_"):
        return True  # A value saved when the function was defined.
    if isinstance(e, ast.UnaryOp):
        return is_const_expr(e.operand)
    if isinstance(e, ast.BinOp):
        return is_const_expr(e.left) and is_const_expr(e.right)
    if isinstance(e, ast.Tuple):
        return all(is_const_expr(x) for x in e.elts)
    return False



def is_main_guard(stmt: ast.stmt) -> bool:
    """Recognize a main guard without an else branch."""
    if not isinstance(stmt, ast.If):
        return False
    t = stmt.test
    return (
        isinstance(t, ast.Compare)
        and isinstance(t.left, ast.Name) and t.left.id == "__name__"
        and len(t.ops) == 1 and isinstance(t.ops[0], ast.Eq)
        and isinstance(t.comparators[0], ast.Constant)
        and t.comparators[0].value == "__main__"
        and not stmt.orelse
    )

