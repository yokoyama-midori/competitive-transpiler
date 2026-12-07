"""math: 数学関数と定数。C++ の実装は runtime/33_math.h ほか。

引数が数値の関数は、int、float、bool と、Fraction のように float に直せる型（`LIBS.unary("float", 型, ...)` を登録した型）を受け取る。
"""

from __future__ import annotations

from ..types import BOOL, FLOAT, INT, TList, TTuple, TVTuple
from .registry import INT_FULL_KIND, INT_KIND, LIBS, NUM_KIND, Kind, P

LIBS.module("math")

X = [P("x", NUM_KIND)]

# 引数 1 個の、float を返す関数
for name, cpp in (("sqrt", "rt::Sqrt({x})"), ("exp", "std::exp({x})"), ("log2", "rt::Log2({x})"), ("log10", "rt::Log10({x})"),
                  ("sin", "std::sin({x})"), ("cos", "std::cos({x})"), ("tan", "std::tan({x})"), ("asin", "std::asin({x})"),
                  ("acos", "std::acos({x})"), ("atan", "std::atan({x})"), ("sinh", "std::sinh({x})"),
                  ("cosh", "std::cosh({x})"), ("tanh", "std::tanh({x})"), ("fabs", "std::fabs({x})"),
                  ("degrees", "({x} * 180.0 / 3.14159265358979323846)"), ("radians", "({x} * 3.14159265358979323846 / 180.0)")):
    LIBS.func(f"math.{name}", X, FLOAT, cpp)
for name, cpp in (("floor", "rt::Floor({x})"), ("ceil", "rt::Ceil({x})"), ("trunc", "rt::Trunc({x})")):
    LIBS.func(f"math.{name}", X, INT, cpp)

LIBS.func("math.log", [P("x", NUM_KIND), P("base", NUM_KIND, "")], FLOAT, "",
          build=lambda v: "rt::Log(" + ", ".join(a for a in (v["x"], v["base"]) if a) + ")")
for name in ("isinf", "isnan", "isfinite"):
    LIBS.func(f"math.{name}", X, BOOL, f"std::{name}(static_cast<double>({{x}}))")
LIBS.func("math.copysign", [P("x", NUM_KIND), P("y", NUM_KIND)], FLOAT,
          "std::copysign(static_cast<double>({x}), static_cast<double>({y}))")
LIBS.func("math.atan2",[P("y", NUM_KIND), P("x", NUM_KIND)], FLOAT, "std::atan2({y}, {x})")
LIBS.func("math.hypot", [P("x", NUM_KIND), P("y", NUM_KIND)], FLOAT, "rt::MathHypot({x}, {y})")
LIBS.func("math.lgamma", X, FLOAT, "std::lgamma(static_cast<double>({x}))")
LIBS.func("math.isclose",
          [P("a", NUM_KIND), P("b", NUM_KIND), P("rel_tol", NUM_KIND, "1e-09"), P("abs_tol", NUM_KIND, "0.0")],
          BOOL,
          "rt::MathIsClose(static_cast<double>({a}), static_cast<double>({b}), "
          "static_cast<double>({rel_tol}), static_cast<double>({abs_tol}))")


def _numeric_sequence(t) -> bool:
    """要素が、すべて同じ数値の型の、list と tuple。"""
    if isinstance(t, TList):  # array と range を含む
        return t.elem in (INT, FLOAT, BOOL)
    if isinstance(t, TVTuple):
        return t.elem in (INT, FLOAT, BOOL)
    if isinstance(t, TTuple):
        return len(set(t.elems)) == 1 and t.elems[0] in (INT, FLOAT, BOOL)
    return False


POINT_KIND = Kind("数値の list か tuple", _numeric_sequence, lambda gen, e, code, t: gen.as_list_code(code, t))
LIBS.func("math.dist", [P("p", POINT_KIND), P("q", POINT_KIND)], FLOAT, "rt::MathDist({p}, {q})")

START_KIND = Kind("int か float", lambda t: t in (INT, FLOAT, BOOL), lambda gen, e, code, t: code)  # 型を変えずに渡す


def _elem_type(t):
    return t.elems[0] if isinstance(t, TTuple) else t.elem


LIBS.func("math.prod", [P("iterable", POINT_KIND), P("start", START_KIND, "rt::Int(1)", True)],
          lambda a: FLOAT if FLOAT in (_elem_type(a["iterable"]), a.get("start")) else INT,
          "rt::MathProd({iterable}, {start})")
LIBS.func("math.modf", X, TTuple((FLOAT, FLOAT)), "rt::MathModf(static_cast<double>({x}))")
LIBS.func("math.fsum", [P("iterable", POINT_KIND)], FLOAT, "rt::MathFsum({iterable})")
LIBS.func("math.erf", X, FLOAT, "rt::MathErf(static_cast<double>({x}))")
LIBS.func("math.erfc", X, FLOAT, "rt::MathErfc(static_cast<double>({x}))")
LIBS.func("math.pow", [P("x", NUM_KIND), P("y", NUM_KIND)], FLOAT, "rt::MathPow({x}, {y})")

LIBS.func("math.gcd", [], INT, "rt::Gcd({*})", rest=P("integers", INT_FULL_KIND))
LIBS.func("math.lcm", [], INT, "rt::Lcm({*})", rest=P("integers", INT_FULL_KIND))
LIBS.func("math.isqrt", [P("n", INT_FULL_KIND)], INT, "rt::ISqrt({n})")
LIBS.func("math.factorial", [P("n", INT_FULL_KIND)], INT, "rt::Factorial({n})")
LIBS.func("math.comb", [P("n", INT_FULL_KIND), P("k", INT_FULL_KIND)], INT, "rt::Comb({n}, {k})")
LIBS.func("math.perm", [P("n", INT_FULL_KIND), P("k", INT_FULL_KIND, "")], INT, "",
          build=lambda v: "rt::Perm(" + ", ".join(a for a in (v["n"], v["k"]) if a) + ")")

LIBS.const("math.pi", FLOAT, "3.14159265358979323846")
LIBS.const("math.e", FLOAT, "2.71828182845904523536")
LIBS.const("math.tau", FLOAT, "6.28318530717958647692")
LIBS.const("math.inf", FLOAT, "std::numeric_limits<double>::infinity()")
LIBS.const("math.nan", FLOAT, "std::numeric_limits<double>::quiet_NaN()")
