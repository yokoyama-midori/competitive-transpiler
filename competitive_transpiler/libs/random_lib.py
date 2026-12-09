"""random: random numbers (the same MT19937 sequence as Python). C++ implementation: runtime/27_random.h."""

from __future__ import annotations

import ast

from ..errors import CompileError
from ..types import BOTTOM, BYTES, FLOAT, FRACTION, INT, NONE, STR, TRange, TDeque, TIter, TList, TTuple, TVTuple, Type, is_numeric, unopt
from .registry import INT_KIND, LIBS, Kind, P, _plain

LIBS.module("random", runtime=("27_random",))


def seq_elem(t: Type) -> Type | None:
    """The element type of an indexable sequence such as list, tuple, str, bytes, or range, or None."""
    t = unopt(t)
    if isinstance(t, TRange):
        return INT
    if isinstance(t, (TList, TDeque, TVTuple, TIter)):
        return t.elem
    if t == STR:
        return STR
    if t == BYTES:
        return INT
    if isinstance(t, TTuple) and t.elems and all(e == t.elems[0] for e in t.elems):
        return t.elems[0]
    return None


def _seq_emit(gen, e: ast.expr, code: str, t: Type) -> str:
    return code if isinstance(unopt(t), TRange) else gen.as_list_code(code, unopt(t))


def _choice_emit(gen, e: ast.expr, code: str, t: Type) -> str:
    return code if unopt(t) == STR or isinstance(unopt(t), TRange) else gen.as_list_code(code, unopt(t))


SEQ_KIND = Kind("a sequence such as list, range, or str", lambda t: seq_elem(t) is not None, _seq_emit)
CHOICE_KIND = Kind("a sequence such as list, range, or str", lambda t: seq_elem(t) is not None, _choice_emit)
LIST_KIND = Kind("list", lambda t: isinstance(t, TList), _plain)
REAL_OR_FRACTION_KIND = Kind("a number", lambda t: is_numeric(t) or t == FRACTION, lambda gen, e, code, t: gen.as_double(code))


def _elem_of(name: str):
    def returns(types: dict[str, Type]) -> Type:
        t = types[name]
        return BOTTOM if t == BOTTOM else seq_elem(t)  # type: ignore[return-value]
    return returns


def _list_of(name: str):
    def returns(types: dict[str, Type]) -> Type:
        t = types[name]
        return BOTTOM if t == BOTTOM else TList(seq_elem(t))  # type: ignore[arg-type]
    return returns


LIBS.func("random.choice", [P("seq", CHOICE_KIND)], _elem_of("seq"), "rt::Choice({seq})")
LIBS.func("random.shuffle", [P("x", LIST_KIND)], NONE, "rt::Shuffle({x})")
LIBS.func("random.sample", [P("population", SEQ_KIND), P("k", INT_KIND)], _list_of("population"),
          "rt::Sample({population}, {k})")
# weights and cum_weights are unsupported (not present as arguments, so a compile error)
LIBS.func("random.choices", [P("population", SEQ_KIND), P("k", INT_KIND, "1", True)], _list_of("population"),
          "rt::Choices({population}, {k})")

LIBS.func("random.seed", [P("a", INT_KIND, "")], NONE, "rt::Seed({a})")
LIBS.func("random.random", [], FLOAT, "rt::RandomFloat()")
LIBS.func("random.randint", [P("a", INT_KIND), P("b", INT_KIND, none_error="unsupported operand type(s) for +: 'NoneType' and 'int'")], INT, "rt::RandInt({a}, {b})")
LIBS.func("random.getrandbits", [P("k", INT_KIND)], INT, "rt::GetRandBits({k})")
LIBS.func("random.uniform", [P("a", REAL_OR_FRACTION_KIND), P("b", REAL_OR_FRACTION_KIND)], FLOAT, "rt::Uniform({a}, {b})")


def check_randrange(infer, args, types, e: ast.Call, scope) -> None:
    if "step" in args and "stop" not in args:
        raise CompileError("random.randrange requires stop when step is passed", e.lineno)


def build_randrange(v: dict[str, str]) -> str:
    return "rt::RandRange(" + ", ".join(x for x in (v["start"], v["stop"], v["step"]) if x) + ")"


LIBS.func("random.randrange", [P("start", INT_KIND), P("stop", INT_KIND, ""), P("step", INT_KIND, "")], INT, "",
          check_randrange, build_randrange)
