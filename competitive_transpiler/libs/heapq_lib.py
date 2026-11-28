"""heapq（heappush、heappop、heapify、heappushpop、heapreplace）と、bisect。C++ の実装は runtime/24_heapq_bisect.h。

第 1 引数は list で、要素の型は、渡した値の型から決まる（空の list に最初に push した値の型など）。
heapq.merge は、itertools と同じ形で、stdlib.py の ITERTOOLS にある。
"""

from __future__ import annotations

import ast

from ..types import BOTTOM, INT, NONE, TList, Type
from .registry import INT_KIND, LIBS, Kind, P, _plain

LIBS.module("heapq", runtime=("24_heapq_bisect",))

LIST_KIND = Kind("list", lambda t: isinstance(t, TList), _plain)
ANY_KIND = Kind("値", lambda t: True, _plain)


def elem_of(heap: str, item: str | None):
    """第 1 引数の list の要素の型（型が決まっていなければ、渡した値の型）。"""
    def returns(types: dict[str, Type]) -> Type:
        t = types[heap]
        if t == BOTTOM:
            return types[item] if item is not None else BOTTOM
        return t.elem  # type: ignore[attr-defined]
    return returns


def refine_list(heap: str, item: str):
    """list の要素の型を、渡した値の型で決める。"""
    def check(infer, args, types, e: ast.Call, scope) -> None:
        infer.refine(args[heap], TList(types[item]), scope)
    return check


LIBS.func("heapq.heappush", [P("heap", LIST_KIND), P("item", ANY_KIND)], NONE, "rt::HeapPush({heap}, {item})",
          refine_list("heap", "item"))
LIBS.func("heapq.heappop", [P("heap", LIST_KIND)], elem_of("heap", None), "rt::HeapPop({heap})")
LIBS.func("heapq.heapify", [P("x", LIST_KIND)], NONE, "rt::Heapify({x})")
LIBS.func("heapq.heappushpop", [P("heap", LIST_KIND), P("item", ANY_KIND)], elem_of("heap", "item"),
          "rt::HeapPushPop({heap}, {item})", refine_list("heap", "item"))
LIBS.func("heapq.heapreplace", [P("heap", LIST_KIND), P("item", ANY_KIND)], elem_of("heap", "item"),
          "rt::HeapReplace({heap}, {item})", refine_list("heap", "item"))

LIBS.module("bisect", runtime=("24_heapq_bisect",))


def bisect_build(fn: str):
    def build(v: dict[str, str]) -> str:
        lo = v["lo"] or ("INT64_C(0)" if v["hi"] else "")
        return f"rt::{fn}(" + ", ".join(a for a in (v["a"], v["x"], lo, v["hi"]) if a) + ")"
    return build


for name, fn in (("bisect_left", "BisectLeft"), ("bisect_right", "BisectRight"), ("bisect", "BisectRight")):
    LIBS.func(f"bisect.{name}", [P("a", LIST_KIND), P("x", ANY_KIND), P("lo", INT_KIND, ""), P("hi", INT_KIND, "")], INT, "",
              build=bisect_build(fn))
for name, fn in (("insort_left", "InsortLeft"), ("insort_right", "InsortRight"), ("insort", "InsortRight")):
    LIBS.func(f"bisect.{name}", [P("a", LIST_KIND), P("x", ANY_KIND), P("lo", INT_KIND, ""), P("hi", INT_KIND, "")], NONE, "",
              refine_list("a", "x"), bisect_build(fn))
