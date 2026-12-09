"""array: array.array (in C++ the same rt::List as list; the typecode is checked at transpile time). C++ implementation: runtime/44_array.h.

The type is `TArray` (inherits from list). Only list methods available on array can be used (append, extend, insert, pop, remove, reverse, count, index,
tolist, fromlist). Display (print, str, repr, format) differs from list (`array('i', [1, 2])`) and is not supported (compile error).
Typecode 'f' (float32 rounding), 'u' (Unicode), and bytes initialization are not supported. Element ranges are checked only on construction."""

from __future__ import annotations

import ast

from ..errors import CompileError
from ..types import BOOL, BOTTOM, FLOAT, INT, STR, TRange, TArray, TDeque, TIter, TList, TTuple, TVTuple, Type, is_intlike, unopt
from .registry import LIBS, Kind, P, STR_KIND

LIBS.module("array", "array.array", runtime=("44_array",))

ITEMSIZE = {"b": 1, "B": 1, "h": 2, "H": 2, "i": 4, "I": 4, "l": 8, "L": 8, "q": 8, "Q": 8, "d": 8}


def seq_elem(t: Type) -> Type | None:
    """The element type of an iterable (list, tuple, range, set, deque, array); None for str and bytes (cannot initialize an array)."""
    t = unopt(t)
    if isinstance(t, TRange):
        return INT
    if isinstance(t, (TList, TDeque, TVTuple, TIter)):
        return t.elem
    if isinstance(t, TTuple) and t.elems and all(e == t.elems[0] for e in t.elems):
        return t.elems[0]
    return None


INIT_KIND = Kind("an iterable such as list, tuple, or range (str and bytes are not supported)", lambda t: seq_elem(t) is not None,
                 lambda gen, e, code, t: gen.as_list_code(code, unopt(t)))


def check(infer, args: dict[str, ast.expr], types: dict[str, Type], e: ast.Call, scope) -> Type:
    tc = args["typecode"]
    if not (isinstance(tc, ast.Constant) and isinstance(tc.value, str)):
        raise CompileError("array typecode must be a string literal", e.lineno)
    code = tc.value
    if code in ("f", "u"):
        raise CompileError(f"array typecode '{code}' is not supported (float32 rounding and Unicode cannot be reproduced)", e.lineno)
    if code not in ITEMSIZE:
        raise CompileError(f"unknown array typecode '{code}' (b, B, h, H, i, I, l, L, q, Q, d)", e.lineno)
    elem = FLOAT if code == "d" else INT
    init = types.get("initializer")
    if init is not None and init != BOTTOM:
        it = seq_elem(init)
        if it is not None and it != BOTTOM and not (is_intlike(it) or (code == "d" and it == FLOAT)):
            raise CompileError(f"array('{code}') initial elements must be {'int or float' if code == 'd' else 'int'} ({it})", e.lineno)
    return TArray(elem, code)


def build(v: dict[str, str]) -> str:
    if v["initializer"] == "":
        return f"rt::ArrayNew<{v['result_ctype']}>({v['typecode']})"
    return f"rt::ArrayNew<{v['result_ctype']}>({v['initializer']}, {v['typecode']})"


LIBS.func("array.array", [P("typecode", STR_KIND), P("initializer", INIT_KIND, "")], TList(INT), "{result_ctype}", check, build)
