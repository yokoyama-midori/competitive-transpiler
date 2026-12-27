"""math: mathematical functions and constants. C++ implementation: runtime/33_math.h etc.

Functions taking numbers accept int, float, bool, and types convertible to float such as Fraction (types registered with `LIBS.unary("float", type, ...)`).
"""

from __future__ import annotations

from ..types import BOOL, FLOAT, INT, TList, TRange, TTuple, TVTuple
from .registry import INT_FULL_KIND, LIBS, NUM_KIND, Kind, P

LIBS.module("math", checks_unions=True)

X = [P("x", NUM_KIND)]

# one-argument functions returning float
for name, cpp in (
    ("sqrt", "rt::Sqrt({x})"),
    ("exp", "std::exp({x})"),
    ("log2", "rt::Log2({x})"),
    ("log10", "rt::Log10({x})"),
    ("sin", "std::sin({x})"),
    ("cos", "std::cos({x})"),
    ("tan", "std::tan({x})"),
    ("asin", "std::asin({x})"),
    ("acos", "std::acos({x})"),
    ("atan", "std::atan({x})"),
    ("sinh", "std::sinh({x})"),
    ("cosh", "std::cosh({x})"),
    ("tanh", "std::tanh({x})"),
    ("fabs", "std::fabs({x})"),
    ("degrees", "({x} * 180.0 / 3.14159265358979323846)"),
    ("radians", "({x} * 3.14159265358979323846 / 180.0)"),
):
    LIBS.func(f"math.{name}", X, FLOAT, cpp)
for name, cpp in (
    ("floor", "rt::Floor({x})"),
    ("ceil", "rt::Ceil({x})"),
    ("trunc", "rt::Trunc({x})"),
):
    LIBS.func(f"math.{name}", X, INT, cpp)

LIBS.func(
    "math.log",
    [P("x", NUM_KIND), P("base", NUM_KIND, "")],
    FLOAT,
    "",
    build=lambda v: (
        "rt::Log(" + ", ".join(a for a in (v["x"], v["base"]) if a) + ")"
    ),
)
for name in ("isinf", "isnan", "isfinite"):
    LIBS.func(
        f"math.{name}", X, BOOL, f"std::{name}(static_cast<double>({{x}}))"
    )
LIBS.func(
    "math.copysign",
    [P("x", NUM_KIND), P("y", NUM_KIND)],
    FLOAT,
    "std::copysign(static_cast<double>({x}), static_cast<double>({y}))",
)
LIBS.func(
    "math.atan2",
    [P("y", NUM_KIND), P("x", NUM_KIND)],
    FLOAT,
    "std::atan2({y}, {x})",
)
LIBS.func(
    "math.hypot",
    [],
    FLOAT,
    "rt::MathHypot({*})",
    rest=P("coordinates", NUM_KIND),
    rest_sequence="rt::MathHypotList({*})",
)
LIBS.func("math.lgamma", X, FLOAT, "std::lgamma(static_cast<double>({x}))")
LIBS.func(
    "math.isclose",
    [
        P("a", NUM_KIND),
        P("b", NUM_KIND),
        P("rel_tol", NUM_KIND, "1e-09"),
        P("abs_tol", NUM_KIND, "0.0"),
    ],
    BOOL,
    "rt::MathIsClose(static_cast<double>({a}), static_cast<double>({b}), "
    "static_cast<double>({rel_tol}), static_cast<double>({abs_tol}))",
)


def _numeric_sequence(t) -> bool:
    """A list or tuple whose elements all have the same numeric type."""
    if isinstance(t, TRange):
        return True
    if isinstance(t, TList):  # includes array and range
        return t.elem in (INT, FLOAT, BOOL)
    if isinstance(t, TVTuple):
        return t.elem in (INT, FLOAT, BOOL)
    if isinstance(t, TTuple):
        return len(set(t.elems)) == 1 and t.elems[0] in (INT, FLOAT, BOOL)
    return False


POINT_KIND = Kind(
    "a list or tuple of numbers",
    _numeric_sequence,
    lambda gen, e, code, t: gen.as_list_code(code, t),
)
LIBS.func(
    "math.dist",
    [P("p", POINT_KIND), P("q", POINT_KIND)],
    FLOAT,
    "rt::MathDist({p}, {q})",
)

START_KIND = Kind(
    "int or float",
    lambda t: t in (INT, FLOAT, BOOL),
    lambda gen, e, code, t: code,
)  # pass without changing the type


def _elem_type(t):
    return (
        INT
        if isinstance(t, TRange)
        else (t.elems[0] if isinstance(t, TTuple) else t.elem)
    )


LIBS.func(
    "math.prod",
    [P("iterable", POINT_KIND), P("start", START_KIND, "rt::Int(1)", True)],
    lambda a: (
        FLOAT if FLOAT in (_elem_type(a["iterable"]), a.get("start")) else INT
    ),
    "rt::MathProd({iterable}, {start})",
)
LIBS.func(
    "math.modf",
    X,
    TTuple((FLOAT, FLOAT)),
    "rt::MathModf(static_cast<double>({x}))",
)
LIBS.func(
    "math.fsum", [P("iterable", POINT_KIND)], FLOAT, "rt::MathFsum({iterable})"
)
LIBS.func("math.erf", X, FLOAT, "rt::MathErf(static_cast<double>({x}))")
LIBS.func("math.erfc", X, FLOAT, "rt::MathErfc(static_cast<double>({x}))")
LIBS.func(
    "math.pow",
    [P("x", NUM_KIND), P("y", NUM_KIND)],
    FLOAT,
    "rt::MathPow({x}, {y})",
)

LIBS.func(
    "math.gcd",
    [],
    INT,
    "rt::Gcd({*})",
    rest=P("integers", INT_FULL_KIND),
    rest_sequence="rt::GcdList({*})",
)
LIBS.func(
    "math.lcm",
    [],
    INT,
    "rt::Lcm({*})",
    rest=P("integers", INT_FULL_KIND),
    rest_sequence="rt::LcmList({*})",
)
LIBS.func("math.isqrt", [P("n", INT_FULL_KIND)], INT, "rt::ISqrt({n})")
LIBS.func("math.factorial", [P("n", INT_FULL_KIND)], INT, "rt::Factorial({n})")
LIBS.func(
    "math.comb",
    [P("n", INT_FULL_KIND), P("k", INT_FULL_KIND)],
    INT,
    "rt::Comb({n}, {k})",
)
LIBS.func(
    "math.perm",
    [P("n", INT_FULL_KIND), P("k", INT_FULL_KIND, "")],
    INT,
    "",
    build=lambda v: (
        "rt::Perm(" + ", ".join(a for a in (v["n"], v["k"]) if a) + ")"
    ),
)

LIBS.const("math.pi", FLOAT, "3.14159265358979323846")
LIBS.const("math.e", FLOAT, "2.71828182845904523536")
LIBS.const("math.tau", FLOAT, "6.28318530717958647692")
LIBS.const("math.inf", FLOAT, "std::numeric_limits<double>::infinity()")
LIBS.const("math.nan", FLOAT, "std::numeric_limits<double>::quiet_NaN()")
