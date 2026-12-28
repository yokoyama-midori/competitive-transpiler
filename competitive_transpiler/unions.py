"""Per-arm dispatch for operations on union values (the type-inference side).

When an operand of an operation (method call, indexing, `len`, arithmetic, ...) has a union type, the operation is
cloned once per arm with the operand replaced by a temporary variable of that arm's type, and ordinary type inference
runs on each clone (`UnionDispatch`). The clones are distinct nodes, so types are recorded per arm. Code generation
checks the runtime tag (the extracted arm) and dispatches to the clone for that arm.

Operations that Python definitely makes TypeError or AttributeError for an arm's type (len/indexing/methods on
scalars, arithmetic with a sequence) raise that exception at runtime for that arm. If type inference fails for an arm
for any other reason, it is a compile error, because the transpiler does not treat unsupported operations as Python
exceptions.
"""

from __future__ import annotations

import ast
import copy
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .errors import CompileError
from .inference_model import Var
from .libs.sys_lib import STREAM_SLOTS
from .types import (
    BOOL,
    BOTTOM,
    BYTES,
    COMPLEX,
    FLOAT,
    INT,
    NONE,
    PYTHON_PRIMITIVES,
    STR,
    TClass,
    TDeque,
    TDict,
    TList,
    TPrim,
    TSet,
    TTuple,
    TUnion,
    TVTuple,
    Type,
    fill_holes,
    union_merge,
    union_of,
    unopt,
)

if TYPE_CHECKING:
    from .classes import ClassInfo
    from .inference_model import FuncInfo, Scope

NUMBERS = (INT, FLOAT, BOOL)
LEN_LIKE = {"len"}
CONVERTERS = {
    "int",
    "float",
    "abs",
    "ord",
    "chr",
    "round",
}  # one-argument builtins whose result type depends on the argument
OP_SYMBOLS = {
    ast.Add: "+",
    ast.Sub: "-",
    ast.Mult: "*",
    ast.Div: "/",
    ast.FloorDiv: "//",
    ast.Mod: "%",
    ast.Pow: "** or pow()",
    ast.BitAnd: "&",
    ast.BitOr: "|",
    ast.BitXor: "^",
    ast.LShift: "<<",
    ast.RShift: ">>",
    ast.MatMult: "@",
}
NUMERIC_PERCENT = re.compile(
    r"%(?!%)(?:[-+ #0]*)(?:\d+|\*)?(?:\.(?:\d+|\*))?[diouxXeEfFgG]"
)


def py_type_name(t: Type) -> str:
    t = unopt(t)
    if t == INT:
        return "int"
    if t == FLOAT:
        return "float"
    if t == COMPLEX:
        return "complex"
    if t == BOOL:
        return "bool"
    if t == STR:
        return "str"
    if t == BYTES:
        return "bytes"
    if isinstance(t, TList):
        return "list"
    if isinstance(t, (TTuple, TVTuple)):
        return "tuple"
    if isinstance(t, TDict):
        return "dict"
    if isinstance(t, TSet):
        return "set"
    if isinstance(t, TDeque):
        return "deque"
    if t == NONE:
        return "NoneType"
    return str(t)


def py_type(t: Type) -> type | None:
    """The actual Python type of a value of type t (to ask Python itself about attributes); None if unsupported."""
    import collections

    t = unopt(t)
    if isinstance(t, TPrim):
        return PYTHON_PRIMITIVES.get(t)
    if isinstance(t, TList):
        return list
    if isinstance(t, (TTuple, TVTuple)):
        return tuple
    if isinstance(t, TDict):
        return dict
    if isinstance(t, TSet):
        return set
    if isinstance(t, TDeque):
        return collections.deque
    return None


def lacks(t: Type, attr: str) -> bool:
    """Whether a value of Python type t definitely lacks attribute attr (Python would raise AttributeError or TypeError)."""
    pt = py_type(t)
    return pt is not None and not hasattr(pt, attr)


def is_sequence(t: Type) -> bool:
    return t in (STR, BYTES) or isinstance(
        t, (TList, TTuple, TVTuple, TDict, TSet, TDeque)
    )


