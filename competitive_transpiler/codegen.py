"""Emit C++ using sealed expression types and call plans."""

from __future__ import annotations

import ast
from collections.abc import Callable

from .analysis import AnalysisResult, CallPlan, UserFunction
from .ast_utils import is_main_guard
from .builtin_ops import UNARY_CONVERSIONS
from .calls import (
    BUILTIN,
    CLASS,
    EXCEPTION,
    NATIVE,
    OPEN_STDIN,
    SUPER,
    USER,
    VALUE,
)
from .classes import SYMBOLS, ClassCodegen, ClassInfo
from .comparison_usage import (
    COMPARISON_GROUPS,
    EQUALITY,
    ORDERING,
    ComparisonUsage,
)
from .cpp_tokens import Bindings, scan
from .errors import CompileError, Diagnostics
from .flow import compatible, emitted, mismatch
from .golf import golf_stream
from .inference_model import FuncInfo, Scope, Var
from .join_builder import plan_join_builders
from .libs import LIBS
from .libs.memoryview_lib import MEMORYVIEW
from .libs.sys_lib import (
    BINARY_STREAM,
    STDIO_METHOD_RECEIVERS,
    STREAM_SLOTS,
    TEXT_STREAM,
)
from .optional import BUILTIN_NONE_MESSAGES, OptGen
from .order import OrderPlan
from .representation import Representation
from .runtime_lib import clean_runtime, runtime_text, select
from .scopes import count_binds
from .stdlib import (
    COPYFUNCS,
    CTORS,
    GENERIC,
    ITERTOOLS,
    OS_GETENV,
    SORTED_SLICE_FUNCS,
    qualified_builtin,
)
from .stream_types import is_text_stream_type, supports_text_stream_identity
from .strings import StrGen, is_none, is_str_maketrans
from .types import (
    BOOL,
    BOTTOM,
    BYTES,
    CLASS_REF,
    COMPLEX,
    EXC,
    FLOAT,
    FRACTION,
    INT,
    NONE,
    STR,
    JoinError,
    TArray,
    TClass,
    TDeque,
    TDict,
    TFrozenSet,
    TFunc,
    TIter,
    TList,
    TOpaque,
    TOpt,
    TQueue,
    TRange,
    TRangeFunc,
    TSet,
    TTuple,
    TUnion,
    TVTuple,
    Type,
    ctype,
    eq_family,
    fill_default,
    fill_holes,
    is_complete,
    is_intlike,
    is_subclass,
    join,
    match_union_arm,
    union_arms,
    union_of,
    unopt,
)

CPP_RESERVED = {
    "alignas",
    "alignof",
    "and",
    "and_eq",
    "asm",
    "auto",
    "bitand",
    "bitor",
    "bool",
    "break",
    "case",
    "catch",
    "char",
    "class",
    "compl",
    "const",
    "constexpr",
    "continue",
    "decltype",
    "default",
    "delete",
    "do",
    "double",
    "else",
    "enum",
    "explicit",
    "export",
    "extern",
    "false",
    "float",
    "for",
    "friend",
    "goto",
    "if",
    "inline",
    "int",
    "long",
    "mutable",
    "namespace",
    "new",
    "noexcept",
    "not",
    "not_eq",
    "nullptr",
    "operator",
    "or",
    "or_eq",
    "private",
    "protected",
    "public",
    "register",
    "return",
    "short",
    "signed",
    "sizeof",
    "static",
    "struct",
    "switch",
    "template",
    "this",
    "throw",
    "true",
    "try",
    "typedef",
    "typeid",
    "typename",
    "union",
    "unsigned",
    "using",
    "virtual",
    "void",
    "volatile",
    "while",
    "xor",
    "xor_eq",
    "main",
    "rt",
    "user",
    "int64_t",
    "int32_t",
    "uint64_t",
    "size_t",
    "std",
    "stdin",
    "stdout",
    "stderr",
    "EOF",
    "NULL",
    "errno",
    "assert",
    "CHAR_BIT",
    "MB_LEN_MAX",
    *{
        f"{kind}_{limit}"
        for kind in (
            "CHAR",
            "SCHAR",
            "UCHAR",
            "SHRT",
            "USHRT",
            "INT",
            "UINT",
            "LONG",
            "ULONG",
            "LLONG",
            "ULLONG",
            "SIZE",
            "PTRDIFF",
            "INTPTR",
            "UINTPTR",
            "INTMAX",
            "UINTMAX",
        )
        for limit in ("MIN", "MAX")
    },
    *{
        f"{kind}{bits}_{suffix}"
        for kind in ("INT", "UINT")
        for bits in (8, 16, 32, 64)
        for suffix in ("MIN", "MAX", "C")
    },
}

# str method name -> runtime function name


def mangle(name: str) -> str:
    if (
        name in CPP_RESERVED
        or name.startswith("py_")
        or name.startswith("__")
        or name.startswith("_py")
    ):
        return name + "_"
    return name


def cpp_str(s: str) -> str:
    out = []
    data = s.encode("utf-8")
    for b in data:
        c = chr(b)
        if c == '"':
            out.append('\\"')
        elif c == "\\":
            out.append("\\\\")
        elif c == "?":
            out.append("\\?")
        elif c == "\n":
            out.append("\\n")
        elif c == "\r":
            out.append("\\r")
        elif c == "\t":
            out.append("\\t")
        elif 0x20 <= b < 0x7F:
            out.append(c)
        else:
            out.append("\\%03o" % b)
    return f'rt::Str("{"".join(out)}", {len(data)})'


_CONTAINER_PREFIXES = (
    (TList, "List"),
    (TDict, "Dict"),
    (TTuple, "Tuple"),
    (TVTuple, "VTuple"),
    (TFrozenSet, "FrozenSet"),
    (TSet, "Set"),
    (TDeque, "Deque"),
    (TRange, "Range"),
    (TIter, "Iter"),
)


def container_prefix(t: Type) -> str:
    """The runtime function prefix for a container type (List, Dict, Str, ...)."""
    while isinstance(t, TOpt):
        t = t.inner
    if t in (STR, BYTES):
        return "Str"  # bytes derives from std::string and shares the Str operations
    for kind, prefix in _CONTAINER_PREFIXES:
        if isinstance(t, kind):
            return prefix
    raise TypeError(f"{t} has no runtime container prefix")


_CONVERSION_PREFIXES = (
    (INT, "Int"),
    (BOOL, "Bool"),
    (FLOAT, "Float"),
    (STR, "Str"),
    (BYTES, "Bytes"),
    (FRACTION, "Fraction"),
)


def conversion_name(t: Type, target: str) -> str:
    """The runtime conversion function for a known source type, or the generic name."""
    suffix = "To" + target.capitalize()
    while isinstance(t, TOpt):
        t = t.inner
    if isinstance(t, TUnion) and target == "int":
        return "UnionToInt"
    for kind, prefix in _CONVERSION_PREFIXES:
        if t == kind:
            return prefix + suffix
    return suffix


_REPR_FILES = frozenset(
    {
        "exception_detail",
        "float_str",
        "repr_complex",
        "repr_tuple",
        "repr_vtuple",
        "repr_list",
        "repr_dict",
        "repr_set",
    }
)


def repr_files(t: Type | None) -> set[str]:
    """Runtime string-conversion files needed to format a value of type t."""
    if t is None:
        return set(_REPR_FILES)
    out: set[str] = set()
    seen: set[int] = set()

    def walk(value: Type) -> None:
        if id(value) in seen:
            return
        seen.add(id(value))
        # Empty iterables can leave a type unresolved until C++ deduction.
        if value == BOTTOM:
            out.update(_REPR_FILES)
        elif value == EXC:
            out.add("exception_detail")
        elif value == FLOAT:
            out.add("float_str")
        elif value == COMPLEX:
            out.add("repr_complex")
        elif isinstance(value, TOpt):
            walk(value.inner)
        elif isinstance(value, TUnion):
            for arm in value.arms:
                walk(arm)
        elif isinstance(value, TFrozenSet):
            walk(value.elem)
        elif isinstance(value, TSet):
            out.add("repr_set")
            walk(value.elem)
        elif isinstance(value, TList):
            out.add("repr_list")
            walk(value.elem)
        elif isinstance(value, TDict):
            out.add("repr_dict")
            walk(value.key)
            walk(value.val)
        elif isinstance(value, TTuple):
            out.add("repr_tuple")
            for elem in value.elems:
                walk(elem)
        elif isinstance(value, TVTuple):
            out.add("repr_vtuple")
            walk(value.elem)
        elif isinstance(value, TDeque):
            walk(value.elem)

    walk(t)
    return out


def exception_key_type(t: Type) -> bool:
    """Whether a dict/set key needs the full exception argument conversion."""
    while isinstance(t, TOpt):
        t = t.inner
    return isinstance(t, TUnion)


# Methods that store an argument value as-is (keeping Optional)
STORING_METHODS = {
    "append",
    "appendleft",
    "add",
    "remove",
    "discard",
    "index",
    "count",
    "insert",
    "setdefault",
    "get",
    "pop",
    "push",
}


class Emitter:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.level = 0

    def emit(self, s: str) -> None:
        self.lines.append("  " * self.level + s)


