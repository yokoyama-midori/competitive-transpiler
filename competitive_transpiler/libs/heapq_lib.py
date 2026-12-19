"""heapq (heappush, heappop, heapify, heappushpop, heapreplace) and bisect. C++ implementation: runtime/24_heapq_bisect.h.

The first argument is a list; its element type comes from the passed value (e.g. the first push into an empty list).
heapq.merge has the same form as itertools and lives in ITERTOOLS in stdlib.py.
"""

from __future__ import annotations

import ast

from ..types import (
    BOTTOM,
    INT,
    NONE,
    TDeque,
    TList,
    TTuple,
    TVTuple,
    Type,
)
from .registry import INT_KIND, LIBS, Kind, P, _plain

LIBS.module("heapq", runtime=("heapq_bisect",))

LIST_KIND = Kind("list", lambda t: isinstance(t, TList), _plain)
ANY_KIND = Kind("value", lambda t: True, _plain)
SEQUENCE_KIND = Kind(
    "list, tuple, or deque",
    lambda t: isinstance(t, (TList, TTuple, TVTuple, TDeque)),
    _plain,
)
MUTABLE_SEQUENCE_KIND = Kind(
    "list or deque", lambda t: isinstance(t, (TList, TDeque)), _plain
)


def elem_of(heap: str, item: str | None):
    """The element type of the first list argument (or the passed value's type if undecided)."""

    def returns(types: dict[str, Type]) -> Type:
        t = types[heap]
        if t == BOTTOM:
            return types[item] if item is not None else BOTTOM
        return t.elem  # type: ignore[attr-defined]

    return returns


def refine_list(heap: str, item: str):
    """Decide the list element type from the passed value type."""

    def check(infer, args, types, e: ast.Call, scope) -> None:
        infer.refine(args[heap], TList(types[item]), scope)

    return check


def refine_sequence(seq: str, item: str):
    """Decide the element type of a mutable sequence from the inserted value."""

    def check(infer, args, types, e: ast.Call, scope) -> None:
        t = types[seq]
        elem = types[item]
        if isinstance(t, TDeque):
            target: Type = TDeque(elem)
        elif isinstance(t, TList):
            target = infer.like_list(t, elem)
        elif t == BOTTOM:
            target = TList(elem)
        else:
            return
        infer.refine(args[seq], target, scope)

    return check


LIBS.func(
    "heapq.heappush",
    [P("heap", LIST_KIND), P("item", ANY_KIND)],
    NONE,
    "rt::HeapPush({heap}, {item})",
    refine_list("heap", "item"),
)
LIBS.func(
    "heapq.heappop",
    [P("heap", LIST_KIND)],
    elem_of("heap", None),
    "rt::HeapPop({heap})",
)
LIBS.func("heapq.heapify", [P("x", LIST_KIND)], NONE, "rt::Heapify({x})")
LIBS.func(
    "heapq.heappushpop",
    [P("heap", LIST_KIND), P("item", ANY_KIND)],
    elem_of("heap", "item"),
    "rt::HeapPushPop({heap}, {item})",
    refine_list("heap", "item"),
)
LIBS.func(
    "heapq.heapreplace",
    [P("heap", LIST_KIND), P("item", ANY_KIND)],
    elem_of("heap", "item"),
    "rt::HeapReplace({heap}, {item})",
    refine_list("heap", "item"),
)

LIBS.module("bisect", runtime=("heapq_bisect",))


def bisect_build(fn: str):
    def build(v: dict[str, str]) -> str:
        lo = v["lo"] or ("INT64_C(0)" if v["hi"] else "")
        return (
            f"rt::{fn}("
            + ", ".join(a for a in (v["a"], v["x"], lo, v["hi"]) if a)
            + ")"
        )

    return build


for name, fn in (
    ("bisect_left", "BisectLeft"),
    ("bisect_right", "BisectRight"),
    ("bisect", "BisectRight"),
):
    LIBS.func(
        f"bisect.{name}",
        [
            P("a", SEQUENCE_KIND),
            P("x", ANY_KIND),
            P("lo", INT_KIND, ""),
            P("hi", INT_KIND, ""),
        ],
        INT,
        "",
        build=bisect_build(fn),
    )
for name, fn in (
    ("insort_left", "InsortLeft"),
    ("insort_right", "InsortRight"),
    ("insort", "InsortRight"),
):
    LIBS.func(
        f"bisect.{name}",
        [
            P("a", MUTABLE_SEQUENCE_KIND),
            P("x", ANY_KIND),
            P("lo", INT_KIND, ""),
            P("hi", INT_KIND, ""),
        ],
        NONE,
        "",
        refine_sequence("a", "x"),
        bisect_build(fn),
    )
