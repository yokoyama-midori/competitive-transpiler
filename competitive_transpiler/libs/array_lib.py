"""array: array.array（C++ では list と同じ rt::List。型コードは、変換時に調べる）。C++ の実装は runtime/44_array.h。

型は、`TArray`（list を継承した型）。list のメソッドのうち、array にあるもの（append、extend、insert、pop、remove、reverse、count、index、
tolist、fromlist）だけを使える。表示（print、str、repr、format）は、list と形が違う（`array('i', [1, 2])`）ので、未対応（変換エラー）。
型コード 'f'（float32 の丸め）、'u'（Unicode）、bytes による初期化は、未対応。要素の範囲は、作るときだけ検査する。
"""

from __future__ import annotations

import ast

from ..errors import CompileError
from ..types import BOOL, BOTTOM, FLOAT, INT, STR, TArray, TDeque, TIter, TList, TTuple, TVTuple, Type, is_intlike, unopt
from .registry import LIBS, Kind, P, STR_KIND

LIBS.module("array", "array.array", runtime=("44_array",))

ITEMSIZE = {"b": 1, "B": 1, "h": 2, "H": 2, "i": 4, "I": 4, "l": 8, "L": 8, "q": 8, "Q": 8, "d": 8}


def seq_elem(t: Type) -> Type | None:
    """反復できる値（list、tuple、range、set、deque、array）の要素の型。str と bytes は、None（array の初期値にできない）。"""
    t = unopt(t)
    if isinstance(t, (TList, TDeque, TVTuple, TIter)):
        return t.elem
    if isinstance(t, TTuple) and t.elems and all(e == t.elems[0] for e in t.elems):
        return t.elems[0]
    return None


INIT_KIND = Kind("list、tuple、range などの反復できる値（str と bytes は未対応）", lambda t: seq_elem(t) is not None,
                 lambda gen, e, code, t: gen.as_list_code(code, unopt(t)))


def check(infer, args: dict[str, ast.expr], types: dict[str, Type], e: ast.Call, scope) -> Type:
    tc = args["typecode"]
    if not (isinstance(tc, ast.Constant) and isinstance(tc.value, str)):
        raise CompileError("array の型コードは、文字列リテラルです", e.lineno)
    code = tc.value
    if code in ("f", "u"):
        raise CompileError(f"array の型コード '{code}' は未対応です（float32 の丸めと Unicode は、再現できません）", e.lineno)
    if code not in ITEMSIZE:
        raise CompileError(f"array の型コード '{code}' が分かりません（b、B、h、H、i、I、l、L、q、Q、d）", e.lineno)
    elem = FLOAT if code == "d" else INT
    init = types.get("initializer")
    if init is not None and init != BOTTOM:
        it = seq_elem(init)
        if it is not None and it != BOTTOM and not (is_intlike(it) or (code == "d" and it == FLOAT)):
            raise CompileError(f"array('{code}') の初期値の要素は {'int か float' if code == 'd' else 'int'} です（{it}）", e.lineno)
    return TArray(elem, code)


def build(v: dict[str, str]) -> str:
    if v["initializer"] == "":
        return f"rt::ArrayNew<{v['result_ctype']}>({v['typecode']})"
    return f"rt::ArrayNew<{v['result_ctype']}>({v['initializer']}, {v['typecode']})"


LIBS.func("array.array", [P("typecode", STR_KIND), P("initializer", INIT_KIND, "")], TList(INT), "{result_ctype}", check, build)
