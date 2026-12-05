"""slice: 組み込みの slice オブジェクト（slice(stop)、slice(start, stop[, step])）。C++ の実装は runtime/46_slice.h（rt::SliceObj）。

start、stop、step は、int か None（それ以外は未対応）。属性 start、stop、step、メソッド indices(length)、==、!=、表示に対応している。
list、str、bytes、tuple の添字（`a[slice(1, 3)]`）に使える（読み出しのみ）。hash、辞書のキーと set の要素、添字への代入と削除は未対応。
"""

from __future__ import annotations

from ..types import INT, TTuple, opt_of
from .registry import INT_KIND, LIBS, OPT_INT_KIND, P

LIBS.module("slice", runtime=("46_slice",))

SLICE = LIBS.opaque_type("slice", "rt::SliceObj", unionable=True)

LIBS.func("slice", [P("a", OPT_INT_KIND), P("b", OPT_INT_KIND, ""), P("c", OPT_INT_KIND, "")], SLICE, "",
          build=lambda v: "rt::MakeSlice(" + ", ".join(x for x in (v["a"], v["b"], v["c"]) if x) + ")")
for name in ("start", "stop", "step"):
    LIBS.attr(SLICE, name, opt_of(INT), f"({{self}}).{name}")
LIBS.method(SLICE, "indices", [P("length", INT_KIND)], TTuple((INT, INT, INT)), "rt::SliceIndicesOf({self}, {length})")
