"""slice: the built-in slice object (slice(stop), slice(start, stop[, step])). C++ implementation: runtime/46_slice.h (rt::SliceObj).

start, stop, and step are int or None (others unsupported). Attributes start/stop/step, the indices(length) method, ==, !=, and display are supported.
Usable for subscripts of list, str, bytes, and tuple (`a[slice(1, 3)]`; read-only). hash, dict keys/set elements, and item assignment/deletion are unsupported."""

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