class CodeGen(ClassCodegen, StrGen, OptGen):
    def __init__(
        self,
        analysis: AnalysisResult,
        diag: Diagnostics,
        bigint: bool = False,
        bounds_check: bool = False,
        compact: bool = False,
    ):
        self.bigint = bigint
        self.bounds_check = bounds_check
        self.compact = compact
        self.analysis = analysis
        # Generator handles can escape through aliases. Keep the coroutine ABI
        # when a caller may resume one with a value rather than next().
        self.uses_send = any(
            isinstance(n, ast.Attribute) and n.attr == "send"
            for n in ast.walk(analysis.tree)
        )
        self.representation = Representation.for_functions(analysis.func_order)
        self.diag = diag
        self.em = Emitter()
        self.scope: Scope = analysis.module_scope
        self.cur_func: FuncInfo | None = None
        self.nested_names: dict[
            int, str
        ] = {}  # nested function (id) -> C++ name
        self.const_globals: dict[
            int, tuple[int | float, ast.expr]
        ] = {}  # global made constant (Var id) -> (value, assignment RHS)
        self.const_assigns: set[int] = (
            set()
        )  # assignment statements (ids) for constant globals; not emitted in the module body
        self.const_ref_vars: dict[
            int, int
        ] = {}  # local assigned once from a temporary (Var id) -> assignment id
        self.in_handler = (
            0  # nesting depth of except bodies (for checking bare raise)
        )
        self.break_flags: list[
            str | None
        ] = []  # per outer loop, the variable recording break (None without else)
        self.tmp = 0
        self.bindings = Bindings()
        self.expr_overrides: dict[int, str] = {}
        # Literal and conditional emitters can fill holes from the expected
        # type. Consume the actual emitted type before wrapping it in a union.
        self.resolved_types: dict[int, Type] = {}
        self.join_plans = plan_join_builders(analysis)
        self.line_views: dict[ast.expr, str] = {}
        self.repr_files: set[str] = set()
        self.comparisons = ComparisonUsage()
        self.needs_system_exit = False
        self.needs_exception_detail = False

    # ------------------------------------------------------------ helpers
    def new_tmp(self, prefix: str = "t") -> str:
        self.tmp += 1
        return self.bindings.mark(f"_py_{prefix}{self.tmp}", "tmp", self.tmp)

    def note_repr(self, t: Type | None) -> None:
        """Record the string-conversion runtime files needed for a value type."""
        self.repr_files |= repr_files(t)

    def note_key_repr(self, container: Type, value: Type | None = None) -> None:
        """Record string conversions used by a missing-key exception."""
        if isinstance(container, TDict):
            self.note_repr(container.key)
            if exception_key_type(container.key):
                self.needs_exception_detail = True
        elif isinstance(container, TSet):
            self.note_repr(container.elem)
            if exception_key_type(container.elem):
                self.needs_exception_detail = True
        if value is not None:
            self.note_repr(value)
            if exception_key_type(value):
                self.needs_exception_detail = True

    def note_system_exit(self) -> None:
        """Record that the generated code can raise or report SystemExit."""
        self.needs_system_exit = True

    def type_of(self, e: ast.expr) -> Type:
        t = self.analysis.expr_types.get(id(e))
        if t is None:
            if isinstance(e, ast.Name):
                load = self.analysis.loads.get(e)
                if load is not None:
                    return load[1]
                v = self.analysis.var_of(e, self.scope)
                if v is not None:
                    return v.ty
            raise CompileError(
                "internal error: the expression type was not recorded",
                getattr(e, "lineno", None),
            )
        return t

    def fill(
        self, t: Type, node: ast.AST | None = None, what: str = ""
    ) -> Type:
        """Fill undecided types; an empty container with no observed element is assumed to hold int."""
        t = self.analysis.resolve_funcs(t)
        if is_complete(t):
            return t
        d = fill_default(t)
        if d is None:
            raise CompileError(
                f"cannot determine the type{what} (a variable is never assigned, or the expression has no "
                f"type; add a type annotation, e.g. x: list[int] = [])",
                getattr(node, "lineno", None),
            )
        self.diag.warn(
            f"the element type of an empty container is unknown; assuming int{what} "
            "(behavior is unchanged unless elements are added)",
            getattr(node, "lineno", None),
        )
        return d

    def ct(self, t: Type, node: ast.AST | None = None, what: str = "") -> str:
        return ctype(self.fill(t, node, what))

    @staticmethod
    def settled(t: Type) -> Type:
        """The type whose C++ form is emitted for t: undecided container elements are assumed int."""
        filled = fill_default(t)
        return t if filled is None else filled

    # ------------------------------------------------------------ global constants
    CONST_BINOPS = (
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.FloorDiv,
        ast.Mod,
        ast.Pow,
        ast.LShift,
        ast.RShift,
    )

    def const_value(self, e: ast.expr) -> int | float | None:
        """The value of an expression made only of literals. Integers must fit in 64 bits at every step (`10 ** 9 + 7`, `1 << 60`). For floats, only a literal and its sign."""
        if isinstance(e, ast.Constant) and (
            type(e.value) is int or type(e.value) is float
        ):
            v = e.value
        elif isinstance(e, ast.UnaryOp) and isinstance(
            e.op, (ast.USub, ast.UAdd)
        ):
            x = self.const_value(e.operand)
            if x is None:
                return None
            v = -x if isinstance(e.op, ast.USub) else x
        elif isinstance(e, ast.BinOp) and isinstance(e.op, self.CONST_BINOPS):
            a, b = self.const_value(e.left), self.const_value(e.right)
            if type(a) is not int or type(b) is not int:
                return None
            op = e.op
            if isinstance(op, (ast.Pow, ast.LShift)) and not 0 <= b <= 64:
                return None
            if isinstance(op, ast.RShift) and b < 0:
                return None
            if isinstance(op, (ast.FloorDiv, ast.Mod)) and b == 0:
                return None
            v = (
                a + b
                if isinstance(op, ast.Add)
                else a - b
                if isinstance(op, ast.Sub)
                else a * b
                if isinstance(op, ast.Mult)
                else a // b
                if isinstance(op, ast.FloorDiv)
                else a % b
                if isinstance(op, ast.Mod)
                else a**b
                if isinstance(op, ast.Pow)
                else a << b
                if isinstance(op, ast.LShift)
                else a >> b
            )
        else:
            return None
        if type(v) is int and not -(1 << 63) < v < (1 << 63):
            return None  # out-of-range values and INT64_MIN (not writable with INT64_C) are computed at runtime
        return v

    def const_int_of(self, e: ast.expr) -> int | None:
        """The value if this is an integer constant (a literal-only expression or a global made constant), excluding INT64_MIN."""
        v = self.const_value(e)
        if (
            type(v) is not int
            and isinstance(e, ast.Name)
            and self.analysis.var_of(e, self.scope) is not None
        ):
            c = self.const_globals.get(id(self.lookup(e)))
            if c is not None:
                v = c[0]
        if type(v) is int and -(1 << 63) < v < (1 << 63):
            return v
        return None

    def find_const_globals(self) -> None:
        """Find globals assigned exactly once at module level as `name = constant expression` with no other binding of the name."""
        inf = self.analysis
        counts: dict[str, int] = {}
        blocked: set[str] = (
            set()
        )  # names bound by other constructs (parameters, functions, classes, imports, global, etc.)
        for n in ast.walk(inf.tree):
            if isinstance(n, ast.Name) and isinstance(
                n.ctx, (ast.Store, ast.Del)
            ):
                counts[n.id] = counts.get(n.id, 0) + 1
            elif isinstance(n, ast.arg):
                blocked.add(n.arg)
            elif isinstance(n, (ast.Global, ast.Nonlocal)):
                blocked.update(n.names)
            elif isinstance(
                n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
            ):
                blocked.add(n.name)
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                blocked.update(
                    (a.asname or a.name).split(".")[0] for a in n.names
                )
            elif isinstance(n, ast.ExceptHandler) and n.name:
                blocked.add(n.name)
            elif isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name:
                blocked.add(n.name)
            elif isinstance(n, ast.MatchMapping) and n.rest:
                blocked.add(n.rest)
        self.scope = inf.module_scope
        for s in inf.module_stmts:
            if not (
                isinstance(s, ast.Assign)
                and len(s.targets) == 1
                and isinstance(s.targets[0], ast.Name)
            ):
                continue
            name = s.targets[0].id
            if counts.get(name) != 1 or name in blocked:
                continue
            value = self.const_value(s.value)
            if value is None:
                continue
            v = inf.var_of(s.targets[0], inf.module_scope, True)
            if (
                v is None
                or v.kind != "global"
                or v.ty not in (INT, FLOAT)
                or (type(value) is int) != (v.ty == INT)
            ):
                continue
            self.const_globals[id(v)] = (value, s.value)
            self.const_assigns.add(id(s))

    def find_const_ref_vars(self, shared_names: set[str]) -> dict[int, int]:
        """Find locals assigned once from a temporary that are only read afterwards.

        Such a variable can be declared at its assignment as `const T&`, avoiding a
        copy of the handle or value and the hoisted default construction. The map is
        Var id -> the id of its single assignment.
        """
        out: dict[int, int] = {}
        mutating_natives = {
            "random.shuffle"
        }  # runtime functions that take a container by non-const reference

        def shallow(node: ast.AST):
            """Walk without entering nested functions, lambdas, or classes."""
            yield node
            if isinstance(
                node,
                (
                    ast.FunctionDef,
                    ast.AsyncFunctionDef,
                    ast.Lambda,
                    ast.ClassDef,
                ),
            ):
                return
            for child in ast.iter_child_nodes(node):
                yield from shallow(child)

        def loads(node: ast.AST, name: str) -> bool:
            return any(
                isinstance(n, ast.Name)
                and n.id == name
                and isinstance(n.ctx, ast.Load)
                for n in ast.walk(node)
            )

        def nested_uses(stmt: ast.stmt, name: str) -> bool:
            nodes = (
                [stmt]
                if isinstance(
                    stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
                )
                else []
            )
            nodes += [
                n
                for n in ast.walk(stmt)
                if isinstance(
                    n,
                    (
                        ast.FunctionDef,
                        ast.AsyncFunctionDef,
                        ast.Lambda,
                        ast.ClassDef,
                    ),
                )
            ]
            return any(
                any(
                    isinstance(x, ast.Name) and x.id == name
                    for x in ast.walk(n)
                )
                or any(
                    isinstance(x, (ast.Global, ast.Nonlocal))
                    and name in x.names
                    for x in ast.walk(n)
                )
                for n in nodes
            )

        def passed_to_mutating_call(
            stmt: ast.stmt, name: str, scope: Scope
        ) -> bool:
            for n in ast.walk(stmt):
                if not isinstance(n, ast.Call):
                    continue
                if not (
                    any(loads(a, name) for a in n.args)
                    or any(loads(k.value, name) for k in n.keywords)
                ):
                    continue
                try:
                    path = self.analysis.native_path(n.func, scope)
                except Exception:
                    path = None
                if path in mutating_natives:
                    return True
            return False

        safe_paths = {
            "len",
            "print",
            "repr",
            "str",
            "sorted",
            "sum",
            "min",
            "max",
            "any",
            "all",
            "enumerate",
            "zip",
            "list",
            "tuple",
            "set",
            "dict",
            "reversed",
            "abs",
            "int",
            "float",
            "bool",
            "format",
            *UNARY_CONVERSIONS,
        }

        def child_bodies(node: ast.AST):
            for field in ("body", "orelse", "finalbody"):
                items = getattr(node, field, None)
                if isinstance(items, list):
                    yield items
            for handler in getattr(node, "handlers", []) or []:
                yield handler.body
            for case in getattr(node, "cases", []) or []:
                yield case.body

        def after_statements(
            stmts: list[ast.stmt], target_id: int
        ) -> tuple[bool, list[ast.stmt]]:
            """Statements that can execute after the target (a binding inside a loop runs again)."""
            for i, s in enumerate(stmts):
                if id(s) == target_id:
                    return True, list(stmts[i + 1 :])
                if not isinstance(
                    s,
                    (
                        ast.For,
                        ast.AsyncFor,
                        ast.While,
                        ast.If,
                        ast.Try,
                        ast.With,
                        ast.AsyncWith,
                        ast.Match,
                    ),
                ):
                    continue
                for b in child_bodies(s):
                    found, inner = after_statements(b, target_id)
                    if not found:
                        continue
                    later = list(stmts[i + 1 :])
                    if isinstance(
                        s, (ast.For, ast.AsyncFor, ast.While, ast.Try)
                    ):
                        later += [x for bb in child_bodies(s) for x in bb]
                    elif inner:
                        later += inner
                    return True, later
            return False, []

        def mutates_base(
            stmt: ast.stmt, name: str, scope: Scope, skip: int | None = None
        ) -> bool:
            for n in ast.walk(stmt):
                if skip is not None and id(n) == skip:
                    continue  # the binding itself re-reads the base each iteration
                if (
                    isinstance(n, ast.Name)
                    and n.id == name
                    and isinstance(n.ctx, (ast.Store, ast.Del))
                ):
                    return True
                if isinstance(n, ast.Call):
                    if any(loads(a, name) for a in n.args) or any(
                        loads(k.value, name) for k in n.keywords
                    ):
                        try:
                            path = self.analysis.native_path(n.func, scope)
                        except Exception:
                            path = None
                        if (path or "").rsplit(".", 1)[-1] not in safe_paths:
                            return True
                    if isinstance(n.func, ast.Attribute) and loads(
                        n.func.value, name
                    ):
                        return True
                if (
                    isinstance(n, ast.Subscript)
                    and isinstance(n.ctx, (ast.Store, ast.Del))
                    and loads(n.value, name)
                ):
                    return True
                if (
                    isinstance(n, (ast.Assign, ast.AnnAssign))
                    and n.value is not None
                    and loads(n.value, name)
                ):
                    return True
                if (
                    isinstance(n, ast.Return)
                    and n.value is not None
                    and loads(n.value, name)
                ):
                    return True
                if (
                    isinstance(n, (ast.Yield, ast.YieldFrom))
                    and n.value is not None
                    and loads(n.value, name)
                ):
                    return True
            return False

        def is_rvalue(e: ast.expr) -> bool:
            if isinstance(e, ast.IfExp):
                return is_rvalue(e.body) and is_rvalue(e.orelse)
            if isinstance(e, ast.BoolOp):
                return all(is_rvalue(v) for v in e.values)
            if isinstance(e, ast.Constant):
                return isinstance(e.value, (str, bytes))
            return isinstance(
                e,
                (
                    ast.List,
                    ast.Dict,
                    ast.Set,
                    ast.Tuple,
                    ast.ListComp,
                    ast.DictComp,
                    ast.SetComp,
                    ast.Call,
                    ast.BinOp,
                    ast.UnaryOp,
                    ast.Compare,
                    ast.JoinedStr,
                ),
            )

        def ref_worthy(t: Type) -> bool:
            t = unopt(t)
            if t in (STR, BYTES):
                return True
            return isinstance(
                t, (TList, TDict, TSet, TDeque, TTuple, TVTuple, TClass, TIter)
            )

        def analyze(scope: Scope, body: list[ast.stmt], module: bool) -> None:
            blocked = {
                name
                for s in body
                for n in ast.walk(s)
                if isinstance(n, (ast.Global, ast.Nonlocal))
                for name in n.names
            }

            def consider(
                stmt: ast.Assign, block: list[ast.stmt], index: int
            ) -> None:
                if not (
                    len(stmt.targets) == 1
                    and isinstance(stmt.targets[0], ast.Name)
                ):
                    return
                target = stmt.targets[0]
                v = self.analysis.var_of(target, scope, True)
                if v is None or id(v) in out or id(v) in self.const_globals:
                    return
                if module:
                    if v.name in shared_names or v.name in blocked:
                        return
                elif v.kind != "local":
                    return
                if not is_complete(v.ty) or not ref_worthy(v.ty):
                    return

                def subscript_ok() -> bool:
                    """`x = base[i]`: safe when base is not mutated while x is alive."""
                    sub = stmt.value
                    if not isinstance(sub, ast.Subscript) or not isinstance(
                        sub.value, ast.Name
                    ):
                        return False
                    bv = self.analysis.var_of(sub.value, scope)
                    if bv is None or not isinstance(unopt(bv.ty), TList):
                        return False
                    if module:
                        if bv.name in shared_names:
                            return False
                    elif bv.kind != "local":
                        return False
                    if any(nested_uses(s, bv.name) for s in body):
                        return False
                    if (
                        len(
                            [
                                n
                                for s in body
                                for n in shallow(s)
                                if isinstance(n, ast.Name)
                                and n.id == bv.name
                                and isinstance(n.ctx, (ast.Store, ast.Del))
                            ]
                        )
                        != 1
                    ):
                        return False  # the handle must not be rebound
                    found, after = after_statements(body, id(stmt))
                    if not found:
                        return False
                    return not any(
                        mutates_base(s, bv.name, scope, id(stmt)) for s in after
                    )

                if not (is_rvalue(stmt.value) or subscript_ok()):
                    return
                if any(loads(s, v.name) for s in block[:index]) or loads(
                    stmt.value, v.name
                ):
                    return
                stores = [
                    n
                    for s in body
                    for n in shallow(s)
                    if isinstance(n, ast.Name)
                    and n.id == v.name
                    and isinstance(n.ctx, (ast.Store, ast.Del))
                ]
                defs = [
                    n
                    for s in body
                    for n in shallow(s)
                    if isinstance(n, (ast.FunctionDef, ast.ClassDef))
                    and n.name == v.name
                ]
                imports = [
                    a
                    for s in body
                    for n in shallow(s)
                    if isinstance(n, (ast.Import, ast.ImportFrom))
                    for a in n.names
                    if (a.asname or a.name).split(".")[0] == v.name
                ]
                if any(id(n) != id(target) for n in stores) or defs or imports:
                    return
                if any(nested_uses(s, v.name) for s in body):
                    return
                if any(passed_to_mutating_call(s, v.name, scope) for s in body):
                    return
                later_ids = {
                    id(n) for s in block[index + 1 :] for n in ast.walk(s)
                }
                if any(
                    isinstance(n, ast.Name)
                    and n.id == v.name
                    and isinstance(n.ctx, ast.Load)
                    and id(n) not in later_ids
                    for s in body
                    for n in ast.walk(s)
                ):
                    return  # used outside the block where it is declared
                out[id(v)] = id(stmt)

            def walk(stmts: list[ast.stmt]) -> None:
                for i, stmt in enumerate(stmts):
                    if isinstance(stmt, ast.Assign):
                        consider(stmt, stmts, i)
                    for child in child_bodies(stmt):
                        walk(child)

            walk(body)

        analyze(
            self.analysis.module_scope, list(self.analysis.module_stmts), True
        )
        for fi in self.analysis.funcs.values():
            if fi.scope is not None:
                analyze(fi.scope, fi.node.body, False)
        return out

    def cname(self, v: Var) -> str:
        if (
            v.cname in self.analysis.classes
        ):  # variable with the same name as a class: rename so it does not hide the type name (std::shared_ptr<Class>)
            name = v.cname + "_"
        else:
            name = mangle(v.cname)
        return self.bindings.mark(name, "var", id(v))

    def lookup(self, node: ast.Name, store: bool = False) -> Var:
        """The variable a Name node refers to (variable splitting may make the same name differ by position)."""
        v = self.analysis.var_of(node, self.scope, store)
        if v is None:
            raise CompileError(
                f"cannot resolve name {node.id}", getattr(node, "lineno", None)
            )
        return v

    def capture(self, fn) -> str:
        saved = self.em
        self.em = Emitter()
        try:
            fn()
            return "\n".join(self.em.lines)
        finally:
            self.em = saved

    def ordered(self, exprs: list[ast.expr], codes: list[str], build) -> str:
        """Evaluate expressions in Python's left-to-right order."""
        plan = OrderPlan.operands(exprs, self.analysis)
        if not plan.temporaries:
            return build(codes)
        decls: list[str] = []
        names = list(codes)
        for index in plan.temporaries:
            e = exprs[index]
            t = self.new_tmp("o")
            borrow = self.representation.borrow_temporary(
                e, self.type_of(e), exprs[index + 1 :]
            )
            bind = "const auto&" if borrow else "auto"
            decls.append(f"{bind} {t} = {codes[index]};")
            names[index] = t
        return "([&]() { " + " ".join(decls) + f" return {build(names)}; }})()"

    def visit_union(self, code: str, t: TUnion, result: str, emit) -> str:
        """Emit one expression per arm, evaluating the tagged value only once."""
        name = self.new_tmp("arm")
        branches = []
        for i, arm in enumerate(t.arms):
            test = ""
            if i + 1 < len(t.arms):
                test = (
                    f"if constexpr (std::is_same_v<std::decay_t<decltype({name})>, "
                    f"{self.ct(arm)}>) "
                )
            branches.append(f"{test}{{ return {emit(arm, name)}; }}")
        return (
            f"rt::VisitValue({code}, [&](const auto& {name}) -> {result} {{ "
            + " else ".join(branches)
            + " })"
        )

    @staticmethod
    def as_int(code: str, t: Type) -> str:
        return f"(rt::Int)({code})" if t == BOOL else code

    def as_int_operand(self, code: str) -> str:
        """Pass an integer operand without copying an existing bigint value and keep Int overloads selected."""
        if self.bigint:
            return f"static_cast<const rt::Int&>({code})"
        return f"(rt::Int)({code})"

    def cast_if_needed(self, code: str, ct: str, actual: Type | None) -> str:
        """Cast code to ct unless it already has the C++ type ct."""
        if actual is not None:
            try:
                if ctype(self.settled(actual)) == ct:
                    return code
            except ValueError:
                pass
        return f"({ct})({code})"

    def mixed_num(self, code: str, t: Type, other: Type) -> str:
        """In int/float arithmetic, convert the int side to double. With --bigint, Int cannot be operated on directly with double."""
        if self.bigint and other == FLOAT and is_intlike(t):
            return f"(double)({self.as_int(code, t)})"
        return self.as_int(code, t)

    @staticmethod
    def is_prvalue_expr(e: ast.expr) -> bool:
        """Whether codegen gives a C++ prvalue for e (a same-type cast would not change its value category)."""
        return isinstance(
            e,
            (
                ast.Constant,
                ast.BinOp,
                ast.UnaryOp,
                ast.BoolOp,
                ast.Compare,
                ast.JoinedStr,
                ast.IfExp,
                ast.List,
                ast.Tuple,
                ast.Set,
                ast.Dict,
                ast.ListComp,
                ast.SetComp,
                ast.DictComp,
                ast.GeneratorExp,
                ast.Lambda,
            ),
        )

    @staticmethod
    def as_double(code: str) -> str:
        return f"(double)({code})"

    # ------------------------------------------------------------ whole program
    def generate(self) -> str:
        inf = self.analysis
        out: list[str] = []
        # global variables
        gl: list[str] = []
        module_locals: list[str] = []
        shared_names = {
            child.id
            for node in ast.walk(inf.tree)
            if isinstance(
                node,
                (
                    ast.FunctionDef,
                    ast.AsyncFunctionDef,
                    ast.ClassDef,
                    ast.Lambda,
                ),
            )
            for child in ast.walk(node)
            if isinstance(child, ast.Name)
        }
        shared_names.update(
            name
            for node in ast.walk(inf.tree)
            if isinstance(node, (ast.Global, ast.Nonlocal))
            for name in node.names
        )
        live = self.live_names(
            list(inf.tree.body)
        )  # everything, including inside functions and classes
        self.find_const_globals()
        self.const_ref_vars = self.find_const_ref_vars(shared_names)
        for v in inf.module_scope.all_vars():
            if self.dead_only(v, live):
                continue
            if id(v) in self.const_ref_vars:
                continue
            ct = self.ct(v.ty, None, f": global variable {v.name}")
            const = self.const_globals.get(id(v))
            if (
                const is not None
            ):  # make it a constant instead of assigning at runtime (% MOD becomes division by a constant)
                value, node = const
                kw = (
                    "const" if self.bigint and ct == "rt::Int" else "constexpr"
                )  # Int cannot be constexpr
                gl.append(
                    f"{kw} {ct} {self.cname(v)} = {f'INT64_C({value})' if type(value) is int else self.cg(node)};"
                )
                continue
            declaration = f"{ct} {self.cname(v)}{{}};"
            if v.name not in shared_names and v.ty in (INT, FLOAT, BOOL):
                module_locals.append(declaration)
            else:
                gl.append(declaration)
        for group in (
            inf.module_scope.cond_funcs.values()
        ):  # conditional definitions are module-level function variables
            if group[0].called:
                gl.append(
                    f"std::function<{self.ret_ctype(group[0])}({self.param_types(group[0])})> {self.fcname(group[0])};"
                )
        # User code goes in a namespace (avoiding collisions with C functions such as log and time)
        out.append("namespace user {")
        out += self.gen_class_decls()
        if gl:
            out.append("// ---- global variables")
            out += gl
        # functions
        called = [
            fi
            for fi in inf.func_order
            if fi.called
            and fi.parent is None
            and not fi.group
            and fi.target_var is None
        ]
        for fi in inf.func_order:
            if (
                not fi.called
                and fi.parent is None
                and fi.cls is None
                and fi.target_var is None
                and (not fi.group or fi is fi.group[0])
            ):
                self.diag.warn(
                    f"function {fi.name} is never called; it is not emitted",
                    fi.node.lineno,
                )
        helpers = self.gen_class_helpers()
        # Only helpers and earlier definitions can require a forward declaration.
        # Check before adding the function's own references so recursion is free.
        seen = self.bindings.tags("\n".join(helpers))
        declarations, definitions = [], []
        for fi in called:
            if not seen.isdisjoint(self.bindings.tags(self.fcname(fi))):
                declarations.append(self.func_signature(fi) + ";")
            definition = self.gen_function(fi)
            definitions.append(definition)
            seen.update(self.bindings.tags(definition))
        if declarations:
            out.append("// ---- function declarations")
            out += declarations
        out += helpers
        if definitions:
            out.append("// ---- function definitions")
            out += definitions
        # module-level statements
        out.append("void py_module_main() {")
        out.extend("  " + declaration for declaration in module_locals)
        self.em = Emitter()
        self.em.level = 1
        self.scope = inf.module_scope
        self.cur_func = None
        self.stmts(list(inf.module_stmts))
        out += self.em.lines
        out.append("}")
        out.append("}  // namespace user")
        out += self.gen_hasher_defs()
        generated = scan("\n".join(out), generated=True)
        roots = generated.roots()
        out = []
        if "Argv" in roots:
            out.append("int main(int argc, char** argv) {")
            out.append("  rt::SetArgv(argc, argv);")
        else:
            out.append("int main() {")
        out.append("  std::ios::sync_with_stdio(false);")
        out.append("  std::cin.tie(nullptr);")
        out.append("  rt::flush_at_exit = rt::FlushAtExit<rt::FlushStdio>;")
        # Deep recursion and freeing long chains of class objects (linked lists, etc.) use a lot of stack
        uses_limit = bool(self.analysis.classes) or any(
            isinstance(n, ast.Call)
            and self.analysis.native_path(n.func, None)
            == "sys.setrecursionlimit"
            for n in ast.walk(self.analysis.tree)
        )
        for ci in self.live_classes():  # register exception class inheritance in the runtime table (used for except matching)
            if ci.is_exc:
                parent = ci.base.name if ci.base is not None else ci.exc_base
                out.append(f'  rt::ExcRegister("{ci.name}", "{parent}");')
        out.append("  try {")
        out.append(
            "    rt::RunWithLargeStack(user::py_module_main);"
            if uses_limit
            else "    user::py_module_main();"
        )
        out.append("  } catch (const rt::PyException& e) {")
        report = (
            "rt::ReportUncaughtWithSystemExit(e)"
            if self.needs_system_exit
            else "rt::ReportUncaught(e)"
        )
        out.append(f"    {report};  // uncaught exception")
        out.append("  }")
        # Flush output and exit without running destructors (avoid stack overflow while freeing long chains at exit)
        out.append("  rt::ExitProcess(0);")
        out.append("}")
        main = scan("\n".join(out) + "\n", generated=True)
        roots.update(main.roots())
        generated.append(main)
        files = list(
            LIBS.runtime_for(self.analysis.used_libs)
        )  # runtime files declared by libs libraries
        files += sorted(self.repr_files)
        if self.needs_system_exit:
            files.append("system_exit")
        if self.needs_exception_detail or any(
            ci.is_exc for ci in self.live_classes()
        ):
            files.append("exception_detail")
        if self.bigint:
            files += [
                "bigint",
                "int_promote",
            ]  # arbitrary-precision integers and their operations
        names = select(roots, required=files)
        if (
            "exception_detail" not in names
            and "union" in names
            and ("dict" in names or "set" in names)
        ):  # union keys use the full exception argument conversion
            names = select(roots, required=[*files, "exception_detail"])
        known_macros = {
            "COMPETITIVE_TRANSPILER_INT_PROMOTE": self.bigint,
            "COMPETITIVE_TRANSPILER_NO_BOUNDS": not self.bounds_check,
            "COMPETITIVE_TRANSPILER_EXCEPTION_DETAIL": "exception_detail"
            in names,
            "COMPETITIVE_TRANSPILER_OMIT_COMPLEX_OVERLOADS": not (
                {
                    "complex",
                    "complex_ops",
                    "cmath",
                    "repr_complex",
                }.intersection(names)
                or "RangeContainsComplex" in roots
            ),
        }
        groups = self.comparisons.finish(roots, names)
        if groups:
            for group in COMPARISON_GROUPS:
                known_macros[f"COMPETITIVE_TRANSPILER_OMIT_{group}"] = (
                    group not in groups
                )
        else:
            # Drop the module before pruning so its dependencies disappear too.
            names.remove("comparison")
        rt = runtime_text(
            names, known_macros, roots=roots, annotate=self.compact
        )
        if not self.compact:
            return clean_runtime(rt) + "\n" + generated.source
        stream = scan(rt)
        stream.append(generated)
        return golf_stream(stream)

    def fcname(self, fi: FuncInfo) -> str:
        """The C++ name of a function. A nested function is a variable (std::function) in the enclosing function, so use a unique name."""
        if fi.cname is not None:
            return self.bindings.mark(fi.cname, "method", id(fi))
        if fi.target_var is not None:
            return self.cname(fi.target_var)
        rep = fi.group[0] if fi.group else fi
        if rep.parent is None and not fi.group:
            return self.bindings.mark(mangle(fi.name), "func", id(rep))
        if id(rep) not in self.nested_names:
            self.nested_names[id(rep)] = (
                f"{mangle(fi.name)}_fn{len(self.nested_names) + 1}"
            )
        return self.bindings.mark(self.nested_names[id(rep)], "func", id(rep))

    def ret_ctype(self, fi: FuncInfo) -> str:
        return (
            "void"
            if fi.ret == NONE
            else self.ct(fi.ret, fi.node, f": return value of {fi.name}")
        )

    def param_ctype(self, fi: FuncInfo, p: Var) -> str:
        ct = self.ct(p.ty, fi.node, f": parameter {p.name} of {fi.name}")
        if self.representation.borrows_parameter(fi, p):
            return f"const {ct}&"
        return ct

    def params_decl(self, fi: FuncInfo) -> str:
        params = (
            fi.params[1:] if fi.kind == "classmethod" else fi.params
        )  # cls is not a C++ parameter
        return ", ".join(
            f"{self.param_ctype(fi, p)} {self.cname(p)}" for p in params
        )

    def func_signature(self, fi: FuncInfo) -> str:
        return f"{self.ret_ctype(fi)} {self.fcname(fi)}({self.params_decl(fi)})"

    def pull_plan(
        self, fi: FuncInfo
    ) -> tuple[ast.For | None, ast.YieldFrom | ast.Yield] | None:
        """Recognize a single delegation, map or flat map with no continuation."""
        if self.uses_send or fi.children:
            return None
        body = [
            s
            for s in fi.node.body
            if not (
                isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)
            )
        ]
        if len(body) != 1:
            return None
        loop = body[0] if isinstance(body[0], ast.For) else None
        if loop:
            if loop.orelse:
                return None
            body = loop.body
        if len(body) != 1 or not isinstance(body[0], ast.Expr):
            return None
        op = body[0].value
        if not isinstance(op, ast.YieldFrom) and not (
            loop and isinstance(op, ast.Yield)
        ):
            return None
        # Nested suspension points and rebinding across the factory/mapper
        # boundary require a shared frame.
        if any(
            isinstance(n, (ast.Yield, ast.YieldFrom, ast.NamedExpr))
            and n is not op
            for n in ast.walk(loop or op)
        ):
            return None
        return loop, op

    def input_view(self, text: ast.expr) -> str | None:
        """Read one owned slice, without changing ordinary Python string locals."""
        if text in self.line_views:
            return self.line_views[text]
        if not isinstance(text, ast.Call) or text.keywords:
            return None
        if id(text) in self.expr_overrides:
            return None
        plan = self.analysis.calls.get(text)
        if not plan or plan.star is not None:
            return None
        target = plan.target
        if target.kind == BUILTIN and target.ref == "input":
            if text.args:
                self.note_repr(self.type_of(text.args[0]))
                return f"rt::InputLineView(rt::ToStr({self.cg(text.args[0])}))"
            return "rt::InputLineView()"
        if text.args:
            return None
        if target.kind == NATIVE and target.ref.endswith(".readline"):
            receiver = STDIO_METHOD_RECEIVERS.get(target.ref)
            if receiver:
                return f"rt::ReadLineView({receiver})"
        f = text.func
        if (
            isinstance(f, ast.Attribute)
            and f.attr == "readline"
            and self.analysis.expr_types.get(id(f.value)) == TEXT_STREAM
        ):
            return f"rt::ReadLineView({self.cg(f.value)})"
        return None

    def split_receiver(self, src: ast.expr) -> ast.expr | None:
        # Only a fresh split result can be replaced: an aliased list may be
        # mutated between calls to next().
        if not (
            isinstance(src, ast.Call)
            and isinstance(src.func, ast.Attribute)
            and src.func.attr == "split"
            # Module calls such as re.split have no typed receiver.
            and self.analysis.expr_types.get(id(src.func.value)) in (STR, BYTES)
            and not src.keywords
            and len(src.args) <= 1
            and (
                not src.args
                or is_none(src.args[0])
                or self.analysis.expr_types.get(id(src.args[0]))
                == self.type_of(src.func.value)
            )
        ):
            return None
        return src.func.value

    def split_cursor(
        self,
        src: ast.expr,
        *,
        integers: bool = False,
        require_view: bool = False,
    ) -> str | None:
        text = self.split_receiver(src)
        if text is None:
            return None
        assert isinstance(src, ast.Call)
        method = "SplitInts" if integers else "SplitView"
        view = self.input_view(text)
        if view:
            method += f"<{self.ct(self.type_of(text), text)}>"
        elif require_view:
            return None
        code = view or self.cg(text)
        if not src.args or is_none(src.args[0]):
            return f"rt::{method}({code})"
        sep = src.args[0]
        return self.ordered(
            [text, sep],
            [code, self.cg(sep)],
            lambda c: f"rt::{method}({c[0]}, {c[1]})",
        )

    def transform_cursor(self, name: str, call: ast.Call) -> str:
        fn, *sources = call.args
        if (
            name == "map"
            and len(sources) == 1
            and isinstance(fn, ast.Name)
            and fn.id == "int"
            and self.analysis.var_of(fn, self.scope) is None
            and self.analysis.func_of(fn.id, self.scope) is None
        ):
            split = self.split_cursor(sources[0], integers=True)
            if split:
                return split

        # A returned pipeline may outlive the current stack frame. Generator
        # bodies already live in their cursor state for the duration of pulls.
        escapes = getattr(fn, "_py_escape", False) or (
            self.cur_func is not None
            and not self.cur_func.is_gen
            and isinstance(unopt(self.cur_func.ret), TIter)
        )
        capture = "=" if escapes else "&"
        if name in ("filter", "takewhile"):
            mapper = (
                "[](const auto& x) -> const auto& { return x; }"
                if is_none(fn)
                else self.callable_code(
                    fn,
                    1,
                    capture=capture,
                    unary_arg=lambda: self.elem_of_source(sources[0]),
                )
            )
        elif name == "starmap":
            row = self.elem_of_source(sources[0])
            assert isinstance(row, TTuple)
            result = self.type_v(call)
            assert isinstance(result, TIter)
            fn_code = self.callable_code(
                fn,
                len(row.elems),
                capture=capture,
                ret_type=result.elem,
                unary_arg=lambda: row.elems[0],
            )
            mapper = f"[f = {fn_code}](const auto& row) mutable {{ return std::apply(f, row); }}"
        else:
            result = self.analysis.as_list_type(self.type_v(call))
            mapper = self.callable_code(
                fn,
                len(sources),
                capture=capture,
                ret_type=result.elem if result else None,
                unary_arg=lambda: self.elem_of_source(sources[0]),
            )
        inputs = [self.pull_source(s) for s in sources]

        def build(f: str, cursors: list[str]) -> str:
            if len(cursors) > 1:
                return f"rt::MapCursorN({f}, {', '.join(cursors)})"
            if name == "takewhile":
                return f"rt::TakeWhileCursor({cursors[0]}, {f})"
            method = "FilterCursor" if name == "filter" else "MapCursor"
            return f"rt::{method}({cursors[0]}, {f})"

        if not OrderPlan.operands(call.args, self.analysis).temporaries:
            return build(mapper, inputs)
        # Builtin callables do not necessarily have an expression type. Bind
        # the callable first, then move the owned cursors into the pipeline.
        temps = [self.new_tmp(name) for _ in call.args]
        decls = " ".join(
            f"auto {t} = {c};" for t, c in zip(temps, [mapper, *inputs])
        )
        expr = build(temps[0], [f"std::move({t})" for t in temps[1:]])
        return f"([&]() {{ {decls} return {expr}; }})()"

    def pull_builtin(self, name: str, call: ast.Call) -> str:
        if name in ("map", "filter"):
            return self.transform_cursor(name, call)
        args = call.args
        if name == "zip":
            return self.ordered(
                args,
                [self.pull_source(a) for a in args],
                lambda c: f"rt::ZipCursor({', '.join(c)})",
            )
        assert name == "enumerate"
        source = self.pull_source(args[0])
        if len(args) == 1:
            return f"rt::EnumerateCursor({source}, 0)"
        start = self.as_int(self.cgv(args[1], None, name), self.type_v(args[1]))
        return self.ordered(
            args,
            [source, start],
            lambda c: f"rt::EnumerateCursor({c[0]}, {c[1]})",
        )

    def pull_source(self, src: ast.expr) -> str:
        """Fuse only within one expression. Existing iterators keep their shared state."""
        split = self.split_cursor(src)
        if split:
            return split
        if isinstance(src, ast.Call) and src.args:
            plan = self.analysis.calls.get(src)
            if (
                plan
                and plan.target.kind == BUILTIN
                and plan.target.ref in ("zip", "enumerate", "map", "filter")
            ):
                return self.pull_builtin(plan.target.ref, src)
        t = self.type_of(src)
        code = self.cg(src)
        if isinstance(t, TOpt):
            code = self.unwrap(
                code, "TypeError", "'NoneType' object is not iterable"
            )
            t = unopt(t)
        if isinstance(t, TIter):
            return f"rt::Cursor({code})"
        if isinstance(t, TRange):
            return f"rt::RangeCursor({code})"
        if isinstance(t, TClass):
            method = self.analysis.classes[t.name].methods.get("__iter__")
            if method and isinstance(method.ret, TIter):
                return f"rt::Cursor({self.mcall(method, [code])})"
        if is_text_stream_type(t) or t == BINARY_STREAM:
            line = "rt::Bytes" if t == BINARY_STREAM else "rt::Str"
            return f"rt::StreamLineCursor<{line}>({code})"
        return f"rt::Cursor({self.as_list_code(code, t)})"

    def stream_split_use(self, loop: ast.For) -> ast.Name | None:
        """Keep a stream line as a slice only when split is its sole use."""
        fi = self.cur_func
        if not fi or fi.children or not isinstance(loop.target, ast.Name):
            return None
        if self.analysis.expr_types.get(id(loop.iter)) not in (
            TEXT_STREAM,
            BINARY_STREAM,
        ):
            return None
        if self.lookup(loop.target, store=True).kind != "local":
            return None
        # A loop variable is still observable after break or exhaustion.
        nodes = list(ast.walk(fi.node))
        if count_binds(nodes, loop.target.id) != 1:
            return None
        uses = [
            n
            for n in nodes
            if isinstance(n, ast.Name)
            and n.id == loop.target.id
            and n is not loop.target
        ]
        if len(uses) != 1:
            return None
        for stmt in loop.body:
            for n in ast.walk(stmt):
                if isinstance(n, (ast.Lambda, ast.GeneratorExp, ast.ClassDef)):
                    return None
                if (
                    isinstance(n, ast.Call)
                    and self.split_receiver(n) is uses[0]
                ):
                    return uses[0]
        return None

    def emit_pull_body(
        self, loop: ast.For | None, op: ast.YieldFrom | ast.Yield, elem: Type
    ) -> None:
        if loop is None:
            assert isinstance(op, ast.YieldFrom)
            self.em.emit(f"return {self.pull_source(op.value)};")
            return
        item = self.new_tmp("item")
        use = self.stream_split_use(loop)
        if use:
            outer = f"rt::StreamLineViewCursor({self.cg(loop.iter)})"
        else:
            outer = self.pull_source(loop.iter)
        ty = self.ct(elem, op)
        method, ret = (
            ("FlatMapCursor", "auto")
            if isinstance(op, ast.YieldFrom)
            else ("MapCursor", ty)
        )
        self.em.emit(
            f"return rt::{method}({outer}, [=](const auto& {item}) mutable -> {ret} {{"
        )
        self.em.level += 1
        if use:
            self.line_views[use] = item
        else:
            self.assign_loop_var(
                loop.target, item, self.elem_of_source(loop.iter), loop
            )
        value = (
            self.pull_source(op.value)
            if isinstance(op, ast.YieldFrom)
            else self.cg(op.value or ast.Constant(value=None), elem)
        )
        if use:
            del self.line_views[use]
        self.em.emit(f"return {value};")
        self.em.level -= 1
        self.em.emit("});")

    def emit_function_body(self, fi: FuncInfo) -> None:
        """Local declarations, nested-function declarations, body, and checks for falling off without a return value."""
        plan = self.pull_plan(fi) if fi.is_gen else None
        if fi.is_gen:
            assert isinstance(fi.ret, TIter)
            ty = self.ct(fi.ret.elem, fi.node, f": yield of {fi.name}")
            if plan:
                self.em.emit(
                    f"return rt::CursorGenerator<{ty}>([=]() mutable {{"
                )
            else:
                self.em.emit(
                    f"return rt::Generate<{ty}>([=](auto& yield_) mutable {{"
                )
            self.em.level += 1
        live = self.live_names(fi.node.body)
        guards: list[ast.stmt] = []
        if not fi.is_gen and not fi.children:
            for stmt in fi.node.body:
                if (
                    not isinstance(stmt, ast.If)
                    or stmt.orelse
                    or len(stmt.body) != 1
                    or not isinstance(stmt.body[0], (ast.Return, ast.Raise))
                    or self.static_cond(stmt) is not None
                ):
                    break
                guards.append(stmt)
        guard_names = {
            n.id
            for stmt in guards
            for n in ast.walk(stmt)
            if isinstance(n, ast.Name)
        }
        if guards and self.analysis.union_seen:
            seen_union: set[int] = set()

            def add_union_arms(node: ast.AST) -> None:
                if id(node) in seen_union:
                    return
                seen_union.add(id(node))
                ud = self.analysis.union_memo.get(id(node))
                if ud is None:
                    return
                for arm in ud[1].arms:
                    guard_names.add(arm.var.name)
                    if arm.expr is not None:
                        add_union_arms(arm.expr)

            for stmt in guards:
                for n in ast.walk(stmt):
                    add_union_arms(n)
        deferred: list[str] = []
        assert fi.scope is not None
        for v in fi.scope.all_vars():
            if (
                v.kind == "local"
                and not self.dead_only(v, live)
                and id(v) not in self.const_ref_vars
                and id(v) not in self.join_plans.variables
            ):
                declaration = f"{self.ct(v.ty, fi.node, f': variable {v.name} of {fi.name}')} {self.cname(v)}{{}};"
                if (
                    guards
                    and v.name not in guard_names
                    and isinstance(v.ty, (TList, TDict, TSet))
                    and not isinstance(v.ty, TArray)
                ):
                    deferred.append(declaration)
                else:
                    self.em.emit(declaration)
        for ch in (
            fi.children
        ):  # declare first for mutual recursion and forward references
            if (
                ch.called
                and ch.target_var is None
                and not (ch.group and ch is not ch.group[0])
            ):
                self.em.emit(
                    f"std::function<{self.ret_ctype(ch)}({self.param_types(ch)})> {self.fcname(ch)};"
                )
        self.stmts(guards)
        for declaration in deferred:
            self.em.emit(declaration)
        if plan:
            assert isinstance(fi.ret, TIter)
            self.emit_pull_body(*plan, fi.ret.elem)
        else:
            self.stmts(fi.node.body[len(guards) :])
        if fi.is_gen:
            self.em.level -= 1
            self.em.emit("});")
        elif fi.ret != NONE:
            if self.analysis.can_fall_through(fi.node.body, fi.scope):
                self.em.emit("return {};")  # falling through returns None
            elif not isinstance(fi.node.body[-1], (ast.Return, ast.Raise)):
                # Keep the fallback for indirect exits that the C++ compiler
                # may not recognize, but not after an explicit return or throw.
                self.em.emit(
                    'rt::Fatal("TypeError", "function ended without returning a value");'
                )

    def param_types(self, fi: FuncInfo) -> str:
        return ", ".join(self.param_ctype(fi, p) for p in fi.params)

    def st_FunctionDef(self, s: ast.FunctionDef) -> None:
        """Definition of a nested function: assign a C++ lambda capturing outer variables by reference to the declared std::function."""
        fi = self.analysis.func_by_node[id(s)]
        if not fi.called:
            self.diag.warn(
                f"function {fi.name} is never called; it is not emitted",
                s.lineno,
            )
            return
        saved_scope, saved_func = self.scope, self.cur_func
        capture = (
            "=" if fi.escapes else "&"
        )  # an escaping nested function captures by value (the enclosing frame is gone)
        self.em.emit(
            f"{self.fcname(fi)} = [{capture}]({self.params_decl(fi)}) -> {self.ret_ctype(fi)} {{"
        )
        self.em.level += 1
        assert fi.scope is not None
        self.scope, self.cur_func = fi.scope, fi
        self.emit_function_body(fi)
        self.scope, self.cur_func = saved_scope, saved_func
        self.em.level -= 1
        self.em.emit("};")

    def st_Nonlocal(self, s) -> None:
        pass

    def gen_function(self, fi: FuncInfo) -> str:
        self.em = Emitter()
        assert fi.scope is not None
        self.scope = fi.scope
        self.cur_func = fi
        self.em.emit(self.func_signature(fi) + " {")
        self.em.level = 1
        self.emit_function_body(fi)
        self.em.level = 0
        self.em.emit("}")
        text = "\n".join(self.em.lines)
        self.cur_func = None
        self.scope = self.analysis.module_scope
        return text

    # ------------------------------------------------------------ statements
    def stmts(self, body: list[ast.stmt]) -> None:
        for s in body:
            self.stmt(s)
            if self.ends_block(s):
                break  # the rest is unreachable (in an always-None check, the taken branch ends with return, etc.)

    def stmt(self, s: ast.stmt) -> None:
        if id(s) in self.const_assigns:
            return
        ud = (
            self.analysis.union_memo.get(id(s))
            if self.analysis.union_seen
            else None
        )
        if (
            ud is not None
        ):  # item assignment to a union: dispatch by the runtime tag to per-arm assignments
            self.cg_dispatch_stmt(ud[1])  # type: ignore[arg-type]
            return
        m = getattr(self, "st_" + type(s).__name__)
        m(s)

    def emit_union_switch(self, child: ast.expr, u: str, code: str) -> None:
        # A lookup may borrow from a container destroyed before the switch.
        bind = "const auto&" if isinstance(child, ast.Name) else "auto"
        self.em.emit(f"{bind} {u} = {code};")
        self.em.emit(f"switch ({u}.index()) {{")

    def cg_dispatch_stmt(self, ud) -> None:
        u = self.new_tmp("u")
        code = self.cg(ud.child)
        if isinstance(self.type_of(ud.child), TOpt):
            code = self.unwrap(
                code,
                "TypeError",
                "'NoneType' object does not support item assignment",
            )
        self.em.emit("{")
        self.em.level += 1
        self.emit_union_switch(ud.child, u, code)
        for i, arm in enumerate(ud.arms):
            self.em.emit(f"case {i}: {{")
            self.em.level += 1
            if arm.error is not None:
                self.em.emit(
                    f'rt::Fatal("{arm.error[0]}", {cpp_str(arm.error[1])});'
                )
            else:
                self.em.emit(f"{self.cname(arm.var)} = std::get<{i}>({u}.v);")
                self.stmt(arm.expr)  # type: ignore[arg-type]
                self.em.emit("break;")
            self.em.level -= 1
            self.em.emit("}")
        self.em.emit("}")
        self.em.level -= 1
        self.em.emit("}")

    def st_Pass(self, s) -> None:
        pass

    def st_Global(self, s) -> None:
        pass

    def st_Break(self, s) -> None:
        if self.break_flags and self.break_flags[-1] is not None:
            self.em.emit(
                f"{self.break_flags[-1]} = true;"
            )  # for-else / while-else: mark that else must not run
        self.em.emit("break;")

    def st_Continue(self, s) -> None:
        self.em.emit("continue;")

    def st_Expr(self, s: ast.Expr) -> None:
        if isinstance(s.value, ast.Constant):
            return
        if isinstance(s.value, ast.Yield):
            self.em.emit(f"{self.cg_Yield(s.value, None)};")
            return
        if isinstance(s.value, ast.YieldFrom):
            src = s.value.value
            if isinstance(unopt(self.type_of(src)), TIter):
                self.em.emit(f"rt::YieldFromIter(yield_, {self.cg(src)});")
            else:
                self.em.emit(
                    f"rt::YieldFromList(yield_, {self.as_list_code(self.cg(src), self.type_of(src))});"
                )
            return
        if isinstance(s.value, ast.Call):
            self.em.emit(f"{self.cg_call(s.value, as_stmt=True)};")
        elif isinstance(s.value, ast.Name):
            pass  # a bare name (including a function object) is a no-op
        else:
            self.em.emit(f"(void)({self.cg(s.value)});")

    def cg_Yield(self, e: ast.Yield, expected) -> str:
        elem = self.cur_func.ret.elem  # type: ignore[union-attr]
        arg = (
            self.cg(e.value, elem)
            if e.value is not None
            else self.cg(ast.Constant(value=None), elem)
        )
        return f"yield_({arg})"

    def cg_YieldFrom(self, e: ast.YieldFrom, expected) -> str:
        src = e.value
        if isinstance(unopt(self.type_of(src)), TIter):
            call = f"rt::YieldFromIter(yield_, {self.cg(src)})"
        else:
            call = f"rt::YieldFromList(yield_, {self.as_list_code(self.cg(src), self.type_of(src))})"
        return f"({call}, rt::NoneType())"

    def target_type(self, t: ast.expr) -> Type | None:
        """The assignment target type (used as the expected type for empty literals, etc.)."""
        if isinstance(t, ast.Name):
            return self.lookup(t, store=True).ty
        if isinstance(t, ast.Subscript) and isinstance(t.slice, ast.Slice):
            bt = unopt(self.type_of(t.value))
            return (
                bt if isinstance(bt, TList) else None
            )  # a value assigned to a slice must have list form
        if isinstance(t, ast.Subscript):
            bt = unopt(self.type_of(t.value))
            if isinstance(bt, TList):
                return bt.elem
            if isinstance(bt, TDeque):
                return bt.elem
            if isinstance(bt, TDict):
                return bt.val
        if isinstance(t, ast.Attribute):
            if self.analysis.native_path(t, self.scope) in STREAM_SLOTS:
                return None
            return self.class_attr_type(t)
        if isinstance(t, ast.Tuple) and not any(
            isinstance(x, ast.Starred) for x in t.elts
        ):
            parts = [self.target_type(x) for x in t.elts]
            if all(p is not None for p in parts):
                return TTuple(tuple(parts))  # type: ignore[arg-type]
        return None

    def emit_join_builder(self, s: ast.Assign | ast.AnnAssign) -> bool:
        sep = self.join_plans.initializers.get(s)
        if sep is None:
            return False
        target = s.targets[0] if isinstance(s, ast.Assign) else s.target
        assert isinstance(target, ast.Name)
        v = self.lookup(target, store=True)
        self.em.emit(f"rt::JoinBuilder {self.cname(v)}({self.cg(sep, STR)});")
        return True

    def st_Assign(self, s: ast.Assign) -> None:
        if self.emit_join_builder(s):
            return
        if (
            len(s.targets) == 1
            and isinstance(s.targets[0], ast.Attribute)
            and self.analysis.is_module_field(s.targets[0], self.scope)
        ):
            return
        if len(s.targets) == 1 and isinstance(s.targets[0], ast.Name):
            v = self.lookup(s.targets[0], store=True)
            if self.const_ref_vars.get(id(v)) == id(s):
                ct = self.ct(v.ty, s, f": variable {v.name}")
                self.em.emit(
                    f"{ct} const& {self.cname(v)} = {self.cg(s.value, v.ty)};"
                )
                return
        if len(s.targets) == 1:
            t = s.targets[0]
            exp = self.target_type(t)
            vt = self.type_of(s.value)
            self.assign_value(
                t,
                self.cg(s.value, exp),
                vt if exp is None or not is_complete(vt) else vt,
                s,
            )
            return
        tmp = self.new_tmp("v")
        vt = self.type_of(s.value)
        expected = self.target_type(s.targets[0])
        # Keep the RHS untagged when only some targets need a union tag.
        # assign_value handles names and sequence slots independently.
        if (
            expected is not None
            and isinstance(unopt(expected), TUnion)
            and is_complete(vt)
            and not isinstance(vt, (TOpt, TUnion))
            and all(
                isinstance(t, ast.Name)
                or (
                    isinstance(t, ast.Subscript)
                    and not isinstance(t.slice, ast.Slice)
                    and isinstance(self.type_v(t.value), (TList, TDeque))
                )
                for t in s.targets
            )
        ):
            expected = vt
        self.em.emit(f"auto {tmp} = {self.cg(s.value, expected)};")
        for t in s.targets:
            self.assign_value(t, tmp, vt, s, raw=True)

    def st_AnnAssign(self, s: ast.AnnAssign) -> None:
        if self.emit_join_builder(s):
            return
        if s.value is None:
            return
        exp = self.target_type(s.target)
        self.assign_value(
            s.target, self.cg(s.value, exp), self.type_of(s.value), s
        )

    def index_code(self, sl: ast.expr, base_type: Type) -> str:
        """C++ expression for a subscript (the key for dict)."""
        if (
            isinstance(base_type, TDict)
            and isinstance(base_type.key, TVTuple)
            and isinstance(sl, ast.Tuple)
        ):
            et = self.ct(base_type.key.elem, sl, ": dict key")
            parts = [
                self.cg(x, base_type.key.elem, cast_to=et) for x in sl.elts
            ]
            pushes = " ".join(f"r_.vec().push_back({c});" for c in parts)
            return f"([&]() {{ rt::List<{et}> r_; {pushes} return rt::VTupleOf<{et}>(r_); }})()"
        code = self.cg(
            sl, base_type.key if isinstance(base_type, TDict) else None
        )
        if isinstance(self.type_of(sl), TOpt) and not isinstance(
            base_type, TDict
        ):
            code = self.unwrap(
                code,
                "TypeError",
                "list indices must be integers or slices, not NoneType",
            )
        if isinstance(base_type, TDict):
            if (
                isinstance(sl, ast.Tuple)
                and isinstance(base_type.key, TTuple)
                and len(sl.elts) == len(base_type.key.elems)
            ):
                kt = self.type_of(sl)
                if isinstance(kt, TTuple) and len(kt.elems) == len(sl.elts):
                    parts = []
                    for x, want, have in zip(
                        sl.elts, base_type.key.elems, kt.elems
                    ):
                        c = self.cg(x, want)
                        if isinstance(have, TOpt):
                            c = self.unwrap(c, "KeyError", "None")
                        parts.append(c)
                    return f"{self.ct(base_type.key, sl)}({', '.join(parts)})"
            if isinstance(self.type_of(sl), TOpt) and not isinstance(
                base_type.key, TOpt
            ):
                code = self.unwrap(
                    code, "KeyError", "None"
                )  # None key means missing (KeyError: None); otherwise look up by the value
            return code
        return self.as_int(code, self.type_v(sl))

    def store(self, base_type: Type, base: str, index: str, value: str) -> None:
        """Emit base[index] = value."""
        if base_type == MEMORYVIEW:
            self.em.emit(f"(void)({value});")
            self.em.emit(f"rt::MemoryViewRejectWrite({base});")
        elif isinstance(base_type, TDict):
            self.em.emit(f"rt::SetItem({base}, {index}, {value});")
        else:
            self.em.emit(
                f"rt::{container_prefix(base_type)}AtStore({base}, {index}) = {value};"
            )

    def repeated_int_list_reads(
        self, target: ast.Subscript, value: ast.expr
    ) -> list[ast.Subscript]:
        if (
            not isinstance(target.value, ast.Name)
            or not isinstance(target.slice, (ast.Name, ast.Constant))
            or not isinstance(self.type_v(target.value), TList)
        ):
            return []
        reads = []
        for node in ast.walk(value):
            if isinstance(node, ast.expr) and not isinstance(
                node,
                (ast.Name, ast.Constant, ast.Subscript, ast.BinOp, ast.UnaryOp),
            ):
                return []
            if isinstance(node, ast.Subscript):
                if (
                    not isinstance(node.value, ast.Name)
                    or node.value.id != target.value.id
                    or ast.dump(node.slice, include_attributes=False)
                    != ast.dump(target.slice, include_attributes=False)
                    or self.type_of(node) != INT
                ):
                    return []
                reads.append(node)
            if isinstance(node, (ast.BinOp, ast.UnaryOp)) and self.type_of(
                node
            ) not in (INT, BOOL):
                return []
            if (
                isinstance(node, ast.Name)
                and node.id != target.value.id
                and self.type_of(node) not in (INT, BOOL)
            ):
                return []
            if isinstance(node, ast.Constant) and not isinstance(
                node.value, (int, bool)
            ):
                return []
        return reads

    def st_AugAssign(self, s: ast.AugAssign) -> None:
        if s in self.join_plans.extensions:
            target = s.target
            assert isinstance(target, ast.Name)
            v = self.lookup(target, store=True)
            code = self.cg(s.value, TList(STR))
            items = self.as_list_code(code, self.type_of(s.value))
            self.em.emit(f"{self.cname(v)}.Extend({items});")
            return
        if id(s) in self.analysis.aug_extend:  # list += iterable
            self.stmt(self.analysis.aug_extend[id(s)])
            return
        lt0 = self.type_of(s.target)
        rt0 = self.type_of(s.value)
        lt, rt = unopt(lt0), unopt(rt0)
        exp = lt if isinstance(lt, (TList, TSet, TDict)) else None
        res = self.analysis.aug_results[s]
        aug = SYMBOLS.get(type(s.op), "?") + "="
        t = s.target
        if isinstance(t, ast.Subscript) and not isinstance(t.slice, ast.Slice):
            # Evaluate the array and index once and share them between read and write
            bt = self.type_v(t.value)
            if isinstance(bt, TDict):
                self.note_key_repr(bt, self.type_v(t.slice))
            b, i = self.new_tmp("b"), self.new_tmp("i")
            self.em.emit("{")
            self.em.level += 1
            # Do not copy the handle when the target is a variable that the right-hand side cannot rebind
            bind = (
                "const auto&"
                if self.representation.keeps_binding(
                    t.value, [t.slice, s.value]
                )
                else "auto"
            )
            self.em.emit(f"{bind} {b} = {self.sub_base(t.value)};")
            self.em.emit(f"auto {i} = {self.index_code(t.slice, bt)};")
            load = (
                f"rt::MemoryViewAt({b}, {i})"
                if bt == MEMORYVIEW
                else f"rt::{container_prefix(bt)}At({b}, {i})"
            )
            reads = (
                self.repeated_int_list_reads(t, s.value)
                if lt0 == INT and rt0 in (INT, BOOL)
                else []
            )
            if reads:
                # Reused list reads are limited to side-effect-free integer expressions.
                old = self.new_tmp("old")
                bind = "const rt::Int&" if self.bigint else "rt::Int"
                self.em.emit(f"{bind} {old} = {load};")
                previous = self.expr_overrides.copy()
                self.expr_overrides.update({id(node): old for node in reads})
                try:
                    right = self.cg(s.value, exp)
                finally:
                    self.expr_overrides = previous
                rhs = self.new_tmp("rhs")
                self.em.emit(f"rt::Int {rhs} = {right};")
                load, right = old, rhs
            else:
                right = self.cg(s.value, exp)
            if isinstance(lt, TList) and isinstance(s.op, ast.Add):
                self.em.emit(f"rt::Extend({load}, {right});")
            else:
                if not reads and lt0 == INT and rt0 in (INT, BOOL):
                    old, rhs = self.new_tmp("old"), self.new_tmp("rhs")
                    self.em.emit(f"rt::Int {old} = {load};")
                    self.em.emit(f"rt::Int {rhs} = {right};")
                    load, right = old, rhs
                self.store(
                    bt,
                    b,
                    i,
                    self.opt_binop(
                        aug,
                        load,
                        lt0,
                        right,
                        rt0,
                        lambda lhs, rhs: self.binop(s.op, lhs, lt, rhs, rt),
                    ),
                )
            self.em.level -= 1
            self.em.emit("}")
            return
        left = self.cg(t)
        if (
            isinstance(lt, TList)
            and isinstance(s.op, ast.Add)
            and self.converts_list_to(self.type_of(s.value), lt)
        ):
            right = self.cg(s.value)  # Extend converts the elements
        else:
            right = self.cg(s.value, exp)
        if isinstance(rt0, TOpt) and isinstance(lt, (TList, TSet)):
            right = self.unwrap(
                right, "TypeError", "'NoneType' object is not iterable"
            )
        if (
            isinstance(lt0, TOpt)
            and isinstance(lt, (TList, TSet))
            and isinstance(s.op, (ast.Add, ast.BitOr, ast.Mult))
        ):
            left = (
                f"rt::UnwrapRef({left}, {cpp_str('TypeError')}, "
                f"{cpp_str(f'unsupported operand type(s) for {aug}: NoneType')})"
            )
        if isinstance(lt, TClass):
            fi = self.class_inplace_code(s.op, lt)
            if fi is not None:  # __iadd__ etc.; assign the result
                self.assign_value(t, self.mcall(fi, [left, right]), lt, s)
                return
        if isinstance(lt, TList) and isinstance(s.op, ast.Add):
            self.em.emit(f"rt::Extend({left}, {right});")
            return
        if isinstance(lt, TSet) and isinstance(s.op, ast.BitOr):
            source = self.as_list_code(right, rt)
            if isinstance(rt, TSet):
                source = self.widen_elements(
                    source, rt.elem, lt.elem, s, ": set element type"
                )
            self.em.emit(f"rt::SetUpdate({left}, {source});")
            return
        if (
            isinstance(lt, TDict)
            and lt.kind == "counter"
            and isinstance(s.op, (ast.Add, ast.Sub, ast.BitAnd, ast.BitOr))
        ):
            fn = {
                ast.Add: "CounterIAdd",
                ast.Sub: "CounterISub",
                ast.BitAnd: "CounterIAnd",
                ast.BitOr: "CounterIOr",
            }[type(s.op)]
            self.em.emit(f"rt::{fn}({left}, {right});")
            return
        if isinstance(lt, TList) and isinstance(s.op, ast.Mult):
            self.em.emit(
                f"rt::RepeatInPlace({left}, {self.as_int(right, rt)});"
            )
            return
        if (
            self.bigint
            and isinstance(t, ast.Name)
            and lt0 == INT
            and rt0 in (INT, BOOL)
            and isinstance(
                s.op,
                (
                    ast.Add,
                    ast.Sub,
                    ast.Mult,
                    ast.BitAnd,
                    ast.BitOr,
                    ast.BitXor,
                    ast.LShift,
                    ast.RShift,
                    ast.FloorDiv,
                    ast.Mod,
                ),
            )
        ):
            old, rhs = self.new_tmp("old"), self.new_tmp("rhs")
            self.em.emit("{")
            self.em.level += 1
            # A simple operand cannot rebind the target. Update it directly
            # instead of copying it, clearing it and moving the result back.
            direct = left.isidentifier() and isinstance(
                s.value, (ast.Name, ast.Constant)
            )
            if direct:
                old = left
                self.em.emit(f"const rt::Int& {rhs} = {right};")
            else:
                self.em.emit(f"rt::Int {old} = {left};")
                self.em.emit(f"rt::Int {rhs} = {right};")
            if isinstance(s.op, (ast.LShift, ast.RShift)):
                fn = "IShl" if isinstance(s.op, ast.LShift) else "IShr"
                too_large = (
                    f" || {rhs}.ToI64() > (int64_t(1) << 40)"
                    if isinstance(s.op, ast.LShift)
                    else ""
                )
                self.em.emit(
                    f"if ({rhs}.Sign() < 0 || !{rhs}.IsSmall(){too_large}) {{"
                )
                self.em.level += 1
                self.assign_value(t, f"rt::{fn}({old}, {rhs})", INT, s)
                self.em.level -= 1
                self.em.emit("} else {")
                self.em.level += 1
            if isinstance(s.op, (ast.FloorDiv, ast.Mod)):
                fn = "FloorDiv" if isinstance(s.op, ast.FloorDiv) else "Mod"
                self.em.emit(
                    f"if ({rhs}.IsZero()) (void)rt::{fn}({old}, {rhs});"
                )
            if not direct:
                self.em.emit(f"{left} = rt::Int();")
            if isinstance(s.op, (ast.LShift, ast.RShift)):
                self.em.emit(
                    f"{old}.AssignShift({rhs}, {'true' if isinstance(s.op, ast.LShift) else 'false'});"
                )
            elif isinstance(s.op, (ast.FloorDiv, ast.Mod)):
                self.em.emit(
                    f"{old}.AssignDivMod({rhs}, {'true' if isinstance(s.op, ast.Mod) else 'false'});"
                )
            else:
                method = (
                    "AssignBitOp"
                    if isinstance(s.op, (ast.BitAnd, ast.BitOr, ast.BitXor))
                    else "AssignArithmetic"
                )
                self.em.emit(f"{old}.{method}({rhs}, '{SYMBOLS[type(s.op)]}');")
            if not direct:
                self.assign_value(t, f"std::move({old})", INT, s)
            if isinstance(s.op, (ast.LShift, ast.RShift)):
                self.em.level -= 1
                self.em.emit("}")
            self.em.level -= 1
            self.em.emit("}")
            return
        set_ops = {
            ast.BitAnd: "Intersection",
            ast.Sub: "Difference",
            ast.BitXor: "SymmetricDifference",
        }
        if isinstance(lt, TSet) and type(s.op) in set_ops:
            self.em.emit(
                f"rt::AssignFrom({left}, rt::{set_ops[type(s.op)]}({left}, {right}));"
            )
            return
        self.assign_value(
            t,
            self.opt_binop(
                aug,
                left,
                lt0,
                right,
                rt0,
                lambda lhs, rhs: self.binop(s.op, lhs, lt, rhs, rt),
            ),
            res,
            s,
        )

    def user_text_stream(self, t: TClass, value: str) -> str:
        """Build a TextStreamOps adapter for a user-defined text stream object."""
        ci = self.analysis.classes[t.name]
        tmp = self.new_tmp("stream")
        self.em.emit(f"auto {tmp} = {value};")
        obj = tmp

        def member(name: str, args: list[str]) -> str | None:
            if name in ci.methods:
                fi = ci.methods[name]
                n = max(fi.n_pos - 1, 0)
                return f"{self.fcname(fi)}({obj}{', ' if n and args else ''}{', '.join(args[:n])})"
            if name in ci.fields:
                ty = ci.fields[name].ty
                ft = unopt(ty)
                if not isinstance(ft, TFunc):
                    return None
                params = ft.params
                n = len(args) if params is None else min(len(params), len(args))
                callback = f"{obj}->{name}"
                if isinstance(ty, TOpt):
                    callback = f"rt::StreamCallback({callback})"
                return f"{callback}({', '.join(args[:n])})"
            return None

        read = member("read", ["n.value_or(-1)"])
        readline = member("readline", ["n.value_or(-1)"])
        write = member("write", ["s"])
        flush = member("flush", [])
        read_expr = (
            f"[{obj}](rt::StreamSize n) -> rt::Str {{ return {read}; }}"
            if read
            else "{}"
        )
        readline_expr = (
            f"[{obj}](rt::StreamSize n) -> rt::Str {{ return {readline}; }}"
            if readline
            else "{}"
        )
        write_expr = (
            f"[{obj}](const rt::Str& s) -> int64_t {{ return rt::IdxOf({write}); }}"
            if write
            else "{}"
        )
        flush_expr = f"[{obj}] {{ {flush}; }}" if flush else "[] {}"
        return f"rt::MakeTextStream({read_expr}, {readline_expr}, {write_expr}, {flush_expr}, {obj}.get())"

    def assign_value(
        self,
        target: ast.expr,
        value: str,
        vt: Type,
        node: ast.AST,
        raw: bool = False,
    ) -> None:
        """raw: value has not yet been converted to the target type (for variables, unpacked tuple elements)."""
        if isinstance(target, ast.Name):
            v = self.lookup(target, store=True)
            if (
                raw
                and isinstance(v.ty, TOpt)
                and isinstance(v.ty.inner, TUnion)
                and vt != v.ty
            ):
                value = f"rt::UnionOptionalAdopt<{self.ct(v.ty.inner, node)}>({value})"
            if (
                raw
                and isinstance(v.ty, TUnion)
                and vt != v.ty
                and not isinstance(vt, TOpt)
            ):
                arm_match = match_union_arm(vt, v.ty.arms)
                if arm_match is not None:
                    value = f"rt::UnionAdopt<{self.ct(v.ty, node)}>({value})"  # accepted as an arm value or an already-converted union value
                else:
                    value = self.union_code(value, vt, v.ty, node)  # type: ignore[arg-type]
            target_list = (
                v.ty
                if isinstance(v.ty, TList)
                else v.ty.inner
                if isinstance(v.ty, TOpt) and isinstance(v.ty.inner, TList)
                else None
            )
            if (
                isinstance(target_list, TList)
                and isinstance(vt, TList)
                and vt != target_list
            ):
                # When the variable became a list[float] but the right side is a list[int] (mixed int/float).
                # Nested lists and None -> Optional are also converted element by element.
                src = vt if is_complete(vt) else self.fill(vt, node)
                # Empty literals can already have the destination type after
                # inference. Preserve their handles instead of cloning every row.
                if is_complete(src) and src != target_list:
                    value = f"rt::ConvertListDeep<{self.ct(target_list.elem, node, ': list element type')}>({value})"
            self.em.emit(f"{self.cname(v)} = {value};")
        elif isinstance(target, ast.Attribute):
            if self.analysis.is_module_field(target, self.scope):
                return
            slot = STREAM_SLOTS.get(
                self.analysis.native_path(target, self.scope) or ""
            )
            if slot is not None:
                # Inference has already checked the slot's required methods.
                if isinstance(vt, TClass):
                    self.em.emit(
                        f"rt::{slot}() = {self.user_text_stream(vt, value)};"
                    )
                else:
                    self.em.emit(f"rt::{slot}() = rt::TextStreamOf({value});")
                return
            if not self.assign_class_attr(target, value):
                raise CompileError(
                    "unsupported assignment target",
                    getattr(node, "lineno", None),
                )
        elif (
            isinstance(target, ast.Subscript)
            and self.type_of(target.value) == MEMORYVIEW
        ):
            tmp, base = self.new_tmp("v"), self.new_tmp("view")
            self.em.emit(f"auto {tmp} = {value};")
            self.em.emit(f"auto {base} = {self.cg(target.value)};")
            parts = (
                (target.slice.lower, target.slice.upper, target.slice.step)
                if isinstance(target.slice, ast.Slice)
                else (target.slice,)
            )
            for part in parts:
                if part is not None:
                    self.em.emit(f"(void)({self.cg(part)});")
            self.em.emit(f"rt::MemoryViewRejectWrite({base});")
        elif isinstance(target, ast.Subscript) and isinstance(
            target.slice, ast.Slice
        ):
            sl = target.slice
            tmp = self.new_tmp("v")
            self.em.emit(
                f"auto {tmp} = {self.as_list_code(value, vt)};"
            )  # evaluate the right side first
            self.em.emit(
                f"rt::SliceAssign({self.sub_base(target.value)}, {self.opt(sl.lower)}, {self.opt(sl.upper)}, "
                f"{self.opt(sl.step)}, {tmp});"
            )
        elif isinstance(target, ast.Subscript):
            bt = unopt(self.type_of(target.value))
            if isinstance(bt, TClass):
                fi = self.analysis.dunder(bt, "__setitem__")
                assert fi is not None
                tmp = self.new_tmp("v")
                self.em.emit(f"auto {tmp} = {value};")
                self.em.emit(
                    self.mcall(
                        fi,
                        [
                            self.obj_code(target.value, "__setitem__"),
                            self.cg(target.slice, fi.params[1].ty),
                            tmp,
                        ],
                    )
                    + ";"
                )
            elif isinstance(bt, TDict):
                # Evaluate the right side first (same order as Python)
                tmp = self.new_tmp("v")
                self.em.emit(f"auto {tmp} = {value};")
                self.em.emit(
                    f"rt::SetItem({self.sub_base(target.value)}, {self.index_code(target.slice, bt)}, {tmp});"
                )
            elif isinstance(bt, (TList, TDeque)) and not isinstance(
                target.slice, ast.Slice
            ):
                et = unopt(bt.elem)
                if (
                    raw
                    and isinstance(et, TUnion)
                    and vt != bt.elem
                    and vt != et
                    and not isinstance(vt, (TOpt, TUnion))
                ):
                    value = f"rt::UnionAdopt<{self.ct(et, node)}>({value})"  # convert an element to the list's union element type (accepts converted values)
                elif (
                    isinstance(et, TList)
                    and isinstance(vt, TList)
                    and is_complete(vt)
                    and vt != et
                    and isinstance(et.elem, TOpt)
                    and et.elem.inner == vt.elem
                ):
                    value = f"rt::ConvertList<{self.ct(et.elem, node, ': list element type')}>({value})"  # convert list[str] to elements of list[Optional[str]] (element-wise on the new list)
                self.em.emit(
                    f"rt::{container_prefix(bt)}AtStore({self.sub_base(target.value)}, {self.index_code(target.slice, bt)}) = {value};"
                )
            else:
                self.em.emit(f"{self.cg(target)} = {value};")
        elif isinstance(target, (ast.Tuple, ast.List)):
            if isinstance(vt, TOpt):
                value = self.unwrap(
                    value,
                    "TypeError",
                    "cannot unpack non-iterable NoneType object",
                )
                vt = unopt(vt)
            if (
                isinstance(vt, TOpaque) and vt.name == "file"
            ):  # expand a file into a list of lines
                value = f"rt::AsList({value})"
                vt = TList(STR)
            if isinstance(vt, TIter) and not any(
                isinstance(el, ast.Starred) for el in target.elts
            ):
                tmp = self.new_tmp("u")
                cursor = f"rt::Cursor({value})"
                if (
                    not raw
                    and isinstance(node, ast.Assign)
                    and len(node.targets) == 1
                    and node.targets[0] is target
                    and isinstance(node.value, ast.Call)
                    and (plan := self.analysis.calls.get(node.value))
                    and plan.target.kind == BUILTIN
                    and plan.target.ref == "map"
                ):
                    cursor = self.pull_builtin("map", node.value)
                self.em.emit(
                    f"auto {tmp} = rt::UnpackCursor<{len(target.elts)}>({cursor});"
                )
                for k, el in enumerate(target.elts):
                    self.assign_value(
                        el, f"std::get<{k}>({tmp})", vt.elem, node, raw=True
                    )
                return
            if isinstance(vt, TIter):
                # Unpacking consumes the whole iterator; materialize it as a
                # list and use the usual list unpacking.
                value = f"rt::AsList({value})"
                vt = TList(vt.elem)
            if (
                isinstance(vt, TClass)
                and self.analysis.classes[vt.name].nt_fields is not None
            ):  # namedtuple unpacking
                ci = self.analysis.classes[vt.name]
                tmp = self.new_tmp("u")
                self.em.emit(f"auto {tmp} = {value};")
                for el, fname in zip(target.elts, ci.nt_fields):  # type: ignore[arg-type]
                    self.assign_value(
                        el,
                        f"{tmp}->{self.field_name(fname)}",
                        ci.fields[fname].ty,
                        node,
                        raw=True,
                    )
                return
            if any(isinstance(el, ast.Starred) for el in target.elts):
                # Unpacking a star target needs indexing and slicing: materialize
                # tuples and sets as lists first.
                if (
                    isinstance(vt, TTuple)
                    and vt.elems
                    and all(e == vt.elems[0] for e in vt.elems)
                ):
                    value = f"rt::AsList({value})"
                    vt = TList(vt.elems[0])
                elif isinstance(vt, (TVTuple, TSet)) and not isinstance(
                    vt, TTuple
                ):
                    value = f"rt::AsList({value})"
                    vt = TList(vt.elem)
            tmp = self.new_tmp("u")
            self.em.emit(f"auto {tmp} = {value};")
            n = len(target.elts)
            stars = [
                i
                for i, el in enumerate(target.elts)
                if isinstance(el, ast.Starred)
            ]
            if stars:
                k = stars[0]
                after = n - k - 1
                if isinstance(vt, TTuple):
                    # A fixed tuple: take elements by index and build the starred rest as a list.
                    if len(vt.elems) < n - 1:
                        self.em.emit(
                            'rt::Fatal("ValueError", "not enough values to unpack");'
                        )
                    for i, el in enumerate(target.elts):
                        if i < k:
                            self.assign_value(
                                el,
                                f"std::get<{i}>({tmp})",
                                vt.elems[i],
                                node,
                                raw=True,
                            )
                        elif i == k:
                            assert isinstance(el, ast.Starred) and isinstance(
                                el.value, ast.Name
                            )
                            rest_ty = self.lookup(el.value, store=True).ty
                            elem = (
                                rest_ty.elem
                                if isinstance(rest_ty, TList)
                                else BOTTOM
                            )
                            items = ", ".join(
                                f"std::get<{j}>({tmp})"
                                for j in range(k, len(vt.elems) - after)
                            )
                            code = f"rt::MakeList<{self.ct(elem, node, ': unpacked element')}>({{{items}}})"
                            self.assign_value(
                                el.value, code, rest_ty, node, raw=True
                            )
                        else:
                            j = len(vt.elems) - (n - i)
                            self.assign_value(
                                el,
                                f"std::get<{j}>({tmp})",
                                vt.elems[j],
                                node,
                                raw=True,
                            )
                    return
                self.em.emit(f"rt::CheckUnpackStar({tmp}, {n - 1});")
                et = vt.elem if isinstance(vt, TList) else BOTTOM
                for i, el in enumerate(target.elts):
                    if i < k:
                        self.assign_value(
                            el,
                            f"rt::{container_prefix(vt)}At({tmp}, {i})",
                            et,
                            node,
                            raw=True,
                        )
                    elif i == k:
                        assert isinstance(el, ast.Starred)
                        self.assign_value(
                            el.value,
                            f"rt::StarRest({tmp}, {k}, {after})",
                            vt,
                            node,
                            raw=True,
                        )
                    else:
                        self.assign_value(
                            el,
                            f"rt::{container_prefix(vt)}At({tmp}, {-(n - i)})",
                            et,
                            node,
                            raw=True,
                        )
                return
            if isinstance(vt, (TList, TVTuple)):
                self.em.emit(f"rt::CheckUnpack({tmp}, {n});")
            for k, el in enumerate(target.elts):
                if isinstance(vt, TTuple):
                    self.assign_value(
                        el, f"std::get<{k}>({tmp})", vt.elems[k], node, raw=True
                    )
                else:
                    et = vt.elem if isinstance(vt, (TList, TVTuple)) else BOTTOM
                    self.assign_value(
                        el,
                        f"rt::{container_prefix(vt)}At({tmp}, {k})",
                        et,
                        node,
                        raw=True,
                    )
        else:
            raise CompileError(
                "unsupported assignment target", getattr(node, "lineno", None)
            )

    def cond(self, e: ast.expr) -> str:
        if isinstance(self.analysis.expr_types.get(id(e)), TClass):
            return self.class_truth(self.cg(e), self.type_of(e))
        if isinstance(
            e, ast.BoolOp
        ):  # condition and/or uses only truthiness (operands need not have the same type)
            return (
                "("
                + (" && " if isinstance(e.op, ast.And) else " || ").join(
                    self.cond(v) for v in e.values
                )
                + ")"
            )
        t = self.type_of(e)
        code = self.cg(e)
        if t == MEMORYVIEW:
            return f"(rt::MemoryViewLen({code}) != 0)"
        return code if t == BOOL else f"rt::Truth({code})"

    @staticmethod
    def strip_cond_parens(code: str) -> str:
        """Remove one pair of parentheses that encloses a whole condition."""
        if not (code.startswith("(") and code.endswith(")")):
            return code
        depth = 0
        tokens = scan(code).tokens
        for i, (_, token) in enumerate(tokens):
            if token == "(":
                depth += 1
            elif token == ")":
                depth -= 1
                if depth == 0:
                    return code[1:-1] if i == len(tokens) - 1 else code
        return code

    def st_If(self, s: ast.If) -> None:
        if is_main_guard(s):
            self.stmts(s.body)
            return
        live = self.static_cond(s)
        if (
            live is not None
        ):  # condition with a statically known truth value: do not emit the untaken branch (its types may be undecidable)
            self.stmts(s.body if live else s.orelse)
            return
        self.em.emit(f"if ({self.strip_cond_parens(self.cond(s.test))}) {{")
        self.em.level += 1
        self.stmts(s.body)
        self.em.level -= 1
        orelse = s.orelse
        while orelse:
            if (
                len(orelse) == 1
                and isinstance(orelse[0], ast.If)
                and not is_main_guard(orelse[0])
            ):
                e = orelse[0]
                sv = self.static_cond(e)
                if (
                    sv is False
                ):  # this elif is not taken: continue to the next branch
                    orelse = e.orelse
                    continue
                if (
                    sv is True
                ):  # this elif is always taken: emit as else and finish
                    self.em.emit("} else {")
                    self.em.level += 1
                    self.stmts(e.body)
                    self.em.level -= 1
                    orelse = []
                    continue
                self.em.emit(
                    f"}} else if ({self.strip_cond_parens(self.cond(e.test))}) {{"
                )
                self.em.level += 1
                self.stmts(e.body)
                self.em.level -= 1
                orelse = e.orelse
            else:
                self.em.emit("} else {")
                self.em.level += 1
                self.stmts(orelse)
                self.em.level -= 1
                orelse = []
        self.em.emit("}")

    def ends_block(self, s: ast.stmt) -> bool:
        """If the always-taken branch of an always-None check ends with return/raise, later statements in the same sequence are unreachable."""
        if not isinstance(s, ast.If):
            return False
        live = self.static_cond(s)
        if live is None:
            return False
        return not self.analysis.can_fall_through(
            s.body if live else s.orelse, self.scope
        )

    def live_names(self, body: list) -> set[str]:
        """Names appearing only in the taken paths of body (excluding untaken sides of statically decided ifs)."""
        names: set[str] = set()

        def walk(n: ast.AST) -> None:
            if isinstance(n, ast.Name):
                names.add(n.id)
            if isinstance(n, ast.If):
                live = self.static_cond(n)
                walk(n.test)
                for s in (n.body if live is not False else []) + (
                    n.orelse if live is not True else []
                ):
                    walk(s)
                return
            if isinstance(n, ast.IfExp):
                live = self.static_cond(n)
                walk(n.test)
                for s in ([n.body] if live is not False else []) + (
                    [n.orelse] if live is not True else []
                ):
                    walk(s)
                return
            for c in ast.iter_child_nodes(n):
                walk(c)

        for s in body:
            walk(s)
        return names

    @staticmethod
    def dead_only(v, live: set[str]) -> bool:
        """Do not declare variables with undecidable types (containing BOTTOM) that do not appear in taken code (they appear only in untaken branches)."""
        return (
            not is_complete(v.ty)
            and fill_default(v.ty) is None
            and v.name not in live
        )

    def static_cond(self, node: ast.AST) -> bool | None:
        """If an if/conditional condition is statically decided, its value (recorded by inference in the final iteration), or None."""
        return self.analysis.static_conds.get(id(node))

    def loop_with_else(self, s, gen_loop) -> None:
        flag = self.new_tmp("brk") if s.orelse else None
        if flag:
            self.em.emit(f"bool {flag} = false;")
        self.break_flags.append(flag)
        gen_loop()
        self.break_flags.pop()
        if flag:
            self.em.emit(f"if (!{flag}) {{")
            self.em.level += 1
            self.stmts(s.orelse)
            self.em.level -= 1
            self.em.emit("}")

    def st_While(self, s: ast.While) -> None:
        def gen() -> None:
            self.em.emit(
                f"while ({self.strip_cond_parens(self.cond(s.test))}) {{"
            )
            self.em.level += 1
            self.stmts(s.body)
            self.em.level -= 1
            self.em.emit("}")

        self.loop_with_else(s, gen)

    def st_For(self, s: ast.For) -> None:
        use = self.stream_split_use(s)
        if use:
            cursor, line = self.new_tmp("lines"), self.new_tmp("line")

            def gen() -> None:
                self.em.emit(
                    f"for (auto {cursor} = rt::StreamLineViewCursor({self.cg(s.iter)}); auto {line} = {cursor}();) {{"
                )
                self.em.level += 1
                self.line_views[use] = f"*{line}"
                self.stmts(s.body)
                del self.line_views[use]
                self.em.level -= 1
                self.em.emit("}")

            self.loop_with_else(s, gen)
            return
        self.loop_with_else(
            s,
            lambda: self.gen_for(
                s.target,
                s.iter,
                self.scope,
                lambda: self.stmts(s.body),
                region=[s.target, *s.body],
            ),
        )

    def st_Return(self, s: ast.Return) -> None:
        fi = self.cur_func
        assert fi is not None
        if fi.is_gen:
            self.em.emit("return;")  # end of generator
            return
        if s.value is None and fi.ret != NONE:
            self.em.emit(
                "return {};"
            )  # a bare return in a value-returning function returns None
            return
        if s.value is None or fi.ret == NONE:
            if isinstance(
                s.value, ast.Call
            ):  # `return print(x)`, `return g(x)` (g returns None): emit the call as a statement and return
                self.em.emit(f"{self.cg_call(s.value, as_stmt=True)};")
            elif s.value is not None:
                self.em.emit(f"(void)({self.cg(s.value)});")
            self.em.emit("return;")
            return
        self.em.emit(f"return {self.cg(s.value, fi.ret)};")

    def st_Assert(self, s: ast.Assert) -> None:
        msg = self.cg(s.msg) if s.msg is not None else 'rt::Str("")'
        if s.msg is not None and self.type_of(s.msg) != STR:
            self.note_repr(self.type_of(s.msg))
            msg = f"rt::ToStr({msg})"
        self.em.emit(
            f"rt::Assert({self.cond(s.test)}, {msg}, {'true' if s.msg is not None else 'false'});"
        )

    def st_Delete(self, s: ast.Delete) -> None:
        for t in s.targets:
            if isinstance(t, ast.Name):
                continue  # del of a variable generates no code (the variable type remains)
            assert isinstance(t, ast.Subscript)
            if isinstance(t.slice, ast.Slice):
                sl = t.slice
                self.em.emit(
                    f"rt::DelSlice({self.cg(t.value)}, {self.opt(sl.lower)}, {self.opt(sl.upper)}, "
                    f"{self.opt(sl.step)});"
                )
                continue
            bt = self.type_of(t.value)
            if isinstance(bt, TDict):
                self.note_key_repr(bt, self.type_of(t.slice))
            self.em.emit(
                f"rt::{container_prefix(bt)}DelItem({self.cg(t.value)}, {self.index_code(t.slice, bt)});"
            )

    # ------------------------------------------------------------ for loops
    def check_target(self, target: ast.expr, vt: Type, node: ast.AST) -> None:
        """Check that a value of type vt can be passed to the target variable type (including tuple unpacking)."""
        if isinstance(target, ast.Name):
            self.check_types(vt, self.lookup(target, store=True).ty, node)
        elif (
            isinstance(target, ast.Tuple)
            and isinstance(vt, TTuple)
            and len(target.elts) == len(vt.elems)
        ):
            for el, et in zip(target.elts, vt.elems):
                self.check_target(el, et, node)

    def assign_loop_var(
        self, target: ast.expr, value: str, vt: Type, node: ast.AST
    ) -> None:
        """Assign the iteration variable in a for statement; check that the element type and variable type agree."""
        self.check_target(target, vt, node)
        self.assign_value(target, value, vt, node, raw=True)

    def gen_for(
        self,
        target: ast.expr,
        it: ast.expr,
        iter_scope: Scope,
        body_cb,
        region: list[ast.AST] | None = None,
    ) -> None:
        """Emit a loop, borrowing the iterable handle when possible.

        The region includes the target and body. If it cannot rebind the
        iterable variable, the handle need not be copied.
        """
        em = self.em

        def with_scope(sc: Scope, fn):
            saved = self.scope
            self.scope = sc
            try:
                return fn()
            finally:
                self.scope = saved

        range_call = None
        range_slice = None
        reverse_range = False
        if isinstance(it, ast.Subscript) and isinstance(it.slice, ast.Slice):
            range_call, range_slice = it.value, it.slice
        elif (
            isinstance(it, ast.Call)
            and isinstance(it.func, ast.Name)
            and it.func.id == "reversed"
            and len(it.args) == 1
        ):
            range_call = it.args[0]
            range_slice = ast.Slice(lower=None, upper=None, step=None)
            reverse_range = True
        if (
            isinstance(range_call, ast.Call)
            and isinstance(range_call.func, ast.Name)
            and range_call.func.id == "range"
        ):
            call, sl = range_call, range_slice
            assert sl is not None
            arg_t = [self.type_of(a) for a in call.args]
            arg_code = [
                with_scope(iter_scope, lambda a=a: self.cg(a))
                for a in call.args
            ]
            arg_names = [self.new_tmp("arg") for _ in call.args]
            args = [
                self.unwrap(
                    c,
                    "TypeError",
                    "'NoneType' object cannot be interpreted as an integer",
                )
                if isinstance(t, TOpt)
                else c
                for c, t in zip(arg_names, arg_t)
            ]
            args = [self.as_int(c, unopt(t)) for c, t in zip(args, arg_t)]
            if len(args) == 1:
                start, stop, step = "0", args[0], "1"
            elif len(args) == 2:
                start, stop, step = args[0], args[1], "1"
            else:
                start, stop, step = args
            a, b, st, lo, hi, stride, sliced, index, value = (
                self.new_tmp(x)
                for x in (
                    "a",
                    "b",
                    "s",
                    "lo",
                    "hi",
                    "step",
                    "range",
                    "index",
                    "value",
                )
            )
            em.emit("{")
            em.level += 1
            for name, code in zip(arg_names, arg_code):
                em.emit(f"auto {name} = {code};")
            em.emit(f"rt::Int {a} = {start};")
            em.emit(f"rt::Int {b} = {stop};")
            em.emit(f"rt::Int {st} = {step};")
            em.emit(f"rt::CheckRangeStep({st});")
            for name, part in (
                (lo, sl.lower),
                (hi, sl.upper),
                (stride, sl.step),
            ):
                code = (
                    "std::optional<rt::Int>(-1)"
                    if reverse_range and name == stride
                    else with_scope(
                        iter_scope, lambda part=part: self.opt(part)
                    )
                )
                em.emit(f"auto {name} = {code};")
            em.emit(
                f"auto {sliced} = rt::SliceRange({a}, {b}, {st}, {lo}, {hi}, {stride});"
            )
            wide_type = "rt::Int" if self.bigint else "__int128"
            em.emit(f"{wide_type} {value} = {sliced}.first;")
            em.emit(
                f"for ({wide_type} {index} = 0; {index} < {sliced}.length; ++{index}, {value} += {sliced}.step) {{"
            )
            em.level += 1
            self.assign_loop_var(
                target, f"static_cast<rt::Int>({value})", INT, it
            )
            body_cb()
            em.level -= 1
            em.emit("}")
            em.level -= 1
            em.emit("}")
            return

        if (
            isinstance(it, ast.Call)
            and isinstance(it.func, ast.Name)
            and it.func.id == "range"
        ):
            args = [
                with_scope(iter_scope, lambda a=a: self.cg(a)) for a in it.args
            ]
            arg_t = [self.type_of(a) for a in it.args]
            args = [
                self.unwrap(
                    c,
                    "TypeError",
                    "'NoneType' object cannot be interpreted as an integer",
                )
                if isinstance(t, TOpt)
                else c
                for c, t in zip(args, arg_t)
            ]
            args = [self.as_int(c, unopt(t)) for c, t in zip(args, arg_t)]
            if len(args) == 1:
                start, stop, step = "0", args[0], "1"
            elif len(args) == 2:
                start, stop, step = args[0], args[1], "1"
            else:
                start, stop, step = args
            step_expr = it.args[2] if len(it.args) == 3 else None
            constant_step = (
                with_scope(iter_scope, lambda: self.const_int_of(step_expr))
                if step_expr is not None
                else 1
            )
            i, b = self.new_tmp("i"), self.new_tmp("b")
            unit_step = constant_step in (1, -1)
            if unit_step:
                # Evaluate bounds once, left to right. A unit step cannot
                # overflow because the stop value is excluded.
                comparison, advance = (
                    ("<", "++") if constant_step == 1 else (">", "--")
                )
                em.emit(
                    f"for (rt::Int {i} = {start}, {b} = {stop}; "
                    f"{i} {comparison} {b}; {advance}{i}) {{"
                )
            else:
                a, st = self.new_tmp("a"), self.new_tmp("s")
                em.emit("{")
                em.level += 1
                em.emit(
                    f"rt::Int {a} = {start}; rt::Int {b} = {stop}; rt::Int {st} = {step};"
                )
                em.emit(f"rt::CheckRangeStep({st});")
                em.emit(
                    f"for (rt::Int {i} = {a}; rt::RangeContinues({i}, {b}, {st}); "
                    f"{i} = rt::RangeNext({i}, {b}, {st})) {{"
                )
            em.level += 1
            self.assign_loop_var(target, i, INT, it)
            body_cb()
            em.level -= 1
            em.emit("}")
            if not unit_step:
                em.level -= 1
                em.emit("}")
            return

        it_type = self.type_of(it)
        if isinstance(it_type, TIter):
            n = self.new_tmp("it")
            em.emit("{")
            em.level += 1
            em.emit(
                f"auto {n} = {with_scope(iter_scope, lambda: self.cg(it))};"
            )
            em.emit(f"while (rt::HasNext({n})) {{")
            em.level += 1
            self.assign_loop_var(target, f"rt::Next({n})", it_type.elem, it)
            body_cb()
            em.level -= 1
            em.emit("}")
            em.level -= 1
            em.emit("}")
            return

        if is_text_stream_type(it_type):
            # Iterate a stream one line at a time so input() keeps reading
            # the same underlying position after a break.
            code = with_scope(iter_scope, lambda: self.cg(it))
            if isinstance(it_type, TOpt):
                code = self.unwrap(
                    code, "TypeError", "'NoneType' object is not iterable"
                )
            if unopt(it_type) != TEXT_STREAM:
                code = f"rt::TextStreamOf({code})"
            n = self.new_tmp("it")
            em.emit("{")
            em.level += 1
            em.emit(f"auto {n} = rt::StreamLineIter({code});")
            em.emit(f"while (rt::HasNext({n})) {{")
            em.level += 1
            self.assign_loop_var(target, f"rt::Next({n})", STR, it)
            body_cb()
            em.level -= 1
            em.emit("}")
            em.level -= 1
            em.emit("}")
            return

        if (
            isinstance(it, ast.Call)
            and isinstance(it.func, ast.Name)
            and it.func.id == "zip"
        ):
            names = []
            prefixes = []
            em.emit("{")
            em.level += 1
            for index, a in enumerate(it.args):
                n = self.new_tmp("z")
                names.append(n)
                later = (
                    [*it.args[index + 1 :], *region]
                    if region is not None
                    else None
                )
                bind = (
                    "const auto&"
                    if later is not None
                    and self.representation.keeps_binding(a, later)
                    else "auto"
                )
                code, prefix = self.iter_source(a, iter_scope)
                em.emit(f"{bind} {n} = {code};")
                prefixes.append(prefix)
            k = self.new_tmp("k")
            lens = ", ".join(
                f"rt::{p}Len({n})" for n, p in zip(names, prefixes)
            )
            em.emit(f"int64_t {k}_n = rt::Min({lens});")
            em.emit(f"for (int64_t {k} = 0; {k} < {k}_n; ++{k}) {{")
            em.level += 1
            elems = ", ".join(
                f"rt::{p}At({n}, {k})" for n, p in zip(names, prefixes)
            )
            vt = self.zip_elem_type(it)
            self.assign_loop_var(target, f"std::make_tuple({elems})", vt, it)
            body_cb()
            em.level -= 1
            em.emit("}")
            em.level -= 1
            em.emit("}")
            return

        if isinstance(unopt(self.type_of(it)), TRange):
            n = self.new_tmp("range_it")
            em.emit("{")
            em.level += 1
            em.emit(
                f"auto {n} = rt::RangeIter({with_scope(iter_scope, lambda: self.cg(it))});"
            )
            em.emit(f"while (rt::HasNext({n})) {{")
            em.level += 1
            self.assign_loop_var(target, f"rt::Next({n})", INT, it)
            body_cb()
            em.level -= 1
            em.emit("}")
            em.level -= 1
            em.emit("}")
            return

        enum_start = None
        src = it
        if (
            isinstance(it, ast.Call)
            and isinstance(it.func, ast.Name)
            and it.func.id == "enumerate"
        ):
            src = it.args[0]
            if len(it.args) == 2:
                enum_start = it.args[1]
        em.emit("{")
        em.level += 1
        n = self.new_tmp("it")
        later = (
            [enum_start, *region]
            if enum_start is not None and region is not None
            else region
        )
        bind = (
            "const auto&"
            if later is not None
            and self.representation.keeps_binding(src, later)
            else "auto"
        )
        code, src_prefix = self.iter_source(src, iter_scope)
        em.emit(f"{bind} {n} = {code};")
        start_name = None
        if enum_start is not None:
            start_name = self.new_tmp("start")
            start = with_scope(
                iter_scope,
                lambda: self.as_int(
                    self.cg(enum_start), self.type_of(enum_start)
                ),
            )
            em.emit(f"rt::Int {start_name} = {start};")
        k = self.new_tmp("k")
        em.emit(
            f"for (int64_t {k} = 0; {k} < rt::{src_prefix}Len({n}); ++{k}) {{"
        )
        em.level += 1
        if src is not it:
            first = f"rt::IAdd(rt::Int({k}), {start_name})" if start_name else k
            vt = TTuple((INT, self.elem_of_source(src)))
            self.assign_loop_var(
                target,
                f"std::make_tuple((rt::Int)({first}), rt::{src_prefix}At({n}, {k}))",
                vt,
                it,
            )
        else:
            self.assign_loop_var(
                target,
                f"rt::{src_prefix}At({n}, {k})",
                self.elem_of_source(src),
                it,
            )
        body_cb()
        em.level -= 1
        em.emit("}")
        em.level -= 1
        em.emit("}")

    def iter_source(self, a: ast.expr, scope: Scope) -> tuple[str, str]:
        """Code for an iterable value and the runtime container prefix of its type."""
        saved = self.scope
        self.scope = scope
        try:
            code = self.cg(a)
            ta = self.type_of(a)
            if isinstance(ta, TOpt):
                code = self.unwrap(
                    code, "TypeError", "'NoneType' object is not iterable"
                )
                ta = unopt(ta)
            # Iterate set and dict over a list snapshot so mutation during iteration is safe
            if isinstance(ta, TClass):
                return self.class_iter_code(code, ta), "List"
            if ta == BYTES:
                return (
                    f"rt::BytesToList({code})",
                    "List",
                )  # iterating bytes yields int
            if isinstance(ta, TUnion):
                elem = self.ct(self.elem_of_source(a), a)
                return f"rt::UnionToList<{elem}>({code})", "List"
            if isinstance(ta, TTuple):
                return self.as_list_code(code, ta), "List"
            if (
                isinstance(ta, (TSet, TDict, TDeque, TVTuple, TIter))
                or ta in LIBS.iterables
            ):
                return (
                    f"rt::AsList({code})",
                    "List",
                )  # iterable library types such as files become a list of remaining lines
            return code, container_prefix(ta)
        finally:
            self.scope = saved

    def elem_of_source(self, a: ast.expr) -> Type:
        if (
            isinstance(a, ast.Call)
            and isinstance(a.func, ast.Name)
            and a.func.id == "range"
        ):
            return INT
        t = self.type_v(a)
        lv = self.analysis.as_list_type(t)
        if lv is None:
            raise CompileError(
                f"{t} is not iterable", getattr(a, "lineno", None)
            )
        return lv.elem

    def zip_elem_type(self, it: ast.Call) -> Type:
        return TTuple(tuple(self.elem_of_source(a) for a in it.args))

    # ------------------------------------------------------------ expressions
    FRESH_CALLS = {"list", "set", "dict", "deque", "defaultdict", "Counter"}

    def is_fresh(self, e: ast.expr) -> bool:
        """Whether this is a newly built empty container (`[]`, `{}`, `set()`, etc.); its type follows the destination."""
        if isinstance(
            e,
            (
                ast.List,
                ast.Set,
                ast.Dict,
                ast.Tuple,
                ast.ListComp,
                ast.SetComp,
                ast.DictComp,
                ast.Constant,
            ),
        ):
            return True  # element expressions are checked individually in cg
        if isinstance(e, ast.Call):
            f = e.func
            name = (
                f.id
                if isinstance(f, ast.Name)
                else (f.attr if isinstance(f, ast.Attribute) else "")
            )
            path = self.analysis.native_path(
                f, self.scope
            )  # resolve aliases such as `DD = defaultdict` to the original name
            if path is not None:
                name = path.rsplit(".", 1)[-1]
            return name == "defaultdict" or (
                name in self.FRESH_CALLS and not e.args
            )
        if isinstance(e, ast.IfExp):
            return self.is_fresh(e.body) and self.is_fresh(e.orelse)
        return False

    def check_flow(self, e: ast.expr, expected: Type) -> None:
        """Check for a container type mismatch when passing expression e to a destination of type expected."""
        src = self.analysis.expr_types.get(id(e))
        if src is None and isinstance(e, ast.Name):
            v = self.analysis.var_of(e, self.scope)
            src = v.ty if v is not None else None
        if (
            src is None
            or not is_complete(expected)
            or (not is_complete(src) and self.is_fresh(e))
        ):
            return
        if self.builds_as(e, src, expected) or self.converts_to_union_list(
            e, src, expected
        ):
            return
        self.check_types(src, expected, e)

    FRESH_LIST_METHODS = {"split", "rsplit", "splitlines", "copy"}
    FRESH_LIST_FUNCS = {"list", "sorted", "map"}

    def converts_to_union_list(
        self, e: ast.expr, src: Type, expected: Type
    ) -> bool:
        """Whether e produces a fresh list[T] and the destination element union has T as an arm.

        The new list has no other references, so it can be copied to a list with union elements (`rt::ToUnionList`).
        """
        src, expected = unopt(src), unopt(expected)
        if not (
            isinstance(src, TList)
            and isinstance(expected, TList)
            and isinstance(expected.elem, TUnion)
            and src.elem in expected.elem.arms
        ):
            return False
        if isinstance(e, ast.Subscript):
            return isinstance(e.slice, ast.Slice) and isinstance(
                self.type_of(e.value), TList
            )
        if isinstance(e, ast.BinOp):
            return isinstance(e.op, ast.Add) or (
                isinstance(e.op, ast.Mult) and not self.is_fresh_repeat(e)
            )
        if not isinstance(e, ast.Call):
            return False
        f = e.func
        if isinstance(f, ast.Attribute):
            if f.attr == "readlines":
                if (
                    self.analysis.native_path(f.value, self.scope)
                    in STREAM_SLOTS
                ):
                    return True
                receiver = self.analysis.expr_types.get(id(f.value))
                return receiver is not None and (
                    is_text_stream_type(receiver) or receiver == BINARY_STREAM
                )
            return f.attr in self.FRESH_LIST_METHODS
        return (
            isinstance(f, ast.Name)
            and f.id in self.FRESH_LIST_FUNCS
            and self.analysis.var_of(f, self.scope) is None
        )

    def is_deque_of_literal(self, e: ast.expr) -> bool:
        """Whether this is `deque([...])` (a deque built from a literal or comprehension)."""
        if not (
            isinstance(e, ast.Call)
            and e.args
            and isinstance(e.args[0], (ast.List, ast.ListComp))
        ):
            return False
        path = self.analysis.native_path(e.func, self.scope)
        return path is not None and path.rsplit(".", 1)[-1] == "deque"

    def is_fresh_repeat(self, e: ast.expr) -> bool:
        """Whether this is `[x] * n` or `[x] * a * b`, repeating a literal or comprehension."""
        if isinstance(e, (ast.List, ast.ListComp)):
            return True
        return (
            isinstance(e, ast.BinOp)
            and isinstance(e.op, ast.Mult)
            and (self.is_fresh_repeat(e.left) or self.is_fresh_repeat(e.right))
        )

    def builds_as(self, e: ast.expr, src: Type, expected: Type) -> bool:
        """Whether e is a newly built container expression that can be built directly as the expected type (with union-widened elements).

        A variable with mismatched element types becomes list[union]. If the expression passed to it is a literal, a comprehension, or `[x] * n`,
        built on the spot, it can be built as the expected type; no other container shares it (build it widened from the start).
        """
        if self.is_deque_of_literal(e):
            return (
                isinstance(expected, TDeque)
                and isinstance(src, TDeque)
                and join(src, expected, elem_union=True) == expected
            )
        if not isinstance(
            e, (ast.List, ast.ListComp, ast.BinOp, ast.Tuple, ast.Dict)
        ):
            return False
        if isinstance(e, ast.BinOp) and not (
            self.is_fresh_repeat(e)
            or (
                isinstance(e.op, ast.Add)
                and isinstance(src, TList)
                and isinstance(expected, TList)
            )
        ):
            return False
        try:
            return join(unopt(src), unopt(expected), elem_union=True) == unopt(
                expected
            )  # src can widen to expected (union elements, tuple[T, ...])
        except JoinError:
            return False

    def check_types(self, src: Type, expected: Type, node: ast.AST) -> None:
        if mismatch(src, expected):
            raise CompileError(
                f"type mismatch: using a value of {emitted(src)} as {expected} "
                "(the element type of the same container was decided differently through another path; "
                "add a type annotation or insert elements before using an empty container)",
                getattr(node, "lineno", None),
            )

    def cg(
        self,
        e: ast.expr,
        expected: Type | None = None,
        *,
        cast_to: str | None = None,
    ) -> str:
        m = getattr(self, "cg_" + type(e).__name__, None)
        if m is None:
            raise CompileError(
                f"unsupported expression: {type(e).__name__}",
                getattr(e, "lineno", None),
            )
        if expected is not None:
            self.check_flow(e, expected)
        ud = (
            self.analysis.union_memo.get(id(e))
            if self.analysis.union_seen
            else None
        )
        if id(e) in self.expr_overrides:
            code = self.expr_overrides[id(e)]
        elif (
            self.analysis.union_seen and id(e) in self.analysis.chain_lowered
        ):  # chained comparison involving a union
            code = self.cg(self.analysis.chain_lowered[id(e)], expected)
        elif (
            ud is not None
        ):  # operations with a union operand dispatch to per-arm code at runtime
            code = self.cg_dispatch(ud[1], expected, False)  # type: ignore[arg-type]
        else:
            code = (
                m(e, as_stmt=False, expected=expected)
                if m == self.cg_Call
                else m(e, expected)
            )
        target = unopt(expected) if expected is not None else None
        src = self.analysis.expr_types.get(id(e))
        emitted = self.resolved_types.pop(id(e), src)
        result = emitted
        if (
            isinstance(target, TList)
            and src is not None
            and self.converts_to_union_list(e, src, target)
        ):
            code = f"rt::ToUnionList<{self.ct(target.elem, e)}>({code})"
            result = target
        if isinstance(target, TUnion):
            if isinstance(expected, TOpt) and isinstance(src, TOpt):
                if src != expected:
                    code = f"rt::UnionOptionalAdopt<{self.ct(expected.inner, e)}>({code})"
                result = expected
            else:
                code = self.union_code(code, emitted, target, e)
                if emitted is not None:
                    result = target
        if isinstance(target, TVTuple) and isinstance(src, TTuple):
            code = f"rt::ToVTuple<{self.ct(target.elem, e)}>({code})"  # tuples are immutable, so they can be rebuilt as tuple[T, ...]
            result = target
        elif (
            isinstance(target, TVTuple)
            and isinstance(src, TVTuple)
            and target != src
        ):
            code = f"rt::ConvertValue<{self.ct(target, e)}>({code})"
            result = target
        elif (
            isinstance(expected, TOpt)
            and isinstance(expected.inner, TVTuple)
            and isinstance(src, TOpt)
            and isinstance(src.inner, TTuple)
        ):
            code = f"rt::ToOptVTuple<{self.ct(expected.inner.elem, e)}>({code})"
            result = expected
        if (
            id(e) in self.analysis.union_applied
        ):  # unwrap a union value as the used type, checked at runtime
            narrow = self.analysis.union_narrow[id(e)]
            code = self.poly_narrow_code(code, narrow)
            result = narrow[1]
        if (
            self.bigint
            and expected == FLOAT
            and self.analysis.expr_types.get(id(e)) == INT
        ):
            code = (
                f"(double)({code})"  # Int does not implicitly convert to double
            )
            result = FLOAT
        if (
            isinstance(e, ast.Constant)
            and e.value is None
            and isinstance(expected, (TClass, TOpt))
            and not isinstance(target, TUnion)
        ):
            result = expected
        return (
            self.cast_if_needed(code, cast_to, result)
            if cast_to is not None
            else code
        )

    def union_code(
        self, code: str, src: Type | None, dst: TUnion, e: ast.AST | None
    ) -> str:
        """Convert a value of type src to union dst (an arm if src is an arm; rebuild a union by arm mapping)."""
        if src is None or src == dst:
            return code
        if isinstance(src, TOpt):
            # An Optional used in a non-Optional union context: None is not
            # representable in dst, so stop with a TypeError at runtime.
            inner = self.unwrap(
                code, "TypeError", "'NoneType' object cannot be used here"
            )
            return self.union_code(inner, src.inner, dst, e)
        du = self.ct(dst, e)
        if isinstance(src, TUnion):
            indices = []
            for arm in src.arms:
                match = match_union_arm(arm, dst.arms)
                if match is None:
                    raise CompileError(
                        f"cannot convert {src} to {dst}: no unique compatible arm for {arm}",
                        getattr(e, "lineno", None),
                    )
                if self.settled(arm) != self.settled(match[1]):
                    raise CompileError(
                        f"cannot convert {src} to {dst}: the source arm {arm} "
                        f"is undecided (assumed {self.settled(arm)}); add a type "
                        "annotation or insert elements before using the container",
                        getattr(e, "lineno", None),
                    )
                indices.append(match[0])
            return f"rt::UnionConvert<{du}>({code}, std::array<size_t, {len(src.arms)}>{{{', '.join(str(i) for i in indices)}}})"
        if src in dst.arms:
            return f"{du}::Of<{dst.arms.index(src)}>({code})"
        if src in (INT, FLOAT, BOOL) and COMPLEX in dst.arms:
            return f"{du}::Of<{dst.arms.index(COMPLEX)}>(rt::ToComplex({code}))"
        if src == NONE:
            nullable = [
                i
                for i, arm in enumerate(dst.arms)
                if isinstance(arm, TClass) and arm.nullable
            ]
            if len(nullable) == 1:
                index = nullable[0]
                return f"{du}::Of<{index}>({self.ct(dst.arms[index], e)}())"
        if isinstance(src, TClass):
            compatible = [
                i
                for i, arm in enumerate(dst.arms)
                if isinstance(arm, TClass)
                and is_subclass(src.name, arm.name)
                and (arm.nullable or not src.nullable)
            ]
            if len(compatible) == 1:
                return f"{du}::Of<{compatible[0]}>({code})"
        match = match_union_arm(src, dst.arms)
        if match is not None:
            index, arm = match
            if self.settled(src) != self.settled(arm):
                raise CompileError(
                    f"cannot convert {src} to {dst}: the source is undecided "
                    f"(assumed {self.settled(src)}); add a type annotation or "
                    "insert elements before using the container",
                    getattr(e, "lineno", None),
                )
            # Equal settled types have the same representation. Wrap the
            # original handle so mutations through the union remain visible.
            return f"{du}::Of<{index}>({code})"
        return code

    def poly_narrow_code(self, code: str, n: tuple[Type, Type, str]) -> str:
        raw, want, what = n
        if what.startswith("class_else:"):
            cls = what.removeprefix("class_else:")
            if want == NONE:
                return f"((void)({code}), rt::NoneType{{}})"
            source = unopt(raw)
            if isinstance(source, TUnion):
                result = self.ct(want)
                inner = want.inner if isinstance(want, TOpt) else want
                cases = []
                value = "(*value_)" if isinstance(raw, TOpt) else "value_"
                for i, arm in enumerate(source.arms):
                    if isinstance(arm, TClass) and arm.name == cls:
                        cases.append(f"case {i}: return {result}{{}};")
                        continue
                    item = f"std::get<{i}>({value}.v)"
                    if isinstance(inner, TUnion):
                        item = self.union_code(item, arm, inner, None)
                    cases.append(f"case {i}: return {result}({item});")
                empty = (
                    f"if (!value_) return {result}{{}}; "
                    if isinstance(raw, TOpt)
                    else ""
                )
                return f"([&](const auto& value_) -> {result} {{ {empty}switch ({value}.v.index()) {{ {' '.join(cases)} }} __builtin_unreachable(); }})({code})"
        if what.startswith("pick"):
            return f"std::get<{what[4:]}>(({code}).v)"
        if want == INT:
            return f"rt::UnionAsInt({code}, {1 if what == 'index' else 0})"
        if want == TList(STR):
            return f"rt::UnionListAsStr({code})"
        raise CompileError(
            "internal error: target type for union extraction", 0
        )

    def cg_NamedExpr(self, e: ast.NamedExpr, expected) -> str:
        """Lower `(x := value)` to the C++ assignment expression `(x = value)` (the assigned value is the expression value)."""
        v = self.lookup(e.target, store=True)  # type: ignore[arg-type]
        return f"({self.cname(v)} = {self.cg(e.value, v.ty)})"

    def cg_Constant(self, e: ast.Constant, expected) -> str:
        v = e.value
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, int):
            if self.bigint:  # make it Int so functions taking Int are selected
                if not -(1 << 63) < v < (1 << 63):  # not writable with INT64_C
                    return f'rt::Int::FromString("{v}")'
                return f"rt::Int(INT64_C({v}))"
            return f"INT64_C({v})"
        if isinstance(v, float):
            if v != v or v in (
                float("inf"),
                float("-inf"),
            ):  # constants such as 1e309 become inf
                return (
                    "std::numeric_limits<double>::infinity()"
                    if v > 0
                    else "(-std::numeric_limits<double>::infinity())"
                )
            return repr(v)
        if isinstance(v, complex):
            real = self.cg_Constant(ast.Constant(v.real), FLOAT)
            imag = self.cg_Constant(ast.Constant(v.imag), FLOAT)
            return f"rt::Complex({real}, {imag})"
        if isinstance(v, str):
            return cpp_str(v)
        if isinstance(v, bytes):
            return f"rt::Bytes({cpp_str(v.decode('ascii'))})"
        if v is None:
            if isinstance(expected, (TClass, TOpt)):
                return f"{self.ct(expected, e)}()"  # empty reference or empty Optional
            return "rt::NoneType{}"
        raise CompileError("unsupported constant", e.lineno)

    def cg_Name(self, e: ast.Name, expected) -> str:
        builtin_class = self.analysis.builtin_class_refs.get(id(e))
        if builtin_class is not None:
            return f'rt::ClassRef{{"{builtin_class}"}}'
        if self.analysis.var_of(e, self.scope) is None:
            path = self.analysis.native_path(e, self.scope)
            if path in LIBS.consts:
                return LIBS.consts[path][1]
            value = self.native_func_value(path)
            if value is not None:
                return value
            if e.id in self.analysis.classes:
                return f'rt::ClassRef{{"{e.id}", true}}'
            nfi = self.analysis.func_of(e.id, self.scope)
            if nfi is not None and nfi.parent is not None:
                return self.fcname(
                    nfi
                )  # a nested function value is its std::function variable
            return self.func_value_code(
                e, expected
            )  # use the function as a value
        return self.cname(self.lookup(e))

    BUILTIN_TYPE_NAMES = {
        INT: "int",
        FLOAT: "float",
        COMPLEX: "complex",
        STR: "str",
        BOOL: "bool",
        BYTES: "bytes",
        NONE: "NoneType",
        TRange(): "range",
    }

    @staticmethod
    def native_func_value(path: str | None) -> str | None:
        spec = LIBS.funcs.get(path or "")
        if spec is None or spec.callable_type is None:
            return None
        ft = spec.callable_type
        names = {
            param.name: f"arg{i}" if i < len(ft.params or ()) else param.default
            for i, param in enumerate(spec.params)
        }
        args = ", ".join(
            f"{ctype(ty)} arg{i}" for i, ty in enumerate(ft.params or ())
        )
        result = spec.cpp.format_map(names)
        receiver = STDIO_METHOD_RECEIVERS.get(path or "")
        capture = ""
        if receiver is not None:
            attr = spec.path.rsplit(".", 1)[-1]
            capture = f'stream = rt::BindTextStream({receiver}, "{attr}")'
            result = result.replace(receiver, "stream", 1)
        return f"{ctype(ft)}([{capture}]({args}) {{ return {result}; }})"

    def class_ref_value(self, code: str, ty: Type, node: ast.AST) -> str:
        if isinstance(ty, TOpt):
            value = self.new_tmp("object")
            present = self.class_ref_value(f"*{value}", ty.inner, node)
            return f'([&](const auto& {value}) {{ return {value} ? {present} : rt::ClassRef{{"NoneType"}}; }})({code})'
        if isinstance(ty, TClass):
            cls = self.analysis.classes[ty.name]
            name = (
                "value->PyClassName()"
                if cls.base or cls.children
                else f'"{ty.name}"'
            )
            return f'([&](const auto& value) {{ return value ? rt::ClassRef{{{name}, true}} : rt::ClassRef{{"NoneType"}}; }})({code})'
        if isinstance(ty, TUnion):
            value = self.new_tmp("object")
            cases = " ".join(
                f"case {i}: return {self.class_ref_value(f'std::get<{i}>({value}.v)', arm, node)};"
                for i, arm in enumerate(ty.arms)
            )
            return f"([&](const auto& {value}) {{ switch ({value}.v.index()) {{ {cases} }} __builtin_unreachable(); }})({code})"
        if ty == EXC:
            return f"rt::ClassRef{{({code}).type}}"
        names = {
            TList: "list",
            TDict: "dict",
            TSet: "set",
            TTuple: "tuple",
            TVTuple: "tuple",
            TDeque: "deque",
        }
        if isinstance(ty, TArray):
            name = ty.code if ty.code in ("range", "bytearray") else "array"
        elif isinstance(ty, TDict) and ty.kind:
            name = ty.kind
        elif ty == CLASS_REF:
            name = "type"
        else:
            name = self.BUILTIN_TYPE_NAMES.get(ty) or names.get(type(ty))
        if name is None:
            raise CompileError(
                f"Class references for {ty} are not supported",
                getattr(node, "lineno", None),
            )
        return f'((void)({code}), rt::ClassRef{{"{name}"}})'

    def cg_Attribute(self, e: ast.Attribute, expected) -> str:
        if e.attr in ("start", "stop", "step") and isinstance(
            self.type_v(e.value), TRange
        ):
            return f"({self.cg(e.value)}).{e.attr}"
        builtin_class = self.analysis.builtin_class_refs.get(id(e))
        if builtin_class is not None:
            return f'rt::ClassRef{{"{builtin_class}"}}'
        if e.attr == "__name__":
            cls = self.analysis.class_ref(e.value, self.scope)
            if cls is not None and e.attr not in cls.class_vars:
                return f'rt::Str("{cls.name}")'
            if self.type_v(e.value) == CLASS_REF:
                return f"({self.recv_code(e)}).name"
        path = self.analysis.native_path(e, self.scope)
        if path in LIBS.consts:
            return LIBS.consts[path][1]
        if qualified_builtin(path) in self.analysis.FUNC_BUILTINS:
            return self.func_value_code(e, expected)
        value = self.native_func_value(path)
        if value is not None:
            return value
        if e.attr == "__class__" and self.type_of(e) == CLASS_REF:
            cls = self.class_of(e.value)
            if cls is None or not any(
                e.attr in fields
                for fields in (
                    cls.fields,
                    cls.props,
                    cls.class_vars,
                    cls.methods,
                )
            ):
                return self.class_ref_value(
                    self.cg(e.value), self.type_of(e.value), e
                )
        if e.attr == "__next__" and isinstance(self.type_v(e.value), TIter):
            iterator = self.recv_code(e)
            return f"{ctype(self.type_of(e))}([iterator = {iterator}]() {{ return rt::Next(iterator); }})"
        code = self.cg_class_attr(e)
        if code is not None:
            return code
        if self.type_v(e.value) == EXC and e.attr == "args":
            return f"rt::ExcArgs({self.cg(e.value)})"
        aspec = LIBS.attrs.get(
            (self.type_v(e.value), e.attr)
        )  # attribute of a library type
        if aspec is not None:
            return LIBS.emit_attr(self, aspec, e.value, e.attr)
        at = self.type_v(e.value)
        if isinstance(at, TQueue) and e.attr == "maxsize":
            return f"({self.cg(e.value)}).Maxsize()"
        if (
            isinstance(at, TArray)
            and at.code != "bytearray"
            and e.attr in ("typecode", "itemsize")
        ):
            from .libs.array_lib import ITEMSIZE

            return self.ordered(
                [e.value],
                [self.cg(e.value)],
                lambda c: (
                    cpp_str(at.code)
                    if e.attr == "typecode"
                    else f"INT64_C({ITEMSIZE[at.code]})"
                ),
            )
        if at == STR and e.attr in (
            "index",
            "find",
            "rindex",
            "rfind",
            "count",
        ):
            return self.func_value_code(e, expected)
        raise CompileError("attribute access is not supported", e.lineno)

    def scalar_arg(self, e: ast.expr, code: str) -> str:
        """Keep const-reference runtime calls from taking a scalar's address."""
        if isinstance(e, ast.Name):
            t = self.type_of(e)
            if t in (FLOAT, BOOL) or (t == INT and not self.bigint):
                return f"{self.ct(t)}({code})"
        return code

    def cg_JoinedStr(self, e: ast.JoinedStr, expected) -> str:
        vals = [v for v in e.values if isinstance(v, ast.FormattedValue)]
        for v in vals:
            self.note_repr(self.type_of(v.value))
        codes = [self.cg(v.value) for v in vals]

        def build(cs: list[str]) -> str:
            parts = ["rt::Str()"]
            it = iter(zip(vals, cs))
            for v in e.values:
                if isinstance(v, ast.Constant):
                    assert isinstance(v.value, str)
                    parts.append(cpp_str(v.value))
                else:
                    fv, c = next(it)
                    dynamic = self.analysis.has_nested_spec(fv.format_spec)
                    spec = (
                        ""
                        if dynamic
                        else self.analysis.format_spec_text(fv.format_spec)
                    )
                    if fv.conversion == 114:  # !r
                        c = f"rt::Str(rt::Repr({c}))"
                    elif fv.conversion == 115:  # !s
                        c = f"rt::Str(rt::ToStr({c}))"
                    elif fv.conversion == 97:  # !a
                        raise CompileError("!a is not supported", e.lineno)
                    elif spec or dynamic:
                        c = self.scalar_arg(fv.value, c)
                    if (spec or dynamic) and isinstance(
                        self.type_of(fv.value), TOpt
                    ):
                        c = self.unwrap(
                            c,
                            "TypeError",
                            "unsupported format string passed to NoneType.__format__",
                        )
                    if dynamic:  # a format spec with nested {} builds the string at runtime
                        assert fv.format_spec is not None
                        parts.append(
                            f"rt::Format({c}, {self.cg(fv.format_spec)})"
                        )
                    elif spec:
                        parts.append(f"rt::Format({c}, {cpp_str(spec)})")
                    else:
                        parts.append(f"rt::ToStr({c})")
            return "(" + " + ".join(parts) + ")"

        return self.ordered([v.value for v in vals], codes, build)

    def cg_UnaryOp(self, e: ast.UnaryOp, expected) -> str:
        t = self.type_v(e.operand)
        x = self.cg(e.operand)
        if isinstance(self.type_of(e.operand), TOpt) and not isinstance(
            e.op, ast.Not
        ):
            sym = {ast.USub: "-", ast.UAdd: "+", ast.Invert: "~"}[type(e.op)]
            x = self.unwrap(
                x, "TypeError", f"bad operand type for unary {sym}: 'NoneType'"
            )
        if isinstance(e.op, ast.Not):
            return f"(!{self.cond(e.operand)})"
        if (
            LIBS.is_opaque(t)
            and (("-" if isinstance(e.op, ast.USub) else "+"), t)
            in LIBS.unaries
        ):
            return LIBS.emit_unary(
                "-" if isinstance(e.op, ast.USub) else "+", x, t
            )
        if (
            isinstance(t, TDict)
            and t.kind == "counter"
            and isinstance(e.op, (ast.UAdd, ast.USub))
        ):
            return f"rt::{'CounterPos' if isinstance(e.op, ast.UAdd) else 'CounterNeg'}({x})"
        if isinstance(t, TClass):
            return self.class_unary_code(e.op, x, t)
        if isinstance(e.op, ast.USub):
            if is_intlike(t) and self.bigint:
                return f"rt::INeg({self.as_int(x, t)})"
            return f"(-{self.as_int(x, t)})"
        if isinstance(e.op, ast.UAdd):
            return f"(+{self.as_int(x, t)})"
        if isinstance(e.op, ast.Invert):
            return f"(~{self.as_int(x, t)})"
        raise CompileError("unsupported unary operation", e.lineno)

    def int_bounds(self, e: ast.expr) -> tuple[int, int] | None:
        constant = self.const_int_of(e)
        if constant is not None:
            return constant, constant
        if (
            isinstance(e, ast.BinOp)
            and isinstance(e.op, ast.Mod)
            and self.type_of(e.left) == INT
            and self.type_of(e.right) == INT
        ):
            divisor = self.const_int_of(e.right)
            if divisor:
                return (0, divisor - 1) if divisor > 0 else (divisor + 1, 0)
        return None

    def converts_list_to(self, src: Type, expected: Type) -> bool:
        """Whether a list value can be converted element by element to the expected list type."""
        src, expected = unopt(src), unopt(expected)
        if not (
            isinstance(src, TList)
            and isinstance(expected, TList)
            and src != expected
            and src.elem != BOTTOM
            and is_complete(expected)
        ):
            return False
        try:
            return join(src, expected, elem_union=True) == expected
        except JoinError:
            return False

    def copied_list_operand(self, e: ast.expr, expected: Type | None) -> str:
        """Concatenation and extend convert individual elements, not the input handle."""
        if expected is not None and self.converts_list_to(
            self.type_of(e), expected
        ):
            return self.cg(e)
        return self.cg(e, expected)

    def cg_BinOp(self, e: ast.BinOp, expected) -> str:
        if id(e) in self.analysis.percent_plans:
            return self.percent_code(e)
        if (
            id(e) in self.analysis.none_binops
        ):  # operation with None: evaluate both sides, then TypeError
            return f"rt::OperandError({self.cg(e.left)}, {self.cg(e.right)}, {cpp_str(self.analysis.none_binops[id(e)])})"
        if self.bigint and isinstance(e.op, ast.Mod):
            product = e.left
            if isinstance(product, ast.BinOp) and isinstance(
                product.op, ast.Mult
            ):
                operands = [product.left, product.right, e.right]
                if all(self.type_of(operand) == INT for operand in operands):
                    left = self.int_bounds(product.left)
                    right = self.int_bounds(product.right)
                    fn = "rt::MulMod"
                    if left is not None and right is not None:
                        endpoints = [a * b for a in left for b in right]
                        if -(1 << 63) <= min(endpoints) and max(endpoints) < (
                            1 << 63
                        ):
                            fn += "<true>"
                    return self.ordered(
                        operands,
                        [self.cg(operand) for operand in operands],
                        lambda c: f"{fn}({', '.join(c)})",
                    )
        if self.bigint and isinstance(e.op, (ast.FloorDiv, ast.Mod)):
            k = self.const_int_of(e.right)
            if (
                k is not None
                and k != 0
                and self.type_of(e.left) == INT
                and self.type_of(e.right) == INT
            ):
                # // and % by a constant use the constant-divisor form (the compiler can turn division into multiplication)
                fn = (
                    "rt::FloorDivK"
                    if isinstance(e.op, ast.FloorDiv)
                    else "rt::ModK"
                )
                return self.ordered(
                    [e.left],
                    [self.cg(e.left)],
                    lambda c: f"{fn}({c[0]}, INT64_C({k}))",
                )
        if self.bigint and isinstance(e.op, ast.BitAnd):
            # (x >> k) & 1 tests a bit without building the shifted huge integer
            for sh, one in ((e.left, e.right), (e.right, e.left)):
                if (
                    isinstance(one, ast.Constant)
                    and type(one.value) is int
                    and one.value == 1
                    and isinstance(sh, ast.BinOp)
                    and isinstance(sh.op, ast.RShift)
                    and self.type_of(sh.left) == INT
                    and self.type_of(sh.right) == INT
                ):
                    return self.ordered(
                        [sh.left, sh.right],
                        [self.cg(sh.left), self.cg(sh.right)],
                        lambda c: f"rt::BitAt({c[0]}, {c[1]})",
                    )
        lt0 = self.type_of(e.left)
        rt0 = self.type_of(e.right)
        if (
            isinstance(e.op, (ast.FloorDiv, ast.Mod))
            and not self.bigint
            and lt0 == INT
            and rt0 == INT
        ):
            k = self.const_int_of(e.right)
            if k is not None:
                # A constant divisor lets the compiler replace the division by
                # a multiplication; the template also folds the sign checks.
                fn = (
                    "rt::FloorDivK"
                    if isinstance(e.op, ast.FloorDiv)
                    else "rt::ModK"
                )
                return self.ordered(
                    [e.left],
                    [self.cg(e.left)],
                    lambda c: f"{fn}<{k}>((rt::Int)({c[0]}))",
                )
        lt, rt = unopt(lt0), unopt(rt0)
        res = self.analysis.expr_types.get(id(e))
        expected_inner = unopt(expected) if expected is not None else None
        if (
            isinstance(res, TList)
            and isinstance(expected_inner, TList)
            and self.converts_to_union_list(e, res, expected_inner)
        ):
            # The result is converted after evaluation; never widen the input lists.
            expected_inner = None
        elif (
            isinstance(e.op, ast.Add)
            and isinstance(res, TList)
            and isinstance(expected_inner, TList)
            and is_complete(expected_inner)
        ):
            res = expected_inner
        if isinstance(expected_inner, (TList, TSet)) and is_complete(
            expected_inner
        ):
            exp_side = expected_inner  # when it can widen to the expected type ([None] * n), use the expected type
        else:
            exp_side = res if isinstance(res, (TList, TSet)) else None

        def convert(code: str, t: Type) -> tuple[str, Type]:
            # When element types differ (list[int] + list[float]), convert elements to the result type
            if (
                isinstance(e.op, ast.Add)
                and isinstance(res, TList)
                and isinstance(t, TList)
                and t != res
            ):
                return (
                    f"rt::ConvertList<{self.ct(res.elem, e, ': list element type')}>({code})",
                    res,
                )
            return code, t

        def build(c: list[str]) -> str:
            def inner(lcode: str, rcode: str) -> str:
                (lc, lt2), (rc, rt2) = convert(lcode, lt), convert(rcode, rt)
                if (
                    isinstance(e.op, ast.Pow)
                    and res == FLOAT
                    and is_intlike(lt2)
                    and is_intlike(rt2)
                ):
                    return f"rt::FloatPow({self.as_double(lc)}, {self.as_double(rc)})"
                return self.binop(e.op, lc, lt2, rc, rt2)

            return self.opt_binop(
                SYMBOLS.get(type(e.op), "?"), c[0], lt0, c[1], rt0, inner
            )

        operand = (
            self.copied_list_operand if isinstance(e.op, ast.Add) else self.cg
        )
        return self.ordered(
            [e.left, e.right],
            [operand(e.left, exp_side), operand(e.right, exp_side)],
            build,
        )

    def binop(
        self, op: ast.operator, left: str, lt: Type, right: str, rt: Type
    ) -> str:
        if LIBS.involves(lt, rt):  # library-type operation (libs registry)
            return LIBS.emit_binop(self, SYMBOLS[type(op)], left, lt, right, rt)
        if isinstance(lt, TClass) or isinstance(rt, TClass):
            return self.class_binop_code(op, left, lt, right, rt)
        both_int = is_intlike(lt) and is_intlike(rt)
        if isinstance(lt, TSet):
            fn = {
                ast.BitOr: "Union",
                ast.BitAnd: "Intersection",
                ast.Sub: "Difference",
                ast.BitXor: "SymmetricDifference",
            }[type(op)]
            return f"rt::{fn}({left}, {right})"
        if (
            isinstance(lt, TDict)
            and isinstance(rt, TDict)
            and lt.kind == "counter"
            and rt.kind == "counter"
        ):
            fn = {
                ast.Add: "CounterAdd",
                ast.Sub: "CounterSub",
                ast.BitAnd: "CounterAnd",
                ast.BitOr: "CounterOr",
            }[type(op)]
            return f"rt::{fn}({left}, {right})"
        if isinstance(op, ast.Add):
            if lt == BYTES:
                return f"rt::Bytes({left} + {right})"
            if isinstance(lt, (TList, TTuple, TVTuple)):
                kind = rt if isinstance(rt, TVTuple) else lt
                return f"rt::{container_prefix(kind)}Add({left}, {right})"
            if lt == STR:
                return f"({left} + {right})"
            if both_int and self.bigint:
                return f"rt::IAdd({self.as_int(left, lt)}, {self.as_int(right, rt)})"
            return f"({self.mixed_num(left, lt, rt)} + {self.mixed_num(right, rt, lt)})"
        if isinstance(op, ast.Sub):
            if both_int and self.bigint:
                return f"rt::ISub({self.as_int(left, lt)}, {self.as_int(right, rt)})"
            return f"({self.mixed_num(left, lt, rt)} - {self.mixed_num(right, rt, lt)})"
        if isinstance(op, ast.Mult):
            t = lt if isinstance(lt, TTuple) else rt
            if isinstance(t, TTuple):
                elem = union_of(*t.elems) if t.elems else INT
                fn = "ToVTupleUnion" if isinstance(elem, TUnion) else "ToVTuple"
                if isinstance(lt, TTuple):
                    left, lt = (
                        f"rt::{fn}<{self.ct(elem)}>({left})",
                        TVTuple(elem),
                    )
                else:
                    right, rt = (
                        f"rt::{fn}<{self.ct(elem)}>({right})",
                        TVTuple(elem),
                    )
            if BYTES in (lt, rt):
                return f"rt::Bytes(rt::StrMul({self.as_int(left, lt)}, {self.as_int(right, rt)}))"
            if (
                lt == STR
                or rt == STR
                or isinstance(lt, (TList, TVTuple))
                or isinstance(rt, (TList, TVTuple))
            ):
                if lt == STR or rt == STR:
                    prefix = "Str"
                elif isinstance(lt, TVTuple) or isinstance(rt, TVTuple):
                    prefix = "VTuple"
                else:
                    prefix = "List"
                return f"rt::{prefix}Mul({self.as_int(left, lt)}, {self.as_int(right, rt)})"
            if both_int and self.bigint:
                return f"rt::IMul({self.as_int(left, lt)}, {self.as_int(right, rt)})"
            return f"({self.mixed_num(left, lt, rt)} * {self.mixed_num(right, rt, lt)})"
        if isinstance(op, ast.Div):
            if (
                both_int and self.bigint
            ):  # integers use correctly rounded results
                return f"rt::TrueDiv({self.as_int(left, lt)}, {self.as_int(right, rt)})"
            fn = (
                "rt::Div" if both_int else "rt::FloatDiv"
            )  # different ZeroDivisionError messages
            return f"{fn}({self.as_double(left)}, {self.as_double(right)})"
        if isinstance(op, (ast.FloorDiv, ast.Mod)):
            fn = "rt::FloorDiv" if isinstance(op, ast.FloorDiv) else "rt::Mod"
            if both_int:
                return f"{fn}({self.as_int_operand(left)}, {self.as_int_operand(right)})"
            return f"{fn}({self.as_double(left)}, {self.as_double(right)})"
        if isinstance(op, ast.Pow):
            if both_int:
                return f"rt::IntPow({self.as_int_operand(left)}, {self.as_int_operand(right)})"
            return (
                f"rt::FloatPow({self.as_double(left)}, {self.as_double(right)})"
            )
        if isinstance(op, (ast.BitAnd, ast.BitOr, ast.BitXor)):
            sym = {ast.BitAnd: "&", ast.BitOr: "|", ast.BitXor: "^"}[type(op)]
            if lt == BOOL and rt == BOOL:
                return f"((bool)(({left}) {sym} ({right})))"
            if both_int and not self.bigint:
                return (
                    f"({self.as_int(left, lt)} {sym} {self.as_int(right, rt)})"
                )
            return f"({self.as_int_operand(left)} {sym} {self.as_int_operand(right)})"
        if isinstance(op, (ast.LShift, ast.RShift)):
            fn = "rt::IShl" if isinstance(op, ast.LShift) else "rt::IShr"
            return f"{fn}({self.as_int_operand(left)}, {self.as_int_operand(right)})"
        raise CompileError("unsupported binary operation")

    def raw_type_of(self, e: ast.expr) -> Type:
        """The type of the value the expression builds. For expressions whose use decides the type (e.g. indexing a union as int), the type before unwrapping (the union type)."""
        n = (
            self.analysis.union_narrow.get(id(e))
            if id(e) in self.analysis.union_applied
            else None
        )
        return n[0] if n is not None else self.type_of(e)

    def cg_BoolOp(self, e: ast.BoolOp, expected) -> str:
        t = self.raw_type_of(e)
        is_and = isinstance(e.op, ast.And)
        if all(self.type_of(v) == BOOL for v in e.values):
            sym = " && " if is_and else " || "
            return "(" + sym.join(self.cg(v) for v in e.values) + ")"
        ct = self.ct(t, e)
        fn = "rt::And" if is_and else "rt::Or"

        def build(i: int) -> str:
            v = self.cg(e.values[i], t)
            if i == len(e.values) - 1:
                return f"(({ct})({v}))"
            return f"{fn}<{ct}>(({ct})({v}), [&]() -> {ct} {{ return {build(i + 1)}; }})"

        return build(0)

    def cg_Compare(self, e: ast.Compare, expected) -> str:
        sym = {
            ast.Eq: "==",
            ast.NotEq: "!=",
            ast.Lt: "<",
            ast.LtE: "<=",
            ast.Gt: ">",
            ast.GtE: ">=",
        }
        operands = [e.left] + list(e.comparators)

        def range_member(a: str, at: Type, b: str) -> str:
            def arm_range(code: str, t: Type) -> str:
                if t in (INT, BOOL):
                    return f"rt::RangeContains({b}, rt::Int({code}))"
                if t == FLOAT:
                    return f"rt::RangeContainsFloat({b}, {code})"
                if t == COMPLEX:
                    return f"rt::RangeContainsComplex({b}, {code})"
                return (
                    f"(static_cast<void>({code}), "
                    f"static_cast<void>({b}), false)"
                )

            if isinstance(at, TUnion):
                return self.visit_union(
                    a, at, "bool", lambda arm, code: arm_range(code, arm)
                )
            return arm_range(a, at)

        def one(op, a: str, at: Type, b: str, bt: Type) -> str:
            self.comparisons.compare(op, at, bt)
            if isinstance(
                op, (ast.Is, ast.IsNot)
            ) and supports_text_stream_identity(at, bt):
                symbol = "==" if isinstance(op, ast.Is) else "!="
                return f"(rt::TextStreamIdentity({a}) {symbol} rt::TextStreamIdentity({b}))"
            if (
                isinstance(op, (ast.Is, ast.IsNot))
                and unopt(at) == unopt(bt) == CLASS_REF
            ):
                symbol = "==" if isinstance(op, ast.Is) else "!="
                return f"({a} {symbol} {b})"
            if isinstance(op, (ast.Is, ast.IsNot)) and {at, bt} == {
                CLASS_REF,
                NONE,
            }:
                result = "false" if isinstance(op, ast.Is) else "true"
                return f"(static_cast<void>({a}), static_cast<void>({b}), {result})"
            if (
                (isinstance(unopt(at), TUnion) or isinstance(unopt(bt), TUnion))
                and isinstance(op, (ast.Eq, ast.NotEq))
                and at != NONE
                and bt != NONE
            ):
                eq = (
                    f"rt::UnionEq({a}, {b})"
                    if isinstance(unopt(at), TUnion)
                    else f"rt::UnionEq({b}, {a})"
                )
                return eq if isinstance(op, ast.Eq) else f"(!{eq})"
            if isinstance(at, TOpt) or isinstance(bt, TOpt):
                code = self.opt_compare_code(op, a, at, b, bt)
                if code is not None:
                    return code
                if isinstance(at, TOpt) and isinstance(op, (ast.In, ast.NotIn)):
                    return one(
                        op,
                        self.unwrap(
                            a,
                            "TypeError",
                            "argument of type 'NoneType' is not iterable",
                        ),
                        unopt(at),
                        b,
                        bt,
                    )
                if isinstance(bt, TOpt) and isinstance(op, (ast.In, ast.NotIn)):
                    return one(
                        op,
                        a,
                        at,
                        self.unwrap(
                            b,
                            "TypeError",
                            "argument of type 'NoneType' is not iterable",
                        ),
                        unopt(bt),
                    )
                at, bt = (
                    unopt(at),
                    unopt(bt),
                )  # Eq etc.: leave it to C++ std::optional comparison
            if (
                isinstance(at, TClass)
                or isinstance(bt, TClass)
                or isinstance(op, (ast.In, ast.NotIn))
            ):
                code = self.class_compare_code(op, a, at, b, bt)
                if code is not None:
                    return code
            if isinstance(op, (ast.In, ast.NotIn)) and (
                isinstance(at, TUnion) or isinstance(bt, TUnion)
            ):
                from .unions import py_type_name

                def arm_member(arm: Type, code: str) -> str:
                    if isinstance(arm, TClass):
                        res = self.class_compare_code(
                            ast.In(), a, at, code, arm
                        )
                        if res is not None:
                            return res
                        msg = f"argument of type '{py_type_name(arm)}' is not iterable"
                        return (
                            f"(static_cast<void>({code}), "
                            f'rt::Fatal("TypeError", {cpp_str(msg)}), false)'
                        )
                    if isinstance(arm, TRange):
                        return range_member(a, at, code)
                    return f"rt::UnionIn({a}, {code})"

                if isinstance(bt, TUnion):
                    arms = union_arms(bt)
                    if any(isinstance(arm, (TClass, TRange)) for arm in arms):
                        has = self.visit_union(b, bt, "bool", arm_member)
                    else:
                        has = f"rt::UnionIn({a}, {b})"
                elif isinstance(bt, TRange) and isinstance(at, TUnion):
                    has = range_member(a, at, b)
                else:
                    has = f"rt::UnionIn({a}, {b})"
                return has if isinstance(op, ast.In) else f"(!{has})"
            if (
                isinstance(op, (ast.Is, ast.IsNot))
                and isinstance(at, (TList, TDict, TSet))
                and type(at) is type(bt)
            ):
                same = f"rt::Same({a}, {b})"
                return same if isinstance(op, ast.Is) else f"(!{same})"
            if isinstance(op, (ast.Is, ast.IsNot)) and at == STR and bt == STR:
                # CPython interns short strings; code compares characters by
                # identity expecting the interned value.
                symbol = "==" if isinstance(op, ast.Is) else "!="
                return f"({a} {symbol} {b})"
            if (
                isinstance(op, (ast.Is, ast.IsNot))
                and unopt(at) == unopt(bt) == BOOL
            ):
                symbol = "==" if isinstance(op, ast.Is) else "!="
                return f"({a} {symbol} {b})"
            if (
                isinstance(op, (ast.Is, ast.IsNot))
                and unopt(at) == unopt(bt) == INT
            ):
                # CPython shares some equal ints; compare values as for str.
                symbol = "==" if isinstance(op, ast.Is) else "!="
                return f"({a} {symbol} {b})"
            if isinstance(op, (ast.Is, ast.IsNot)):
                res = at == NONE
                if isinstance(op, ast.IsNot):
                    res = not res
                return f"(static_cast<void>({a}), static_cast<void>({b}), {'true' if res else 'false'})"  # keep evaluating operands
            if (
                isinstance(op, (ast.In, ast.NotIn))
                and bt == BYTES
                and at in (INT, BOOL)
            ):
                has = f"rt::BytesHasByte({b}, {a})"
                return has if isinstance(op, ast.In) else f"(!{has})"
            if isinstance(op, (ast.In, ast.NotIn)) and isinstance(
                unopt(bt), TRange
            ):
                if at in (INT, BOOL):
                    has = f"rt::RangeContains({b}, {a})"
                else:
                    has = range_member(a, at, b)
                return has if isinstance(op, ast.In) else f"(!{has})"
            if isinstance(op, (ast.In, ast.NotIn)) and isinstance(
                bt, (TList, TSet, TDict)
            ):
                key = bt.key if isinstance(bt, TDict) else bt.elem
                if COMPLEX in (at, key) and {at, key} <= {
                    INT,
                    BOOL,
                    FLOAT,
                    COMPLEX,
                }:
                    has = f"rt::ComplexIn({a}, {b})"
                    return has if isinstance(op, ast.In) else f"(!{has})"
            if isinstance(op, ast.In):
                return f"rt::{container_prefix(bt)}In({a}, {b})"
            if isinstance(op, ast.NotIn):
                return f"(!rt::{container_prefix(bt)}In({a}, {b}))"
            if isinstance(op, (ast.Eq, ast.NotEq)):
                if isinstance(unopt(at), TRange) or isinstance(
                    unopt(bt), TRange
                ):
                    if isinstance(unopt(at), TRange) and isinstance(
                        unopt(bt), TRange
                    ):
                        eq = f"rt::RangeEqual({a}, {b})"
                    else:
                        eq = f"(static_cast<void>({a}), static_cast<void>({b}), false)"
                    return eq if isinstance(op, ast.Eq) else f"(!{eq})"
                fa, fb = eq_family(at), eq_family(bt)
                if at != bt and COMPLEX in (at, bt) and fa == fb == "number":
                    eq = f"rt::ComplexEq({a}, {b})"
                    return eq if isinstance(op, ast.Eq) else f"(!{eq})"
                if fa is not None and fb is not None and fa != fb:
                    # Values of different families are never equal (keep evaluating operands)
                    return f"(static_cast<void>({a}), static_cast<void>({b}), {'false' if isinstance(op, ast.Eq) else 'true'})"
            if (
                isinstance(at, TTuple)
                and isinstance(bt, TTuple)
                and len(at.elems) != len(bt.elems)
            ):
                # Tuples of different lengths cannot be compared with std::tuple, so use a lexicographic comparison function
                return f"(rt::TupleCmp({a}, {b}) {sym[type(op)]} 0)"
            if COMPLEX in (at, bt) and isinstance(
                op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)
            ):
                msg = f"'{sym[type(op)]}' not supported between instances of '{at}' and '{bt}'"
                return f'(static_cast<void>({a}), static_cast<void>({b}), rt::Fatal("TypeError", {cpp_str(msg)}), false)'
            return f"({a} {sym[type(op)]} {b})"

        def exp_of(
            other: ast.expr, op: ast.cmpop, x_is_left: bool
        ) -> Type | None:
            # When the other side is list/set/dict/deque, match the empty literal type to it
            t = unopt(self.type_of(other))
            if not (
                isinstance(t, (TList, TSet, TDict, TDeque)) and is_complete(t)
            ):
                return None
            if isinstance(
                op, (ast.In, ast.NotIn)
            ):  # `x in c`: x's type hint is c's element type (no hint for c)
                return (
                    (t.key if isinstance(t, TDict) else t.elem)
                    if x_is_left
                    else None
                )
            return t

        if len(e.ops) == 1:
            a, b = e.left, e.comparators[0]
            return self.ordered(
                [a, b],
                [
                    self.cg(a, exp_of(b, e.ops[0], True)),
                    self.cg(b, exp_of(a, e.ops[0], False)),
                ],
                lambda c: one(
                    e.ops[0], c[0], self.type_of(a), c[1], self.type_of(b)
                ),
            )
        tmps = [self.new_tmp("c") for _ in operands]
        lines = []
        for i, (x, tn) in enumerate(zip(operands, tmps)):
            is_left = i + 1 < len(operands)
            nb = operands[i + 1] if is_left else operands[i - 1]
            lines.append(
                f"auto {tn} = {self.cg(x, exp_of(nb, e.ops[i if is_left else i - 1], is_left))};"
            )
            if i > 0:
                cmp = one(
                    e.ops[i - 1],
                    tmps[i - 1],
                    self.type_of(operands[i - 1]),
                    tn,
                    self.type_of(x),
                )
                lines.append(f"if (!{cmp}) return false;")
        lines.append("return true;")
        return "([&]() -> bool { " + " ".join(lines) + " })()"

    def cg_IfExp(self, e: ast.IfExp, expected) -> str:
        live = self.static_cond(e)
        if (
            live is not None
        ):  # condition statically decided: do not emit the untaken side
            return self.cg(e.body if live else e.orelse, expected)
        t = self.raw_type_of(e)
        if isinstance(t, TUnion) and expected is not None:
            t = fill_holes(t, expected)
        # A lambda's return type can be inferred from uses of the destination
        # after the conditional itself was typed. Preserve it in both casts.
        if (
            isinstance(t, TOpt)
            and isinstance(t.inner, TFunc)
            and t.inner.ret == BOTTOM
            and isinstance(expected, TOpt)
            and isinstance(expected.inner, TFunc)
        ):
            t = expected
        self.resolved_types[id(e)] = t
        ct = self.ct(t, e)

        def branch(expr: ast.expr) -> str:
            if self.is_prvalue_expr(expr):
                return self.cg(expr, t, cast_to=ct)
            return f"({ct})({self.cg(expr, t)})"

        return f"({self.cond(e.test)} ? {branch(e.body)} : {branch(e.orelse)})"

    def resolve_type(
        self, own: Type, expected: Type | None, node: ast.AST | None = None
    ) -> Type:
        """When the expression type is undecided (empty literal), fill it with the expected type, or int."""
        if isinstance(expected, TOpt):
            expected = (
                expected.inner
            )  # match the Optional inner type (None is handled by cg_Constant)
        result = self._resolve_type(own, expected, node)
        if isinstance(node, ast.expr):
            self.resolved_types[id(node)] = result
        return result

    def _resolve_type(
        self, own: Type, expected: Type | None, node: ast.AST | None = None
    ) -> Type:
        if is_complete(own):
            # When the type can widen to expected ([None] * n, None -> class, int -> float), use expected
            if (
                expected is not None
                and own != expected
                and is_complete(expected)
                and not isinstance(expected, TUnion)
            ):
                try:
                    if join(own, expected, elem_union=True) == expected:
                        return expected
                except JoinError:
                    pass
            return own
        if isinstance(
            expected, TUnion
        ):  # assign to a union: an empty literal takes an arm type that can fill it
            match = match_union_arm(own, expected.arms)
            if match is not None and is_complete(match[1]):
                return match[1]
        if expected is not None and is_complete(expected):
            return expected
        if isinstance(expected, (TList, TSet, TDeque, TDict)) and type(
            expected
        ) is type(own):  # expected is also undecided: fill, then match
            fe = fill_default(expected)
            if fe is not None and fill_holes(own, fe) == fe:
                return fe
        return self.fill(own, node)

    def cg_List(self, e: ast.List, expected) -> str:
        t = self.resolve_type(self.type_of(e), expected, e)
        if not isinstance(t, TList):
            raise CompileError("internal error: list expression type", e.lineno)
        et = self.ct(t.elem, e, ": list element type")
        if any(isinstance(x, ast.Starred) for x in e.elts):
            # Build with a sequence of statements to evaluate left to right
            parts = []
            for x in e.elts:
                if isinstance(x, ast.Starred):
                    src = self.as_list_code(
                        self.cg(x.value), self.type_of(x.value)
                    )
                    push = (
                        f"rt::UnionAdopt<{et}>(v_)"
                        if isinstance(t.elem, TUnion)
                        else "v_"
                    )  # when elements widen to a union: wrap each element
                    parts.append(
                        f"{{ auto s_ = {src}; for (const auto& v_ : s_.vec()) r_.vec().push_back({push}); }}"
                    )
                else:
                    code = self.cg(x, t.elem, cast_to=et)
                    parts.append(f"r_.vec().push_back({code});")
            return f"([&]() {{ rt::List<{et}> r_; {' '.join(parts)} return r_; }})()"
        items = ", ".join(self.cg(x, t.elem, cast_to=et) for x in e.elts)
        return f"rt::MakeList<{et}>({{{items}}})"

    def cg_Tuple(self, e: ast.Tuple, expected) -> str:
        own = self.type_of(e)
        t = self.resolve_type(own, expected, e)
        if (
            isinstance(t, TTuple)
            and isinstance(expected, TTuple)
            and COMPLEX in expected.elems
            and len(t.elems) == len(expected.elems)
        ):
            t = expected
        if (
            isinstance(t, TTuple)
            and isinstance(own, TTuple)
            and isinstance(expected, TTuple)
            and len(t.elems) == len(own.elems) == len(expected.elems)
        ):
            # An undecided element elsewhere in the tuple keeps the whole
            # expected type incomplete; choose compatible element types here.
            chosen = []
            for cur, own_e, want in zip(t.elems, own.elems, expected.elems):
                if not is_complete(own_e) and is_complete(want) and want != cur:
                    try:
                        if join(own_e, want, elem_union=True) == want:
                            cur = want
                    except JoinError:
                        pass
                chosen.append(cur)
            t = TTuple(tuple(chosen))
        if isinstance(
            t, TVTuple
        ):  # destination is tuple[T, ...]: build with its own type (cg rebuilds it)
            t = self.type_of(e)
        self.resolved_types[id(e)] = t
        if isinstance(t, TVTuple):
            # A starred element makes the length dynamic: build a list first.
            et = self.ct(t.elem, e, ": tuple element type")
            parts = []
            for x in e.elts:
                if isinstance(x, ast.Starred):
                    src = self.as_list_code(
                        self.cg(x.value), self.type_of(x.value)
                    )
                    actual = self.list_elem_type(x.value)
                    parts.append(
                        f"{{ auto s_ = {src}; for (const auto& v_ : s_.vec()) r_.vec().push_back({self.cast_if_needed('v_', et, actual)}); }}"
                    )
                else:
                    code = self.cg(x, t.elem, cast_to=et)
                    parts.append(f"r_.vec().push_back({code});")
            return (
                "([&]() { rt::List<"
                + et
                + "> r_; "
                + " ".join(parts)
                + f" return rt::VTupleOf<{et}>(r_); }})()"
            )
        if not isinstance(t, TTuple):
            raise CompileError(
                "internal error: tuple expression type", e.lineno
            )
        ctn = self.ct(t, e)
        items = ", ".join(
            f"rt::ToComplex({self.cg(x)})"
            if et == COMPLEX and self.type_v(x) in (INT, BOOL, FLOAT)
            else self.cg(x, et)
            for x, et in zip(e.elts, t.elems)
        )
        return f"{ctn}{{{items}}}"  # brace initialization guarantees left-to-right evaluation

    def cg_Set(self, e: ast.Set, expected) -> str:
        t = self.resolve_type(self.type_of(e), expected, e)
        if not isinstance(t, TSet):
            raise CompileError("internal error: set expression type", e.lineno)
        et = self.ct(t.elem, e, ": set element type")
        if any(isinstance(x, ast.Starred) for x in e.elts):
            parts = []
            for x in e.elts:
                if isinstance(x, ast.Starred):
                    src = self.as_list_code(
                        self.cg(x.value), self.type_of(x.value)
                    )
                    actual = self.list_elem_type(x.value)
                    parts.append(
                        f"{{ auto s_ = {src}; for (const auto& v_ : s_.vec()) r_.vec().push_back({self.cast_if_needed('v_', et, actual)}); }}"
                    )
                else:
                    code = self.cg(x, t.elem, cast_to=et)
                    parts.append(f"r_.vec().push_back({code});")
            return (
                "([&]() { rt::List<"
                + et
                + "> r_; "
                + " ".join(parts)
                + " return rt::SetOf(r_); })()"
            )
        items = ", ".join(self.cg(x, t.elem, cast_to=et) for x in e.elts)
        return f"rt::MakeSet<{et}>({{{items}}})"

    def cg_Dict(self, e: ast.Dict, expected) -> str:
        t = self.resolve_type(self.type_of(e), expected, e)
        if not isinstance(t, TDict):
            raise CompileError("internal error: dict expression type", e.lineno)
        return self.dict_literal(e, t)

    def dict_literal(self, e: ast.Dict, t: TDict) -> str:
        kt = self.ct(t.key, e, ": dict key type")
        vt = self.ct(t.val, e, ": dict value type")
        parts = []
        for k, v in zip(e.keys, e.values):
            assert (
                k is not None
            )  # ** expansion in a dict is rejected during inference
            key = self.cg(k, t.key, cast_to=kt)
            value = self.cg(v, t.val, cast_to=vt)
            parts.append(f"{{{key}, {value}}}")
        items = ", ".join(parts)
        return f"rt::MakeDict<{kt}, {vt}>({{{items}}})"

    def cg_ListComp(self, e: ast.ListComp, expected) -> str:
        return self.cg_comp(e, expected, TList)

    def cg_SetComp(self, e: ast.SetComp, expected) -> str:
        return self.cg_comp(e, expected, TSet)

    def cg_DictComp(self, e: ast.DictComp, expected) -> str:
        return self.cg_comp(e, expected, TDict)

    def cg_comp(
        self,
        e: ast.ListComp | ast.SetComp | ast.DictComp,
        expected: Type | None,
        kind: type[TList] | type[TSet] | type[TDict],
    ) -> str:
        """List/set/dict comprehension, emitted as an immediately invoked lambda that builds the result."""
        t = self.resolve_type(
            self.raw_type_of(e), expected, e
        )  # for use-site-typed expressions (e.g. join reading a union list as list[str]), build with the pre-unwrap type
        if not (
            (kind is TList and isinstance(t, TList))
            or (kind is TSet and isinstance(t, TSet))
            or (kind is TDict and isinstance(t, TDict))
        ):
            raise CompileError("internal error: comprehension type", e.lineno)
        lt = self.ct(t, e, ": comprehension")
        if (
            kind is TList
            and isinstance(t, TList)
            and isinstance(t.elem, TList)
            and isinstance(e, ast.ListComp)
            and isinstance(e.elt, ast.List)
            and not e.elt.elts
            and len(e.generators) == 1
        ):
            gen = e.generators[0]
            it = gen.iter
            # Sharing a block must not keep arbitrary Python objects alive.
            filled = self.fill(t, e)
            assert isinstance(filled, TList) and isinstance(filled.elem, TList)
            elem = filled.elem.elem
            if (
                elem in (INT, FLOAT, BOOL)
                and isinstance(gen.target, ast.Name)
                and not gen.ifs
                and isinstance(it, ast.Call)
                and isinstance(it.func, ast.Name)
                and it.func.id == "range"
                and self.analysis.var_of(it.func, self.scope) is None
                and self.analysis.func_of(it.func.id, self.scope) is None
            ):
                return f"rt::EmptyRows<{self.ct(elem, e)}>(({self.cg(it)}).n)"
        cs = self.analysis.comp_scopes[id(e)]
        r = self.new_tmp("r")
        outer = self.scope

        def leaf() -> None:
            def add() -> str:
                if (
                    kind is TList
                    and isinstance(t, TList)
                    and isinstance(e, ast.ListComp)
                ):
                    et = self.ct(t.elem, e)
                    cast = self.cg(e.elt, t.elem, cast_to=et)
                    return f"{r}.vec().push_back({cast});"
                if (
                    kind is TSet
                    and isinstance(t, TSet)
                    and isinstance(e, ast.SetComp)
                ):
                    et = self.ct(t.elem, e)
                    cast = self.cg(e.elt, t.elem, cast_to=et)
                    return f"rt::SetAdd({r}, {cast});"
                assert isinstance(t, TDict) and isinstance(e, ast.DictComp)
                kt, vt = self.ct(t.key, e), self.ct(t.val, e)
                # Evaluate keys before values (as in Python)
                key = self.cg(e.key, t.key, cast_to=kt)
                value = self.cg(e.value, t.val, cast_to=vt)
                return (
                    self.ordered(
                        [e.key, e.value],
                        [key, value],
                        lambda c: f"rt::SetItem({r}, {c[0]}, {c[1]})",
                    )
                    + ";"
                )

            self.em.emit(self.with_scope(cs, add))

        def build() -> None:
            self.em.emit(f"{lt} {r};")
            for v in cs.vars.values():
                self.em.emit(
                    f"{self.ct(v.ty, e, f': comprehension variable {v.name}')} {self.cname(v)}{{}};"
                )
            self.gen_generators(e, 0, cs, outer, leaf)
            self.em.emit(f"return {r};")

        body = self.capture(build)
        return f"([&]() -> {lt} {{\n{body}\n}})()"

    def first_of_generator(self, e: ast.Call) -> str:
        """next(generator[, default]): stop at the first element (later element expressions are not evaluated); without elements, use the default or StopIteration."""
        g = e.args[0]
        assert isinstance(g, ast.GeneratorExp)
        lc = g._lc  # type: ignore[attr-defined]
        cs = self.analysis.comp_scopes[id(lc)]
        outer = self.scope
        t = self.type_of(e)
        ct = self.ct(t, e, ": next value")

        def leaf() -> None:
            code = self.with_scope(cs, lambda: self.cg(g.elt, t, cast_to=ct))
            self.em.emit(f"return {code};")

        def build() -> None:
            if (
                len(e.args) == 2
            ):  # the default is evaluated before the generator body starts
                code = self.cg(e.args[1], t, cast_to=ct)
                self.em.emit(f"auto dflt_ = {code};")
            for v in cs.vars.values():
                self.em.emit(
                    f"{self.ct(v.ty, g, f': comprehension variable {v.name}')} {self.cname(v)}{{}};"
                )
            self.gen_generators(lc, 0, cs, outer, leaf)
            self.em.emit(
                "return dflt_;"
                if len(e.args) == 2
                else 'rt::Fatal("StopIteration", "");'
            )

        return f"([&]() -> {ct} {{\n{self.capture(build)}\n}})()"

    def short_circuit(self, g: ast.GeneratorExp, is_any: bool) -> str:
        """Turn any(expr for ...) and all(expr for ...) into a lambda that evaluates elements lazily.

        Stop when the result is decided (later element expressions are not evaluated, as in a Python generator).
        """
        lc = g._lc  # type: ignore[attr-defined]
        cs = self.analysis.comp_scopes[id(lc)]
        outer = self.scope

        def leaf() -> None:
            c = self.with_scope(cs, lambda: self.cond(g.elt))
            c = self.strip_cond_parens(c)
            self.em.emit(
                f"if ({c}) return true;"
                if is_any
                else f"if (!({c})) return false;"
            )

        def build() -> None:
            for v in cs.vars.values():
                self.em.emit(
                    f"{self.ct(v.ty, g, f': comprehension variable {v.name}')} {self.cname(v)}{{}};"
                )
            self.gen_generators(lc, 0, cs, outer, leaf)
            self.em.emit("return false;" if is_any else "return true;")

        return f"([&]() -> bool {{\n{self.capture(build)}\n}})()"

    def with_scope(self, sc: Scope, fn):
        saved = self.scope
        self.scope = sc
        try:
            return fn()
        finally:
            self.scope = saved

    def gen_generators(
        self,
        e: ast.ListComp | ast.SetComp | ast.DictComp,
        i: int,
        cs: Scope,
        outer: Scope,
        leaf,
    ) -> None:
        if i == len(e.generators):
            leaf()
            return
        g = e.generators[i]
        iter_scope = outer if i == 0 else cs

        def inner() -> None:
            conds = g.ifs
            if conds:
                cond = " && ".join(
                    self.with_scope(cs, lambda c=c: self.cond(c)) for c in conds
                )
                self.em.emit(f"if ({self.strip_cond_parens(cond)}) {{")
                self.em.level += 1
                self.gen_generators(e, i + 1, cs, outer, leaf)
                self.em.level -= 1
                self.em.emit("}")
            else:
                self.gen_generators(e, i + 1, cs, outer, leaf)

        result_exprs = (
            [e.key, e.value] if isinstance(e, ast.DictComp) else [e.elt]
        )
        region = [g.target, *g.ifs, *e.generators[i + 1 :], *result_exprs]
        self.with_scope(
            cs,
            lambda: self.gen_for(
                g.target, g.iter, iter_scope, inner, region=region
            ),
        )

    def cg_GeneratorExp(self, e: ast.GeneratorExp, expected) -> str:
        return self.cg_ListComp(e._lc, expected)  # type: ignore[attr-defined]

    def opt_bound(self, code: str) -> str:
        """Pass std::optional<Int> to the runtime std::optional<int64_t> (out-of-range values clamp to the ends)."""
        return f"rt::BoundOf({code})" if self.bigint else code

    def opt(self, x: ast.expr | None) -> str:
        if x is None:
            return "std::optional<rt::Int>()"
        return f"std::optional<rt::Int>({self.as_int(self.cg(x), self.type_of(x))})"

    def cg_Subscript(self, e: ast.Subscript, expected) -> str:
        bt = self.type_v(e.value)
        if isinstance(bt, TDict) and not isinstance(e.slice, ast.Slice):
            self.note_key_repr(bt, self.type_v(e.slice))
        if bt == MEMORYVIEW:
            sl = e.slice
            base = self.cg(e.value)
            if isinstance(sl, ast.Slice):
                parts = (sl.lower, sl.upper, sl.step)
                exprs = [e.value, *(part for part in parts if part is not None)]
                codes = [
                    base,
                    *(
                        self.opt_bound(self.opt(part))
                        for part in parts
                        if part is not None
                    ),
                ]

                def build_slice(values):
                    it = iter(values[1:])
                    bounds = [
                        next(it) if part is not None else "std::nullopt"
                        for part in parts
                    ]
                    return (
                        f"rt::MemoryViewSlice({values[0]}, {', '.join(bounds)})"
                    )

                return self.ordered(exprs, codes, build_slice)
            if self.type_v(sl) == LIBS.slice_type():
                return self.ordered(
                    [e.value, sl],
                    [base, self.cg(sl)],
                    lambda c: (
                        f"rt::MemoryViewSlice({c[0]}, {c[1]}.start, {c[1]}.stop, {c[1]}.step)"
                    ),
                )
            return self.ordered(
                [e.value, sl],
                [base, self.index_code(sl, bt)],
                lambda c: f"rt::MemoryViewAt({c[0]}, {c[1]})",
            )
        if LIBS.is_opaque(bt) and not isinstance(
            e.slice, ast.Slice
        ):  # subscript of a library type
            return LIBS.emit_call(
                self,
                LIBS.methods[(bt, "__getitem__")],
                LIBS.getitem_call(e),
                receiver=e.value,
            )
        base = self.sub_base(e.value)
        sl = e.slice
        if isinstance(bt, TRange):
            if isinstance(sl, ast.Slice):
                return f"rt::SliceRangeValue({base}, {self.opt(sl.lower)}, {self.opt(sl.upper)}, {self.opt(sl.step)})"
            if self.type_v(sl) == LIBS.slice_type():
                s = self.new_tmp("sl")
                return self.ordered(
                    [e.value, sl],
                    [base, self.cg(sl)],
                    lambda c: (
                        f"([&]() {{ const auto {s} = {c[1]}; return rt::SliceRangeValue({c[0]}, {s}.start, {s}.stop, {s}.step); }})()"
                    ),
                )
            return self.ordered(
                [e.value, sl],
                [base, self.index_code(sl, bt)],
                lambda c: f"rt::{container_prefix(bt)}At({c[0]}, {c[1]})",
            )
        if isinstance(bt, TClass) and (
            isinstance(sl, ast.Slice) or self.type_v(sl) == LIBS.slice_type()
        ):
            fi = self.analysis.dunder(bt, "__getitem__")
            assert fi is not None
            obj = self.obj_code(e.value, "__getitem__")
            if not isinstance(sl, ast.Slice):
                return self.ordered(
                    [e.value, sl],
                    [obj, self.cg(sl, fi.params[1].ty)],
                    lambda c: self.mcall(fi, [c[0], c[1]]),
                )
            parts = (sl.lower, sl.upper, sl.step)
            exprs = [e.value, *(part for part in parts if part is not None)]
            codes = [
                obj,
                *(
                    self.opt_bound(self.opt(part))
                    for part in parts
                    if part is not None
                ),
            ]

            def build_class_slice(values):
                it = iter(values[1:])
                bounds = [
                    next(it) if part is not None else "std::nullopt"
                    for part in parts
                ]
                key = f"rt::MakeSlice({', '.join(bounds)})"
                if isinstance(fi.params[1].ty, TUnion):
                    key = self.union_code(
                        key, LIBS.slice_type(), fi.params[1].ty, e
                    )
                return self.mcall(fi, [values[0], key])

            return self.ordered(exprs, codes, build_class_slice)
        if isinstance(bt, TTuple) and (
            isinstance(sl, ast.Slice) or self.type_v(sl) == LIBS.slice_type()
        ):
            result = self.type_of(e)
            indices = (
                self.analysis.const_tuple_slice(sl, len(bt.elems))
                if isinstance(result, TTuple)
                else None
            )
            if indices is not None:
                tmp = self.new_tmp("tuple")
                items = ", ".join(f"std::get<{i}>({tmp})" for i in indices)
                return f"([](const auto& {tmp}) {{ return std::make_tuple({items}); }})({base})"
            if isinstance(result, TVTuple):
                base = f"rt::ToVTuple<{self.ct(result.elem, e)}>({base})"
                if isinstance(sl, ast.Slice):
                    parts = (sl.lower, sl.upper, sl.step)
                    exprs = [
                        e.value,
                        *(part for part in parts if part is not None),
                    ]
                    codes = [
                        base,
                        *(self.opt(part) for part in parts if part is not None),
                    ]

                    def build_tuple_slice(values):
                        args = iter(values[1:])
                        bounds = [
                            next(args)
                            if part is not None
                            else "std::optional<rt::Int>()"
                            for part in parts
                        ]
                        return (
                            f"rt::VTupleSlice({values[0]}, {', '.join(bounds)})"
                        )

                    return self.ordered(exprs, codes, build_tuple_slice)

                def build_tuple_slice_obj(values):
                    obj = self.new_tmp("sl")
                    return f"([&]() {{ const auto {obj} = {values[1]}; return rt::VTupleSlice({values[0]}, {obj}.start, {obj}.stop, {obj}.step); }})()"

                return self.ordered(
                    [e.value, sl], [base, self.cg(sl)], build_tuple_slice_obj
                )
        if (
            not isinstance(sl, ast.Slice)
            and self.type_v(sl) == LIBS.slice_type()
        ):  # a[slice(1, 3)]
            s = self.new_tmp("sl")
            code = f"([&]() {{ const auto {s} = {self.cg(sl)}; return rt::{container_prefix(bt)}Slice({base}, {s}.start, {s}.stop, {s}.step); }})()"
            return f"rt::Bytes({code})" if bt == BYTES else code
        if isinstance(sl, ast.Slice):
            code = f"rt::{container_prefix(bt)}Slice({base}, {self.opt(sl.lower)}, {self.opt(sl.upper)}, {self.opt(sl.step)})"
            return f"rt::Bytes({code})" if bt == BYTES else code
        if bt == BYTES:
            return self.ordered(
                [e.value, sl],
                [base, self.index_code(sl, bt)],
                lambda c: f"rt::ByteAt({c[0]}, {c[1]})",
            )
        if (
            isinstance(bt, TClass)
            and self.analysis.classes[bt.name].nt_fields is not None
        ):
            k = self.analysis.const_index(sl)
            fields = self.analysis.classes[bt.name].nt_fields
            if k is not None and -len(fields) <= k < len(fields):  # type: ignore[arg-type]
                return f"{self.obj_code(e.value, '__getitem__')}->{self.field_name(fields[k])}"  # type: ignore[index]
        if isinstance(bt, TClass):
            fi = self.analysis.dunder(bt, "__getitem__")
            assert fi is not None
            return self.ordered(
                [e.value, sl],
                [
                    self.obj_code(e.value, "__getitem__"),
                    self.cg(sl, fi.params[1].ty),
                ],
                lambda c: self.mcall(fi, [c[0], c[1]]),
            )
        if isinstance(bt, TTuple) and self.analysis.const_index(sl) is None:
            rt_ = self.ct(self.type_of(e), e, ": tuple element")
            fn = (
                "TupleAtUnion"
                if isinstance(self.type_of(e), TUnion)
                else "TupleAt"
            )  # non-uniform tuple uses union elements
            return self.ordered(
                [e.value, sl],
                [base, self.index_code(sl, bt)],
                lambda c: f"rt::{fn}<{rt_}>({c[0]}, {c[1]})",
            )
        if isinstance(bt, TTuple):
            k = self.analysis.const_index(sl)
            assert k is not None
            if k < 0:
                k += len(bt.elems)
            return f"std::get<{k}>({base})"
        return self.ordered(
            [e.value, sl],
            [base, self.index_code(sl, bt)],
            lambda c: f"rt::{container_prefix(bt)}At({c[0]}, {c[1]})",
        )

    # ------------------------------------------------------------ calls
    def cg_Call(
        self, e: ast.Call, as_stmt: bool = False, expected: Type | None = None
    ) -> str:
        return self.cg_call(e, as_stmt, expected)

    def cg_dispatch(self, ud, expected: Type | None, as_stmt: bool) -> str:
        """Operation with a union operand: inspect the runtime tag (arm) and dispatch to per-arm code (UnionDispatch clones)."""
        r = ud.rtype
        if (
            not as_stmt
            and not is_complete(r)
            and isinstance(ud.orig, ast.Subscript)
        ):
            # The element type of a nested empty list can stay undetermined;
            # the container arm still tells us the result type.
            elems = []
            for arm in ud.arms:
                if arm.error is not None:
                    continue
                t = getattr(arm.var, "ty", None)
                e = (
                    t.elem
                    if isinstance(t, TList)
                    else t.val
                    if isinstance(t, TDict)
                    else None
                )
                if e is not None:
                    elems.append(e if is_complete(e) else INT)
            if elems and all(e == elems[0] for e in elems):
                r = elems[0]
        if (
            not as_stmt
            and expected is not None
            and is_complete(expected)
            and not is_complete(r)
        ):
            # The arm results were not refined (for example a nested empty
            # list); the surrounding expression tells us the result type.
            r = expected
        void = r in (NONE, BOTTOM)
        ret = (
            "void"
            if void
            else self.ct(r, ud.orig, ": value of a union operation")
        )
        u = self.new_tmp("u")
        code = self.cg(ud.child)
        if isinstance(self.type_of(ud.child), TOpt):
            code = self.unwrap(
                code, "TypeError", "'NoneType' object is not subscriptable"
            )

        def build() -> None:
            self.emit_union_switch(ud.child, u, code)
            for i, arm in enumerate(ud.arms):
                self.em.emit(f"case {i}: {{")
                self.em.level += 1
                if arm.error is not None:
                    self.em.emit(
                        f'rt::Fatal("{arm.error[0]}", {cpp_str(arm.error[1])});'
                    )
                else:
                    self.em.emit(
                        f"{self.cname(arm.var)} = std::get<{i}>({u}.v);"
                    )
                    if void:
                        self.em.emit(
                            f"{self.cg_call(arm.expr, True) if isinstance(arm.expr, ast.Call) else self.cg(arm.expr)};"
                        )
                        self.em.emit("return;")
                    else:
                        self.em.emit(f"return {self.cg(arm.expr, r)};")
                self.em.level -= 1
                self.em.emit("}")
            self.em.emit("}")
            self.em.emit("__builtin_unreachable();")

        return f"([&]() -> {ret} {{\n{self.capture(build)}\n}})()"

    def cg_call(
        self, e: ast.Call, as_stmt: bool, expected: Type | None = None
    ) -> str:
        ud = (
            self.analysis.union_memo.get(id(e))
            if self.analysis.union_seen
            else None
        )
        if ud is not None:
            return self.cg_dispatch(ud[1], expected, as_stmt)  # type: ignore[arg-type]
        plan = self.analysis.calls[e]
        if plan.star is not None:
            return self.cg_star_call(e, plan, as_stmt, expected)
        return self.cg_resolved_call(e, plan, as_stmt, expected)

    def cg_star_call(
        self,
        e: ast.Call,
        plan: CallPlan,
        as_stmt: bool,
        expected: Type | None,
    ) -> str:
        star = plan.star
        assert star is not None
        declarations = []
        overrides = {}
        for operand in star.operands:
            name = self.new_tmp("arg")
            declarations.append(f"auto {name} = {self.cg(operand)};")
            if operand is star.source and star.snapshot:
                sequence = name
                if isinstance(self.type_of(operand), TOpt):
                    sequence = self.unwrap(
                        name,
                        "TypeError",
                        "argument after * must be iterable, not NoneType",
                    )
                declarations.append(f"{name} = rt::ListCall({sequence});")
            overrides[id(operand)] = name

        seq_node = star.materialized
        if seq_node is not None:
            # The starred argument is an iterator: materialize the synthesized
            # list(...) expression once.
            seq_name = self.new_tmp("arg")
            declarations.append(
                f"auto {seq_name} = rt::AsList({overrides[id(star.source)]});"
            )
            overrides[id(seq_node)] = seq_name

        if star.count is not None:
            minimum, exact = star.count
            sequence = (
                overrides[id(seq_node)]
                if seq_node is not None
                else overrides[id(star.source)]
            )
            if isinstance(self.type_of(star.source), TOpt):
                sequence = self.unwrap(
                    sequence,
                    "TypeError",
                    "argument after * must be iterable, not NoneType",
                )
            declarations.append(
                f"rt::CheckStarArgumentCount(({sequence}).size(), {minimum}, {str(exact).lower()});"
            )

        saved = self.expr_overrides
        self.expr_overrides = saved | overrides
        try:
            call = self.cg_resolved_call(e, plan, as_stmt, expected)
        finally:
            self.expr_overrides = saved
        return "([&]() { " + " ".join(declarations) + f" return {call}; }})()"

    def cg_resolved_call(
        self,
        e: ast.Call,
        plan: CallPlan,
        as_stmt: bool,
        expected: Type | None,
    ) -> str:
        target = plan.target
        if target.kind == CLASS:
            return self.cg_class_new(self.analysis.classes[target.name], e)
        if target.kind == NATIVE:
            code = self.cg_native(target.ref, e, expected)
            if not as_stmt and plan.result == NONE:
                return f"({code}, rt::NoneType())"  # use the value of a call returning None (s.add(x), l.append(x), etc.)
            return code
        if target.kind == OPEN_STDIN:
            if isinstance(
                e.args[0], ast.NamedExpr
            ):  # open(x := 0): assign 0 to x, then read stdin
                return f'(static_cast<void>({self.cg(e.args[0])}), rt::OpenFile(int64_t(0), rt::Str("r")))'
            return 'rt::OpenFile(int64_t(0), rt::Str("r"))'
        if target.kind == USER:
            return self.cg_user_call(target, e, as_stmt)
        if target.kind == BUILTIN:
            return self.cg_builtin(e, target.ref, as_stmt, expected)
        if target.kind == VALUE:
            return self.cg_value_call(e, as_stmt)
        if target.kind == EXCEPTION:
            return self.exception_code(target.ref, e.args)
        if target.kind == SUPER:
            return self.cg_super_call(e, target.ref, as_stmt)
        code = self.cg_method(e, as_stmt)
        if (
            not as_stmt
            and plan.result == NONE
            and isinstance(e.func, ast.Attribute)
            and isinstance(
                self.type_v(e.func.value), (TList, TSet, TDict, TDeque)
            )
        ):
            return f"({code}, rt::NoneType())"  # use the value of a built-in method returning None (s.add(x), l.append(x))
        return code

    def cg_super_call(self, e: ast.Call, name: str, as_stmt: bool) -> str:
        """super().method(...): call the base-class definition directly (pass self as-is)."""
        cur = self.cur_func
        assert cur is not None
        ci = cur.cls
        assert ci is not None
        fi = ci.base.methods.get(name) if ci.base is not None else None
        if fi is None:
            if (
                ci.is_exc and name == "__init__"
            ):  # built-in exception __init__: arguments become args
                me = self.cname(cur.params[0])
                items = ", ".join(
                    f"rt::MakeExcArg({self.cg(a)})"
                    for a in self.analysis.calls[e].arguments()
                )
                return f"({me}->args = rt::VTuple<rt::ExcArg>(std::vector<rt::ExcArg>{{{items}}}), (void)0)"
            return "((void)0)"  # the base has no __init__
        if fi.ret == NONE and not as_stmt:
            raise CompileError(
                f"the value of method {name}, which returns None, cannot be used",
                e.lineno,
            )
        bound = self.analysis.calls[e].arguments()
        codes = [self.cg(a, p.ty) for a, p in zip(bound, fi.params[1:])]
        me = self.cname(cur.params[0])
        return self.ordered(
            list(bound),
            codes,
            lambda c: f"{self.fcname(fi)}({', '.join([me] + c)})",
        )

    def exception_code(self, name: str, args: list[ast.expr]) -> str:
        """An expression creating a built-in exception value (rt::PyException)."""
        self.needs_exception_detail = True
        if name == "SystemExit":
            self.note_system_exit()
        codes = [f"rt::ArgV({self.cg(a)})" for a in args]
        return f'rt::PyException("{name}", std::vector<rt::PolyValue>{{{", ".join(codes)}}})'

    def st_Try(self, s: ast.Try) -> None:
        em = self.em
        if s.handlers:
            self.needs_exception_detail = True
        if self.exits_block(s.finalbody):
            raise CompileError(
                "return, break, continue, and yield inside finally are not supported",
                s.lineno,
            )
        em.emit("{")
        em.level += 1
        if s.finalbody:  # finally runs when leaving the block (including return, break, continue, and exceptions)
            guard = self.new_tmp("fin")
            em.emit(f"rt::Finally {guard}([&]() {{")
            em.level += 1
            self.stmts(s.finalbody)
            em.level -= 1
            em.emit("});")
        if not s.handlers:
            self.stmts(s.body)
        else:
            ok = self.new_tmp("ok") if s.orelse else None
            if ok:
                em.emit(f"bool {ok} = false;")
            em.emit("try {")
            em.level += 1
            self.stmts(s.body)
            if ok:
                em.emit(f"{ok} = true;")
            em.level -= 1
            ex = self.new_tmp("ex")
            em.emit(f"}} catch (const rt::PyException& {ex}) {{")
            em.level += 1
            for i, h in enumerate(s.handlers):
                if h.type is None:
                    cond = "true"
                else:
                    types = (
                        h.type.elts
                        if isinstance(h.type, ast.Tuple)
                        else [h.type]
                    )
                    names = []
                    for htype in types:
                        exc_name = self.analysis.exc_name(htype, self.scope)
                        if exc_name is None:
                            exc_cls = self.analysis.exc_class(htype, self.scope)
                            assert exc_cls is not None
                            exc_name = exc_cls.name
                        names.append(exc_name)
                    cond = " || ".join(
                        f'rt::ExcMatches({ex}, "{n}")' for n in names
                    )
                em.emit(f"{'if' if i == 0 else '} else if'} ({cond}) {{")
                em.level += 1
                if h.name:
                    v = self.scope.lookup(h.name)
                    assert v is not None
                    if isinstance(
                        v.ty, TClass
                    ):  # user-defined exception: extract the thrown object
                        em.emit(
                            f"{self.cname(v)} = std::static_pointer_cast<{v.ty.name}>({ex}.object);"
                        )
                    else:
                        em.emit(f"{self.cname(v)} = {ex};")
                self.in_handler += 1
                self.stmts(h.body)
                self.in_handler -= 1
                em.level -= 1
            em.emit("} else {")
            em.emit(
                "  throw;  // an exception matching no except propagates outward"
            )
            em.emit("}")
            em.level -= 1
            em.emit("}")
            if ok:
                em.emit(f"if ({ok}) {{")
                em.level += 1
                self.stmts(s.orelse)
                em.level -= 1
                em.emit("}")
        em.level -= 1
        em.emit("}")

    def exits_block(self, stmts: list[ast.stmt]) -> bool:
        """Whether a statement list contains a statement that exits outward (return, yield, break/continue leaving the loop)."""

        def walk(n: ast.AST, in_loop: bool) -> bool:
            if isinstance(n, (ast.FunctionDef, ast.Lambda, ast.ClassDef)):
                return False
            if isinstance(n, (ast.Return, ast.Yield, ast.YieldFrom)):
                return True
            if isinstance(n, (ast.Break, ast.Continue)) and not in_loop:
                return True
            loop = in_loop or isinstance(n, (ast.For, ast.While))
            return any(walk(c, loop) for c in ast.iter_child_nodes(n))

        return any(walk(s, False) for s in stmts)

    def st_Raise(self, s: ast.Raise) -> None:
        self.needs_exception_detail = True
        if s.exc is None:
            if self.in_handler == 0:
                raise CompileError(
                    "a bare raise is only allowed inside except", s.lineno
                )
            self.em.emit("throw;")
            return
        name = self.analysis.exc_name(s.exc, self.scope)
        if name is not None:  # raise ValueError
            self.em.emit(f"throw {self.exception_code(name, [])};")
        elif (
            isinstance(s.exc, ast.Call)
            and self.analysis.exc_name(s.exc.func, self.scope) is not None
        ):
            self.em.emit(f"throw {self.cg(s.exc)};")
        else:
            t = self.type_of(s.exc)
            if isinstance(t, TClass):  # user-defined exception object
                ci = self.analysis.classes[t.name]
                tmp = self.new_tmp("obj")
                self.em.emit(f"auto {tmp} = {self.cg(s.exc)};")
                name = (
                    f"{tmp}->PyClassName()"
                    if (ci.base or ci.children)
                    else f'"{t.name}"'
                )
                self.em.emit(f"throw rt::ExcFromObject({name}, {tmp});")
            else:
                self.em.emit(
                    f"throw {self.cg(s.exc)};"
                )  # an exception instance variable

    def cg_bytes_method(self, e: ast.Call) -> str:
        f = e.func
        assert isinstance(f, ast.Attribute)
        n, a = f.attr, list(e.args)

        def build(c: list[str]) -> str:
            r = c[0]
            if n in ("split", "rsplit"):
                fn = "SplitNAs" if n == "split" else "RSplitNAs"
                if not a:
                    return f"rt::SplitAs<rt::Bytes>({r})"
                maxsplit = c[2] if len(a) > 1 else "INT64_C(-1)"
                sep = (
                    "std::optional<rt::Str>()"
                    if is_none(a[0])
                    else f"std::optional<rt::Str>({c[1]})"
                )
                return f"rt::{fn}<rt::Bytes>({r}, {sep}, {maxsplit})"
            if n == "splitlines":
                return f"rt::SplitLinesAs<rt::Bytes, true>({r}, {c[1] if a else 'false'})"
            if n in ("strip", "lstrip", "rstrip"):
                if not a or is_none(a[0]):
                    return f"rt::Bytes(rt::{ {'strip': 'Strip', 'lstrip': 'LStrip', 'rstrip': 'RStrip'}[n] }({r}))"
                mode = {"strip": 0, "lstrip": 1, "rstrip": 2}[n]
                return f"rt::Bytes(rt::StripChars({r}, std::optional<rt::Str>({c[1]}), {mode}))"
            if n == "decode":
                return f"rt::Str({r})"
            if n == "hex":
                return f"rt::Str(rt::BytesHex({r}))"
            if n in ("startswith", "endswith", "find", "rfind", "count"):
                fn = {
                    "startswith": "StrStartsWith",
                    "endswith": "StrEndsWith",
                    "find": "StrFind",
                    "rfind": "StrRFind",
                    "count": "StrCount",
                }[n]
                start = (
                    f"std::optional<int64_t>({c[2]})"
                    if len(c) > 2
                    else "std::nullopt"
                )
                end = (
                    f"std::optional<int64_t>({c[3]})"
                    if len(c) > 3
                    else "std::nullopt"
                )
                return f"rt::{fn}({r}, {c[1]}, {start}, {end})"
            if n == "replace":
                return f"rt::Bytes(rt::ReplaceN({r}, {c[1]}, {c[2]}, {c[3] if len(a) > 2 else 'INT64_C(-1)'}))"
            if n in ("upper", "lower"):
                return f"rt::Bytes(rt::{n.capitalize()}({r}))"
            if n in ("isdigit", "isalpha", "isalnum", "isspace"):
                return f"rt::{ {'isdigit': 'IsDigit', 'isalpha': 'IsAlpha', 'isalnum': 'IsAlnum', 'isspace': 'IsSpaceStr'}[n] }({r})"
            if n == "join":
                return f"rt::BytesJoin({r}, {c[1]})"
            raise CompileError(f"bytes method {n} is not supported", e.lineno)

        codes = (
            [self.as_list_code(self.cg(a[0]), self.type_of(a[0]))]
            if n == "join"
            else [self.cg(x) for x in a]
        )
        return self.ordered([f.value] + a, [self.cg(f.value)] + codes, build)

    def cg_value_call(self, e: ast.Call, as_stmt: bool) -> str:
        """Call of a function (std::function) held in a variable, argument, or attribute."""
        optional = isinstance(self.type_of(e.func), TOpt)
        ft = unopt(self.type_of(e.func))
        if isinstance(ft, TRangeFunc):
            func = self.cg(e.func)
            if optional:
                func = f'rt::NotNone({func}, "{getattr(e.func, "attr", "")}")'
            codes = [self.cg(a, INT) for a in e.args]
            return self.ordered(
                [e.func] + list(e.args),
                [func] + codes,
                lambda c: f"{c[0]}({', '.join(c[1:])})",
            )
        if not isinstance(ft, TFunc):
            raise CompileError("internal error: function value type", e.lineno)
        ft = self.fill(ft, e, ": function value")
        assert isinstance(ft, TFunc)
        params = ft.params
        assert params is not None
        if ft.ret == NONE and not as_stmt:
            raise CompileError(
                "the value of a function that returns None cannot be used",
                e.lineno,
            )
        func = self.cg(e.func)
        if optional:
            func = f'rt::NotNone({func}, "{getattr(e.func, "attr", "")}")'
        bound = self.analysis.calls[e].bound
        args = e.args if bound is None else bound
        codes = [self.cg(a, p) for a, p in zip(args, params)]
        return self.ordered(
            [e.func] + list(e.args),
            [func] + codes,
            lambda c: f"{c[0]}({', '.join(c[1:])})",
        )

    def func_value_code(self, e: ast.expr, expected: Type | None) -> str:
        """An expression using a function (def, lambda, or builtin) as a value (std::function)."""
        if isinstance(unopt(self.type_of(e)), TRangeFunc):
            return "rt::RangeFunc{}"
        want = unopt(expected) if expected is not None else None
        ft = (
            want
            if isinstance(want, TFunc) and want.params is not None
            else self.type_of(e)
        )
        ft = self.fill(ft, e, ": function value")
        assert isinstance(ft, TFunc)
        params = ft.params
        assert params is not None
        ret = None if ft.ret == NONE else ft.ret
        unary = {"abs", "len", "repr", *UNARY_CONVERSIONS}
        if (
            isinstance(e, ast.Name)
            and self.analysis.var_of(e, self.scope) is None
            and self.analysis.func_of(e.id, self.scope) is None
            and (
                (e.id in unary and len(params) != 1)
                or (e.id == "sum" and len(params) not in (1, 2))
            )
        ):
            result = "void" if ft.ret == NONE else self.ct(ft.ret, e)
            return (
                f"{ctype(ft)}([](const auto&...) -> {result} {{ "
                f'rt::Fatal("TypeError", "{e.id}() called with wrong number of arguments"); }})'
            )
        capture = "=" if getattr(e, "_py_escape", False) else "&"
        return f"{ctype(ft)}({self.callable_code(e, len(params), capture=capture, ret_type=ret, unary_arg=lambda: params[0])})"

    def cg_Lambda(self, e: ast.Lambda, expected) -> str:
        return self.func_value_code(e, expected)

    def cg_user_call(
        self, target: UserFunction, e: ast.Call, as_stmt: bool
    ) -> str:
        fi = self.analysis.func_by_node[target.definition]
        bound = self.analysis.calls[e].arguments()
        if e.keywords:
            OrderPlan.check_keywords(
                e, tuple(p.name for p in fi.params), self.analysis
            )
        codes = []
        for index, (arg, ty) in enumerate(
            zip(bound, target.parameters, strict=True)
        ):
            param = fi.params[index]
            if param is fi.kwarg:
                # Build the synthetic **kwargs dict with the joined value type.
                assert isinstance(arg, ast.Dict) and isinstance(ty, TDict)
                code = self.dict_literal(arg, ty)
            else:
                code = self.cg(arg, ty)
            if self.representation.borrows_parameter(
                fi, param
            ) and not self.representation.keeps_binding(
                arg, bound[index + 1 :]
            ):
                # Pin a handle before invoking a function that could replace
                # the variable or invalidate a reference to a container slot.
                code = f"{self.ct(ty, arg)}({code})"
            codes.append(code)
        callee = self.fcname(fi)
        # A library overload found by argument-dependent lookup can win
        # over a Python function when an argument needs implicit conversion.
        if any(
            self.analysis.expr_types.get(id(arg)) != ty
            for arg, ty in zip(bound, target.parameters, strict=True)
        ):
            callee = f"({callee})"
        call = self.ordered(
            list(bound), codes, lambda c: f"{callee}({', '.join(c)})"
        )
        # The value of a None-returning function (void in C++) is None after the call
        return (
            f"({call}, rt::NoneType())"
            if target.result == NONE and not as_stmt
            else call
        )

    def cg_itertools(self, path: str, e: ast.Call) -> str:
        name = path.split(".", 1)[1]
        if name in ("starmap", "takewhile"):
            return f"rt::BoxCursor({self.transform_cursor(name, e)})"
        a = list(e.args)
        kw = {k.arg: k.value for k in e.keywords}

        def src(x: ast.expr) -> str:
            return self.as_list_code(self.cg(x), self.type_of(x))

        if name == "chain" and len(a) == 1 and isinstance(a[0], ast.Starred):
            result = self.type_of(e)
            assert isinstance(result, TList)
            t = result.elem
            outer = self.type_of(a[0].value)
            return f"rt::ChainFrom<{self.ct(t, e, ': chain(*x)')}>({self.as_list_code(self.cg(a[0].value), outer)})"
        if name == "compress":
            return f"rt::Compress({src(a[0])}, {src(a[1])})"
        if name == "zip_longest":
            fill = kw.get("fillvalue")
            srcs = [src(x) for x in a]
            if fill is None:
                return self.ordered(
                    list(a),
                    srcs,
                    lambda c: (
                        f"rt::ZipLongest(rt::NoneType{{}}, {', '.join(c)})"
                    ),
                )
            return self.ordered(
                list(a) + [fill],
                srcs + [self.cg(fill)],
                lambda c: f"rt::ZipLongest({c[-1]}, {', '.join(c[:-1])})",
            )
        if name in (
            "permutations",
            "combinations",
            "combinations_with_replacement",
        ):
            r = kw.get("r") if len(a) < 2 else a[1]
            rcode = "-1"
            if r is not None and not (
                isinstance(r, ast.Constant) and r.value is None
            ):
                rcode = self.as_int(self.cg(r), self.type_of(r))
            fn = {
                "permutations": "Permutations",
                "combinations": "Combinations",
                "combinations_with_replacement": "CombinationsWithReplacement",
            }[name]
            return f"rt::{fn}({src(a[0])}, {rcode})"
        if name == "product" and len(a) == 1 and isinstance(a[0], ast.Starred):
            elem = self.type_of(e).elem.elem  # type: ignore[attr-defined]
            outer = self.type_of(a[0].value)
            return f"rt::ProductOfLists<{self.ct(elem, e, ': product(*x)')}>({self.as_list_code(self.cg(a[0].value), outer)})"
        if name == "product":
            repeat = kw.get("repeat")
            srcs = [src(x) for x in a]
            if repeat is not None and not (
                isinstance(repeat, ast.Constant) and type(repeat.value) is int
            ):
                return f"rt::ProductRepeat({srcs[0]}, {self.as_int(self.cg(repeat), self.type_of(repeat))})"
            if repeat is None:
                k = 1
            else:
                assert isinstance(repeat, ast.Constant)
                repeat_value = repeat.value
                assert isinstance(repeat_value, int)
                k = repeat_value
            names = [f"s{i}_" for i in range(len(srcs))]
            decl = ", ".join(f"const auto& {n}" for n in names)
            return f"[&]({decl}) {{ return rt::Product({', '.join(names * k)}); }}({', '.join(srcs)})"
        if name == "accumulate":
            func = kw.get("func") if len(a) < 2 else a[1]
            init = kw.get("initial")
            if (
                init is not None
                and isinstance(init, ast.Constant)
                and init.value is None
            ):
                init = None
            acc_t = self.type_of(e).elem  # type: ignore[attr-defined]
            acc = self.ct(acc_t, e, ": accumulate")
            tail = f", {self.cg(init)}" if init is not None else ""
            if func is None:
                return f"rt::AccumulateAdd<{acc}>({src(a[0])}{tail})"
            return f"rt::Accumulate<{acc}>({src(a[0])}, {self.callable_code(func, 2)}{tail})"
        if name == "groupby":
            key = kw.get("key") if len(a) < 2 else a[1]
            if key is None or (
                isinstance(key, ast.Constant) and key.value is None
            ):
                return f"rt::GroupBy({src(a[0])})"
            return f"rt::GroupByKey({src(a[0])}, {self.callable_code(key, 1, unary_arg=lambda: self.elem_of_source(a[0]))})"
        if name in ("chain", "merge"):
            t = self.type_of(e).elem  # type: ignore[attr-defined]
            fn = "Chain" if name == "chain" else "Merge"
            return self.ordered(
                list(a),
                [src(x) for x in a],
                lambda c: (
                    f"rt::{fn}<{self.ct(t, e, ': ' + name)}>({', '.join(c)})"
                ),
            )
        if name == "chain.from_iterable":
            t = self.type_of(e).elem  # type: ignore[attr-defined]
            outer = self.type_of(a[0])
            return f"rt::ChainFrom<{self.ct(t, e, ': chain.from_iterable')}>({self.as_list_code(self.cg(a[0]), outer)})"
        if name == "pairwise":
            return f"rt::Pairwise({src(a[0])})"
        if name in ("count", "repeat"):
            result = self.type_of(e)
            assert isinstance(result, TIter)
            et = self.ct(result.elem, e, f": {name}")
            names = (
                ("start", "step") if name == "count" else ("object", "times")
            )
            # Preserve source order until the operands have been evaluated.
            bound: dict[str, ast.expr] = dict(zip(names, a))
            for k in e.keywords:
                assert k.arg is not None
                bound[k.arg] = k.value
            codes = []
            for param, x in bound.items():
                code = self.cg(x)
                if param == "times" or (name == "count" and result.elem == INT):
                    code = self.as_int(code, self.type_of(x))
                codes.append(code)

            def build_iterator(c: list[str]) -> str:
                args = dict(zip(bound, c))
                if name == "count":
                    start = args.get("start", f"{et}(0)")
                    step = args.get("step", f"{et}(1)")
                    return f"rt::CountIter<{et}>({start}, {step})"
                obj = args["object"]
                if "times" not in args:
                    return f"rt::RepeatForever<{et}>({obj})"
                return f"rt::RepeatIter<{et}>({obj}, {args['times']})"

            return self.ordered(list(bound.values()), codes, build_iterator)
        if name == "cycle":
            return f"rt::Cycle({self.pull_source(a[0])})"
        if name == "islice":

            def islice_arg(x: ast.expr) -> str:
                if isinstance(x, ast.Constant) and x.value is None:
                    return "std::nullopt"
                t = self.type_of(x)
                if isinstance(t, TOpt):
                    return self.cg(x)
                return f"std::optional<rt::Int>({self.as_int(self.cg(x), t)})"

            codes = [self.pull_source(a[0])] + [islice_arg(x) for x in a[1:]]

            def build_islice(c: list[str]) -> str:
                if len(a) == 2:
                    return (
                        f"rt::Islice({c[0]}, std::nullopt, {c[1]}, "
                        "std::nullopt)"
                    )
                if len(a) == 3:
                    return f"rt::Islice({c[0]}, {c[1]}, {c[2]}, std::nullopt)"
                return f"rt::Islice({c[0]}, {c[1]}, {c[2]}, {c[3]})"

            return self.ordered(list(a), codes, build_islice)
        raise CompileError(f"{path} is not supported", e.lineno)

    def cg_exit_callback(self, e: ast.Call) -> str:
        callback = e.args[0]
        call = self.analysis.exit_callback_calls.get(id(e))
        native_value = self.native_func_value(
            self.analysis.native_path(callback, self.scope)
        )
        if native_value is not None:
            value = native_value
        elif isinstance(callback, ast.Lambda):
            value = self.callable_code(callback, 0, capture="")
        elif call is None or (
            isinstance(callback, ast.Name)
            and self.analysis.var_of(callback, self.scope) is not None
        ):
            value = self.cg(callback)
        else:
            capture = ""
            receiver = None
            if (
                isinstance(callback, ast.Attribute)
                and self.analysis.native_path(callback, self.scope) is None
            ):
                if self.analysis.class_ref(callback.value, self.scope) is None:
                    receiver = callback.value
                    name = self.new_tmp("receiver")
                    capture = (
                        f"{name} = {self.obj_code(receiver, callback.attr)}"
                        if self.class_of(receiver)
                        else f"{name} = {self.cg(receiver)}"
                    )
                    self.expr_overrides[id(receiver)] = name
            try:
                body = self.cg_call(call, as_stmt=True)
            finally:
                if receiver is not None:
                    del self.expr_overrides[id(receiver)]
            if self.analysis.expr_types[id(call)] == NONE:
                value = f"[{capture}]() {{ {body}; }}"
            else:
                value = f"[{capture}]() {{ return {body}; }}"
        return f"rt::RegisterExitHandler({ctype(self.type_of(e))}({value}))"

    def cg_native(
        self, path: str, e: ast.Call, expected: Type | None = None
    ) -> str:
        if path == "atexit.register":
            return self.cg_exit_callback(e)
        if (
            path in SORTED_SLICE_FUNCS
        ):  # heapq.nsmallest/nlargest: emit as sorted(...)[:n]
            return self.cg(self.analysis.dunder_calls[id(e)])
        if path == "sys.exit":
            self.note_system_exit()
            if not e.args:
                return "rt::Exit()"
            t = self.type_of(e.args[0])
            arg = e.args[0]
            code = (
                self.cg_call(arg, as_stmt=True)
                if isinstance(arg, ast.Call) and t == NONE
                else self.cg(arg)
            )
            if t == NONE:
                return f"({code}, rt::Exit())"  # Evaluate void calls such as main() first.
            return f"rt::Exit({code})"
        if path == OS_GETENV:
            if len(e.args) == 1:
                return f"rt::GetEnv({self.cg(e.args[0])})"
            rt_ = self.ct(self.type_of(e), e, ": os.getenv value")
            return self.ordered(
                list(e.args),
                [self.cg(e.args[0]), self.cg(e.args[1], self.type_of(e))],
                lambda c: f"rt::GetEnvOr<{rt_}>({c[0]}, {c[1]})",
            )
        if (
            path in LIBS.unary_names
            and e.args
            and (path, self.type_v(e.args[0])) in LIBS.unaries
        ):  # e.g. math.floor(Fraction) (library type)
            return LIBS.emit_unary(
                path, self.cg(e.args[0]), self.type_v(e.args[0])
            )
        if path in COPYFUNCS:
            fn = "ShallowCopy" if path == "copy.copy" else "DeepCopy"
            return f"rt::{fn}({self.cg(e.args[0])})"
        if path in self.OP_FUNCS:  # direct calls such as operator.add(a, b)
            lt, rt_ = self.type_of(e.args[0]), self.type_of(e.args[1])
            op = {
                "operator.add": ast.Add,
                "operator.sub": ast.Sub,
                "operator.mul": ast.Mult,
                "operator.truediv": ast.Div,
                "operator.floordiv": ast.FloorDiv,
                "operator.mod": ast.Mod,
                "operator.and_": ast.BitAnd,
                "operator.or_": ast.BitOr,
                "operator.xor": ast.BitXor,
                "operator.lshift": ast.LShift,
                "operator.rshift": ast.RShift,
            }[path]()
            return self.ordered(
                list(e.args),
                [self.cg(x) for x in e.args],
                lambda c: self.binop(op, c[0], lt, c[1], rt_),
            )
        if path in self.OP_COMPARE:
            sym = self.OP_COMPARE[path]
            self.comparisons.pair(
                self.analysis.expr_types.get(id(e.args[0]), BOTTOM),
                self.analysis.expr_types.get(id(e.args[1]), BOTTOM),
                order=sym not in ("==", "!="),
            )
            return self.ordered(
                list(e.args),
                [self.cg(x) for x in e.args],
                lambda c: f"({c[0]} {sym} {c[1]})",
            )
        if path in ITERTOOLS:
            return self.cg_itertools(path, e)
        if path in CTORS:
            return self.cg_collection(path, e, expected)
        if path == "functools.reduce":
            src = self.as_list_code(self.cg(e.args[1]), self.type_of(e.args[1]))
            acc = self.ct(self.type_of(e), e, ": reduce accumulator")
            fn = self.callable_code(e.args[0], 2)
            init = [self.cg(e.args[2])] if len(e.args) == 3 else []
            return self.ordered(
                list(e.args[1:]),
                [src] + init,
                lambda c: (
                    f"rt::Reduce<{acc}>({c[0]}, {fn}"
                    + "".join(", " + x for x in c[1:])
                    + ")"
                ),
            )
        if (
            path in LIBS.funcs
        ):  # library functions and constructors (libs registry)
            return LIBS.emit_call(self, LIBS.funcs[path], e, expected=expected)
        if path == "builtins.zip_star":
            elem = self.type_of(e).elem.elem  # type: ignore[attr-defined]
            outer = self.type_of(e.args[0])
            return f"rt::ZipStar<{self.ct(elem, e, ': zip(*x)')}>({self.as_list_code(self.cg(e.args[0]), outer)})"
        if path in GENERIC:
            codes = [self.cg(e.args[0])] + [self.cg(a) for a in e.args[1:]]
            return self.ordered(
                list(e.args),
                codes,
                lambda c: f"rt::{GENERIC[path]}({', '.join(c)})",
            )
        raise CompileError(
            f"{path} is not supported (not a function or not implemented)",
            e.lineno,
        )

    BUILTIN_FN_CODE = {
        "complex": "rt::MakeComplex(v_)",
        "str": "rt::Str(rt::ToStr(v_))",
        "bool": "rt::Truth(v_)",
        **{
            name: op.emit(op.callback_argument)
            for name, op in UNARY_CONVERSIONS.items()
        },
        "abs": "rt::Abs(v_)",
        "round": "rt::UnionRound(v_)",
        "repr": "rt::Str(rt::Repr(v_))",
        "list": "rt::ListCall(v_)",
        "sum": "rt::SumOf(rt::IterList(v_))",
        "max": "rt::Max(rt::IterList(v_))",
        "min": "rt::Min(rt::IterList(v_))",
        "any": "rt::Any(rt::IterList(v_))",
        "all": "rt::All(rt::IterList(v_))",
    }

    def callable_code(
        self,
        f: ast.expr,
        nargs: int,
        capture: str = "&",
        ret_type: Type | None = None,
        unary_arg: Callable[[], Type] | None = None,
    ) -> str:
        """A C++ expression that can call function f (lambda, builtin, or def)."""
        if isinstance(f, ast.Name) and f.id in ("min", "max"):
            self.comparisons.groups.update(ORDERING)
        f = self.analysis.eta_nodes.get(
            id(f), f
        )  # a function passed by name, rewritten to a lambda
        if (
            isinstance(f, ast.Attribute)
            and self.analysis.native_path(f.value, self.scope) is None
        ):
            ci = self.class_of(f.value) or self.analysis.class_ref(
                f.value, self.scope
            )
            if (
                ci is not None
                and f.attr in ci.class_vars
                and isinstance(unopt(self.type_of(f)), TFunc)
            ):
                return self.cg(
                    f
                )  # a function in a class attribute (or the bound expression)
        if isinstance(f, ast.Lambda):
            cs = self.analysis.comp_scopes[id(f)]
            params = [cs.vars[a.arg] for a in f.args.args]
            decl = ", ".join(
                f"const {self.ct(p.ty, f, ': lambda argument ' + p.name)}& {self.cname(p)}"
                for p in params
            )
            # Match the return type to the receiving side (e.g. defaultdict value type) when decided
            rtype = ret_type if ret_type is not None else self.type_of(f.body)
            ret = self.ct(rtype, f, ": lambda return value")
            # Declare variables used in the body (union arm variables, etc.; excluding parameters) inside the body
            param_ids = {id(p) for p in params}
            locals_decl = "".join(
                f"{self.ct(v.ty, f, f': lambda variable {v.name}')} {self.cname(v)}{{}}; "
                for v in cs.vars.values()
                if id(v) not in param_ids
            )
            if rtype == NONE and isinstance(
                f.body, ast.Call
            ):  # e.g. lambda: print(x), a call returning None
                body_call = f.body
                call = self.with_scope(
                    cs, lambda body=body_call: self.cg_call(body, as_stmt=True)
                )
                return (
                    f"[{capture}]({decl}) -> {ret} {{ {locals_decl}{call}; return {{}}; }}"
                    if ret != "void"
                    else f"[{capture}]({decl}) -> void {{ {locals_decl}{call}; }}"
                )
            body = self.with_scope(cs, lambda: self.cg(f.body, ret_type))
            return f"[{capture}]({decl}) -> {ret} {{ {locals_decl}return {body}; }}"
        if isinstance(f, (ast.Attribute, ast.Call)) or (
            isinstance(f, ast.Name)
            and (self.analysis.native_path(f, self.scope) or "").startswith(
                "operator."
            )
        ):
            return self.method_callable_code(
                f, nargs
            )  # operator.add, add from `from operator import add`
        assert isinstance(f, ast.Name)
        if self.analysis.var_of(f, self.scope) is not None:
            return self.cg(f)
        nfi = self.analysis.func_of(f.id, self.scope)
        if nfi is not None and nfi.parent is not None:
            return self.fcname(nfi)
        native_path = self.analysis.native_path(f, self.scope)
        if native_path is not None and native_path in LIBS.value_funcs:
            return LIBS.value_funcs[native_path][1]
        if (
            f.id == "range"
            and self.analysis.func_of(f.id, self.scope) is None
            and nargs in (1, 2, 3)
        ):
            names = [f"v{i}_" for i in range(nargs)]
            decl = ", ".join(f"const auto& {name}" for name in names)
            if nargs == 1:
                call = f"rt::MakeRange(rt::Int(0), {names[0]}, rt::Int(1))"
            elif nargs == 2:
                call = f"rt::MakeRange({names[0]}, {names[1]}, rt::Int(1))"
            else:
                call = f"rt::MakeRange({', '.join(names)})"
            return f"[]({decl}) {{ return {call}; }}"
        if f.id in ("max", "min") and nargs >= 2:
            names = [f"v{i}_" for i in range(nargs)]
            decl = ", ".join(f"const auto& {name}" for name in names)
            return f"[]({decl}) {{ return rt::{f.id.capitalize()}({', '.join(names)}); }}"
        if f.id == "input" and self.analysis.func_of(f.id, self.scope) is None:
            if nargs == 1:
                self.note_repr(unary_arg() if unary_arg is not None else None)
                return "[](const auto& prompt) { return rt::Input(rt::ToStr(prompt)); }"
            return "[]() { return rt::Input(); }"
        if f.id == "print" and self.analysis.func_of(f.id, self.scope) is None:
            self.note_repr(unary_arg() if unary_arg is not None else None)
            names = [f"v{i}_" for i in range(nargs)]
            decl = ", ".join(f"const auto& {n}" for n in names)
            extra = "".join(f", {n}" for n in names)
            return (
                f'[]({decl}) {{ rt::Print(rt::Stdout(), rt::Str(" "), rt::Str("\\n"){extra}); '
                f"return rt::NoneType{{}}; }}"
            )
        if f.id == "exit" and self.analysis.func_of(f.id, self.scope) is None:
            self.note_system_exit()
            names = [f"v{i}_" for i in range(nargs)]
            decl = ", ".join(f"const auto& {n}" for n in names)
            arg = names[0] if names else ""
            return f"[]({decl}) {{ rt::Exit({arg}); }}"
        if f.id == "tuple" and self.analysis.func_of(f.id, self.scope) is None:
            rt = unopt(ret_type) if ret_type is not None else None
            if isinstance(rt, TTuple):
                return "[](const auto& v_) { return v_; }"
            if isinstance(rt, TVTuple):
                et = self.ct(rt.elem, f, ": tuple element type")
                return f"[](const auto& v_) {{ return rt::VTupleOf<{et}>(rt::IterList(v_)); }}"
            raise CompileError(
                "cannot determine the return type when a tuple is used as a function value",
                f.lineno,
            )
        if f.id == "len" and self.analysis.func_of(f.id, self.scope) is None:
            if nargs != 1 or unary_arg is None:
                raise CompileError(
                    "cannot determine the argument type of len used as a function value",
                    f.lineno,
                )
            arg_type = unary_arg()
            arg = "v_"
            if isinstance(arg_type, TOpt):
                arg = self.unwrap(
                    arg, "TypeError", BUILTIN_NONE_MESSAGES["len"]
                )
                arg_type = arg_type.inner
            if isinstance(arg_type, TUnion):
                from .unions import py_type_name

                def arm_length(arm: Type, value: str) -> str:
                    if arm == MEMORYVIEW:
                        return f"rt::MemoryViewLen({value})"
                    if arm in (STR, BYTES) or any(
                        isinstance(arm, kind)
                        for kind, _ in _CONTAINER_PREFIXES
                        if kind is not TIter
                    ):
                        return f"rt::{container_prefix(arm)}Len({value})"
                    msg = f"object of type '{py_type_name(arm)}' has no len()"
                    return (
                        f'(rt::Fatal("TypeError", {cpp_str(msg)}), rt::Int{{}})'
                    )

                body = self.visit_union(arg, arg_type, "rt::Int", arm_length)
                return f"[](const auto& v_) {{ return {body}; }}"
            return f"[](const auto& v_) {{ return rt::{container_prefix(arg_type)}Len({arg}); }}"
        if (
            f.id == "sum"
            and self.analysis.func_of(f.id, self.scope) is None
            and nargs == 2
        ):
            acc = (
                self.ct(ret_type, f, ": sum value")
                if ret_type is not None and ret_type != BOTTOM
                else "std::decay_t<decltype(v1_)>"
            )
            return (
                f"[](const auto& v0_, const auto& v1_) {{ "
                f"return rt::SumStart<{acc}>(rt::IterList(v0_), v1_); }}"
            )
        fi = self.analysis.func_of(f.id, self.scope)
        if fi is not None:
            names = [f"a{i}_" for i in range(nargs)]
            decl = ", ".join(f"const auto& {n}" for n in names)
            args = [
                f"std::decay_t<decltype({name})>({name})"
                if self.representation.borrows_parameter(fi, param)
                else name
                for name, param in zip(names, fi.params)
            ]
            args.extend(names[len(args) :])
            return f"[&]({decl}) {{ return {self.fcname(fi)}({', '.join(args)}); }}"
        if f.id in ("int", "float"):
            name = (
                conversion_name(unary_arg(), f.id)
                if unary_arg is not None
                else "To" + f.id.capitalize()
            )
            return f"[](const auto& v_) {{ return rt::{name}(v_); }}"
        if f.id in ("str", "repr"):
            self.note_repr(unary_arg() if unary_arg is not None else None)
        return f"[](const auto& v_) {{ return {self.BUILTIN_FN_CODE[f.id]}; }}"

    OP_FUNCS = {
        "operator.add": "OpAdd",
        "operator.sub": "OpSub",
        "operator.mul": "OpMul",
        "operator.truediv": "OpTrueDiv",
        "operator.floordiv": "OpFloorDiv",
        "operator.mod": "OpMod",
        "operator.and_": "OpAnd",
        "operator.or_": "OpOr",
        "operator.xor": "OpXor",
        "operator.lshift": "OpLShift",
        "operator.rshift": "OpRShift",
    }
    OP_COMPARE = {
        "operator.lt": "<",
        "operator.le": "<=",
        "operator.gt": ">",
        "operator.ge": ">=",
        "operator.eq": "==",
        "operator.ne": "!=",
    }

    def method_callable_code(self, f: ast.expr, nargs: int) -> str:
        """Turn d.get, operator.add, or operator.itemgetter(1) into a callable C++ expression."""
        if isinstance(f, ast.Call):  # operator.itemgetter(i)
            t = self.analysis.fn_arg_types.get(id(f))
            assert t is not None
            idx = self.cg(f.args[0])
            if isinstance(t, TTuple):
                k = self.analysis.const_index(f.args[0])
                assert k is not None
                return f"[](const auto& x_) {{ return std::get<{k % len(t.elems)}>(x_); }}"
            if isinstance(t, TDict):
                self.note_key_repr(t, self.type_of(f.args[0]))
                return (
                    f"[=](const auto& x_) {{ return rt::DictAt(x_, {idx}); }}"
                )
            return f"[=](const auto& x_) {{ return rt::{container_prefix(t)}At(x_, {self.as_int(idx, self.type_of(f.args[0]))}); }}"
        path = self.analysis.native_path(f, self.scope)
        if path in self.OP_FUNCS:
            return f"[](const auto& a_, const auto& b_) {{ return rt::{self.OP_FUNCS[path]}(a_, b_); }}"
        if path in self.OP_COMPARE:
            self.comparisons.groups.update(
                EQUALITY if self.OP_COMPARE[path] in ("==", "!=") else ORDERING
            )
            return f"[](const auto& a_, const auto& b_) {{ return (a_ {self.OP_COMPARE[path]} b_); }}"
        if path == "operator.neg":
            return "[](const auto& a_) { return -a_; }"
        if isinstance(f, ast.Attribute) and f.attr in (
            "index",
            "find",
            "rindex",
            "rfind",
            "count",
        ):
            try:
                vt = unopt(self.type_of(f.value))
            except CompileError:
                vt = None
            if vt == STR:
                recv = self.cg(f.value)
                names = [f"a{i}_" for i in range(nargs)]
                decl = ", ".join(f"const rt::Str& {n}" for n in names)
                fn = {
                    "index": "StrIndex",
                    "find": "StrFind",
                    "rindex": "StrRIndex",
                    "rfind": "StrRFind",
                    "count": "StrCount",
                }[f.attr]
                if nargs == 1:
                    call = f"rt::{fn}({recv}, {names[0]}, std::nullopt, std::nullopt)"
                elif nargs == 2:
                    call = f"rt::{fn}({recv}, {names[0]}, {names[1]}, std::nullopt)"
                elif nargs == 3:
                    call = (
                        f"rt::{fn}({recv}, {names[0]}, {names[1]}, {names[2]})"
                    )
                else:
                    raise CompileError(
                        f"str.{f.attr} used as a function value takes 1 to 3 arguments",
                        f.lineno,
                    )
                return f"[&]({decl}) {{ return {call}; }}"
        assert isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)
        base = self.cg(f.value)
        bt = self.type_of(f.value)
        if f.attr == "get" and isinstance(bt, TDict):
            return f"[&](const auto& k_) {{ return rt::Get<{self.ct(bt.val, f, ': dict value')}>({base}, k_, {self.ct(bt.val, f, ': dict value')}()); }}"
        if isinstance(bt, TDict):
            self.note_key_repr(bt)
            self.note_repr(None)
        return f"[&](const auto& k_) {{ return rt::{container_prefix(bt)}At({base}, k_); }}"

    def cg_collection(
        self, path: str, e: ast.Call, expected: Type | None
    ) -> str:
        t = self.resolve_type(self.type_of(e), expected, e)
        name = path.split(".")[1]
        if name == "deque":
            et = (
                self.ct(t.elem, e, ": deque element type")
                if isinstance(t, TDeque)
                else ""
            )
            maxlen = next(
                (k.value for k in e.keywords if k.arg == "maxlen"),
                e.args[1] if len(e.args) == 2 else None,
            )
            ml = "-1"
            if maxlen is not None and not (
                isinstance(maxlen, ast.Constant) and maxlen.value is None
            ):
                ml = self.as_int(self.cg(maxlen), self.type_of(maxlen))
            if e.args:
                src = e.args[0]
                if (
                    isinstance(t, TDeque)
                    and isinstance(src, (ast.List, ast.ListComp))
                    and t.elem != BOTTOM
                ):
                    return f"rt::DequeFrom<{et}>({self.cg(src, TList(t.elem))}, {ml})"  # build the literal as the deque element type from the start
                return f"rt::DequeFrom<{et}>({self.as_list_code(self.cg(src), self.type_of(src))}, {ml})"
            return f"rt::Deque<{et}>({ml})"
        if name == "defaultdict":
            if not e.args:
                return f"{self.ct(t, e, ': defaultdict')}()"  # no factory: a plain dict
            if isinstance(e.args[0], ast.Lambda):
                # Capture the value-initializer function by copy (safe if the dict outlives the created function)
                assert isinstance(t, TDict)
                return f"rt::WithFactory({self.ct(t, e, ': defaultdict')}(1), {self.callable_code(e.args[0], 0, '=', t.val)})"
            return f"{self.ct(t, e, ': defaultdict')}(1)"
        if name == "Counter":
            if e.args:
                src = e.args[0]
                if isinstance(self.type_of(src), TDict):
                    return f"rt::CounterFromDict({self.cg(src)})"
                return f"rt::CounterOf({self.as_list_code(self.cg(src), self.type_of(src))})"
            return f"{self.ct(t, e, ': Counter')}(2)"
        raise CompileError(f"collections.{name} is not supported", e.lineno)

    def kw(self, e: ast.Call, name: str, default: str) -> str:
        for k in e.keywords:
            if k.arg == name:
                return self.cg(k.value)
        return default

    def list_elem_type(self, e: ast.expr) -> Type | None:
        """The element type of the list expression as_list_code builds for e."""
        lt = self.analysis.as_list_type(self.type_of(e))
        return lt.elem if isinstance(lt, TList) else None

    def widen_elements(
        self,
        source: str,
        src_elem: Type | None,
        dst_elem: Type | None,
        node: ast.AST,
        what: str,
    ) -> str:
        """Convert a newly built list of elements when its element type widens to dst_elem."""
        if (
            src_elem is None
            or dst_elem is None
            or not is_complete(src_elem)
            or not is_complete(dst_elem)
            or src_elem == dst_elem
        ):
            return source
        try:
            widened = join(src_elem, dst_elem, elem_union=True) == dst_elem
        except JoinError:
            widened = False
        if widened:
            return f"rt::ConvertList<{self.ct(dst_elem, node, what)}>({source})"
        return source

    def as_list_code(self, code: str, t: Type) -> str:
        """Turn an iterable value into a list expression (keep lists; convert set/dict/str)."""
        t = unopt(t)
        if isinstance(t, TClass):
            return self.class_iter_code(code, t)
        if t == BYTES:
            return f"rt::BytesToList({code})"
        if isinstance(t, TRange):
            return f"rt::RangeToList({code})"
        if isinstance(t, TArray) and t.code == "range":
            print("RANGE ARRAY ASLIST", code, flush=True)
        if isinstance(t, TUnion):
            return f"rt::UnionToList<{self.ct(self.analysis.as_list_type(t).elem, None)}>({code})"  # type: ignore[union-attr]
        if isinstance(t, TTuple):
            seq = self.analysis.as_list_type(t)
            assert seq is not None
            elem = seq.elem
            if t.elems and all(x == elem for x in t.elems):
                return f"rt::AsList({code})"
            out = self.ct(elem, None)
            if isinstance(unopt(elem), TUnion):
                adopt = (
                    "UnionOptionalAdopt"
                    if isinstance(elem, TOpt)
                    else "UnionAdopt"
                )
                convert = f"rt::{adopt}<{self.ct(unopt(elem), None)}>(v)"
            else:
                convert = f"{out}(v)"
            return f"rt::TupleToList<{out}>({code}, [](const auto& v) {{ return {convert}; }})"
        return code if isinstance(t, TList) else f"rt::AsList({code})"

    def type_is_code(self, e: ast.Call) -> str:
        """type(x) is T: decide statically known types at transpile time; check subclasses and unions at runtime."""
        raw = self.type_of(e.args[0])
        st = unopt(raw)
        kind, ref = self.analysis.isinstance_specs(e.args[1], self.scope, e)[0]
        if isinstance(st, TUnion):
            body = self.union_arm_test(
                st, [(kind, ref)], True, isinstance(raw, TOpt)
            )
        elif kind == "class":
            assert isinstance(ref, ClassInfo)
            c = ref
            if not isinstance(st, TClass):
                body = "false"
            elif st.name == c.name and not c.children:
                body = "(x_ != nullptr)"
            elif st.name == c.name or is_subclass(c.name, st.name):
                body = f'(x_ != nullptr && x_->PyClassName() == rt::Str("{c.name}"))'
            else:
                body = "false"
        else:
            assert isinstance(ref, str)
            if ref == "GeneratorType" and isinstance(st, TIter):
                body = (
                    "(x_.has_value() && rt::IsGenerator(*x_))"
                    if isinstance(raw, TOpt)
                    else "rt::IsGenerator(x_)"
                )
                return f"([&](const auto& x_) {{ (void)x_; return {body}; }})({self.cg(e.args[0])})"
            ok = {
                "int": st == INT,
                "bool": st == BOOL,
                "float": st == FLOAT,
                "complex": st == COMPLEX,
                "str": st == STR,
                "bytes": st == BYTES,
                "list": isinstance(st, TList) and not isinstance(st, TArray),
                "dict": isinstance(st, TDict) and not st.kind,
                "set": isinstance(st, TSet),
                "tuple": isinstance(st, (TTuple, TVTuple)),
                "slice": st == LIBS.slice_type(),
                "range": isinstance(st, TRange),
                "FunctionType": self.analysis.is_python_function_type(st),
                "GeneratorType": False,
            }[ref]
            body = "true" if ok else "false"
        if isinstance(raw, TOpt):
            body = (
                f"(x_.has_value() && ({body}))" if body != "false" else "false"
            )
        return f"([&](const auto& x_) {{ (void)x_; return {body}; }})({self.cg(e.args[0])})"

    def union_arm_test(
        self, st: TUnion, specs, exact: bool, opt: bool = False
    ) -> str:
        """A C++ expression testing whether union value x_ is in the arms selected by specs (by arm index)."""
        tests = self.analysis.union_type_tests(st, specs, exact)
        if any(r is None for r in tests):
            value = "(*x_)" if opt else "x_"
            checks = []
            for i, (arm, result) in enumerate(zip(st.arms, tests)):
                if result is False:
                    continue
                condition = "true" if result is True else "false"
                if result is None and isinstance(arm, TClass):
                    obj = f"std::get<{i}>({value}.v)"
                    matches = []
                    for kind, ref in specs:
                        if kind != "class":
                            continue
                        if exact and (
                            arm.name == ref.name
                            or is_subclass(ref.name, arm.name)
                        ):
                            if arm.name == ref.name and not ref.children:
                                matches.append(f"({obj} != nullptr)")
                            else:
                                matches.append(
                                    f'({obj} != nullptr && {obj}->PyClassName() == rt::Str("{ref.name}"))'
                                )
                        elif not exact and is_subclass(arm.name, ref.name):
                            matches.append(f"({obj} != nullptr)")
                        elif not exact and is_subclass(ref.name, arm.name):
                            matches.append(
                                f"(std::dynamic_pointer_cast<{ref.name}>({obj}) != nullptr)"
                            )
                    condition = " || ".join(matches) or "false"
                elif result is None and isinstance(arm, TIter):
                    obj = f"std::get<{i}>({value}.v)"
                    matches = [
                        f"rt::IsGenerator({obj})"
                        for kind2, ref2 in specs
                        if kind2 != "class" and ref2 == "GeneratorType"
                    ]
                    condition = " || ".join(matches) or "false"
                checks.append(f"({value}.v.index() == {i} && ({condition}))")
            return " || ".join(checks) if checks else "false"
        hits = [str(i) for i, r in enumerate(tests) if r]
        if not hits:
            return "false"
        if len(hits) == len(tests):
            return "true"
        return f"rt::UnionIsArm<{', '.join(hits)}>({'*x_' if opt else 'x_'})"

    def isinstance_code(self, e: ast.Call) -> str:
        """isinstance(x, type): decide statically known types at transpile time; check class inheritance and unions at runtime."""
        raw = self.type_of(e.args[0])
        st = unopt(raw)
        checks: list[str] = []
        specs = self.analysis.isinstance_specs(e.args[1], self.scope, e)
        if isinstance(st, TUnion):
            u = self.union_arm_test(st, specs, False, isinstance(raw, TOpt))
            if u != "false":
                checks.append(u)
            specs = []
        for kind, ref in specs:
            if kind == "class":
                assert isinstance(ref, ClassInfo)
                c = ref
                if not isinstance(st, TClass):
                    continue
                if is_subclass(
                    st.name, c.name
                ):  # isinstance against a base is true when the value is non-null
                    checks.append("(x_ != nullptr)")
                elif is_subclass(
                    c.name, st.name
                ):  # whether it is a derived class is decided by the runtime type
                    checks.append(
                        f"(std::dynamic_pointer_cast<{c.name}>(x_) != nullptr)"
                    )
                continue
            assert isinstance(ref, str)
            name = ref
            if isinstance(st, TUnion):
                u = self.union_arm_test(
                    st, [(kind, ref)], False, isinstance(raw, TOpt)
                )
                if u != "false":
                    checks.append(u)
                continue
            if name == "GeneratorType":
                if isinstance(st, TIter):
                    checks.append(
                        "(x_.has_value() && rt::IsGenerator(*x_))"
                        if isinstance(raw, TOpt)
                        else "rt::IsGenerator(x_)"
                    )
                continue
            match = {
                "int": st in (INT, BOOL),
                "float": st == FLOAT,
                "complex": st == COMPLEX,
                "str": st == STR,
                "bool": st == BOOL,
                "bytes": st == BYTES,
                "list": isinstance(st, TList),
                "dict": isinstance(st, TDict),
                "set": isinstance(st, TSet),
                "tuple": isinstance(st, (TTuple, TVTuple)),
                "slice": st == LIBS.slice_type(),
                "range": isinstance(st, TRange),
                "FunctionType": self.analysis.is_python_function_type(st),
            }[name]
            if match:
                checks.append("true")
        body = " || ".join(checks) if checks else "false"
        if isinstance(raw, TOpt):  # Optional counts only when it has a value
            body = f"(x_.has_value() && ({body}))" if checks else "false"
        code = self.cg(e.args[0])
        return f"([&](const auto& x_) {{ (void)x_; return {body}; }})({code})"

    def cg_builtin(
        self,
        e: ast.Call,
        name: str,
        as_stmt: bool,
        expected: Type | None = None,
    ) -> str:
        a = e.args
        cgv = lambda x, exp=None: self.cgv(x, exp, name)  # noqa: E731
        conv = self.analysis.dunder_calls.get(id(e))
        if (
            conv is not None
            and isinstance(conv, ast.Call)
            and name in ("max", "min")
        ):  # 3+ arguments including a union: emit as nested 2-argument calls
            return self.cg(conv)
        if conv is not None and name in (
            "int",
            "float",
        ):  # class __int__/__float__
            call = self.cg(conv)
            return f"static_cast<double>({call})" if name == "float" else call
        if name == "callable":
            r = "true" if self.analysis.callable_results.get(id(e)) else "false"
            if self.analysis.is_pure_ref(a[0]) or isinstance(a[0], ast.Name):
                return r
            return f"(static_cast<void>({self.cg(a[0])}), {r})"
        if name == "type":
            return self.class_ref_value(self.cg(a[0]), self.type_of(a[0]), e)
        if name == "next" and isinstance(a[0], ast.GeneratorExp):
            return self.first_of_generator(e)
        if (
            name == "dict"
            and a
            and isinstance(self.type_v(a[0]), TList)
            and not isinstance(self.type_v(a[0]), TDict)
        ):
            d = self.ct(self.type_of(e), e, ": dict(pair sequence)")
            return f"rt::DictFromPairs<{d}>({cgv(a[0])})"
        if name == "isinstance":
            return self.isinstance_code(e)
        if name == "__type_is":
            return self.type_is_code(e)
        if name == "__nn":
            return self.unwrap(
                self.cg(a[0]),
                "TypeError",
                "'NoneType' object cannot be used here",
            )
        if name == "set":
            if not a:
                t = self.resolve_type(self.type_of(e), expected, e)
                return f"{self.ct(t, e, ': empty set()')}()"
            source = self.as_list_code(cgv(a[0]), self.type_v(a[0]))
            t = unopt(expected) if expected is not None else None
            if isinstance(t, TSet):
                lv = self.analysis.as_list_type(self.type_v(a[0]))
                source = self.widen_elements(
                    source,
                    lv.elem if lv is not None else None,
                    t.elem,
                    e,
                    ": set element type",
                )
            return f"rt::SetOf({source})"
        if name == "frozenset":
            if not a:
                t = self.resolve_type(self.type_of(e), expected, e)
                return f"{self.ct(t, e, ': empty frozenset()')}()"
            source = self.as_list_code(cgv(a[0]), self.type_v(a[0]))
            t = unopt(expected) if expected is not None else None
            if isinstance(t, TSet):
                lv = self.analysis.as_list_type(self.type_v(a[0]))
                source = self.widen_elements(
                    source,
                    lv.elem if lv is not None else None,
                    t.elem,
                    e,
                    ": frozenset element type",
                )
            return f"rt::FrozenSetOf({source})"
        if name == "dict":
            if a:
                return f"rt::PlainCopy({cgv(a[0])})"
            t = self.resolve_type(self.type_of(e), expected, e)
            return f"{self.ct(t, e, ': empty dict()')}()"
        if name == "print":
            self.kw(e, "sep", 'rt::Str(" ")')
            self.kw(e, "end", 'rt::Str("\\n")')
            stderr = any(
                k.arg == "file"
                and self.analysis.native_path(k.value, self.scope)
                == "sys.stderr"
                for k in e.keywords
            )
            # file= is evaluated in keyword order (sys.stdout and sys.stderr have no type or value)
            kws = [
                k
                for k in e.keywords
                if k.arg != "file"
                or self.analysis.native_path(k.value, self.scope) is None
            ]
            exprs = [
                x.value if isinstance(x, ast.Starred) else x for x in a
            ] + [k.value for k in kws]
            starred = [isinstance(x, ast.Starred) for x in a]
            codes = []
            for x, st in zip(a, starred):
                if st:
                    inner = x.value  # type: ignore[attr-defined]
                    self.note_repr(self.elem_of_source(inner))
                    spread = self.cg(inner)
                    if isinstance(self.type_of(inner), TOpt):
                        spread = self.unwrap(
                            spread,
                            "TypeError",
                            "print() argument after * must be an iterable, not NoneType",
                        )
                    codes.append(
                        f"rt::Spread({self.as_list_code(spread, self.type_of(inner))})"
                    )
                else:
                    self.note_repr(self.type_of(x))
                    codes.append(self.scalar_arg(x, self.cg(x)))
            # sep/end are evaluated after the arguments (as in Python)
            kwcodes = [self.cg(k.value) for k in kws]

            def build(cs: list[str]) -> str:
                n = len(a)
                kwmap = {k.arg: c for k, c in zip(kws, cs[n:])}
                s = kwmap.get("sep", 'rt::Str(" ")')
                en = kwmap.get("end", 'rt::Str("\\n")')
                fn = "rt::PrintSpread" if any(starred) else "rt::Print"
                target = "rt::OriginalStderr()" if stderr else "rt::Stdout()"
                if "file" in kwmap:
                    target = (
                        f"rt::PrintStream(rt::TextStreamOf({kwmap['file']}))"
                    )
                args = f"{s}, {en}" + "".join(", " + c for c in cs[:n])
                if "flush" in kwmap:
                    flush = kwmap["flush"]
                    inner = (
                        f"([&](const auto& output) {{ {fn}(output, {args}); "
                        f"rt::StreamFlushIf(output, rt::Truth({flush})); }})({target})"
                    )
                else:
                    inner = f"{fn}({target}, {args})"
                return inner if as_stmt else f"({inner}, rt::NoneType())"

            return self.ordered(exprs, codes + kwcodes, build)
        if name == "input":
            if a:  # write the prompt to stdout, then read one line
                self.note_repr(self.type_of(a[0]))
                return f"rt::Input(rt::ToStr({self.cg(a[0])}))"
            return "rt::Input()"
        if name == "pow":
            if len(a) == 3:
                return self.ordered(
                    list(a),
                    [self.as_int(cgv(x), self.type_v(x)) for x in a],
                    lambda c: f"rt::PowMod({', '.join(c)})",
                )
            lt, rt = self.type_v(a[0]), self.type_v(a[1])
            both_int = is_intlike(lt) and is_intlike(rt)

            def build_pow(c: list[str]) -> str:
                if COMPLEX in (lt, rt):
                    return f"rt::ComplexPow({c[0]}, {c[1]})"
                if both_int and self.type_of(e) != FLOAT:
                    return f"rt::IntPow({self.as_int_operand(c[0])}, {self.as_int_operand(c[1])})"
                return f"rt::FloatPow({self.as_double(c[0])}, {self.as_double(c[1])})"

            return self.ordered(list(a), [cgv(x) for x in a], build_pow)
        if (
            name in ("int", "float")
            and len(a) == 1
            and (name, self.type_v(a[0])) in LIBS.unaries
        ):  # e.g. int(Decimal)
            return LIBS.emit_unary(name, cgv(a[0]), self.type_v(a[0]))
        if name == "int":
            if not a and not e.keywords:
                return self.cg_Constant(ast.Constant(value=0), None)
            base = self.analysis.int_base_arg(e)
            if base is not None:
                if isinstance(self.type_v(a[0]), TUnion):
                    return self.ordered(
                        [a[0], base],
                        [cgv(a[0]), self.as_int(cgv(base), self.type_v(base))],
                        lambda c: f"rt::UnionToIntBase({c[0]}, {c[1]})",
                    )
                return self.ordered(
                    [a[0], base],
                    [cgv(a[0]), self.as_int(cgv(base), self.type_v(base))],
                    lambda c: f"rt::ToIntBase({c[0]}, {c[1]})",
                )
            view = self.input_view(a[0])
            if view:
                return f"rt::ToIntView<{self.ct(self.type_of(a[0]), a[0])}>({view})"
            return (
                f"rt::{conversion_name(self.type_v(a[0]), 'int')}({cgv(a[0])})"
            )
        if name == "complex":
            if a and isinstance(a[0], ast.Starred):
                seq = a[0].value
                items = self.analysis.as_list_type(self.type_v(seq))
                mixed = (
                    "<true>" if items and isinstance(items.elem, TUnion) else ""
                )
                return f"rt::ComplexFromArgs{mixed}({self.as_list_code(cgv(seq), self.type_v(seq))})"
            args = [*a, *(kw.value for kw in e.keywords)]
            names = [
                *("real", "imag")[: len(a)],
                *(kw.arg for kw in e.keywords),
            ]

            def make(parts: list[str]) -> str:
                values = dict(zip(names, parts))
                if "imag" in values:
                    return f"rt::MakeComplex({values.get('real', '0.0')}, {values['imag']})"
                return f"rt::MakeComplex({values.get('real', '')})"

            return self.ordered(args, [self.cg(x) for x in args], make)
        if name == "float":
            if not a and not e.keywords:
                return self.cg_Constant(ast.Constant(value=0.0), None)
            return f"rt::{conversion_name(self.type_v(a[0]), 'float')}({cgv(a[0])})"
        if name == "str":
            if not a and not e.keywords:
                return self.cg_Constant(ast.Constant(value=""), None)
            arg = (
                a[0]
                if a
                else next(k.value for k in e.keywords if k.arg == "object")
            )
            self.note_repr(self.type_of(arg))
            return f"rt::Str(rt::ToStr({self.cg(arg)}))"
        if name == "format":
            self.note_repr(self.type_of(a[0]))
            if len(a) == 1:
                return f"rt::Str(rt::ToStr({self.cg(a[0])}))"
            return self.ordered(
                list(a),
                [self.cg(x) for x in a],
                lambda c: f"rt::Format({self.scalar_arg(a[0], c[0])}, {c[1]})",
            )
        op = UNARY_CONVERSIONS.get(name)
        if op is not None:
            value = cgv(a[0])
            if op.argument == INT:
                value = self.as_int(value, self.type_v(a[0]))
            return op.emit(value)
        if name == "repr":
            self.note_repr(self.type_of(a[0]))
            return f"rt::Str(rt::Repr({self.cg(a[0])}))"
        if name == "slice":
            return LIBS.emit_call(self, LIBS.funcs["slice"], e, expected=None)
        if name == "open":
            return LIBS.emit_call(self, LIBS.funcs["open"], e, expected=None)
        if name == "ascii":
            self.note_repr(self.type_of(a[0]))
            return f"rt::Str(rt::Ascii(rt::Str(rt::Repr({self.cg(a[0])}))))"
        if name == "bool":
            if not a and not e.keywords:
                return self.cg_Constant(ast.Constant(value=False), None)
            if self.type_v(a[0]) == MEMORYVIEW:
                return f"(rt::MemoryViewLen({cgv(a[0])}) != 0)"
            if isinstance(self.type_of(a[0]), TClass):
                return self.class_truth(self.cg(a[0]), self.type_of(a[0]))
            return f"rt::Truth({self.cg(a[0])})"
        if name == "len":
            if self.type_v(a[0]) == MEMORYVIEW:
                return f"rt::MemoryViewLen({cgv(a[0])})"
            r = a[0]
            if (
                isinstance(r, ast.Call)
                and isinstance(r.func, ast.Name)
                and r.func.id == "range"
                and 1 <= len(r.args) <= 3
                and not r.keywords
                and not any(isinstance(x, ast.Starred) for x in r.args)
            ):
                # len(range(...)): compute the count without materializing elements
                def full(c):
                    c = (
                        ["0", c[0], "1"]
                        if len(c) == 1
                        else (c + ["1"] if len(c) == 2 else c)
                    )
                    return f"rt::RangeLen({', '.join(c)})"

                return self.ordered(
                    list(r.args),
                    [self.as_int(cgv(x), self.type_v(x)) for x in r.args],
                    full,
                )
            if isinstance(self.type_v(a[0]), TClass):
                return self.mcall(
                    self.analysis.dunder(self.type_v(a[0]), "__len__"),
                    [self.obj_code(a[0], "__len__")],
                )
            v = (
                self.analysis.var_of(r, self.scope)
                if isinstance(r, ast.Name)
                else None
            )
            if v is not None and id(v) in self.join_plans.variables:
                return f"rt::JoinBuilderLen({cgv(a[0])})"
            return f"rt::{container_prefix(self.type_v(a[0]))}Len({cgv(a[0])})"
        if name == "abs":
            if ("abs", self.type_v(a[0])) in LIBS.unaries:
                return LIBS.emit_unary("abs", cgv(a[0]), self.type_v(a[0]))
            return f"rt::Abs({self.as_int(cgv(a[0]), self.type_v(a[0]))})"  # Fraction keeps its own overload
        if name == "round":
            t0 = self.type_v(a[0])
            if isinstance(t0, TUnion):
                from .unions import py_type_name

                ret = self.ct(self.type_of(e), e, ": round value")

                def union_round(c: list[str]) -> str:
                    def rounded(arm: Type, v: str) -> str:
                        if arm in (INT, BOOL):
                            call = self.as_int(v, arm)
                            if len(c) == 2:
                                call = f"rt::RoundIntDigits({call}, {c[1]})"
                        elif arm == FLOAT:
                            call = (
                                f"rt::RoundDigits({v}, {c[1]})"
                                if len(c) == 2
                                else f"rt::Round({v})"
                            )
                        elif len(c) == 1 and ("round", arm) in LIBS.unaries:
                            call = LIBS.unaries[("round", arm)].cpp.format(x=v)
                        else:
                            message = f"type {py_type_name(arm)} doesn't define __round__ method"
                            return f'(rt::Fatal("TypeError", {cpp_str(message)}), {ret}{{}})'
                        return f"{ret}({call})"

                    return self.visit_union(c[0], t0, ret, rounded)

                codes = [cgv(a[0])]
                if len(a) == 2:
                    codes.append(self.as_int(cgv(a[1]), self.type_v(a[1])))
                return self.ordered(list(a), codes, union_round)
            if len(a) == 2:
                digits = self.as_int(cgv(a[1]), self.type_v(a[1]))
                if self.type_v(a[0]) == FLOAT:
                    return f"rt::RoundDigits({cgv(a[0])}, {digits})"
                return f"rt::RoundIntDigits({self.as_int(cgv(a[0]), self.type_v(a[0]))}, {digits})"
            if ("round", self.type_v(a[0])) in LIBS.unaries:
                return LIBS.emit_unary("round", cgv(a[0]), self.type_v(a[0]))
            return f"rt::Round({self.as_double(cgv(a[0]))})"
        if name == "divmod":
            ints = all(is_intlike(self.type_v(x)) for x in a)
            conv = (
                (lambda x: self.as_int(cgv(x), self.type_v(x)))
                if ints
                else (lambda x: self.as_double(cgv(x)))
            )
            return self.ordered(
                list(a),
                [conv(x) for x in a],
                lambda c: f"rt::DivMod({c[0]}, {c[1]})",
            )
        if name in ("min", "max"):
            self.comparisons.note(self.type_of(e), order=True)
            if e.keywords and e.keywords[0].arg == "default":
                src = self.as_list_code(cgv(a[0]), self.type_v(a[0]))
                et = self.ct(self.type_of(e), e, f": {name} value")
                return f"rt::{name.capitalize()}Default<{et}>({src}, ({et})({cgv(e.keywords[0].value)}))"
            if e.keywords:
                source = a[0] if len(a) == 1 else conv
                assert source is not None
                key = e.keywords[0].value
                src_tmp = self.new_tmp("src")
                key_tmp = self.new_tmp("key")
                src_code = self.as_list_code(cgv(source), self.type_v(source))
                key_code = self.callable_code(
                    key,
                    1,
                    unary_arg=lambda: self.elem_of_source(source),
                )
                return (
                    "([&]() { "
                    f"auto {src_tmp} = {src_code}; "
                    f"auto {key_tmp} = {key_code}; "
                    f"return rt::{name.capitalize()}By({src_tmp}, {key_tmp}); }})()"
                )
            if len(a) == 2:
                t = unopt(self.type_of(e))
                if isinstance(t, TUnion):
                    u = self.ct(t, e, f": {name} value")
                    fn = "MinUnion" if name == "min" else "MaxUnion"
                    return self.ordered(
                        list(a),
                        [cgv(x) for x in a],
                        lambda c: f"rt::{fn}<{u}>({c[0]}, {c[1]})",
                    )
            if len(a) == 1:
                return f"rt::{name.capitalize()}({self.as_list_code(cgv(a[0]), self.type_v(a[0]))})"
            return self.ordered(
                list(a),
                [cgv(x) for x in a],
                lambda c: f"rt::{name.capitalize()}({', '.join(c)})",
            )
        if name == "sum":
            start = (
                a[1]
                if len(a) == 2
                else next(
                    (k.value for k in e.keywords if k.arg == "start"), None
                )
            )
            lv = self.analysis.as_list_type(self.type_v(a[0]))
            if lv is not None and isinstance(
                lv.elem, TUnion
            ):  # sum of list[union]
                R = self.ct(self.type_of(e), e, ": sum value")
                s0 = (
                    cgv(start, self.type_of(start))
                    if start is not None
                    else "rt::Int(INT64_C(0))"
                )
                return f"rt::SumUnion<{R}>({self.as_list_code(cgv(a[0]), self.type_v(a[0]))}, {s0})"
            if self.type_of(e) == COMPLEX and start is not None:
                return f"rt::ComplexSum({self.as_list_code(cgv(a[0]), self.type_v(a[0]))}, {cgv(start)})"
            if start is not None:
                acc = self.ct(self.type_of(e), e, ": sum value")
                return (
                    f"rt::SumStart<{acc}>({self.as_list_code(cgv(a[0]), self.type_v(a[0]))}, "
                    f"({acc})({cgv(start, self.type_of(e))}))"
                )
            return f"rt::Sum<{ctype(self.type_of(e))}>({self.as_list_code(cgv(a[0]), self.type_v(a[0]))})"
        if name == "sorted":
            src = a[0]
            self.comparisons.note(self.elem_of_source(src), order=True)
            code = self.as_list_code(cgv(src), self.type_v(src))
            key = next((k.value for k in e.keywords if k.arg == "key"), None)
            reverse = next(
                (self.cond(k.value) for k in e.keywords if k.arg == "reverse"),
                "false",
            )
            if key is not None and self.analysis.is_cmp_key(key, self.scope):
                return f"rt::SortedCmp({code}, {self.callable_code(key.args[0], 2)}, {reverse})"  # type: ignore[attr-defined]
            if key is not None and not (
                isinstance(key, ast.Constant) and key.value is None
            ):
                return f"rt::SortedBy({code}, {self.callable_code(key, 1, unary_arg=lambda: self.elem_of_source(src))}, {reverse})"
            return f"rt::Sorted({code}, {reverse})"
        if name == "reversed":
            if isinstance(unopt(self.type_v(a[0])), TRange):
                return f"rt::RangeReversed({cgv(a[0])})"
            if self.type_v(a[0]) == STR:
                return f"rt::Reversed(rt::AsList({cgv(a[0])}))"
            if isinstance(self.type_v(a[0]), (TTuple, TVTuple)):
                return f"rt::Reversed(rt::AsList({cgv(a[0])}))"
            return f"rt::Reversed({cgv(a[0])})"
        if name == "hash":
            return f"rt::HashOf({self.cg(a[0])})"
        if name == "iter":
            if len(a) == 2:
                result = self.type_of(e)
                assert isinstance(result, TIter)
                et = result.elem
                return (
                    f"rt::IterUntil<{self.ct(et, e, ': iter')}>("
                    f"{self.callable_code(a[0], 0)}, {self.cg(a[1], et)})"
                )
            if isinstance(self.type_v(a[0]), TIter):
                return cgv(a[0])
            if isinstance(unopt(self.type_v(a[0])), TRange):
                return f"rt::RangeIter({cgv(a[0])})"
            return (
                f"rt::IterOf({self.as_list_code(cgv(a[0]), self.type_v(a[0]))})"
            )
        if name == "next":
            if len(a) == 1:
                code = self.cg(a[0])
                if isinstance(self.type_of(a[0]), TOpt):
                    code = self.unwrap(
                        code,
                        "TypeError",
                        "'NoneType' object is not an iterator",
                    )
                if is_text_stream_type(self.type_v(a[0])):
                    code = f"rt::StreamLineIter({code})"
                return f"rt::Next({code})"
            et = self.ct(self.type_of(e), e, ": next value")
            code0 = self.cg(a[0])
            if isinstance(self.type_of(a[0]), TOpt):
                code0 = self.unwrap(
                    code0, "TypeError", "'NoneType' object is not an iterator"
                )
            if is_text_stream_type(self.type_v(a[0])):
                code0 = f"rt::StreamLineIter({code0})"
            return self.ordered(
                list(a),
                [code0, self.cg(a[1], self.type_of(e))],
                lambda c: f"rt::NextOrAs<{et}>({c[0]}, {c[1]})",
            )
        if name == "tuple":
            t = self.resolve_type(self.type_of(e), expected, e)
            if not a:
                return f"{self.ct(t, e, ': empty tuple()')}()"
            if isinstance(self.type_v(a[0]), TVTuple):
                return cgv(a[0])
            assert isinstance(t, TVTuple)
            src = self.as_list_code(cgv(a[0]), self.type_v(a[0]))
            lv = self.analysis.as_list_type(unopt(self.type_v(a[0])))
            if (
                isinstance(t.elem, TUnion)
                and lv is not None
                and not isinstance(lv.elem, TUnion)
                and lv.elem != t.elem
            ):
                src = f"rt::ToUnionList<{self.ct(t.elem, e, ': tuple element type')}>({src})"
            return f"rt::VTupleOf<{self.ct(t.elem, e, ': tuple element type')}>({src})"
        if name == "bytes":
            if len(a) == 1 and self.type_v(a[0]) == MEMORYVIEW:
                return f"rt::MemoryViewBytes({cgv(a[0])})"

            def b_arg(x: ast.expr) -> str:
                t = self.type_v(x)
                if is_intlike(t):
                    return self.as_int(cgv(x), t)
                if t in (BYTES, STR):
                    return cgv(x)
                return self.as_list_code(cgv(x), t)

            return self.ordered(
                list(a),
                [b_arg(x) for x in a],
                lambda c: f"rt::BytesOf({', '.join(c)})",
            )
        if name == "memoryview":
            return f"rt::MakeMemoryView({cgv(a[0])})"
        if name == "bytearray":

            def ba_arg(x: ast.expr) -> str:
                t = self.type_v(x)
                if is_intlike(t):
                    return self.as_int(cgv(x), t)
                if t in (BYTES, STR):
                    return cgv(x)
                return self.as_list_code(cgv(x), t)

            return self.ordered(
                list(a),
                [ba_arg(x) for x in a],
                lambda c: f"rt::ByteArrayOf({', '.join(c)})",
            )
        if name == "list":
            if isinstance(self.type_v(a[0]), TList):
                # Pass the destination type to newly built expressions (generators, comprehensions) so widened element types are built from the start
                exp = (
                    expected
                    if isinstance(expected, TList)
                    and isinstance(a[0], (ast.GeneratorExp, ast.ListComp))
                    else None
                )
                fresh_range = (
                    isinstance(a[0], ast.Call)
                    and isinstance(a[0].func, ast.Name)
                    and a[0].func.id == "range"
                    and 1 <= len(a[0].args) <= 3
                    and not a[0].keywords
                    and not any(isinstance(x, ast.Starred) for x in a[0].args)
                )
                source = cgv(a[0], exp)
                code = source if fresh_range else f"rt::ListOf({source})"
                src_elem = self.analysis.as_list_type(
                    unopt(self.type_v(a[0]))
                ).elem  # type: ignore[union-attr]
                if (
                    exp is None
                    and isinstance(expected, TList)
                    and is_complete(expected)
                    and expected.elem != src_elem
                    and (
                        isinstance(expected.elem, TOpt)
                        and expected.elem.inner == src_elem
                        or (expected.elem, src_elem) == (FLOAT, INT)
                    )
                ):
                    code = f"rt::ConvertList<{self.ct(expected.elem, e, ': list element type')}>({code})"  # list(...) builds a new list, so its elements can be converted
                return code
            if isinstance(self.type_v(a[0]), TUnion):
                return self.as_list_code(cgv(a[0]), self.type_v(a[0]))
            if isinstance(self.type_v(a[0]), TIter):
                code = f"rt::AsList({cgv(a[0])})"
                src_elem = self.analysis.as_list_type(
                    unopt(self.type_v(a[0]))
                ).elem  # type: ignore[union-attr]
                if (
                    isinstance(expected, TList)
                    and is_complete(expected)
                    and expected.elem != src_elem
                    and (
                        isinstance(expected.elem, TOpt)
                        and expected.elem.inner == src_elem
                        or (expected.elem, src_elem) == (FLOAT, INT)
                    )
                ):
                    code = f"rt::ConvertList<{self.ct(expected.elem, e, ': list element type')}>({code})"  # list(...) builds a new list, so its elements can be converted to the expected element type
                return code
            return self.as_list_code(cgv(a[0]), self.type_v(a[0]))
        if name == "range":
            args = [self.as_int(cgv(x), self.type_v(x)) for x in a]
            if len(args) == 1:
                args = ["0", args[0], "1"]
            elif len(args) == 2:
                args.append("1")
            return f"rt::MakeRange({', '.join(args)})"
        if name in ("map", "filter") or (
            name in ("zip", "enumerate") and isinstance(self.type_of(e), TIter)
        ):
            return f"rt::BoxCursor({self.pull_builtin(name, e)})"
        if name == "zip":
            return self.ordered(
                list(a),
                [self.as_list_code(cgv(x), self.type_v(x)) for x in a],
                lambda c: f"rt::ZipList({', '.join(c)})",
            )
        if name == "enumerate":
            start = (
                self.as_int(cgv(a[1]), self.type_v(a[1]))
                if len(a) == 2
                else "0"
            )
            return f"rt::EnumerateList({self.as_list_code(cgv(a[0]), self.type_v(a[0]))}, {start})"
        if name in ("any", "all") and isinstance(a[0], ast.GeneratorExp):
            return self.short_circuit(a[0], name == "any")
        if name == "any":
            return f"rt::Any({self.as_list_code(cgv(a[0]), self.type_v(a[0]))})"
        if name == "all":
            return f"rt::All({self.as_list_code(cgv(a[0]), self.type_v(a[0]))})"
        raise CompileError(
            f"builtin function {name} is not supported", e.lineno
        )

    @staticmethod
    def method_arg_expected(rt: Type, n: str, i: int) -> Type | None:
        """The expected type of a method's i-th argument (used to fill empty-literal types)."""
        if isinstance(rt, TList):
            if n in ("append", "index", "count", "remove") and i == 0:
                return rt.elem
            if n == "insert" and i == 1:
                return rt.elem
            if n == "extend" and i == 0:
                return rt
        if isinstance(rt, TDict):
            if n in ("get", "pop") and i == 1:
                return rt.val
            if n == "setdefault" and i == 1:
                return rt.val
            if n == "update" and i == 0 and rt.kind != "counter":
                return rt
        if (
            isinstance(rt, TSet)
            and n in ("add", "remove", "discard")
            and i == 0
        ):
            return rt.elem
        if isinstance(rt, TQueue):
            if n in ("put", "put_nowait") and i == 0:
                return rt.elem
        if isinstance(rt, TDeque):
            if (
                n in ("append", "appendleft", "index", "count", "remove")
                and i == 0
            ):
                return rt.elem
            if n == "insert" and i == 1:
                return rt.elem
        if rt == STR and n == "join" and i == 0:
            return TList(STR)
        return None

    def cg_method(self, e: ast.Call, as_stmt: bool) -> str:
        f = e.func
        assert isinstance(f, ast.Attribute)
        action = self.join_plans.calls.get(e)
        if action is not None:
            return self.cg_join_call(e, action)
        if is_str_maketrans(
            f,
            self.scope,
            self.analysis.var_of,
            self.analysis.funcs,
            self.analysis.classes,
        ):
            return self.cg_str_maketrans(e)
        if self.analysis.is_dict_fromkeys(
            e, self.scope
        ):  # dict.fromkeys(keys, value)
            result = self.type_of(e)
            assert isinstance(result, TDict)
            d = self.ct(result, e, ": dict.fromkeys result")
            return self.ordered(
                list(e.args),
                [
                    self.as_list_code(
                        self.cg(e.args[0]), self.type_of(e.args[0])
                    ),
                    self.cg(e.args[1], result.val),
                ],
                lambda c: f"rt::DictFromKeys<{d}>({c[0]}, {c[1]})",
            )
        if (
            isinstance(f.value, ast.Name)
            and f.value.id == "int"
            and self.analysis.var_of(f.value, self.scope) is None
            and f.attr in ("bit_length", "bit_count")
            and len(e.args) == 1
        ):
            arg = e.args[0]
            fn = "BitLength" if f.attr == "bit_length" else "BitCount"
            return f"rt::{fn}({self.as_int(self.cg(arg), self.type_of(arg))})"
        code = self.cg_class_call(e, as_stmt)
        if code is not None:
            return code
        dunder = self.analysis.dunder_calls.get(id(e))
        if (
            dunder is not None
        ):  # x.__repr__(), x.__add__(y), etc.: emit repr(x), x + y, etc.
            return (
                self.cg_call(dunder, as_stmt)
                if isinstance(dunder, ast.Call)
                else self.cg(dunder)
            )
        rt = self.type_v(f.value)
        if f.attr == "sort" and isinstance(rt, TList):
            self.comparisons.note(rt.elem, order=True)
        if (
            f.attr in ("count", "index", "remove")
            and e.args
            and isinstance(rt, (TList, TDeque, TTuple, TVTuple))
        ):
            self.comparisons.search(
                rt, self.analysis.expr_types.get(id(e.args[0]), BOTTOM)
            )
        if isinstance(rt, TRange) and f.attr in ("count", "index"):
            fn = "RangeCountValue" if f.attr == "count" else "RangeIndex"
            return self.ordered(
                [f.value, e.args[0]],
                [
                    self.cg(f.value),
                    self.as_int(self.cg(e.args[0]), self.type_of(e.args[0])),
                ],
                lambda c: f"rt::{fn}({c[0]}, {c[1]})",
            )
        kwargs_pop = self.analysis.kwargs_pops.get(id(e))
        if kwargs_pop is not None and len(e.args) == 2:
            if isinstance(rt, TDict) and isinstance(rt.val, TUnion):
                recv = self.recv_code(f, mutable=True)
                key = self.cg(e.args[0])
                default = self.cg(e.args[1])
                result = self.ct(kwargs_pop, e, ": kwargs.pop value")
                return f"rt::UnionGet<{result}>(rt::DictPop({recv}, {key}, {default}))"
        if isinstance(rt, TIter) and f.attr == "__next__":
            return f"rt::Next({self.recv_code(f)})"
        if isinstance(rt, TIter) and f.attr == "send":
            return self.ordered(
                [f.value, e.args[0]],
                [self.recv_code(f), self.cg(e.args[0], rt.elem)],
                lambda c: f"rt::Send({c[0]}, {c[1]})",
            )
        if f.attr == "split" and rt in (STR, BYTES):
            cursor = self.split_cursor(e, require_view=True)
            if cursor:
                return f"rt::CollectSplit({cursor})"
        if rt == STR:
            return self.cg_str_method(e)
        if rt == BYTES:
            return self.cg_bytes_method(e)
        mspec = LIBS.methods.get((rt, f.attr))  # method of a library type
        if mspec is not None:
            return LIBS.emit_call(self, mspec, e, receiver=f.value)
        n = f.attr
        a = e.args
        recv = self.recv_code(f, mutable=f.attr in STORING_METHODS)
        if not is_complete(rt):
            # The receiver element type stays undecided (unlike variables, expression types are not decided later), so int is assumed.
            # Passing a value of another type to a value-storing method causes a C++ type mismatch
            check_rt = self.type_of(f.value)
            if is_complete(check_rt):
                check_rt = rt
            for i, x in enumerate(a):
                want = self.method_arg_expected(check_rt, n, i)
                have = self.analysis.expr_types.get(id(x))
                if (
                    want is not None
                    and have is not None
                    and is_complete(have)
                    and not compatible(have, emitted(want))
                ):
                    raise CompileError(
                        f"type mismatch: the receiver element type for {n} is unknown (assuming {emitted(want)}), "
                        f"but a value of {have} is passed (insert elements into the receiver first or add a type annotation)",
                        e.lineno,
                    )
        emit_arg = self.copied_list_operand if n == "extend" else self.cg
        codes = []
        for i, x in enumerate(a):
            expected = self.method_arg_expected(rt, n, i)
            if isinstance(rt, TDict) and n == "get" and i == 1:
                expected = self.type_of(e)
            code = emit_arg(x, expected)
            # Only materialize elements and keys, not indices or converted values.
            dict_key = (
                isinstance(rt, TDict)
                and i == 0
                and n in ("get", "pop", "setdefault")
            )
            if dict_key or (
                expected is not None
                and isinstance(x, ast.Name)
                and expected == self.type_of(x)
            ):
                code = self.scalar_arg(x, code)
            codes.append(code)
        if n not in STORING_METHODS:
            codes = [
                self.unwrap(c, "TypeError", "'NoneType' object is not iterable")
                if isinstance(self.type_of(x), TOpt)
                else c
                for c, x in zip(codes, a)
            ]
        kwvals = [k.value for k in e.keywords if k.arg != "key"]
        kwcodes = [self.cg(v) for v in kwvals]
        na = len(a)
        return self.ordered(
            [f.value] + list(a) + kwvals,
            [recv] + codes + kwcodes,
            lambda c: self.method_code(e, rt, c[0], c[1 : 1 + na], c[1 + na :]),
        )

    def cg_join_call(self, e: ast.Call, action: str) -> str:
        f = e.func
        assert isinstance(f, ast.Attribute)
        if action == "join":
            arg = e.args[0]
            assert isinstance(arg, ast.Name)
            v = self.lookup(arg)
            return f"{self.cname(v)}.Finish()"
        receiver = f.value
        assert isinstance(receiver, ast.Name)
        name = self.cname(self.lookup(receiver))
        if action == "clear":
            return f"{name}.Clear()"
        if action == "append":
            arg = e.args[0]
            return f"{name}.Append({self.cg(arg, STR)})"
        arg = e.args[0]
        raw = self.type_of(arg)
        code = self.cg(arg, TList(STR))
        items = self.as_list_code(code, raw)
        return f"{name}.Extend({items})"

    def method_code(
        self,
        e: ast.Call,
        rt: Type,
        recv: str,
        args: list[str],
        kwargs: list[str],
    ) -> str:
        f = e.func
        assert isinstance(f, ast.Attribute)
        n = f.attr
        a = e.args
        kwmap = {
            k.arg: c
            for k, c in zip([k for k in e.keywords if k.arg != "key"], kwargs)
        }

        def int_arg(i: int) -> str:
            return self.as_int(args[i], self.type_of(a[i]))

        if is_intlike(rt) and n in ("bit_length", "bit_count"):
            return f"rt::{'BitLength' if n == 'bit_length' else 'BitCount'}({self.as_int(recv, rt)})"
        if rt == FLOAT and n in ("is_integer", "hex", "as_integer_ratio"):
            fn = {
                "is_integer": "FloatIsInteger",
                "hex": "FloatHex",
                "as_integer_ratio": "FloatAsIntegerRatio",
            }[n]
            return f"rt::{fn}({recv})"
        if isinstance(rt, TList):
            if n == "__iter__":
                return f"rt::IterOf({recv})"
            if n == "append":
                return f"rt::Append({recv}, {args[0]})"
            if n == "extend":
                return f"rt::Extend({recv}, {self.as_list_code(args[0], self.type_of(a[0]))})"
            if n == "insert":
                return f"rt::Insert({recv}, {int_arg(0)}, {args[1]})"
            if n == "pop":
                return (
                    f"rt::Pop({recv}, {int_arg(0)})"
                    if a
                    else f"rt::Pop({recv})"
                )
            if n == "sort":
                reverse = (
                    f"rt::Truth({kwmap['reverse']})"
                    if "reverse" in kwmap
                    else "false"
                )
                key = next(
                    (k.value for k in e.keywords if k.arg == "key"), None
                )
                if key is not None and self.analysis.is_cmp_key(
                    key, self.scope
                ):
                    return f"rt::SortCmp({recv}, {self.callable_code(key.args[0], 2)}, {reverse})"  # type: ignore[attr-defined]
                if key is not None and not (
                    isinstance(key, ast.Constant) and key.value is None
                ):
                    return f"rt::SortBy({recv}, {self.callable_code(key, 1, unary_arg=lambda: rt.elem)}, {reverse})"
                return f"rt::Sort({recv}, {reverse})"
            if n == "reverse":
                return f"rt::Reverse({recv})"
            if n == "clear":
                return f"rt::Clear({recv})"
            if n == "copy":
                return f"rt::Copy({recv})"
            if n == "tolist":
                return f"rt::Copy({recv})"
            if n == "decode":
                return f"rt::ByteArrayDecode({', '.join([recv] + args)})"
            if n == "hex":
                return f"rt::ByteArrayHex({recv})"
            if n == "fromlist":
                return f"rt::Extend({recv}, {args[0]})"
            if n == "index":
                self.note_repr(self.type_of(a[0]))
                if len(a) == 1:
                    return f"rt::IndexOf({recv}, {args[0]})"
                rng = [
                    self.opt_bound(f"std::optional<rt::Int>({int_arg(i)})")
                    for i in (1, 2)
                    if i < len(a)
                ]
                rng += ["std::nullopt"] * (2 - len(rng))
                return f"rt::IndexRange({recv}, {args[0]}, {rng[0]}, {rng[1]})"
            if n == "count":
                return f"rt::Count({recv}, {args[0]})"
            if n == "remove":
                return f"rt::ListRemove({recv}, {args[0]})"
        if isinstance(rt, (TTuple, TVTuple)) and n == "count":
            return f"rt::TupleCount({recv}, {args[0]})"
        if isinstance(rt, (TTuple, TVTuple)) and n == "index":
            return f"rt::TupleIndex({recv}, {args[0]})"
        if isinstance(rt, TQueue):
            member = {
                "put": "Put",
                "put_nowait": "Put",
                "get": "Get",
                "get_nowait": "Get",
                "empty": "Empty",
                "qsize": "Qsize",
                "full": "Full",
                "task_done": "TaskDone",
                "join": "Join",
            }[n]
            return f"{recv}.{member}({', '.join(args)})"
        if isinstance(rt, TDeque):
            names = {
                "append": "DequeAppend",
                "appendleft": "AppendLeft",
                "pop": "DequePop",
                "popleft": "PopLeft",
                "clear": "DequeClear",
                "reverse": "DequeReverse",
                "copy": "DequeCopy",
                "count": "DequeCount",
                "index": "Index",
                "remove": "DequeRemove",
            }
            if n in names:
                if n in ("index", "remove"):
                    self.note_repr(self.type_of(a[0]))
                return f"rt::{names[n]}({', '.join([recv] + args)})"
            if n in ("extend", "extendleft"):
                src = self.as_list_code(args[0], self.type_of(a[0]))
                return f"rt::{'DequeExtend' if n == 'extend' else 'ExtendLeft'}({recv}, {src})"
            if n == "rotate":
                return f"rt::Rotate({recv}, {int_arg(0) if a else '1'})"
            if n == "insert":
                return f"rt::DequeInsert({recv}, {int_arg(0)}, {args[1]})"
        if (
            isinstance(rt, TDict)
            and rt.kind == "counter"
            and n in ("most_common", "elements", "update", "subtract", "total")
        ):
            if n == "most_common":
                return f"rt::MostCommon({recv}, {int_arg(0) if a else '-1'})"
            if n == "elements":
                return f"rt::Elements({recv})"
            if n == "total":
                return f"rt::Total({recv})"
            arg_t = self.type_of(a[0])
            src = (
                args[0]
                if isinstance(arg_t, TDict)
                else self.as_list_code(args[0], arg_t)
            )
            return f"rt::{'CounterUpdate' if n == 'update' else 'CounterSubtract'}({recv}, {src})"
        if isinstance(rt, TDict):
            default_none = (
                len(a) == 2
                and isinstance(a[1], ast.Constant)
                and a[1].value is None
                and isinstance(self.type_of(e), TOpt)
            )
            if n == "get":
                if (
                    len(a) == 1 or default_none
                ):  # default is None (result Optional): missing keys yield None
                    return f"rt::GetOpt<{self.ct(self.type_of(e), e, ': dict.get value')}>({recv}, {args[0]})"
                return f"rt::Get<{self.ct(self.type_of(e), e, ': dict.get value')}>({recv}, {args[0]}, {args[1]})"
            if n == "pop":
                if default_none:
                    return f"rt::PopOpt<{self.ct(self.type_of(e), e, ': dict.pop value')}>({recv}, {args[0]})"
                if len(a) == 1:
                    self.note_key_repr(rt, self.type_of(a[0]))
                return (
                    f"rt::DictPop({recv}, {args[0]}, {args[1]})"
                    if len(a) == 2
                    else f"rt::DictPop({recv}, {args[0]})"
                )
            if n == "setdefault":
                return f"rt::SetDefault({recv}, {args[0]}, {args[1]})"
            if n == "update":
                return f"rt::Update({recv}, {args[0]})"
            if n in ("keys", "values", "items"):
                return f"rt::{n.capitalize()}({recv})"
            if n in ("clear", "copy"):
                return f"rt::Dict{n.capitalize()}({recv})"
            if n == "popitem":
                return f"rt::PopItem({recv})"
        if isinstance(rt, TSet):
            if n in ("add", "remove", "discard"):
                fn = {
                    "add": "SetAdd",
                    "remove": "SetRemove",
                    "discard": "Discard",
                }[n]
                if n == "remove":
                    self.note_key_repr(rt, self.type_of(a[0]))
                return f"rt::{fn}({recv}, {args[0]})"
            if n in ("pop", "clear", "copy"):
                fn = {"pop": "SetPop", "clear": "SetClear", "copy": "SetCopy"}[
                    n
                ]
                return f"rt::{fn}({recv})"

            def as_set(
                i: int,
            ) -> str:  # convert non-set iterables to sets before passing
                t = self.type_of(a[i])
                return (
                    args[i]
                    if isinstance(t, TSet)
                    else f"rt::SetOf({self.as_list_code(args[i], t)})"
                )

            if n == "update":
                calls = [
                    f"rt::SetUpdate({recv}, {self.as_list_code(args[i], self.type_of(a[i]))})"
                    for i in range(len(a))
                ]
                return (
                    calls[0]
                    if len(calls) == 1
                    else "(" + ", ".join(calls) + ")"
                )
            if n in (
                "difference_update",
                "intersection_update",
                "symmetric_difference_update",
            ):
                fn = {
                    "difference_update": "DifferenceUpdate",
                    "intersection_update": "IntersectionUpdate",
                    "symmetric_difference_update": "SymmetricDifferenceUpdate",
                }[n]
                calls = [
                    f"rt::{fn}({recv}, {as_set(i)})" for i in range(len(a))
                ]
                return (
                    calls[0]
                    if len(calls) == 1
                    else "(" + ", ".join(calls) + ")"
                )
            if n in (
                "union",
                "intersection",
                "difference",
                "symmetric_difference",
            ):
                fn = (
                    n.capitalize()
                    if n != "symmetric_difference"
                    else "SymmetricDifference"
                )
                code = recv
                for i in range(len(a)):
                    code = f"rt::{fn}({code}, {as_set(i)})"
                return code
            if n == "issubset":
                return f"rt::IsSubset({recv}, {as_set(0)})"
            if n == "issuperset":
                return f"rt::IsSubset({as_set(0)}, {recv})"
            if n == "isdisjoint":
                return f"rt::IsDisjoint({recv}, {as_set(0)})"
        raise CompileError(f"method {n} of {rt} is not supported", e.lineno)
