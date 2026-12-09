"""Name generation for AST rewrite passes that create new names (avoiding collisions).

Rewrite passes create temporary variables (such as `__bm_f` and `__default_f_x`). With fixed names, they could collide with
user names or names created by other passes, silently changing behavior from CPython. Therefore all names in the AST are
collected first, and every new name is created with `NameGen.fresh` (which returns an unused name and marks it used).

Names reserved as internal markers (`__nn`, `__zip_star`) cause a compile error if user code uses them.
"""

from __future__ import annotations

import ast

from .errors import CompileError
from .scopes import all_names

# Internal markers passed by name to later stages (type inference and code generation): name -> (meaning, creating pass, readers).
# User code cannot use these names because they would be confused (NameGen raises a compile error).
MARKERS: dict[str, tuple[str, str, str]] = {
    "__nn": ("extract a value known not to be None", "optional.narrow_none_checks", "infer.bi___nn and codegen.cg_builtin"),
    "__zip_star": ("zip(*x) (a list of column tuples)", "stmt_sugar.sugar", "infer.native builtins.zip_star (stdlib.GENERIC)"),
    "__dec_set_prec": ("getcontext().prec = n (Decimal precision)", "decctx.rewrite_decimal_context", "infer.native decimal.set_prec (libs/decimal_lib.py)"),
    "__dec_set_emax": ("getcontext().Emax", "decctx.rewrite_decimal_context", "infer.native decimal.set_emax"),
    "__dec_set_emin": ("getcontext().Emin", "decctx.rewrite_decimal_context", "infer.native decimal.set_emin"),
    "__dec_set_rounding": ("getcontext().rounding = r (Decimal rounding)", "decctx.rewrite_decimal_context", "infer.native decimal.set_rounding (libs/decimal_lib.py)"),
    "__type_is": ("type(x) is T comparison (exact type match)", "typechecks.rewrite_type_checks", "infer.bi___type_is and codegen.type_is_code"),
}
RESERVED = set(MARKERS)


class NameGen:
    def __init__(self, tree: ast.AST) -> None:
        self.used = all_names(tree)
        clash = sorted(self.used & RESERVED)
        if clash:
            raise CompileError(f"the name {clash[0]} is reserved for the transpiler")

    def fresh(self, base: str) -> str:
        """Return base unchanged if unused, otherwise with `_2`, `_3`, ... appended to make it unused."""
        name, i = base, 1
        while name in self.used:
            i += 1
            name = f"{base}_{i}"
        self.used.add(name)
        return name
