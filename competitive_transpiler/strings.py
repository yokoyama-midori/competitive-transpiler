"""Type inference and code generation for str methods, str.format, and `%` formatting.

Methods are checked against a table of argument counts, kinds, and result types (STR_SPECS). Format strings are
supported only as literals; they are parsed at transpile time and lowered to the same rt::Format calls as f-strings.
"""

from __future__ import annotations

import _string  # type: ignore[reportMissingImports]
import ast
import re
import string
from typing import TYPE_CHECKING

from .errors import CompileError
from .libs import LIBS
from .types import (
    BOOL,
    BOTTOM,
    BYTES,
    FLOAT,
    INT,
    STR,
    TDict,
    TIter,
    TList,
    TOpt,
    TTuple,
    TUnion,
    TVTuple,
    Type,
    is_intlike,
    scalar_arms,
    unopt,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from .analysis import AnalysisResult
    from .inference_model import Scope

# Argument kinds: s = str, i = int, oi = int or None, ns = str or None, S = str or a tuple of str, b = bool
STR_LIST = TList(STR)
PARTS = TTuple((STR, STR, STR))
# name -> (minimum args, maximum args, argument kinds, return type, C++ default for omitted args)
STR_SPECS: dict[str, tuple] = {
    "count": (
        1,
        3,
        ("s", "oi", "oi"),
        INT,
        ("", "std::nullopt", "std::nullopt"),
    ),
    "find": (
        1,
        3,
        ("s", "oi", "oi"),
        INT,
        ("", "std::nullopt", "std::nullopt"),
    ),
    "rfind": (
        1,
        3,
        ("s", "oi", "oi"),
        INT,
        ("", "std::nullopt", "std::nullopt"),
    ),
    "index": (
        1,
        3,
        ("s", "oi", "oi"),
        INT,
        ("", "std::nullopt", "std::nullopt"),
    ),
    "rindex": (
        1,
        3,
        ("s", "oi", "oi"),
        INT,
        ("", "std::nullopt", "std::nullopt"),
    ),
    "startswith": (
        1,
        3,
        ("S", "oi", "oi"),
        BOOL,
        ("", "std::nullopt", "std::nullopt"),
    ),
    "endswith": (
        1,
        3,
        ("S", "oi", "oi"),
        BOOL,
        ("", "std::nullopt", "std::nullopt"),
    ),
    "strip": (0, 1, ("ns",), STR, ("std::optional<rt::Str>()",)),
    "lstrip": (0, 1, ("ns",), STR, ("std::optional<rt::Str>()",)),
    "rstrip": (0, 1, ("ns",), STR, ("std::optional<rt::Str>()",)),
    "split": (
        0,
        2,
        ("ns", "i"),
        STR_LIST,
        ("std::optional<rt::Str>()", "INT64_C(-1)"),
    ),
    "rsplit": (
        0,
        2,
        ("ns", "i"),
        STR_LIST,
        ("std::optional<rt::Str>()", "INT64_C(-1)"),
    ),
    "splitlines": (0, 1, ("b",), STR_LIST, ("false",)),
    "partition": (1, 1, ("s",), PARTS, ("",)),
    "rpartition": (1, 1, ("s",), PARTS, ("",)),
    "replace": (2, 3, ("s", "s", "i"), STR, ("", "", "INT64_C(-1)")),
    "zfill": (1, 1, ("i",), STR, ("",)),
    "rjust": (1, 2, ("i", "s"), STR, ("", 'rt::Str(" ")')),
    "ljust": (1, 2, ("i", "s"), STR, ("", 'rt::Str(" ")')),
    "center": (1, 2, ("i", "s"), STR, ("", 'rt::Str(" ")')),
    "removeprefix": (1, 1, ("s",), STR, ("",)),
    "removesuffix": (1, 1, ("s",), STR, ("",)),
}
for _n in ("upper", "lower", "capitalize", "title", "swapcase", "casefold"):
    STR_SPECS[_n] = (0, 0, (), STR, ())
for _n in (
    "isalpha",
    "isalnum",
    "isascii",
    "isdecimal",
    "isdigit",
    "islower",
    "isnumeric",
    "isspace",
    "isupper",
):
    STR_SPECS[_n] = (0, 0, (), BOOL, ())
# Methods that accept keyword arguments: name -> keyword names in positional order
STR_KEYWORDS = {
    "split": ("sep", "maxsplit"),
    "rsplit": ("sep", "maxsplit"),
    "splitlines": ("keepends",),
}

RUNTIME_FUNCS = {
    "count": "StrCount",
    "find": "StrFind",
    "rfind": "StrRFind",
    "index": "StrIndex",
    "rindex": "StrRIndex",
    "startswith": "StrStartsWith",
    "endswith": "StrEndsWith",
    "partition": "Partition",
    "rpartition": "RPartition",
    "replace": "ReplaceN",
    "zfill": "ZFill",
    "removeprefix": "RemovePrefix",
    "removesuffix": "RemoveSuffix",
    "capitalize": "Capitalize",
    "title": "Title",
    "swapcase": "SwapCase",
    "casefold": "Lower",
    "upper": "Upper",
    "lower": "Lower",
    "isalpha": "IsAlpha",
    "isalnum": "IsAlnum",
    "isascii": "IsAscii",
    "isdecimal": "IsDigit",
    "isdigit": "IsDigit",
    "islower": "IsLower",
    "isnumeric": "IsDigit",
    "isspace": "IsSpaceStr",
    "isupper": "IsUpper",
}


def is_str_maketrans(f: ast.expr, scope, var_of, funcs, classes) -> bool:
    """Whether f is the built-in str.maketrans (not a shadowed name)."""
    if not (isinstance(f, ast.Attribute) and f.attr == "maketrans"):
        return False
    v = f.value
    return (
        isinstance(v, ast.Name)
        and v.id == "str"
        and var_of(v, scope) is None
        and "str" not in funcs
        and "str" not in classes
    )


def is_none(e: ast.expr) -> bool:
    return isinstance(e, ast.Constant) and e.value is None


def parse_format_field(
    field: str,
) -> tuple[str | int, list[tuple[str, str | int]]]:
    """Split a format field name into its argument name and access operations.

    The argument name is "" for automatic numbering, an int for manual
    numbering, or a keyword name. Access operations are ("index", int | str)
    or ("attr", str).
    """
    base, rest = _string.formatter_field_name_split(field)
    return base, [
        ("attr" if is_attr else "index", key) for is_attr, key in rest
    ]


class FormatPlan:
    """The parsed format string. items is ('lit', string) or ('arg', argument index, conversion, format spec)."""

    def __init__(
        self,
        items: list,
        args: list[ast.expr],
        star_types: list[Type] | None = None,
        star_list: bool = False,
        star_tuple: bool = False,
    ) -> None:
        self.items = items
        self.args = args  # arguments in evaluation order (expressions, or (expression, type) pairs)
        self.star_types = (
            star_types  # for `format(*t)`: positional argument types
        )
        self.star_list = star_list  # for `format(*t)`: whether t is passed through AsList first
        self.star_tuple = (
            star_tuple  # for `format(*t)`: whether t is a fixed-length tuple
        )


class StrInfer:
    """str method and format type inference mixed into Infer."""

    if TYPE_CHECKING:
        str_args: dict[int, tuple]
        format_plans: dict[int, FormatPlan]
        percent_plans: dict[int, tuple]
        format_placeholder_types: dict[ast.Name, Type]

        def ty(
            self, e: ast.expr, scope: Scope, as_stmt: bool = False
        ) -> Type: ...
        def tyv(
            self, e: ast.expr, scope: Scope, as_stmt: bool = False
        ) -> Type: ...
        def args_exact(self, e: ast.Call, n: int, what: str) -> None: ...
        def as_list_type(self, t: Type) -> TList | None: ...
        def narrow_union(
            self, e: ast.expr, t: Type, raw: Type, want: Type, what: str
        ) -> Type: ...

    # ------------------------------------------------------------ methods
    def str_maketrans(self, e: ast.Call, scope: Scope) -> Type:
        """str.maketrans(x[, y[, z]]): a dict table for str.translate."""
        a = e.args
        if e.keywords or any(isinstance(x, ast.Starred) for x in a):
            raise CompileError(
                "str.maketrans takes positional arguments only", e.lineno
            )
        if not 1 <= len(a) <= 3:
            raise CompileError("str.maketrans takes 1 to 3 arguments", e.lineno)
        if len(a) == 1:
            t = self.ty(a[0], scope)
            if t == BOTTOM:
                return TDict(INT, BOTTOM)
            if not isinstance(t, TDict):
                raise CompileError(
                    f"str.maketrans expects a dict ({t})", e.lineno
                )
            key = t.key
            arms = key.arms if isinstance(key, TUnion) else (key,)
            if key != BOTTOM and not all(
                x in (INT, BOOL, STR, BOTTOM) for x in arms
            ):
                raise CompileError(
                    f"str.maketrans expects dict keys that are str or int ({t})",
                    e.lineno,
                )
            return TDict(INT, t.val)
        for x in a:
            t = self.ty(x, scope)
            self.check_str_arg("s", x, t, "maketrans")
        return TDict(INT, INT if len(a) == 2 else TOpt(INT))

    def str_method(self, e: ast.Call, scope: Scope, name: str) -> Type:
        a = e.args
        if (
            name == "encode"
        ):  # str to bytes (UTF-8 only; non-ASCII is kept as raw bytes)
            if len(a) > 2 or e.keywords:
                raise CompileError(
                    "encode takes 0 to 2 positional arguments", e.lineno
                )
            for x in a:
                self.ty(x, scope)
            return BYTES
        if name == "format":
            return self.str_format(e, scope)
        if name == "translate":
            if e.keywords or len(a) != 1 or isinstance(a[0], ast.Starred):
                raise CompileError("str.translate takes 1 argument", e.lineno)
            t = self.ty(a[0], scope)
            if t == BOTTOM:
                return STR
            if not isinstance(t, TDict):
                raise CompileError(
                    f"str.translate expects a dict table ({t})", e.lineno
                )
            if t.key != BOTTOM and t.key != INT:
                raise CompileError(
                    f"str.translate expects a dict with int keys ({t})",
                    e.lineno,
                )
            return STR
        if name == "join":
            if e.keywords:
                raise CompileError(
                    "str.join does not support keyword arguments", e.lineno
                )
            self.args_exact(e, 1, "join")
            t = self.ty(a[0], scope)
            if (
                isinstance(t, TList)
                and isinstance(t.elem, TUnion)
                and STR in t.elem.arms
            ):  # list of union elements: read elements as str (checked and extracted at runtime)
                t = self.narrow_union(a[0], t, t, TList(STR), "join")
            lv = None if t == BOTTOM else self.as_list_type(t)
            if t != BOTTOM and (
                lv is None or unopt(lv.elem) not in (STR, BOTTOM)
            ):
                raise CompileError(
                    f"join expects a list, tuple, or similar containing str ({t})",
                    e.lineno,
                )
            return STR
        spec = STR_SPECS.get(name)
        if spec is None:
            raise CompileError(f"str method {name} is not supported", e.lineno)
        lo, hi, kinds, ret, _ = spec
        names = STR_KEYWORDS.get(name, ())
        pos: list[ast.expr | None] = list(a) + [None] * (hi - len(a))
        if len(a) > hi:
            raise CompileError(
                f"str.{name} takes {lo} to {hi} arguments", e.lineno
            )
        for k in e.keywords:
            if k.arg not in names:
                raise CompileError(
                    f"str.{name} does not support keyword argument {k.arg}",
                    e.lineno,
                )
            i = names.index(k.arg)
            if i < len(a) or pos[i] is not None:
                raise CompileError(
                    f"str.{name} argument {k.arg} is passed twice", e.lineno
                )
            pos[i] = k.value
        if sum(1 for x in pos if x is not None) < lo or any(
            x is None for x in pos[:lo]
        ):
            raise CompileError(
                f"str.{name} takes {lo} to {hi} arguments", e.lineno
            )
        for x, kind in zip(pos, kinds):
            if x is None:
                continue
            t = self.ty(x, scope)
            self.check_str_arg(kind, x, t, name)
        self.str_args[id(e)] = (pos, kinds)
        return ret

    def check_str_arg(self, kind: str, x: ast.expr, t: Type, name: str) -> None:
        t = unopt(t)
        if t == BOTTOM:
            return
        ok = {
            "s": t == STR,
            "i": is_intlike(t),
            "oi": is_intlike(t) or is_none(x),
            "ns": t == STR or is_none(x),
            "b": t in (BOOL, INT),
            "S": t == STR
            or (isinstance(t, TTuple) and all(y == STR for y in t.elems))
            or (isinstance(t, TVTuple) and t.elem == STR),
        }[kind]
        if not ok:
            want = {
                "s": "str",
                "i": "int",
                "oi": "int or None",
                "ns": "str or None",
                "b": "bool",
                "S": "str or a tuple of str",
            }[kind]
            raise CompileError(
                f"str.{name} expects {want} ({t})", getattr(x, "lineno", None)
            )

    # ------------------------------------------------------------ str.format
    def str_format(self, e: ast.Call, scope: Scope) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        if not (
            isinstance(f.value, ast.Constant) and isinstance(f.value.value, str)
        ):
            raise CompileError(
                "str.format is supported only when the format string is a string literal",
                e.lineno,
            )
        named: dict[str, ast.expr] = {}
        for k in e.keywords:
            if k.arg is None:
                raise CompileError("** expansion is not supported", e.lineno)
            named[k.arg] = k.value
        try:
            parsed = list(string.Formatter().parse(f.value.value))
        except ValueError as ex:
            raise CompileError(f"invalid format string: {ex}", e.lineno)
        star: ast.expr | None = None
        star_types: list[Type] = []
        star_list = False
        star_tuple = False
        if any(isinstance(x, ast.Starred) for x in e.args):
            if e.keywords:
                raise CompileError(
                    "str.format cannot combine starred and keyword arguments",
                    e.lineno,
                )
            if len(e.args) != 1 or not isinstance(e.args[0], ast.Starred):
                raise CompileError(
                    "str.format supports exactly one starred argument", e.lineno
                )
            star = e.args[0].value
            need = self.format_positional_count(parsed, e)
            st = self.tyv(star, scope)
            if isinstance(st, TTuple):
                if need > len(st.elems):
                    raise CompileError(
                        f"the format string has {need} {{}} fields but the tuple has only {len(st.elems)} elements",
                        e.lineno,
                    )
                star_types = list(st.elems[:need])
                star_tuple = True
            elif st != BOTTOM:
                lv = self.as_list_type(st)
                if lv is None:
                    raise CompileError(
                        f"str.format does not support *{st}", e.lineno
                    )
                star_types = [lv.elem] * need
                star_list = isinstance(st, TIter)
            else:
                star_types = [BOTTOM] * need
                star_list = True
            positional = []
            for i, t in enumerate(star_types):
                placeholder = ast.Name(id=f"__format_star_{i}", ctx=ast.Load())
                ast.copy_location(placeholder, e)
                positional.append(placeholder)
                self.format_placeholder_types[placeholder] = t
            order = positional
            types = {id(x): t for x, t in zip(positional, star_types)}
        else:
            positional = list(e.args)
            order = positional + [k.value for k in e.keywords]
            types = {id(x): self.ty(x, scope) for x in order}
        items: list = []
        auto = 0
        manual = False
        for literal, field, spec, conv in parsed:
            if literal:
                items.append(("lit", literal))
            if field is None:
                continue
            if conv not in (None, "r", "s"):
                raise CompileError(
                    f"format conversion !{conv} is not supported", e.lineno
                )
            if spec and ("{" in spec or "}" in spec):
                raise CompileError(
                    "nested {} in a format spec is not supported", e.lineno
                )
            try:
                base, accesses = parse_format_field(field)
            except ValueError as ex:
                raise CompileError(
                    f"invalid format field {{{field}}}: {ex}", e.lineno
                )
            if base == "":
                if manual:
                    raise CompileError(
                        "cannot mix automatic and manual field numbering in a format string",
                        e.lineno,
                    )
                idx = auto
                auto += 1
                if idx >= len(positional):
                    raise CompileError(
                        f"the format string has more {{}} fields than the {len(positional)} arguments",
                        e.lineno,
                    )
                arg = positional[idx]
            elif isinstance(base, int):
                if auto:
                    raise CompileError(
                        "cannot mix automatic and manual field numbering in a format string",
                        e.lineno,
                    )
                manual = True
                if base >= len(positional):
                    raise CompileError(
                        f"format field number {base} exceeds the {len(positional)} arguments",
                        e.lineno,
                    )
                arg = positional[base]
            elif isinstance(base, str) and base.isidentifier():
                if base not in named:
                    raise CompileError(
                        f"no argument named {base} in the format string",
                        e.lineno,
                    )
                arg = named[base]
            else:
                raise CompileError(
                    f"format field {{{field}}} is not supported (attribute or index access)",
                    e.lineno,
                )
            expr = arg
            for kind, key in accesses:
                if kind == "index":
                    sl = ast.Constant(value=key)
                    ast.copy_location(sl, e)
                    access: ast.expr = ast.Subscript(
                        value=expr, slice=sl, ctx=ast.Load()
                    )
                else:
                    assert isinstance(key, str)
                    access = ast.Attribute(value=expr, attr=key, ctx=ast.Load())
                ast.copy_location(access, e)
                expr = access
            t = (
                self.ty(expr, scope)
                if accesses or star is not None
                else types[id(arg)]
            )
            if (
                spec
                and conv is None
                and t not in (BOTTOM, INT, BOOL, FLOAT, STR)
                and t not in LIBS.formattable_types
                and scalar_arms(t) is None
            ):
                raise CompileError(
                    f"{t} cannot be used with a format spec", e.lineno
                )
            items.append(("arg", order.index(arg), conv, spec, expr))
        if star is not None:
            self.format_plans[id(e)] = FormatPlan(
                items,
                [star],
                star_types=star_types,
                star_list=star_list,
                star_tuple=star_tuple,
            )
        else:
            self.format_plans[id(e)] = FormatPlan(items, order)
        return STR

    def format_positional_count(self, parsed: list, e: ast.Call) -> int:
        """The number of positional arguments referenced by the format string (automatic and manual numbering)."""
        auto = 0
        manual: int | None = None
        for literal, field, spec, conv in parsed:
            if field is None:
                continue
            try:
                base, _ = parse_format_field(field)
            except ValueError as ex:
                raise CompileError(
                    f"invalid format field {{{field}}}: {ex}", e.lineno
                )
            if base == "":
                auto += 1
            elif isinstance(base, int):
                manual = max(manual or 0, base + 1)
        if auto and manual is not None:
            raise CompileError(
                "cannot mix automatic and manual field numbering in a format string",
                e.lineno,
            )
        return auto if auto else (manual or 0)

    # ------------------------------------------------------------ % formatting
    PERCENT_RE = re.compile(
        r"%(?:\((?P<key>[^)]*)\))?(?P<flags>[-+ #0]*)(?P<width>\*|\d+)?"
        r"(?:\.(?P<prec>\*|\d+))?[hlL]?(?P<type>[diouxXeEfFgGcrsa%])"
    )

    def percent_format(self, node: ast.BinOp, scope: Scope, rt: Type) -> Type:
        assert isinstance(node.left, ast.Constant) and isinstance(
            node.left.value, str
        )
        fmt = node.left.value
        right = node.right
        if (
            rt == BOTTOM
        ):  # the right side type is not decided yet (decided in a later iteration)
            return STR
        if isinstance(right, ast.Tuple):
            if any(isinstance(x, ast.Starred) for x in right.elts):
                raise CompileError(
                    "starred elements on the right side of % formatting are not supported",
                    node.lineno,
                )
            args: list = [("expr", x) for x in right.elts]
            types = [self.ty(x, scope) for x in right.elts]
        elif isinstance(rt, TTuple):
            args = [("get", right, i) for i in range(len(rt.elems))]
            types = list(rt.elems)
        else:
            args = [("expr", right)]
            types = [rt]
        items: list = []
        pos = 0
        used = 0
        for m in self.PERCENT_RE.finditer(fmt):
            if m.start() > pos:
                items.append(("lit", fmt[pos : m.start()].replace("%%", "%")))
            pos = m.end()
            if m.group("key") is not None:
                raise CompileError(
                    "%(name)s format is not supported", node.lineno
                )
            ty = m.group("type")
            if ty == "%":
                items.append(("lit", "%"))
                continue
            if ty == "a":
                raise CompileError("%a format is not supported", node.lineno)
            star: dict[
                str, tuple
            ] = {}  # * width and precision come from arguments before the value (width, then precision)
            for part in ("width", "prec"):
                if (m.group(part) or "") == "*":
                    if used >= len(args):
                        raise CompileError(
                            "not enough arguments for the % format conversions (TypeError: not enough arguments)",
                            node.lineno,
                        )
                    if types[used] not in (BOTTOM, INT, BOOL):
                        raise CompileError(
                            f"% format * cannot use {types[used]} (TypeError: * wants int)",
                            node.lineno,
                        )
                    star[part] = ("arg", used)
                    used += 1
            if used >= len(args):
                raise CompileError(
                    "not enough arguments for the % format conversions (TypeError: not enough arguments)",
                    node.lineno,
                )
            t = types[used]
            if ty in "diouxXeEfFgG" and not (
                t in (BOTTOM, INT, BOOL, FLOAT)
                or (
                    isinstance(t, TUnion)
                    and all(a in (INT, BOOL, FLOAT) for a in t.arms)
                )
            ):
                raise CompileError(
                    f"%{ty} format cannot use {t} (TypeError)", node.lineno
                )
            if ty == "c" and t not in (BOTTOM, INT, BOOL, STR):
                raise CompileError(
                    f"%c format cannot use {t} (TypeError)", node.lineno
                )
            items.append(
                (
                    "pf",
                    used,
                    m.group("flags"),
                    star.get("width", m.group("width") or ""),
                    star.get("prec", m.group("prec")),
                    ty,
                )
            )
            used += 1
        if pos < len(fmt):
            items.append(("lit", fmt[pos:].replace("%%", "%")))
        if used != len(args):
            raise CompileError(
                "too many arguments for the % format conversions (TypeError: not all arguments converted)",
                node.lineno,
            )
        self.percent_plans[id(node)] = (items, args)
        return STR


class StrGen:
    """str method and format code generation mixed into CodeGen."""

    if TYPE_CHECKING:
        analysis: AnalysisResult
        bigint: bool

        def type_of(self, e: ast.expr) -> Type: ...
        def cg(self, e: ast.expr, expected: Type | None = None) -> str: ...
        def note_repr(self, t: Type | None) -> None: ...
        def new_tmp(self, prefix: str = "t") -> str: ...
        def unwrap(self, code: str, exc: str, msg: str) -> str: ...
        def recv_code(self, f: ast.Attribute, mutable: bool = False) -> str: ...
        def opt_bound(self, code: str) -> str: ...
        def as_list_code(self, code: str, t: Type) -> str: ...
        def ordered(
            self,
            exprs: list[ast.expr],
            codes: list[str],
            build: Callable[[list[str]], str],
        ) -> str: ...

        @staticmethod
        def as_int(code: str, t: Type) -> str: ...

    def str_arg_code(self, x: ast.expr, kind: str) -> str:
        if isinstance(
            self.type_of(x), TOpt
        ):  # unwrap Optional (None raises TypeError)
            code = self.str_arg_code_raw(
                x,
                kind,
                self.unwrap(
                    self.cg(x),
                    "TypeError",
                    "argument must be str, not NoneType",
                ),
            )
            return code
        return self.str_arg_code_raw(x, kind, None)

    def str_arg_code_raw(self, x: ast.expr, kind: str, code: str | None) -> str:
        if code is not None:
            t = unopt(self.type_of(x))
            if kind == "oi":
                return self.opt_bound(
                    f"std::optional<rt::Int>({self.as_int(code, t)})"
                )
            if kind == "ns":
                return f"std::optional<rt::Str>({code})"
            if kind == "i":
                return self.as_int(code, t)
            if kind == "b":
                return f"rt::Truth({code})"
            if kind == "S" and t != STR:
                return f"rt::AsStrList({code})"
            return code
        if kind == "oi":
            return (
                "std::nullopt"
                if is_none(x)
                else self.opt_bound(
                    f"std::optional<rt::Int>({self.as_int(self.cg(x), self.type_of(x))})"
                )
            )
        if kind == "ns":
            return (
                "std::optional<rt::Str>()"
                if is_none(x)
                else f"std::optional<rt::Str>({self.cg(x)})"
            )
        if kind == "i":
            return self.as_int(self.cg(x), self.type_of(x))
        if kind == "b":
            return f"rt::Truth({self.cg(x)})"
        if kind == "S" and self.type_of(x) != STR:
            return f"rt::AsStrList({self.cg(x)})"
        return self.cg(x)

    def cg_str_method(self, e: ast.Call) -> str:
        f = e.func
        assert isinstance(f, ast.Attribute)
        n = f.attr
        if n == "format":
            return self.str_format_code(e)
        if n == "encode":
            return f"rt::Bytes({self.cg(f.value)})"
        recv = self.recv_code(f)
        if n == "translate":
            src = e.args[0]
            return self.ordered(
                [f.value, src],
                [recv, self.cg(src)],
                lambda c: f"rt::StrTranslate({c[0]}, {c[1]})",
            )
        if n == "join":
            src = e.args[0]
            raw = self.type_of(src)
            code = self.cg(
                src,
                None if id(src) in self.analysis.union_applied else TList(STR),
            )  # build a union-element list as-is; read as str later
            if isinstance(raw, TOpt):
                code = self.unwrap(
                    code, "TypeError", "can only join an iterable"
                )
            lv = self.analysis.as_list_type(unopt(raw))
            if (
                isinstance(unopt(raw), TIter)
                and lv is not None
                and lv.elem == STR
            ):
                return self.ordered(
                    [f.value, src],
                    [recv, code],
                    lambda c: f"rt::JoinIter({c[0]}, {c[1]})",
                )
            code = self.as_list_code(code, raw)
            if lv is not None and isinstance(lv.elem, TOpt):
                code = f"rt::UnwrapList({code})"  # turn a list of Optionals into a list of values (None raises TypeError)
            return self.ordered(
                [f.value, src],
                [recv, code],
                lambda c: f"rt::Join({c[0]}, {c[1]})",
            )
        pos, kinds = self.analysis.str_args[id(e)]
        _, _, _, _, defaults = STR_SPECS[n]
        present = [x for x in pos if x is not None]
        codes = [
            self.str_arg_code(x, k) for x, k in zip(pos, kinds) if x is not None
        ]

        def build(c: list[str]) -> str:
            it = iter(c[1:])
            full = [
                next(it) if x is not None else defaults[i]
                for i, x in enumerate(pos)
            ]
            r = c[0]
            if n in ("strip", "lstrip", "rstrip"):
                mode = {"strip": 0, "lstrip": 1, "rstrip": 2}[n]
                if pos[0] is None:
                    return f"rt::{ {'strip': 'Strip', 'lstrip': 'LStrip', 'rstrip': 'RStrip'}[n] }({r})"
                return f"rt::StripChars({r}, {full[0]}, {mode})"
            if n == "split":
                if all(x is None for x in pos):
                    return f"rt::Split({r})"
                return f"rt::SplitN({r}, {full[0]}, {full[1]})"
            if n == "rsplit":
                return f"rt::RSplitN({r}, {full[0]}, {full[1]})"
            if n == "splitlines":
                return f"rt::SplitLines({r}, {full[0]})"
            if n in ("rjust", "ljust", "center"):
                mode = {"rjust": 0, "ljust": 1, "center": 2}[n]
                return f"rt::Justify({r}, {full[0]}, {full[1]}, {mode})"
            if n in ("startswith", "endswith") and self.type_of(pos[0]) != STR:
                return f"rt::{RUNTIME_FUNCS[n]}Any({r}, {', '.join(full)})"
            return f"rt::{RUNTIME_FUNCS[n]}({', '.join([r] + full)})"

        return self.ordered([f.value] + present, [recv] + codes, build)

    def cg_str_maketrans(self, e: ast.Call) -> str:
        a = e.args
        if len(a) == 1:
            return f"rt::StrMaketrans({self.cg(a[0])})"
        codes = [self.str_arg_code(x, "s") for x in a]
        return self.ordered(
            list(a),
            codes,
            lambda c: f"rt::StrMaketrans({', '.join(c)})",
        )

    # ------------------------------------------------------------ formatting
    def format_piece(
        self, code: str, t: Type, conv: str | None, spec: str
    ) -> str:
        self.note_repr(t)
        if spec and conv is None and isinstance(t, TOpt):
            code = self.unwrap(
                code,
                "TypeError",
                "unsupported format string passed to NoneType.__format__",
            )
        if conv == "r":
            code = f"rt::Str(rt::Repr({code}))"
        elif conv == "s":
            code = f"rt::Str(rt::ToStr({code}))"
        return (
            f"rt::Format({code}, {self.cpp_str_lit(spec)})"
            if spec
            else f"rt::ToStr({code})"
        )

    def cpp_str_lit(self, s: str) -> str:
        from .codegen import cpp_str

        return cpp_str(s)

    def str_format_code(self, e: ast.Call) -> str:
        from .codegen import container_prefix, cpp_str

        plan = self.analysis.format_plans[id(e)]
        overrides: dict[int, str] = {}
        if plan.star_types is not None:
            seq = self.cg(plan.args[0])
            if plan.star_list:
                seq = f"rt::AsList({seq})"
            seq_name = self.new_tmp("f")
            decls = [f"auto {seq_name} = {seq};"]
            prefix = (
                None
                if plan.star_tuple
                else (
                    "List"
                    if plan.star_list
                    else container_prefix(self.type_of(plan.args[0]))
                )
            )
            for item in plan.items:
                if item[0] == "lit":
                    continue
                _, i, _, _, expr = item
                root: ast.expr = expr
                while isinstance(root, (ast.Subscript, ast.Attribute)):
                    root = root.value
                overrides[id(root)] = (
                    f"std::get<{i}>({seq_name})"
                    if plan.star_tuple
                    else f"rt::{prefix}At({seq_name}, {i})"
                )
        else:
            names = [self.new_tmp("f") for _ in plan.args]
            decls = [
                f"auto {n} = {self.cg(x)};" for n, x in zip(names, plan.args)
            ]
            overrides = {id(x): n for x, n in zip(plan.args, names)}
        saved = self.expr_overrides
        self.expr_overrides = saved | overrides
        try:
            parts = ["rt::Str()"]
            for item in plan.items:
                if item[0] == "lit":
                    parts.append(cpp_str(item[1]))
                else:
                    _, _, conv, spec, expr = item
                    parts.append(
                        self.format_piece(
                            self.cg(expr), self.type_of(expr), conv, spec
                        )
                    )
        finally:
            self.expr_overrides = saved
        return (
            "([&]() { "
            + " ".join(decls)
            + " return ("
            + " + ".join(parts)
            + "); })()"
        )

    def percent_spec(
        self, flags: str, width: str, prec: str | None, ty: str, t: Type
    ) -> str:
        left = "-" in flags
        spec = ""
        numeric = ty in "diouxXeEfFgG"
        if left:
            spec += "<"
        elif ty in "src" or (ty == "c"):
            spec += ">"
        if "+" in flags and numeric:
            spec += "+"
        elif " " in flags and numeric:
            spec += " "
        if "#" in flags:
            spec += "#"
        if "0" in flags and not left and numeric:
            spec += "0"
        spec += width
        if prec is not None:
            spec += "." + prec
        spec += {"d": "d", "i": "d", "u": "d", "s": "", "r": "", "c": ""}.get(
            ty, ty
        )
        return spec

    def percent_code(self, e: ast.BinOp) -> str:
        from .codegen import conversion_name, cpp_str

        items, args = self.analysis.percent_plans[id(e)]
        names, decls, types = [], [], []
        for a in args:
            n = self.new_tmp("p")
            names.append(n)
            if a[0] == "expr":
                decls.append(f"auto {n} = {self.cg(a[1])};")
                types.append(self.type_of(a[1]))
            else:
                tup = self.cg(a[1])
                decls.append(f"auto {n} = std::get<{a[2]}>({tup});")
                tuple_type = self.type_of(a[1])
                assert isinstance(tuple_type, TTuple)
                types.append(tuple_type.elems[a[2]])
        parts = ["rt::Str()"]
        for item in items:
            if item[0] == "lit":
                parts.append(cpp_str(item[1]))
                continue
            _, i, flags, width, prec, ty = item
            v, t = names[i], types[i]
            if ty in ("s", "r"):
                self.note_repr(t)
            if ty == "s":
                v = f"rt::Str(rt::ToStr({v}))"
            elif ty == "r":
                v = f"rt::Str(rt::Repr({v}))"
            elif ty == "c":
                v = f"rt::Str(rt::Chr({v}))" if t != STR else v
            elif ty in "diu":
                if isinstance(t, TUnion):
                    v = f"rt::{conversion_name(t, 'int')}({v})"
                elif self.bigint:  # float truncates toward zero; int stays Int (preserving huge values)
                    v = (
                        f"rt::{conversion_name(t, 'int')}({v})"
                        if t == FLOAT
                        else f"((rt::Int)({v}))"
                    )
                else:
                    v = f"((int64_t)({v}))"
            if isinstance(width, tuple) or isinstance(
                prec, tuple
            ):  # width or precision is decided at runtime
                wcode = (
                    f"static_cast<int64_t>({names[width[1]]})"
                    if isinstance(width, tuple)
                    else (width or "0")
                )
                pcode = (
                    f"static_cast<int64_t>({names[prec[1]]})"
                    if isinstance(prec, tuple)
                    else (prec or "0")
                )
                wgiven = (
                    "true" if (isinstance(width, tuple) or width) else "false"
                )
                pgiven = (
                    "true"
                    if (isinstance(prec, tuple) or prec is not None)
                    else "false"
                )
                parts.append(
                    f"rt::Format({v}, rt::PercentSpec({cpp_str(flags)}, '{ty}', {wgiven}, {wcode}, {pgiven}, {pcode}))"
                )
                continue
            spec = self.percent_spec(flags, width, prec, ty, t)
            parts.append(
                f"rt::Format({v}, {cpp_str(spec)})"
                if spec
                else f"rt::ToStr({v})"
            )
        return (
            "([&]() { "
            + " ".join(decls)
            + " return ("
            + " + ".join(parts)
            + "); })()"
        )