class NestedAllError(Exception):
    """Every arm of the inner dispatch raises at runtime (make it the runtime exception of the outer arm)."""

    def __init__(self, error: tuple[str, str]) -> None:
        super().__init__(error[1])
        self.error = error


@dataclass
class Arm:
    type: Type
    name: str
    var: Var
    expr: ast.expr | ast.stmt | None = None
    error: tuple[str, str] | None = (
        None  # (exception name, message): raised at runtime for this arm
    )
    rtype: Type = BOTTOM


class UnionDispatch(ast.expr):
    """Per-arm dispatch of operation orig, which has a union operand (`orig` and its operand `child`)."""

    _fields = ()

    def __init__(
        self,
        orig: ast.expr,
        child: ast.expr,
        arms: list[Arm],
        rtype: Type,
        key: tuple[Type, ...],
    ) -> None:
        super().__init__()
        self.orig, self.child, self.arms, self.rtype, self.key = (
            orig,
            child,
            arms,
            rtype,
            key,
        )
        ast.copy_location(self, orig)


class UnionDispatchStmt(ast.stmt):
    """Per-arm dispatch of item assignment to a union value (`u[i] = v`, `u[i] += v`)."""

    _fields = ()

    def __init__(
        self,
        orig: ast.stmt,
        child: ast.expr,
        arms: list[Arm],
        key: tuple[Type, ...],
    ) -> None:
        super().__init__()
        self.orig, self.child, self.arms, self.key = orig, child, arms, key
        ast.copy_location(self, orig)


class Replace(ast.NodeTransformer):
    def __init__(self, target: ast.AST, new: ast.AST) -> None:
        self.target, self.new = target, new

    def visit(self, node: ast.AST) -> ast.AST:
        if node is self.target:
            return self.new
        return super().visit(node)


