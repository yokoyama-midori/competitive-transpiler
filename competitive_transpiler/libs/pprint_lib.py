"""pprint: pprint, pformat, pp. C++ implementation: runtime/40_pprint.h."""

from __future__ import annotations

import ast

from ..errors import CompileError
from ..types import (
    BOOL,
    BOTTOM,
    BYTES,
    FLOAT,
    INT,
    NONE,
    STR,
    TDict,
    TList,
    TSet,
    TTuple,
    TVTuple,
    Type,
    unopt,
)
from .io_lib import STRINGIO
from .registry import INT_KIND, LIBS, OPT_INT_KIND, Kind, P, _plain

LIBS.module("pprint", runtime=("pprint",))


def pprint_ok(t: Type) -> bool:
    """Supported types (combinations of list, tuple, set, dict, str, bytes, numbers, and None)."""
    t = unopt(t)
    if t in (BOTTOM, INT, FLOAT, BOOL, STR, BYTES, NONE):
        return True
    if isinstance(t, (TList, TSet, TVTuple)):
        return pprint_ok(t.elem)
    if isinstance(t, TTuple):
        return all(pprint_ok(x) for x in t.elems)
    if isinstance(t, TDict) and t.kind == "":
        return pprint_ok(t.key) and pprint_ok(t.val)
    return False


OBJECT_KIND = Kind(
    "combinations of list, tuple, set, dict, str, bytes, numbers, and None",
    pprint_ok,
    _plain,
)
BOOL_KIND = Kind("bool", lambda t: t == BOOL, _plain)


def _stream_emit(gen, e: ast.expr, code: str, t: Type) -> str:
    return "sys.stdout" if t == NONE else code


# stream: sys.stdout, sys.stderr, None (stdout), io.StringIO
STREAM_KIND = Kind(
    "sys.stdout, sys.stderr, StringIO",
    lambda t: t in (NONE, STRINGIO),
    _stream_emit,
    natives=("sys.stdout", "sys.stderr"),
)


def check(
    infer, args: dict[str, ast.expr], types: dict[str, Type], e: ast.Call, scope
) -> None:
    un = args.get("underscore_numbers")
    if un is not None and not (
        isinstance(un, ast.Constant) and un.value is False
    ):
        raise CompileError(
            "pprint supports underscore_numbers=False only", e.lineno
        )


def params(stream: bool) -> list[P]:
    out = [P("object", OBJECT_KIND)]
    if stream:
        out.append(P("stream", STREAM_KIND, "sys.stdout"))
    out += [
        P("indent", INT_KIND, "INT64_C(1)"),
        P("width", INT_KIND, "INT64_C(80)"),
        P("depth", OPT_INT_KIND, "std::optional<int64_t>()"),
        P("compact", BOOL_KIND, "false", True),
        P("sort_dicts", BOOL_KIND, "true", True),
        P("underscore_numbers", BOOL_KIND, "false", True),
    ]
    return out


def make(name: str):
    def build(v: dict[str, str]) -> str:
        call = f"rt::PFormat({v['object']}, {v['indent']}, {v['width']}, {v['depth']}, {v['compact']}, {v['sort_dicts']})"
        if name == "pformat":
            return call
        s = v["stream"]
        if s in ("sys.stdout", "sys.stderr"):
            return f"rt::PPrintOut({call}, {1 if s == 'sys.stderr' else 0})"
        return f"rt::PPrintTo({s}, {call})"

    return build


for fname in ("pprint", "pformat", "pp"):
    ps = params(fname != "pformat")
    if fname == "pp":  # pp defaults sort_dicts to False
        ps = [
            P(p.name, p.kind, "false", True) if p.name == "sort_dicts" else p
            for p in ps
        ]
    LIBS.func(
        f"pprint.{fname}",
        ps,
        STR if fname == "pformat" else NONE,
        "",
        check,
        make(fname),
        repr_params=("object",),
    )
