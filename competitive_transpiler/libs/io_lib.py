"""io: BytesIO, StringIO. C++ implementation: runtime/39_io.h."""

from __future__ import annotations

from ..types import BOOL, BYTES, EXC, INT, NONE, STR, TList, Type
from .registry import INT_KIND, LIBS, OPT_INT_KIND, Kind, P, _plain

LIBS.module("io", runtime=("memory_stream",))
LIBS.module_paths.add("io.IOBase")
LIBS.const("io.UnsupportedOperation", EXC, 'rt::PyException("UnsupportedOperation", {})')

BYTESIO = LIBS.opaque_type("io.BytesIO", "rt::BytesIO")
STRINGIO = LIBS.opaque_type("io.StringIO", "rt::StringIO", unionable=True)

NO_INT = "std::optional<int64_t>()"


def list_kind(elem: Type) -> Kind:
    """A list with element type elem (including an empty list with an undecided element type)."""
    from ..types import BOTTOM
    return Kind(f"list of {elem}", lambda t: isinstance(t, TList) and t.elem in (elem, BOTTOM), _plain)


for typ, elem, name, init in ((BYTESIO, BYTES, "BytesIO", "initial_bytes"), (STRINGIO, STR, "StringIO", "initial_value")):
    elem_kind = Kind(str(elem), lambda t, elem=elem: t == elem, _plain)
    # Omitting the initial value gives an empty object (rt::BytesIO()). newline= etc. are unsupported (not arguments, so a compile error)
    LIBS.func(f"io.{name}", [P(init, elem_kind, "")], typ, f"rt::{name}({{{init}}})")
    LIBS.method(typ, "read", [P("size", OPT_INT_KIND, NO_INT)], elem, "{self}.Read({size})")
    LIBS.method(typ, "readline", [P("size", OPT_INT_KIND, NO_INT)], elem, "{self}.ReadLine({size})")
    LIBS.method(typ, "readlines", [P("hint", OPT_INT_KIND, NO_INT)], TList(elem), "{self}.ReadLines({hint})")
    LIBS.method(typ, "write", [P("b" if elem == BYTES else "s", elem_kind)], INT, "{self}.Write({%s})" % ("b" if elem == BYTES else "s"))
    LIBS.method(typ, "writelines", [P("lines", list_kind(elem))], NONE, "{self}.WriteLines({lines})")
    LIBS.method(typ, "getvalue", [], elem, "{self}.GetValue()")
    LIBS.method(typ, "seek", [P("offset", INT_KIND), P("whence", INT_KIND, "INT64_C(0)")], INT,
                "{self}.Seek({offset}, {whence})")
    LIBS.method(typ, "tell", [], INT, "{self}.Tell()")
    LIBS.method(typ, "truncate", [P("size", OPT_INT_KIND, NO_INT)], INT, "{self}.Truncate({size})")
    for m, cpp in (("close", "Close"), ("flush", "Flush")):
        LIBS.method(typ, m, [], NONE, "{self}.%s()" % cpp)
    LIBS.method(typ, "fileno", [], INT, "{self}.Fileno()")
    for m, cpp in (("readable", "Readable"), ("writable", "Writable"), ("seekable", "Seekable"), ("isatty", "Isatty")):
        LIBS.method(typ, m, [], BOOL, "{self}.%s()" % cpp)
    LIBS.attr(typ, "closed", BOOL, "({self}).Closed()")
