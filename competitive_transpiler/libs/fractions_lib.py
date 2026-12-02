"""fractions: Fraction（分子と分母は 64 ビット）。C++ の実装は runtime/30_fraction.h。

Fraction は、int、float との演算、int()、float()、round()、abs()、math.floor など、組み込みの関数とも組み合わさる。
組み込みの関数への対応は、`LIBS.unary("int", FRACTION, ...)` のように、関数の名前を演算として登録する。
"""

from __future__ import annotations

import ast

from ..errors import CompileError
from ..types import BOOL, FLOAT, FRACTION, INT, STR, TTuple, Type
from .registry import INT_KIND, LIBS, Kind, P

LIBS.module("fractions", runtime=("30_fraction",))
LIBS.register_type(FRACTION, numeric=True, unionable=True)

F = FRACTION
ARG_OK = (INT, BOOL, FLOAT, STR, F)
FRAC_ARG = Kind("int、bool、float、str、Fraction", lambda t: t in ARG_OK, lambda gen, e, code, t: gen.as_int(code, t))


def check_new(infer, args: dict[str, ast.expr], types: dict[str, Type], e: ast.Call, scope) -> None:
    if "denominator" in args:  # Fraction(分子, 分母) は、どちらも int か Fraction
        for t in types.values():
            if t not in (INT, BOOL, F) and t in ARG_OK:
                raise CompileError(f"Fraction(分子, 分母) の引数は、int、bool、Fraction です（{t} が渡されています）", e.lineno)


def build_new(v: dict[str, str]) -> str:
    return "rt::FracNew(" + ", ".join(x for x in (v["numerator"], v["denominator"]) if x) + ")"


LIBS.func("fractions.Fraction", [P("numerator", FRAC_ARG, ""), P("denominator", FRAC_ARG, "")], F, "", check_new, build_new)
LIBS.func_value("fractions.Fraction", F, "[](const auto& v_) { return rt::FracNew(v_); }")

LIBS.attr(F, "numerator", INT, "({self}).num")
LIBS.attr(F, "denominator", INT, "({self}).den")
LIBS.method(F, "limit_denominator", [P("max_denominator", INT_KIND, "INT64_C(1000000)")], F,
            "rt::LimitDenominator({self}, {max_denominator})")
LIBS.method(F, "is_integer", [], BOOL, "(({self}).den == 1)")  # 分母が 1（約分済み）
LIBS.method(F, "as_integer_ratio", [], TTuple((INT, INT)), "rt::AsIntegerRatio({self})")

# ---- 演算。int と bool は Fraction として、float とは float として計算する
for op in ("+", "-", "*", "/"):
    for a, b in ((F, F), (F, "int"), ("int", F)):
        LIBS.binop(a, op, b, F, f"({{l}} {op} {{r}})")
    for a, b in ((F, FLOAT), (FLOAT, F)):
        LIBS.binop(a, op, b, FLOAT, f"({{l}} {op} {{r}})")
for a, b in ((F, F), (F, "int"), ("int", F)):
    LIBS.binop(a, "//", b, INT, "rt::FracFloorDiv({l}, {r})")
    LIBS.binop(a, "%", b, F, "rt::FracMod({l}, {r})")
for a, b in ((F, FLOAT), (FLOAT, F)):
    LIBS.binop(a, "//", b, FLOAT, "rt::FracFloorDiv({l}, {r})")
    LIBS.binop(a, "%", b, FLOAT, "rt::FracMod({l}, {r})")
    LIBS.binop(a, "**", b, FLOAT, "rt::MathPow(rt::FracDouble({l}), rt::FracDouble({r}))")
LIBS.binop(F, "**", "int", F, "rt::FracPowInt({l}, {r})")

LIBS.unary("-", F, F, "(-{x})")
LIBS.unary("+", F, F, "(+{x})")
# 組み込みの関数
LIBS.unary("abs", F, F, "rt::Abs({x})")
LIBS.unary("int", F, INT, "rt::ToInt({x})")
LIBS.unary("float", F, FLOAT, "rt::ToFloat({x})")
LIBS.unary("round", F, INT, "rt::Round({x})")  # 厳密な丸め（偶数への丸め）。round(Fraction, 桁数) は未対応
for fn in ("floor", "ceil", "trunc"):
    LIBS.unary(f"math.{fn}", F, INT, f"rt::{fn.capitalize()}({{x}})")  # 厳密な計算