class UnionInfer:
    """Union dispatch mixed into Infer (the union_seen, union_memo, union_keep, and union_counter fields are created by Infer.__init__)."""

    if TYPE_CHECKING:
        classes: dict[str, ClassInfo]
        funcs: dict[str, FuncInfo]
        load_var: dict[int, Var]
        store_var: dict[int, Var]
        union_memo: dict[
            int, tuple[tuple[Type, ...], UnionDispatch | UnionDispatchStmt]
        ]
        union_keep: list[object]
        union_counter: int
        union_depth: int

        def native_path(
            self, e: ast.expr, scope: Scope | None
        ) -> str | None: ...
        def var_of(
            self, node: ast.Name, scope: Scope, store: bool = False
        ) -> Var | None: ...
        def ty(
            self, e: ast.expr, scope: Scope, as_stmt: bool = False
        ) -> Type: ...
        def tyv(
            self, e: ast.expr, scope: Scope, as_stmt: bool = False
        ) -> Type: ...
        def as_list_type(self, t: Type) -> TList | None: ...
        def class_ref(self, e: ast.expr, scope: Scope) -> ClassInfo | None: ...
        def descendants(self, ci: ClassInfo) -> list[ClassInfo]: ...
        def stmt(self, s: ast.stmt, scope: Scope) -> None: ...
        def refine(self, expr: ast.expr, t: Type, scope: Scope) -> None: ...

    def refine_dispatch(
        self, ud: UnionDispatch | UnionDispatchStmt, scope: Scope
    ) -> None:
        """Propagate container types learned on temporary arms to the original operand."""
        if any(a.var.ty != a.type for a in ud.arms):
            arms = tuple(fill_holes(a.type, a.var.ty) for a in ud.arms)
            if arms != ud.key:
                self.refine(ud.child, union_of(*arms), scope)

    # ------------------------------------------------------------ choosing the operand
    def union_child(self, e: ast.expr, scope: Scope) -> ast.expr | None:
        """The first union operand of operation e, or None."""
        cands: list[ast.expr] = []
        if isinstance(e, ast.Call):
            f = e.func
            if (self.native_path(f, scope) or "").startswith("cmath."):
                cands = [*e.args, *(k.value for k in e.keywords)]
            elif (
                isinstance(f, ast.Attribute)
                and self.native_path(f, scope) is None
                and not (
                    isinstance(f.value, ast.Name)
                    and self.var_of(f.value, scope) is None
                )
            ):
                cands = [f.value]
            elif (
                isinstance(f, ast.Name)
                and f.id in ("max", "min")
                and len(e.args) == 2
                and not e.keywords
                and not any(isinstance(x, ast.Starred) for x in e.args)
                and self.var_of(f, scope) is None
                and f.id not in self.funcs
            ):
                cands = list(e.args)
            elif (
                isinstance(f, ast.Name)
                and f.id in (LEN_LIKE | CONVERTERS)
                and len(e.args) == 1
                and not e.keywords
                and self.var_of(f, scope) is None
                and f.id not in self.funcs
            ):
                cands = [e.args[0]]
        elif isinstance(e, ast.Subscript):
            cands = [e.value]
        elif (
            isinstance(e, ast.Attribute)
            and isinstance(e.ctx, ast.Load)
            and self.native_path(e, scope) is None
            and self.class_ref(e.value, scope) is None
            and not (
                isinstance(e.value, ast.Name)
                and self.var_of(e.value, scope) is None
            )
        ):
            cands = [e.value]
        elif isinstance(e, ast.BinOp):
            cands = [e.left, e.right]
        elif isinstance(e, ast.UnaryOp) and not isinstance(e.op, ast.Not):
            cands = [e.operand]
        elif (
            isinstance(e, ast.Compare)
            and len(e.ops) == 1
            and isinstance(e.ops[0], (ast.Lt, ast.LtE, ast.Gt, ast.GtE))
        ):
            cands = [e.left, e.comparators[0]]
        for c in cands:
            if isinstance(unopt(self.ty(c, scope)), TUnion):
                return c
        return None

    # ------------------------------------------------------------ type inference per arm
    def union_dispatch(
        self, e: ast.expr, scope: Scope, as_stmt: bool
    ) -> UnionDispatch | None:
        child = self.union_child(e, scope)
        if child is None:
            # Refinement can merge a union of lists into one list. Codegen
            # must not dispatch on a tag from an earlier inference pass.
            self.union_memo.pop(id(e), None)
            return None
        if scope.kind not in ("module", "func", "comp"):
            raise CompileError(
                "operations on union values are not supported in this scope (e.g. lambda)",
                getattr(e, "lineno", None),
            )
        ct = unopt(self.ty(child, scope))
        assert isinstance(ct, TUnion)
        old = self.union_memo.get(id(e))
        if (
            old is not None
            and old[0] == ct.arms
            and isinstance(old[1], UnionDispatch)
            and old[1].child is child
        ):
            ud = old[1]
        else:
            arms: list[Arm] = []
            for a in ct.arms:
                name = f"__u{self.union_counter}"
                self.union_counter += 1
                v = self.new_arm_var(scope, name, a)
                memo: dict = {}
                clone = copy.deepcopy(e, memo)
                visited = Replace(
                    memo[id(child)],
                    ast.copy_location(ast.Name(id=name, ctx=ast.Load()), child),
                ).visit(clone)
                assert isinstance(visited, ast.expr)
                self.copy_webs(memo, visited)
                arms.append(Arm(a, name, v, visited))
            ud = UnionDispatch(e, child, arms, BOTTOM, ct.arms)
            self.union_memo[id(e)] = (ct.arms, ud)
            self.union_keep.append(ud)
        rtype: Type = BOTTOM
        self.union_depth = getattr(self, "union_depth", 0)
        for arm in ud.arms:
            arm.error = self.arm_error(
                e, child, arm.type, scope
            )  # operations that definitely raise in Python raise at runtime regardless of inference
            if arm.error is not None:
                arm.rtype = BOTTOM
                continue
            self.union_depth += 1
            try:
                assert isinstance(arm.expr, ast.expr)
                arm.rtype = self.ty(arm.expr, scope, as_stmt)
                if arm.rtype == BOTTOM and isinstance(arm.expr, ast.Subscript):
                    # An empty list's element type is assumed int; keep the
                    # arm in the result union instead of dropping it.
                    bt = unopt(self.tyv(arm.expr.value, scope))
                    if isinstance(bt, TList) and bt.elem == BOTTOM:
                        arm.rtype = INT
            except NestedAllError as ex:  # every arm of the inner dispatch raises: this arm raises the same exception
                arm.error, arm.rtype = ex.error, BOTTOM
                continue
            finally:
                self.union_depth -= 1
            rtype = (
                arm.rtype if rtype == BOTTOM else union_merge(rtype, arm.rtype)
            )  # do not unify int and float; keep separate arms
        if all(a.error is not None for a in ud.arms):
            if getattr(self, "union_depth", 0) > 0:
                raise NestedAllError(
                    next(a.error for a in ud.arms if a.error)
                )  # the outer arm raises this exception
            raise CompileError(
                f"none of the arms of union type {ct} supports this operation",
                getattr(e, "lineno", None),
            )
        ud.rtype = rtype
        self.refine_dispatch(ud, scope)
        return ud

    def copy_webs(self, memo: dict, clone: ast.AST) -> None:
        """Assign the same variable as the original name to the cloned name (after webs.py splitting)."""
        kept = {
            id(n) for n in ast.walk(clone)
        }  # discarded subtree ids may be reused by other clauses later; keep only surviving clauses
        for oid, cl in list(memo.items()):
            if (
                isinstance(cl, ast.Name)
                and isinstance(oid, int)
                and id(cl) in kept
            ):
                if oid in self.load_var:
                    self.load_var[id(cl)] = self.load_var[oid]
                if oid in self.store_var:
                    self.store_var[id(cl)] = self.store_var[oid]

    def new_arm_var(self, scope: Scope, name: str, t: Type) -> Var:
        v = Var(name, "global" if scope.kind == "module" else "local")
        v.raw = t
        scope.vars[name] = v
        return v

    # ------------------------------------------------------------ operations that definitely raise in Python
    def arm_error(
        self, e: ast.expr, child: ast.expr, a: Type, scope: Scope
    ) -> tuple[str, str] | None:
        name = py_type_name(a)
        if isinstance(e, ast.Call):
            f = e.func
            if (
                isinstance(f, ast.Attribute)
                and f.value is child
                and lacks(a, f.attr)
            ):
                return (
                    "AttributeError",
                    f"'{name}' object has no attribute '{f.attr}'",
                )
            if (
                isinstance(f, ast.Name)
                and f.id in ("max", "min")
                and len(e.args) == 2
                and child in e.args
            ):
                first, second = e.args
                other = second if first is child else first
                ot = unopt(self.ty(other, scope))
                if isinstance(ot, TUnion):
                    return None
                ft, st_ = (a, ot) if first is child else (ot, a)
                if (
                    (ft in NUMBERS and is_sequence(st_))
                    or (is_sequence(ft) and st_ in NUMBERS)
                    or (
                        is_sequence(ft)
                        and is_sequence(st_)
                        and py_type_name(ft) != py_type_name(st_)
                    )
                ):
                    sym = (
                        ">" if f.id == "max" else "<"
                    )  # max(a, b) checks b > a; min(a, b) checks b < a
                    return (
                        "TypeError",
                        f"'{sym}' not supported between instances of '{py_type_name(st_)}' and '{py_type_name(ft)}'",
                    )
            if (
                isinstance(f, ast.Name)
                and f.id == "len"
                and lacks(a, "__len__")
            ):
                return ("TypeError", f"object of type '{name}' has no len()")
            if (
                isinstance(f, ast.Name)
                and f.id in CONVERTERS
                and e.args
                and e.args[0] is child
            ):
                return self.converter_error(f.id, a, name)
        if (
            isinstance(e, ast.Attribute)
            and e.value is child
            and self.lacks_attr(a, e.attr)
        ):
            return (
                "AttributeError",
                f"'{name}' object has no attribute '{e.attr}'",
            )
        if (
            isinstance(e, ast.Subscript)
            and e.value is child
            and lacks(a, "__getitem__")
        ):
            return ("TypeError", f"'{name}' object is not subscriptable")
        if isinstance(e, ast.Compare):
            other = e.comparators[0] if e.left is child else e.left
            ot = unopt(self.ty(other, scope))
            if isinstance(ot, TUnion):
                return None
            lt, rt = (a, ot) if e.left is child else (ot, a)
            if (
                COMPLEX in (lt, rt)
                or (lt in NUMBERS and is_sequence(rt))
                or (is_sequence(lt) and rt in NUMBERS)
                or (
                    is_sequence(lt)
                    and is_sequence(rt)
                    and py_type_name(lt) != py_type_name(rt)
                )
            ):
                sym = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}[
                    type(e.ops[0])
                ]
                return (
                    "TypeError",
                    f"'{sym}' not supported between instances of '{py_type_name(lt)}' and '{py_type_name(rt)}'",
                )
        if isinstance(e, ast.UnaryOp) and is_sequence(a):
            sym = {ast.USub: "-", ast.UAdd: "+", ast.Invert: "~"}.get(
                type(e.op)
            )
            if sym is not None:
                return (
                    "TypeError",
                    f"bad operand type for unary {sym}: '{name}'",
                )
        if isinstance(e, ast.BinOp) and OP_SYMBOLS.get(type(e.op)):
            other = e.right if e.left is child else e.left
            ot = unopt(self.ty(other, scope))
            if isinstance(ot, TUnion):
                return None
            lt, rt = (a, ot) if e.left is child else (ot, a)
            if (
                isinstance(e.op, ast.Mod)
                and isinstance(other, ast.Constant)
                and isinstance(other.value, str)
            ):
                # A literal format string: numeric conversions reject non-number arms at runtime.
                if (
                    NUMERIC_PERCENT.search(other.value)
                    and a not in NUMBERS
                    and not isinstance(unopt(a), (TTuple, TVTuple))
                ):
                    return self.binop_error(e.op, lt, rt)
                return None
            return self.binop_error(e.op, lt, rt)
        return None

    def lacks_attr(self, a: Type, attr: str) -> bool:
        """Whether a value of arm type a definitely lacks attribute attr (ask Python for primitives; check classes including derived classes)."""
        a = unopt(a)
        if isinstance(a, TClass):
            ci = self.classes[a.name]
            return not any(
                attr in c.fields
                or attr in c.props
                or attr in c.class_vars
                or attr in c.methods
                or attr in c.statics
                or attr in c.classmethods
                for c in [ci] + list(self.descendants(ci))
            )
        return lacks(a, attr)

    def converter_error(
        self, fn: str, a: Type, name: str
    ) -> tuple[str, str] | None:
        """Passing a value whose type Python definitely rejects with TypeError to int, float, abs, ord, chr, or round."""
        number = a in NUMBERS
        if fn == "ord" and a != STR:
            return (
                "TypeError",
                f"ord() expected string of length 1, but {name} found",
            )
        if fn == "chr" and a not in (INT, BOOL):
            return (
                "TypeError",
                f"'{name}' object cannot be interpreted as an integer",
            )
        if fn == "int" and not number and a not in (STR, BYTES):
            return (
                "TypeError",
                f"int() argument must be a string, a bytes-like object or a real number, not '{name}'",
            )
        if fn == "float" and not number and a not in (STR, BYTES):
            return (
                "TypeError",
                f"float() argument must be a string or a real number, not '{name}'",
            )
        if fn == "abs" and not number and a != COMPLEX:
            return ("TypeError", f"bad operand type for abs(): '{name}'")
        if fn == "round" and not number:
            return ("TypeError", f"type {name} doesn't define __round__ method")
        return None

    def binop_error(
        self, op: ast.operator, lt: Type, rt: Type
    ) -> tuple[str, str] | None:
        """Pairs of primitive types (numbers, str, bytes, list, tuple, dict, set) that Python rejects with TypeError."""
        if (
            COMPLEX in (lt, rt)
            and isinstance(
                op,
                (
                    ast.FloorDiv,
                    ast.Mod,
                    ast.BitAnd,
                    ast.BitOr,
                    ast.BitXor,
                    ast.LShift,
                    ast.RShift,
                ),
            )
            and lt != STR
        ):
            return (
                "TypeError",
                f"unsupported operand type(s) for {OP_SYMBOLS[type(op)]}: '{py_type_name(lt)}' and '{py_type_name(rt)}'",
            )
        if (lt in NUMBERS and rt in NUMBERS) or not (
            is_sequence(lt) or is_sequence(rt)
        ):
            return None
        sym = OP_SYMBOLS[type(op)]
        ln, rn = py_type_name(lt), py_type_name(rt)
        seq_l, seq_r = is_sequence(lt), is_sequence(rt)

        def repeatable(x: Type) -> bool:
            return x in (STR, BYTES) or isinstance(x, (TList, TTuple, TVTuple))

        if isinstance(op, ast.Mult) and (
            (repeatable(lt) and rt in (INT, BOOL))
            or (repeatable(rt) and lt in (INT, BOOL))
        ):
            return None  # repetition
        if isinstance(op, ast.Mod) and lt == STR:
            # % formatting: a non-literal str format is treated as the TypeError case when it has no format spec
            return (
                "TypeError",
                "not all arguments converted during string formatting",
            )
        if seq_l and seq_r and ln == rn:
            valid = {
                "str": (ast.Add, ast.Mod),
                "bytes": (ast.Add, ast.Mod),
                "list": (ast.Add,),
                "tuple": (ast.Add,),
                "set": (ast.BitAnd, ast.BitOr, ast.BitXor, ast.Sub),
                "dict": (ast.BitOr,),
            }.get(ln, ())
            if isinstance(op, valid):
                return None  # an operation Python allows for the same kind of value: the transpiler handles it or reports unsupported
        if (
            isinstance(op, ast.Add)
            and seq_l
            and rt in NUMBERS
            and repeatable(lt)
        ):
            return (
                "TypeError",
                f'can only concatenate {ln} (not "{rn}") to {ln}',
            )
        if isinstance(op, ast.Mult) and seq_l and seq_r:
            return (
                "TypeError",
                f"can't multiply sequence by non-int of type '{rn}'",
            )
        return (
            "TypeError",
            f"unsupported operand type(s) for {sym}: '{ln}' and '{rn}'",
        )

    # ------------------------------------------------------------ iteration
    # ------------------------------------------------------------ item assignment
    def union_store_child(self, s: ast.stmt, scope: Scope) -> ast.expr | None:
        if (
            isinstance(s, ast.Assign)
            and any(isinstance(t, (ast.Tuple, ast.List)) for t in s.targets)
            and isinstance(unopt(self.ty(s.value, scope)), TUnion)
        ):
            return s.value  # `a, b = x`: the right side is a union value
        stack = list(
            s.targets
            if isinstance(s, ast.Assign)
            else [s.target]
            if isinstance(s, ast.AugAssign)
            else []
        )
        while stack:
            tg = stack.pop(0)
            if isinstance(tg, (ast.Tuple, ast.List)):
                stack = list(tg.elts) + stack
            elif isinstance(tg, ast.Starred):
                stack.insert(0, tg.value)
            elif (
                isinstance(tg, ast.Attribute)
                and self.native_path(tg, scope) in STREAM_SLOTS
            ):
                continue
            elif (
                isinstance(tg, (ast.Subscript, ast.Attribute))
                and isinstance(unopt(self.ty(tg.value, scope)), TUnion)
                and not (
                    isinstance(tg, ast.Attribute)
                    and self.class_ref(tg.value, scope) is not None
                )
            ):
                return tg.value
        return None

    def unpack_error(
        self, s: ast.stmt, child: ast.expr, a: Type
    ) -> tuple[str, str] | None:
        """The case where Python definitely raises when the arm a of x in `a, b = x` is used."""
        if not (isinstance(s, ast.Assign) and s.value is child):
            return None
        tg = next(t for t in s.targets if isinstance(t, (ast.Tuple, ast.List)))
        n = len(tg.elts)
        star = any(isinstance(e, ast.Starred) for e in tg.elts)
        a = unopt(a)
        if lacks(a, "__iter__"):
            return (
                "TypeError",
                f"cannot unpack non-iterable {py_type_name(a)} object",
            )
        if isinstance(a, TTuple):
            m = len(a.elems)
            if star and m < n - 1:
                return (
                    "ValueError",
                    f"not enough values to unpack (expected at least {n - 1}, got {m})",
                )
            if not star and m > n:
                return (
                    "ValueError",
                    f"too many values to unpack (expected {n})",
                )
            if not star and m < n:
                return (
                    "ValueError",
                    f"not enough values to unpack (expected {n}, got {m})",
                )
        return None

    def store_attr(self, s: ast.stmt, child: ast.expr) -> str | None:
        """For an assignment target in statement s that assigns an attribute of child, the attribute name."""
        stack = list(
            s.targets
            if isinstance(s, ast.Assign)
            else [s.target]
            if isinstance(s, ast.AugAssign)
            else []
        )
        while stack:
            tg = stack.pop(0)
            if isinstance(tg, (ast.Tuple, ast.List)):
                stack = list(tg.elts) + stack
            elif isinstance(tg, ast.Starred):
                stack.insert(0, tg.value)
            elif isinstance(tg, ast.Attribute) and tg.value is child:
                return tg.attr
        return None

    def union_store_dispatch(
        self, s: ast.stmt, scope: Scope
    ) -> UnionDispatchStmt | None:
        child = self.union_store_child(s, scope)
        if child is None:
            self.union_memo.pop(id(s), None)
            return None
        if scope.kind not in ("module", "func", "comp"):
            raise CompileError(
                "operations on union values are not supported in this scope (e.g. lambda)",
                getattr(s, "lineno", None),
            )
        ct = unopt(self.ty(child, scope))
        assert isinstance(ct, TUnion)
        old = self.union_memo.get(id(s))
        if (
            old is not None
            and old[0] == ct.arms
            and isinstance(old[1], UnionDispatchStmt)
            and old[1].child is child
        ):
            ud = old[1]
        else:
            arms: list[Arm] = []
            for a in ct.arms:
                name = f"__u{self.union_counter}"
                self.union_counter += 1
                v = self.new_arm_var(scope, name, a)
                memo: dict = {}
                clone = copy.deepcopy(s, memo)
                visited = Replace(
                    memo[id(child)],
                    ast.copy_location(ast.Name(id=name, ctx=ast.Load()), child),
                ).visit(clone)
                assert isinstance(visited, ast.stmt)
                self.copy_webs(memo, visited)
                arms.append(Arm(a, name, v, visited))
            ud = UnionDispatchStmt(s, child, arms, ct.arms)
            self.union_memo[id(s)] = (ct.arms, ud)
            self.union_keep.append(ud)
        for arm in ud.arms:
            arm.error = self.unpack_error(s, ud.child, arm.type)
            if arm.error is not None:
                continue
            try:
                assert isinstance(arm.expr, ast.stmt)
                self.stmt(arm.expr, scope)
            except CompileError:
                attr = self.store_attr(s, ud.child)
                if (
                    attr is not None
                    and self.lacks_attr(arm.type, attr)
                    and not isinstance(unopt(arm.type), TClass)
                ):
                    arm.error = (
                        "AttributeError",
                        f"'{py_type_name(arm.type)}' object has no attribute '{attr}'",
                    )
                elif attr is None and lacks(arm.type, "__setitem__"):
                    arm.error = (
                        "TypeError",
                        f"'{py_type_name(arm.type)}' object does not support item assignment",
                    )
                else:
                    raise
        if all(a.error is not None for a in ud.arms):
            raise CompileError(
                f"none of the arms of union type {ct} supports item assignment",
                getattr(s, "lineno", None),
            )
        self.refine_dispatch(ud, scope)
        return ud
