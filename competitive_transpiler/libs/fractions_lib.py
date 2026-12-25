"""fractions: Fraction (numerator and denominator are 64-bit). C++ implementation: runtime/30_fraction.h.

Fraction combines with int/float arithmetic and builtins such as int(), float(), round(), abs(), and math.floor.
Builtin support is registered as an operation under the function name, e.g. `LIBS.unary("int", FRACTION, ...)`.
"""

from __future__ import annotations

import ast

from ..errors import CompileError
from ..types import BOOL, FLOAT, FRACTION, INT, STR, TTuple, Type
from .registry import INT_KIND, LIBS, Kind, P

LIBS.module("fractions", runtime=("fraction",))
LIBS.register_type(FRACTION, numeric=True, unionable=True)

F = FRACTION
ARG_OK = (INT, BOOL, FLOAT, STR, F)
FRAC_ARG = Kind(
    "int, bool, float, str, Fraction",
    lambda t: t in ARG_OK,
    lambda gen, e, code, t: gen.as_int(code, t),
)


def check_new(
    infer, args: dict[str, ast.expr], types: dict[str, Type], e: ast.Call, scope
) -> None:
    if (
        "denominator" in args
    ):  # Fraction(numerator, denominator): both are int or Fraction
        for t in types.values():
            if t not in (INT, BOOL, F) and t in ARG_OK:
                raise CompileError(
                    f"Fraction(numerator, denominator) takes int, bool, or Fraction ({t} was passed)",
                    e.lineno,
                )


def build_new(v: dict[str, str]) -> str:
    return (
        "rt::FracNew("
        + ", ".join(x for x in (v["numerator"], v["denominator"]) if x)
        + ")"
    )


LIBS.func(
    "fractions.Fraction",
    [P("numerator", FRAC_ARG, ""), P("denominator", FRAC_ARG, "")],
    F,
    "",
    check_new,
    build_new,
)
LIBS.func_value(
    "fractions.Fraction", F, "[](const auto& v_) { return rt::FracNew(v_); }"
)

LIBS.attr(F, "numerator", INT, "({self}).num")
LIBS.attr(F, "denominator", INT, "({self}).den")
LIBS.method(
    F,
    "limit_denominator",
    [P("max_denominator", INT_KIND, "INT64_C(1000000)")],
    F,
    "rt::LimitDenominator({self}, {max_denominator})",
)
LIBS.method(
    F, "is_integer", [], BOOL, "(({self}).den == 1)"
)  # denominator is 1 (already reduced)
LIBS.method(
    F, "as_integer_ratio", [], TTuple((INT, INT)), "rt::AsIntegerRatio({self})"
)

# ---- arithmetic: int and bool as Fraction; float as float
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
    LIBS.binop(
        a,
        "**",
        b,
        FLOAT,
        "rt::MathPow(rt::FracDouble({l}), rt::FracDouble({r}))",
    )
LIBS.binop(F, "**", "int", F, "rt::FracPowInt({l}, {r})")

LIBS.unary("-", F, F, "(-{x})")
LIBS.unary("+", F, F, "(+{x})")
# builtin functions
LIBS.unary("abs", F, F, "rt::Abs({x})")
LIBS.unary("int", F, INT, "rt::FractionToInt({x})")
LIBS.unary("float", F, FLOAT, "rt::FractionToFloat({x})")
LIBS.unary(
    "round", F, INT, "rt::Round({x})"
)  # exact rounding (round-half-to-even); round(Fraction, ndigits) is not supported
for fn in ("floor", "ceil", "trunc"):
    LIBS.unary(
        f"math.{fn}", F, INT, f"rt::{fn.capitalize()}({{x}})"
    )  # exact computation
