"""Standard-library functionality modules: registry and shared machinery (typing and C++ generation).

Each library's functionality lives in one file `competitive_transpiler/libs/<name>.py` and declares:
  - types (`opaque_type`): a type with a name and a C++ type name
  - functions and constructors (`func`): path, arguments (name, kind, default), return type, C++ expression format
  - methods (`method`) and attributes (`attr`): per type
  - operators (`binop`, `unary`): from (left type, operation, right type) to the result type and C++ expression format
  - types usable with format specs (`formattable`) and module names
`Infer` and `CodeGen` only consult this table and have no per-library branches. Argument binding (positional, keyword,
defaults), type checking, and evaluation-order-preserving C++ expression construction happen here in one place.

C++ expression formats are `str.format` strings containing argument names (`{year}`), the method receiver (`{self}`),
operator operands (`{l}`, `{r}`), and the unary operand (`{x}`). Checks not expressible in the table are passed as a
`check` function.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from ..errors import CompileError
from ..types import (
    BOOL,
    BOTTOM,
    BYTES,
    INT,
    NONE,
    STR,
    TFunc,
    TIter,
    TList,
    TOpaque,
    TOpt,
    TTuple,
    TUnion,
    TVTuple,
    Type,
    is_intlike,
    is_numeric,
    union_arms,
    unopt,
)

if TYPE_CHECKING:
    from ..codegen import CodeGen
    from ..infer import Infer
    from ..inference_model import Scope

REQUIRED = None  # default value for arguments that cannot be omitted


@dataclass(frozen=True)
class Kind:
    """Argument kind: accepted-type check and conversion to a C++ expression."""

    name: str
    accepts: Callable[[Type], bool]
    emit: Callable[
        [Any, ast.expr, str, Type], str
    ]  # (CodeGen, expression, C++ code, expression type) -> C++ code
    # Argument that accepts a typeless standard-library name (sys.stdout, etc.) as-is; neither typed nor emitted; the name itself is the C++ expression
    natives: tuple[str, ...] = ()
    # A union argument is accepted when at least one arm is accepted; invalid
    # arms raise this TypeError at runtime instead of failing at transpile time.
    union_error: Callable[[Type], str] | None = None


def _plain(gen: Any, e: ast.expr, code: str, t: Type) -> str:
    return code


def _int_emit(gen: Any, e: ast.expr, code: str, t: Type) -> str:
    """Library functions operate on 64-bit integers. With --bigint, Int converts to int64_t (out-of-range values raise OverflowError)."""
    if gen.bigint and t != BOOL:
        return f"rt::IdxOf({code})"
    return gen.as_int(code, t)


def _type_name(t: Type) -> str:
    from ..unions import py_type_name

    return py_type_name(t)


def _int_union_error(t: Type) -> str:
    return f"'{_type_name(t)}' object cannot be interpreted as an integer"


def _num_union_error(t: Type) -> str:
    return f"must be real number, not {_type_name(t)}"


INT_KIND = Kind(
    "int",
    lambda t: is_intlike(t),
    _int_emit,
    union_error=_int_union_error,
)
# Argument of functions accepting arbitrary-precision integers (the runtime has an Int overload)
INT_FULL_KIND = Kind(
    "int",
    lambda t: is_intlike(t),
    lambda gen, e, code, t: gen.as_int(code, t),
    union_error=_int_union_error,
)
STR_KIND = Kind("str", lambda t: t == STR, _plain)
BYTES_KIND = Kind("bytes", lambda t: t == BYTES, _plain)


def _opt_int_emit(gen: Any, e: ast.expr, code: str, t: Type) -> str:
    if t == NONE:
        return "std::optional<int64_t>()"
    if isinstance(t, TOpt):
        return gen.opt_bound(code)
    return gen.opt_bound(f"std::optional<rt::Int>({gen.as_int(code, t)})")


OPT_INT_KIND = Kind(
    "int or None", lambda t: t == NONE or is_intlike(unopt(t)), _opt_int_emit
)


@dataclass(frozen=True)
class P:
    """A function or method parameter. default is a C++ expression (REQUIRED if it cannot be omitted)."""

    name: str
    kind: Kind
    default: str | None = REQUIRED
    kwonly: bool = False  # keyword-only parameter (after `*`)
    none_error: str | None = None


@dataclass(frozen=True)
class FuncSpec:
    path: str  # standard-library path for functions/constructors; method name for methods
    params: tuple[P, ...]
    returns: Type | Callable[[dict[str, Type]], Type]
    cpp: str
    check: (
        Callable[
            [Any, dict[str, ast.expr], dict[str, Type], ast.Call, Any],
            Type | None,
        ]
        | None
    ) = None  # returning a Type sets the result type
    receiver: Type | None = None  # receiver type of a method
    lib: str = ""  # declaring library name (records used libraries)
    rest: "P | None" = None  # variadic positional argument (`*args`); in cpp use {*}, all joined by commas
    build: Callable[[dict[str, str]], str] | None = (
        None  # builds the expression from argument C++ code (by name) when the cpp format is insufficient
    )

    callable_type: TFunc | None = None
    repr_params: tuple[str, ...] = ()  # arguments formatted with Repr/ToStr
    # C++ format used when a starred sequence supplies the variadic arguments.
    # The sequence is passed as the first variadic argument (`{*}`).
    rest_sequence: str | None = None


@dataclass(frozen=True)
class AttrSpec:
    returns: Type
    cpp: str


@dataclass(frozen=True)
class OpSpec:
    left: Any  # a type, or "int" (int and bool)
    right: Any
    returns: Type
    cpp: str


def _kinds(spec: FuncSpec, args: dict[str, Any]) -> dict[str, Kind]:
    """Argument name -> kind (variadic positional arguments are `*0`, `*1`, ...)."""
    kinds = {p.name: p.kind for p in spec.params}
    if spec.rest is not None:
        for name in args:
            if name.startswith("*"):
                kinds[name] = spec.rest.kind
    return kinds


class Registry:
    def __init__(self) -> None:
        self.types: set[Type] = set()
        self.modules: list[str] = []  # module names added to SUPPORTED_MODULES
        self.module_paths: set[str] = (
            set()
        )  # names whose attribute chains resolve as paths (e.g. "datetime.date")
        self.funcs: dict[str, FuncSpec] = {}
        self.union_checked_modules: set[str] = set()
        self.methods: dict[tuple[Type, str], FuncSpec] = {}
        self.attrs: dict[tuple[Type, str], AttrSpec] = {}
        self.binops: list[tuple[str, OpSpec]] = []
        self.unaries: dict[tuple[str, Type], OpSpec] = {}
        self.formattable_types: set[Type] = set()
        self.iterables: dict[
            Type, Type
        ] = {}  # iterable library type -> element type when iterated (rt::AsList makes a list in C++)
        self.runtime: dict[
            str, tuple[str, ...]
        ] = {}  # library -> runtime files emitted when that library is used
        self.current = ""  # library currently being registered
        self.consts: dict[
            str, tuple[Type, str]
        ] = {}  # constants: path -> (type, C++ expression)
        self.unary_names: set[str] = (
            set()
        )  # operation/function names registered as unary
        self.union_types: set[Type] = set()
        self.numeric_types: set[Type] = (
            set()
        )  # types treated as numbers in sum/join (alongside int and float)
        self.value_func_lib: dict[
            str, str
        ] = {}  # functions usable as values -> declaring library
        self.value_funcs: dict[
            str, tuple[Type, str]
        ] = {}  # one-argument functions usable as values (e.g. map(Fraction, xs)): path -> (return type, C++ expression)

    # ------------------------------------------------------------ registration
    def module(
        self,
        name: str,
        *paths: str,
        runtime: tuple[str, ...] = (),
        checks_unions: bool = False,
    ) -> None:
        """Begin a library declaration.

        runtime lists runtime files emitted when used (names from runtime/ORDER).
        Files listed here are not selected by generated C++ names; they are selected only when this library's functions/methods are used.
        checks_unions delegates union validation to each function's parameter kinds.
        """
        self.current = name
        if checks_unions:
            self.union_checked_modules.add(name)
        self.runtime[name] = tuple(runtime)
        if name not in self.modules:
            self.modules.append(name)
        self.module_paths.add(name)
        self.module_paths.update(paths)

    def opaque_type(
        self, name: str, cpp: str, *, unionable: bool = False
    ) -> TOpaque:
        t = TOpaque(name, cpp)
        self.register_type(t, unionable=unionable)
        return t

    def slice_type(self) -> TOpaque | None:
        """The built-in slice object type (libs/slice_lib.py)."""
        return next(
            (
                t
                for t in self.types
                if isinstance(t, TOpaque) and t.name == "slice"
            ),
            None,
        )

    def func(
        self,
        path: str,
        params: list[P],
        returns: Type | Callable[[dict[str, Type]], Type],
        cpp: str,
        check: Callable | None = None,
        build: Callable[[dict[str, str]], str] | None = None,
        rest: P | None = None,
        callable_params: tuple[Type, ...] | None = None,
        repr_params: tuple[str, ...] = (),
        rest_sequence: str | None = None,
    ) -> None:
        callable_type = None
        if callable_params is not None:
            assert isinstance(returns, Type)
            callable_type = TFunc(frozenset(), callable_params, returns)
        self.funcs[path] = FuncSpec(
            path,
            tuple(params),
            returns,
            cpp,
            check,
            None,
            self.current,
            rest,
            build,
            callable_type,
            repr_params=repr_params,
            rest_sequence=rest_sequence,
        )

    def method(
        self,
        recv: Type,
        name: str,
        params: list[P],
        returns: Type | Callable[[dict[str, Type]], Type],
        cpp: str,
        check: Callable | None = None,
        build: Callable[[dict[str, str]], str] | None = None,
        rest: P | None = None,
        repr_params: tuple[str, ...] = (),
    ) -> None:
        self.methods[(recv, name)] = FuncSpec(
            name,
            tuple(params),
            returns,
            cpp,
            check,
            recv,
            self.current,
            rest,
            build,
            callable_type=None,
            repr_params=repr_params,
        )

    def attr(self, recv: Type, name: str, returns: Type, cpp: str) -> None:
        self.attrs[(recv, name)] = AttrSpec(returns, cpp)

    def binop(
        self, left: Any, op: str, right: Any, returns: Type, cpp: str
    ) -> None:
        self.binops.append((op, OpSpec(left, right, returns, cpp)))

    def unary(self, op: str, t: Type, returns: Type, cpp: str) -> None:
        self.unaries[(op, t)] = OpSpec(t, None, returns, cpp)
        self.unary_names.add(op)

    def register_type(
        self, t: Type, numeric: bool = False, *, unionable: bool = False
    ) -> None:
        """Register a type that has a constant in types.py (used by join rules, etc.) as a library type."""
        self.types.add(t)
        if unionable:
            self.union_types.add(t)
        if numeric:
            self.numeric_types.add(t)

    def const(self, path: str, t: Type, cpp: str) -> None:
        self.consts[path] = (t, cpp)

    def func_value(self, path: str, returns: Type, cpp: str) -> None:
        self.value_funcs[path] = (returns, cpp)
        self.value_func_lib[path] = self.current

    def iterable(self, t: Type, elem: Type) -> None:
        self.iterables[t] = elem

    def formattable(self, *types: Type) -> None:
        self.formattable_types.update(types)

    # ------------------------------------------------------------ queries
    def runtime_files(self) -> frozenset[str]:
        """Runtime files selected by declarations (not selected by name)."""
        return frozenset(f for files in self.runtime.values() for f in files)

    def runtime_for(self, libs: set[str] | frozenset[str]) -> list[str]:
        """Runtime files emitted by the used libraries."""
        return sorted({f for lib in libs for f in self.runtime.get(lib, ())})

    def getitem_call(self, e: ast.Subscript) -> ast.Call:
        """An AST treating `obj[key]` as `obj.__getitem__(key)` so typing and emission share the method path."""
        cached = getattr(e, "_getitem_call", None)
        if cached is None:
            attr = ast.Attribute(
                value=e.value, attr="__getitem__", ctx=ast.Load()
            )
            cached = ast.Call(func=attr, args=[e.slice], keywords=[])
            ast.copy_location(attr, e)
            ast.copy_location(cached, e)
            e._getitem_call = cached  # type: ignore[attr-defined]
        return cached

    def is_numeric(self, t: Type) -> bool:
        return t in self.numeric_types

    def is_opaque(self, t: Type) -> bool:
        return t in self.types

    def involves(self, *types: Type) -> bool:
        return any(t in self.types for t in types)

    @staticmethod
    def _match(pattern: Any, t: Type) -> bool:
        return is_intlike(t) if pattern == "int" else t == pattern

    def find_binop(self, op: str, lt: Type, rt: Type) -> OpSpec | None:
        for o, spec in self.binops:
            if (
                o == op
                and self._match(spec.left, lt)
                and self._match(spec.right, rt)
            ):
                return spec
        return None

    # ------------------------------------------------------------ typing (from Infer)
    def bind(
        self,
        spec: FuncSpec,
        e: ast.Call,
        positional_args: list[ast.expr] | None = None,
    ) -> dict[str, ast.expr]:
        """Group positional and keyword arguments by name (checking counts, duplicates, and required arguments)."""
        what = (
            spec.path
            if spec.receiver is None
            else f"{spec.receiver}.{spec.path}"
        )
        positional_exprs = (
            list(e.args) if positional_args is None else positional_args
        )
        if any(isinstance(a, ast.Starred) for a in positional_exprs) or any(
            k.arg is None for k in e.keywords
        ):
            raise CompileError(
                f"{what} does not support starred arguments", e.lineno
            )
        names = [p.name for p in spec.params]
        positional = [p.name for p in spec.params if not p.kwonly]
        if len(positional_exprs) > len(positional) and spec.rest is None:
            raise CompileError(
                f"{what} takes at most {len(positional)} positional arguments",
                e.lineno,
            )
        args: dict[str, ast.expr] = dict(zip(positional, positional_exprs))
        for i, a in enumerate(positional_exprs[len(positional) :]):
            args[f"*{i}"] = a  # variadic positional argument
        for k in e.keywords:
            if k.arg not in names or k.arg in args:
                raise CompileError(
                    f"keyword {k.arg} for {what} is unsupported or duplicated",
                    e.lineno,
                )
            args[k.arg] = k.value  # type: ignore[index]
        for p in spec.params:
            if p.default is REQUIRED and p.name not in args:
                raise CompileError(
                    f"{what} requires argument {p.name}", e.lineno
                )
        return args

    def expand_star_args(
        self,
        infer: "Infer",
        spec: FuncSpec,
        e: ast.Call,
        scope: "Scope",
    ) -> list[ast.expr]:
        """Expand a starred positional argument once, before parameter binding."""
        args = list(e.args)
        if not any(isinstance(a, ast.Starred) for a in args):
            return args
        what = (
            spec.path
            if spec.receiver is None
            else f"{spec.receiver}.{spec.path}"
        )
        if spec.build is not None or spec.check is not None:
            raise CompileError(
                f"{what} does not support starred arguments", e.lineno
            )
        if not isinstance(args[-1], ast.Starred) or any(
            isinstance(a, ast.Starred) for a in args[:-1]
        ):
            raise CompileError(
                "starred arguments are supported only as the last positional argument",
                e.lineno,
            )
        star = args[-1]
        assert isinstance(star, ast.Starred)
        val = star.value
        prefix = args[:-1]
        st = unopt(infer.ty(val, scope))

        def synth(node: ast.expr) -> ast.expr:
            ast.copy_location(node, e)
            ast.fix_missing_locations(node)
            return node

        def const(v: int) -> ast.expr:
            return synth(ast.Constant(value=v))

        def subscript(base: ast.expr, i: int) -> ast.expr:
            return synth(
                ast.Subscript(value=base, slice=const(i), ctx=ast.Load())
            )

        if isinstance(st, TTuple):
            infer.star_seq_nodes.pop(id(e), None)
            infer.star_arg_counts.pop(id(e), None)
            return prefix + [subscript(val, i) for i in range(len(st.elems))]
        if not (isinstance(st, (TList, TVTuple, TIter)) or st == BOTTOM):
            raise CompileError(
                f"starred arguments support only lists and tuples ({st})",
                e.lineno,
            )
        seq: ast.expr = val
        if isinstance(st, TIter):
            seq = synth(
                ast.Call(
                    func=synth(ast.Name(id="list", ctx=ast.Load())),
                    args=[val],
                    keywords=[],
                )
            )
            infer.star_seq_nodes[id(e)] = seq
        else:
            infer.star_seq_nodes.pop(id(e), None)
        positional = [p for p in spec.params if not p.kwonly]
        n_pos = len(positional)
        need = max(n_pos - len(prefix), 0)
        if any(
            p.default is not REQUIRED for p in positional[len(prefix) : n_pos]
        ):
            raise CompileError(
                "a starred argument followed by a parameter with a default is not supported",
                e.lineno,
            )
        if spec.rest is None:
            infer.star_arg_counts[id(e)] = (need, True)
            return prefix + [subscript(seq, j) for j in range(need)]
        if spec.rest_sequence is None:
            raise CompileError(
                f"starred arguments for the variadic arguments of {what} are not supported",
                e.lineno,
            )
        tail = seq
        if need:
            tail = synth(
                ast.Subscript(
                    value=seq,
                    slice=synth(
                        ast.Slice(lower=const(need), upper=None, step=None)
                    ),
                    ctx=ast.Load(),
                )
            )
        rest = synth(
            ast.List(
                elts=[synth(ast.Starred(value=tail, ctx=ast.Load()))],
                ctx=ast.Load(),
            )
        )
        rest._rest_sequence = True  # type: ignore[attr-defined]
        infer.star_arg_counts[id(e)] = (need, False)
        return (
            prefix[:n_pos]
            + [subscript(seq, j) for j in range(need)]
            + [rest]
            + prefix[n_pos:]
        )

    def type_call(
        self, infer: "Infer", spec: FuncSpec, e: ast.Call, scope: "Scope"
    ) -> Type:
        what = (
            spec.path
            if spec.receiver is None
            else f"{spec.receiver}.{spec.path}"
        )
        positional = self.expand_star_args(infer, spec, e, scope)
        if any(isinstance(a, ast.Starred) for a in e.args):
            infer.bound[id(e)] = positional
        args = self.bind(spec, e, positional)
        infer.used_libs.add(spec.lib)
        types: dict[str, Type] = {}
        kinds = _kinds(spec, args)
        for name, a in args.items():
            kind = kinds[name]
            if getattr(a, "_rest_sequence", False):
                t = infer.tyv(a, scope)
                types[name] = t
                elem = t.elem if isinstance(t, TList) else BOTTOM
                if isinstance(elem, TUnion):
                    raise CompileError(
                        f"starred argument of {what} has union elements ({elem})",
                        e.lineno,
                    )
                if elem != BOTTOM and not kind.accepts(elem):
                    raise CompileError(
                        f"argument {name} of {what} must be {kind.name} ({elem} was passed)",
                        e.lineno,
                    )
                continue
            if kind.natives and infer.native_path(a, scope) in kind.natives:
                continue  # e.g. sys.stdout (no type)
            t = infer.tyv(a, scope)
            types[name] = t
            ok = t == BOTTOM or kind.accepts(t)
            if (
                not ok
                and t != BOTTOM
                and isinstance(t, TUnion)
                and kind.union_error is not None
            ):
                ok = any(kind.accepts(arm) for arm in union_arms(t))
            if not ok:
                raise CompileError(
                    f"argument {name} of {what} must be {kind.name} ({t} was passed)",
                    e.lineno,
                )
        if spec.check is not None:
            override = spec.check(infer, args, types, e, scope)
            if (
                override is not None
            ):  # check decides the result type (e.g. from a pattern string)
                return override
        return spec.returns(types) if callable(spec.returns) else spec.returns

    def binop_type(self, op: str, lt: Type, rt: Type) -> Type | None:
        spec = self.find_binop(op, lt, rt)
        return spec.returns if spec is not None else None

    # ------------------------------------------------------------ C++ generation (from CodeGen)
    def emit_call(
        self,
        gen: "CodeGen",
        spec: FuncSpec,
        e: ast.Call,
        receiver: ast.expr | None = None,
        expected: Type | None = None,
    ) -> str:
        plan = gen.analysis.calls.get(e)
        positional = (
            list(plan.bound)
            if plan is not None and plan.bound is not None
            else None
        )
        args = self.bind(
            spec, e, positional
        )  # same binding as typing (source order: positional, variadic `*0`..., keywords)
        for name in spec.repr_params:
            if name in args:
                gen.note_repr(gen.type_of(args[name]))
        given = list(args)
        exprs = list(args.values())
        kinds = _kinds(spec, args)

        def arg_code(x: ast.expr, n: str) -> str:
            if getattr(x, "_rest_sequence", False):
                return gen.cg(x)
            if kinds[n].natives:
                p = gen.analysis.native_path(x, gen.scope)
                if p in kinds[n].natives:
                    return p  # type: ignore[return-value]
            t = gen.type_of(x)
            if kinds[n] in (INT_KIND, INT_FULL_KIND):
                if t == NONE:
                    return f"(static_cast<void>({gen.cg(x)}), std::optional<rt::Int>())"
                if isinstance(t, TOpt):
                    return gen.cg(x)
            return _emit_arg(gen, x, gen.cg(x), t, kinds[n])

        codes = [arg_code(x, n) for x, n in zip(exprs, given)]
        defaults = {
            p.name: p.default for p in spec.params if p.default is not REQUIRED
        }

        def build(c: list[str]) -> str:
            values: dict[str, str] = dict(defaults)  # type: ignore[arg-type]
            cs = c[1:] if receiver is not None else c
            cs = list(cs)
            prechecks = []
            params = {p.name: p for p in spec.params}
            for i, (name, expr) in enumerate(zip(given, exprs)):
                p = params.get(name)
                if (
                    p is not None
                    and p.none_error is not None
                    and kinds[name] in (INT_KIND, INT_FULL_KIND)
                    and (
                        gen.type_of(expr) == NONE
                        or isinstance(gen.type_of(expr), TOpt)
                    )
                ):
                    tmp = gen.new_tmp("arg")
                    prechecks.append(
                        f"auto {tmp} = {cs[i]}; (void){gen.unwrap(tmp, 'TypeError', p.none_error)};"
                    )
                    cs[i] = tmp
            for i, (name, expr) in enumerate(zip(given, exprs)):
                if kinds[name] in (INT_KIND, INT_FULL_KIND):
                    typ = gen.type_of(expr)
                    if typ == NONE or isinstance(typ, TOpt):
                        value = gen.unwrap(
                            cs[i],
                            "TypeError",
                            "'NoneType' object cannot be interpreted as an integer",
                        )
                        cs[i] = _emit_arg(
                            gen,
                            expr,
                            value,
                            INT if typ == NONE else unopt(typ),
                            kinds[name],
                        )
            values.update(zip(given, cs))
            values["*"] = ", ".join(
                v for n, v in zip(given, cs) if n.startswith("*")
            )
            if receiver is not None:
                values["self"] = c[0]
            rest_sequence = any(
                getattr(x, "_rest_sequence", False) for x in exprs
            )
            cpp = spec.cpp
            if rest_sequence:
                if spec.rest_sequence is None:
                    raise CompileError(
                        "internal error: missing variadic sequence format",
                        e.lineno,
                    )
                cpp = spec.rest_sequence
            if (
                "{result_ctype}" in cpp
            ):  # C++ result type (e.g. findall's list[str] vs list[tuple])
                # An empty container with undecided element types (e.g. Queue()) is filled from the destination type (expected)
                values["result_ctype"] = gen.ct(
                    gen.resolve_type(gen.type_of(e), expected, e),
                    e,
                    ": return value",
                )
            result = (
                spec.build(values)
                if spec.build is not None
                else cpp.format(**values)
            )
            if prechecks:
                return (
                    "([&]() { "
                    + " ".join(prechecks)
                    + f" return {result}; }})()"
                )
            return result

        if receiver is not None:
            # An Optional receiver is checked non-None and unwrapped (AttributeError on None)
            recv = (
                gen.recv_code(e.func)
                if isinstance(e.func, ast.Attribute)
                else gen.cg(receiver)
            )
            return gen.ordered([receiver] + exprs, [recv] + codes, build)
        return gen.ordered(exprs, codes, build)

    def emit_attr(
        self, gen: "CodeGen", spec: AttrSpec, obj: ast.expr, attr: str = ""
    ) -> str:
        code = gen.cg(obj)
        if isinstance(
            gen.type_of(obj), TOpt
        ):  # Optional receiver raises AttributeError on None
            code = gen.unwrap(
                code,
                "AttributeError",
                f"'NoneType' object has no attribute '{attr}'",
            )
        return spec.cpp.format(self=code)

    def emit_binop(
        self, gen: "CodeGen", op: str, left: str, lt: Type, right: str, rt: Type
    ) -> str:
        spec = self.find_binop(op, lt, rt)
        assert spec is not None
        lc = gen.as_int(left, lt) if is_intlike(lt) else left
        rc = gen.as_int(right, rt) if is_intlike(rt) else right
        return spec.cpp.format(l=lc, r=rc)

    def emit_unary(self, op: str, x: str, t: Type) -> str:
        return self.unaries[(op, t)].cpp.format(x=x)


LIBS = Registry()

# Numbers (int, float, bool, and library types convertible to float); convert to double
NUM_KIND = Kind(
    "number",
    lambda t: is_numeric(t) or ("float", t) in LIBS.unaries,
    lambda gen, e, code, t: gen.as_double(code),
    union_error=_num_union_error,
)


def _emit_arg(
    gen: "CodeGen", x: ast.expr, code: str, t: Type, kind: Kind
) -> str:
    """Apply the parameter conversion after any optional argument is unwrapped."""
    from ..codegen import cpp_str

    error = kind.union_error
    if not isinstance(t, TUnion) or error is None:
        return kind.emit(gen, x, code, t)
    result = (
        "double"
        if kind is NUM_KIND
        else "rt::Int"
        if kind is INT_FULL_KIND
        else "int64_t"
    )

    def convert(arm: Type, value: str) -> str:
        if not kind.accepts(arm):
            return (
                f'(rt::Fatal("TypeError", {cpp_str(error(arm))}), {result}{{}})'
            )
        if kind is INT_KIND and arm == BOOL:
            return f"static_cast<int64_t>({value})"
        return kind.emit(gen, x, value, arm)

    return gen.visit_union(code, t, result, convert)
