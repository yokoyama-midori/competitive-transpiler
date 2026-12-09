"""decimal: Decimal (finite values only; Infinity and NaN are unsupported). C++ implementation: runtime/42_decimal.h.

Context assignments to prec, rounding, Emax and Emin are rewritten to setter calls.
Rounding modes (e.g. `decimal.ROUND_HALF_UP`) are str values as in CPython."""

from __future__ import annotations

from ..types import BOOL, FLOAT, INT, NONE, STR
from .registry import INT_KIND, LIBS, STR_KIND, Kind, P

LIBS.module("decimal", "decimal.Decimal", runtime=("42_decimal",))

DECIMAL = LIBS.opaque_type("decimal.Decimal", "rt::Decimal", unionable=True)
D = DECIMAL

# Decimal(value): int, bool, float (exact value), str, Decimal
NEW_KIND = Kind("int、bool、float、str、Decimal", lambda t: t in (INT, BOOL, FLOAT, STR, D),
                lambda gen, e, code, t: gen.as_int(code, t))
# arithmetic operands (int is treated as an exact Decimal)
OPERAND_KIND = Kind("int、Decimal", lambda t: t == D or t in (INT, BOOL), lambda gen, e, code, t: gen.as_int(code, t))

LIBS.func("decimal.Decimal", [P("value", NEW_KIND, "")], D, "rt::DecNew({value})")
LIBS.func_value("decimal.Decimal", D, "[](const auto& v_) { return rt::DecNew(v_); }")
LIBS.func("decimal.set_prec", [P("prec", INT_KIND)], NONE, "rt::DecSetPrec({prec})")
LIBS.func("decimal.set_emax", [P("emax", INT_KIND)], NONE, "rt::DecSetEmax({emax})")
LIBS.func("decimal.set_emin", [P("emin", INT_KIND)], NONE, "rt::DecSetEmin({emin})")
LIBS.func("decimal.set_rounding", [P("rounding", STR_KIND)], NONE, "rt::DecSetRounding({rounding})")

for name in ("ROUND_UP", "ROUND_DOWN", "ROUND_CEILING", "ROUND_FLOOR", "ROUND_HALF_UP", "ROUND_HALF_DOWN",
             "ROUND_HALF_EVEN", "ROUND_05UP"):
    LIBS.const(f"decimal.{name}", STR, f'rt::Str("{name}")')

# ---- methods
LIBS.method(D, "quantize", [P("exp", OPERAND_KIND), P("rounding", STR_KIND, "std::string()")], D,
            "rt::DecQuantize({self}, {exp}, {rounding})")
LIBS.method(D, "sqrt", [], D, "rt::DecSqrt({self})")
LIBS.method(D, "to_integral", [P("rounding", STR_KIND, "std::string()")], D, "rt::DecToIntegral({self}, {rounding})")
LIBS.method(D, "to_integral_value", [P("rounding", STR_KIND, "std::string()")], D, "rt::DecToIntegral({self}, {rounding})")
LIBS.method(D, "normalize", [], D, "rt::DecNormalizeValue({self})")

for dunder, mode in (("__ceil__", "ROUND_CEILING"), ("__floor__", "ROUND_FLOOR"), ("__trunc__", "ROUND_DOWN")):
    LIBS.method(D, dunder, [], INT, f'rt::DecToInt(rt::DecToIntegral({{self}}, "{mode}"))')
LIBS.formattable(D)  # only f format specs are supported (checked at runtime)

# ---- arithmetic (int is an exact Decimal; float arithmetic is unsupported, as in CPython)
for op, fn in (("+", "DecAdd"), ("-", "DecSub"), ("*", "DecMul"), ("/", "DecDiv"), ("//", "DecFloorDiv"), ("%", "DecMod")):
    for a, b in ((D, D), (D, "int"), ("int", D)):
        LIBS.binop(a, op, b, D, f"rt::{fn}({{l}}, {{r}})")

LIBS.unary("-", D, D, "rt::DecNeg({x})")
LIBS.unary("+", D, D, "rt::DecPos({x})")
LIBS.unary("abs", D, D, "rt::DecAbs({x})")
LIBS.unary("float", D, FLOAT, "rt::DecToFloat({x})")
LIBS.unary("int", D, INT, "rt::DecToInt({x})")
LIBS.unary("round", D, INT, 'rt::DecToInt(rt::DecToIntegral({x}, "ROUND_HALF_EVEN"))')
for fn, mode in (("floor", "ROUND_FLOOR"), ("ceil", "ROUND_CEILING"), ("trunc", "ROUND_DOWN")):
    LIBS.unary(f"math.{fn}", D, INT, f'rt::DecToInt(rt::DecToIntegral({{x}}, "{mode}"))')
