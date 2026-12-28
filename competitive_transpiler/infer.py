"""Type inference.

Approach: analyze the whole program repeatedly until the type tables stop changing (fixed-point iteration).
- Variable type = join of the types of all values assigned to it.
- Function parameter type = join of the argument types at all call sites.
- Function return type = join of the types of all returned values.
- The element type of an empty container `[]` is decided by later appends etc. (refine).

After convergence, scan once more (final pass) and record each expression type. Code generation uses that record.
"""

from __future__ import annotations

import ast
import copy
from typing import Literal

from .ast_utils import is_const_expr, is_main_guard
from .builtin_ops import UNARY_CONVERSIONS
from .calls import (
    BUILTIN,
    CLASS,
    EXCEPTION,
    METHOD,
    NATIVE,
    OPEN_STDIN,
    SUPER,
    USER,
    VALUE,
    CallTarget,
    ClassTarget,
    FunctionTarget,
    NamedTarget,
    SimpleTarget,
)
from .classes import (
    BINOP_DUNDERS,
    COMPARE_DUNDERS,
    SYMBOLS,
    ClassInfer,
    ClassInfo,
)
from .errors import CompileError, Diagnostics
from .inference_model import FuncInfo, Scope, Var
from .iowrap import rebinds_standard_stream
from .iterable_types import iterable_type
from .libs import LIBS
from .libs.memoryview_lib import MEMORYVIEW
from .libs.sys_lib import STDIO_METHOD_RECEIVERS, STREAM_SLOTS
from .passes_facts import PassFacts
from .queries import Queries
from .scopes import module_binding_counts, stmt_lists
from .stdlib import (
    BUILTINS,
    COPYFUNCS,
    CTORS,
    DECORATOR_ONLY,
    GENERIC,
    IGNORED_MODULES,
    ITERTOOLS,
    MODULE_PATHS,
    OPERATOR_BINARY,
    OPERATOR_COMPARE,
    OS_GETENV,
    SORTED_SLICE_FUNCS,
    SUPPORTED_MODULES,
    is_known,
    qualified_builtin,
    star_names,
)
from .stream_types import is_text_stream_type, supports_text_stream_identity
from .strings import FormatPlan, StrInfer, is_str_maketrans
from .types import (
    BOOL,
    BOTTOM,
    BYTES,
    CLASS_BASE,
    CLASS_REF,
    COMPLEX,
    EXC,
    EXC_ARG,
    FLOAT,
    INT,
    MAX_TYPE_DEPTH,
    NONE,
    PYTHON_PRIMITIVES,
    STR,
    BoundFuncRef,
    FuncRef,
    JoinError,
    TArray,
    TClass,
    TClassObj,
    TDeque,
    TDict,
    TFrozenSet,
    TFunc,
    TIter,
    TList,
    TOpaque,
    TOpt,
    TPrim,
    TQueue,
    TRange,
    TRangeFunc,
    TSet,
    TTuple,
    TUnion,
    TVTuple,
    Type,
    cap_titer_depth,
    eq_family,
    fill_holes,
    is_complete,
    is_intlike,
    is_numeric,
    is_shared_ref,
    is_unhashable,
    join,
    opt_of,
    scalar_arms,
    titer_depth,
    type_depth,
    union_arms,
    union_merge,
    union_of,
    unopt,
    value_type,
)
from .unions import UnionDispatch, UnionDispatchStmt, UnionInfer
from .webs import WebAnalysis

INT64_MAX = 2**63 - 1


def is_negative_int_literal(e: ast.expr) -> bool:
    """True for a negative integer literal (-1 is parsed as UnaryOp(USub, 1))."""
    if isinstance(e, ast.Constant) and type(e.value) is int:
        return e.value < 0
    return (
        isinstance(e, ast.UnaryOp)
        and isinstance(e.op, ast.USub)
        and isinstance(e.operand, ast.Constant)
        and type(e.operand.value) is int
        and e.operand.value > 0
    )


def expand_const_star_args(e: ast.Call) -> None:
    """Expand a starred constant, such as f(*(1, 2)) or s.replace(*"ab")."""
    out = []
    changed = False
    for a in e.args:
        if isinstance(a, ast.Starred) and isinstance(a.value, ast.Constant):
            v = a.value.value
            if isinstance(v, (str, bytes, tuple, list)) and all(
                x is None or isinstance(x, (int, float, bool, str, bytes))
                for x in v
            ):
                for x in v:
                    out.append(ast.copy_location(ast.Constant(value=x), a))
                changed = True
                continue
        out.append(a)
    if changed:
        e.args = out


def is_typevar_decl(s: ast.stmt) -> bool:
    """Whether this is `T = TypeVar("T")` (a type-variable declaration)."""
    if not (
        isinstance(s, ast.Assign)
        and len(s.targets) == 1
        and isinstance(s.targets[0], ast.Name)
        and isinstance(s.value, ast.Call)
    ):
        return False
    f = s.value.func
    return (isinstance(f, ast.Name) and f.id == "TypeVar") or (
        isinstance(f, ast.Attribute)
        and f.attr == "TypeVar"
        and isinstance(f.value, ast.Name)
        and f.value.id == "typing"
    )


def target_names(t: ast.expr) -> list[str]:
    if isinstance(t, ast.Name):
        return [t.id]
    if isinstance(t, (ast.Tuple, ast.List)):
        out: list[str] = []
        for e in t.elts:
            out += target_names(e)
        return out
    if isinstance(t, ast.Starred):
        return target_names(t.value)
    return []  # e.g. Subscript; no variables are added


def unsupported(node: ast.AST, what: str) -> CompileError:
    return CompileError(
        f"unsupported {what}: {type(node).__name__}",
        getattr(node, "lineno", None),
    )


def collect_assigned(
    stmts: list[ast.stmt],
    nested: list[ast.FunctionDef] | None = None,
    nonlocals: set[str] | None = None,
    at_module: bool = False,
) -> tuple[list[str], set[str]]:
    """Names assigned directly under a function (or module) and names declared global.

    If nested and nonlocals are passed, collect nested function definitions and nonlocal names there
    (when not passed at module level, nested functions are a compile error). At module level
    (at_module), definitions inside branches are collected as conditional definitions.
    """
    assigned: list[str] = []
    globals_: set[str] = set()

    def add(names: list[str]) -> None:
        for n in names:
            if n not in assigned:
                assigned.append(n)

    def walk(body: list[ast.stmt]) -> None:
        for s in body:
            add(walrus_names(s))
            if isinstance(s, ast.Assign):
                for t in s.targets:
                    add(target_names(t))
            elif isinstance(s, (ast.AugAssign, ast.AnnAssign)):
                add(target_names(s.target))
            elif isinstance(s, ast.For):
                add(target_names(s.target))
                walk(s.body)
                walk(s.orelse)
            elif isinstance(s, (ast.While, ast.If)):
                walk(s.body)
                walk(s.orelse)
            elif isinstance(s, ast.Try):
                walk(s.body)
                for h in s.handlers:
                    if h.name:
                        add([h.name])
                    walk(h.body)
                walk(s.orelse)
                walk(s.finalbody)
            elif isinstance(s, ast.Global):
                globals_.update(s.names)
            elif isinstance(s, ast.Nonlocal):
                if nonlocals is None:
                    raise CompileError(
                        "nonlocal is only allowed inside a function", s.lineno
                    )
                nonlocals.update(s.names)
            elif isinstance(s, ast.FunctionDef):
                if nested is None:
                    raise CompileError(
                        "nested functions are not supported", s.lineno
                    )
                nested.append(
                    s
                )  # the function name is not a variable; its body is handled when analyzing that function
            elif isinstance(s, ast.ClassDef):
                if nested is not None and not at_module:
                    raise CompileError(
                        "classes inside functions are not supported", s.lineno
                    )

    walk(stmts)
    return assigned, globals_


def walrus_names(s: ast.stmt) -> list[str]:
    """Names assigned by `(x := ...)` in expressions of statement s (nested functions and lambdas have their own scope)."""
    out: list[str] = []

    def walk(n: ast.AST) -> None:
        if isinstance(
            n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)
        ):
            return
        if isinstance(n, ast.NamedExpr) and isinstance(n.target, ast.Name):
            out.append(n.target.id)
        for c in ast.iter_child_nodes(n):
            if not isinstance(
                c, ast.stmt
            ):  # collect_assigned walks nested statements separately
                walk(c)

    for c in ast.iter_child_nodes(s):
        if not isinstance(c, ast.stmt):
            walk(c)
    return out


def has_yield(stmts: list[ast.stmt]) -> bool:
    """Whether the function body contains yield (nested functions, lambdas, and classes have their own scopes)."""

    def walk(n: ast.AST) -> bool:
        if isinstance(n, (ast.Yield, ast.YieldFrom)):
            return True
        if isinstance(
            n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)
        ):
            return False
        return any(walk(c) for c in ast.iter_child_nodes(n))

    return any(walk(s) for s in stmts)


def has_value_return(stmts: list[ast.stmt]) -> bool:
    for s in stmts:
        if isinstance(s, ast.FunctionDef):
            continue  # a nested function's return belongs to that function
        if isinstance(s, ast.Return) and s.value is not None:
            return True
        if any(has_value_return(sub) for sub in stmt_lists(s)):
            return True
    return False


class Infer(Queries, ClassInfer, StrInfer, UnionInfer):
    @property
    def _indexes(self):
        return self

    bigint = False  # --bigint (set by the compiler before running)

    def __init__(
        self,
        tree: ast.Module,
        diag: Diagnostics,
        facts: PassFacts | None = None,
    ):
        self.tree = tree
        self.default_initializers = {
            s.targets[0].id: s.value
            for s in tree.body
            if isinstance(s, ast.Assign)
            and len(s.targets) == 1
            and isinstance(s.targets[0], ast.Name)
            and s.targets[0].id.startswith("__default_")
        }
        self.callable_results: dict[
            int, bool
        ] = {}  # statically decided result of callable(x)
        self.eta_nodes: dict[
            int, ast.Lambda
        ] = {}  # functions passed by name, rewritten to lambdas (codegen uses the same lambda)
        self.eta_cache: dict[int, ast.Lambda] = {}
        self.union_narrow: dict[
            int, tuple[Type, Type, str]
        ] = {}  # expression id -> (current type, extracted type, use): use a union where the type is decided (checked and extracted at runtime)
        self.union_applied: set[int] = (
            set()
        )  # expressions (ids) needing extraction in the final iteration
        self.recv_ty: tuple[ast.expr, Type] | None = (
            None  # receiver expression and type decided by class_call (used by call_method)
        )
        self.bound_class_attributes: set[int] = (
            set()
        )  # expressions (ids) reading a class-attribute function bound to an instance in the final iteration
        self.user_stream = False  # a user-defined IOBase stream is assigned to sys.stdin or sys.stdout
        self.kwargs_pops: dict[
            int, Type
        ] = {}  # kwargs.pop(key, default) call -> default type
        self.module_fields: dict[
            tuple[str, str], str
        ] = {}  # (class, field) -> module path
        self.cond_groups: list[
            list[FuncInfo]
        ] = []  # conditional definitions of the same name (all scopes)
        self.scope_class: dict[int, str] = {}  # id(method scope) -> class name
        self.union_seen = (
            False  # whether a union was created (if not, skip dispatch checks)
        )
        self.union_memo: dict[
            int, tuple[tuple[Type, ...], UnionDispatch | UnionDispatchStmt]
        ] = {}
        self.union_keep: list[
            object
        ] = []  # discarded UnionDispatch objects kept so their ids are not reused
        self.union_counter = 0
        self.chain_lowered: dict[
            int, ast.expr
        ] = {}  # chained comparison (id) with a union -> expression rewritten as `a < b and b < c`
        self.pending_cond = False  # whether static_truth met an undecided value (read by record_static_cond)
        self.had_pending = False  # whether this iteration skipped analysis while waiting for a type
        self.open_pending = (
            False  # use fallbacks once no more types can be inferred
        )
        self.static_conds: dict[
            int, bool
        ] = {}  # results for statically decided if/conditional conditions (untaken sides are neither checked nor emitted)
        self.aug_results: dict[ast.AugAssign, Type] = {}
        self.aug_extend: dict[
            int, ast.stmt
        ] = {}  # statements replacing `x += iterable` (x is a list) with x.extend(...)
        self.dunder_calls: dict[
            int, ast.expr
        ] = {}  # expressions replacing x.__repr__() etc. (on built-in values) with repr(x) etc.
        self.facts = (
            facts or PassFacts()
        )  # facts passed by rewrite passes (passes.py)
        CLASS_BASE.clear()
        self.diag = diag
        self.module_scope = Scope("module")
        self.funcs: dict[str, FuncInfo] = {}
        self.func_order: list[FuncInfo] = []
        self.module_stmts: list[ast.stmt] = []
        self.comp_scopes: dict[int, Scope] = {}
        self.expr_types: dict[int, Type] = {}
        self.call_targets: dict[ast.Call, CallTarget] = {}
        self.argument_vars: dict[ast.Name, Var] = {}
        self.changed = False
        self.final = False
        self.cur_func: FuncInfo | None = None
        # Variable splitting results: Name node id -> variable at that position (reads and writes are separate)
        self.load_var: dict[int, Var] = {}
        self.store_var: dict[int, Var] = {}
        self.comp_counter = 0
        self.classes: dict[str, ClassInfo] = {}
        self.str_args: dict[
            int, tuple
        ] = {}  # str method call (id) -> (positional arguments, argument kinds)
        self.format_plans: dict[
            int, FormatPlan
        ] = {}  # str.format call (id) -> parsed format
        self.format_placeholder_types: dict[
            ast.Name, Type
        ] = {}  # synthetic str.format field roots -> base element type
        self.none_binops: dict[
            int, str
        ] = {}  # binary operation with None (id) -> TypeError message
        self.percent_plans: dict[
            int, tuple
        ] = {}  # % formatting expression (id) -> (parsed format, arguments)
        self.func_by_node: dict[
            int, FuncInfo
        ] = {}  # function-definition node (id) -> FuncInfo
        self.ref_sigs: dict[
            FuncRef, tuple[tuple, Type]
        ] = {}  # function used as a value -> called argument types and return type
        self.fn_arg_types: dict[
            int, Type
        ] = {}  # operator.itemgetter(...) call (id) -> type of the value passed
        self.star_arg_counts: dict[int, tuple[int, bool]] = {}
        self.star_receivers: dict[ast.Call, ast.expr] = {}
        self.star_seq_nodes: dict[
            int, ast.expr
        ] = {}  # call (id) -> synthesized list(...) expr for an iterator starred argument
        self.builtin_class_refs: dict[int, str] = {}
        self.bound: dict[
            int, list[ast.expr]
        ] = {}  # call (id) -> actual arguments rearranged to parameters (including defaults)
        self.os_calls: list[
            tuple[str, ast.Call]
        ] = []  # os.read, os.write, os.close calls
        self.rebinds_stdio = rebinds_standard_stream(tree)
        self.exit_callback_calls: dict[int, ast.Call] = {}
        self.used_libs: set[str] = (
            set()
        )  # libs libraries used (decides runtime files to emit)
        self.used_paths: dict[
            str, int
        ] = {}  # called standard-library/builtin name -> first line number
        self.native: dict[str, str] = {
            "exit": "sys.exit",
            "quit": "sys.exit",
            "__zip_star": "builtins.zip_star",
            "__dec_set_prec": "decimal.set_prec",
            "__dec_set_rounding": "decimal.set_rounding",
            "__dec_set_emax": "decimal.set_emax",
            "__dec_set_emin": "decimal.set_emin",
        }  # names from imports/aliases -> standard-library path (e.g. "math.sqrt")
        self.collect()
        self.split_variables()

    def split_variables(self) -> None:
        """Split variables into webs per function and at module level."""
        # Module variables referenced from functions stay one variable (cross-function flow is not tracked)
        self.walrus = {
            n.target.id
            for n in ast.walk(self.tree)
            if isinstance(n, ast.NamedExpr) and isinstance(n.target, ast.Name)
        }  # variables assigned inside expressions are not split
        # Variables appearing in try statements are not split (an exception anywhere in the body jumps to except, so flow cannot be tracked)
        self.walrus |= {
            n.id
            for t in ast.walk(self.tree)
            if isinstance(t, ast.Try)
            for n in ast.walk(t)
            if isinstance(n, ast.Name)
        } | {
            h.name
            for t in ast.walk(self.tree)
            if isinstance(t, ast.Try)
            for h in t.handlers
            if h.name
        }
        module_vars = set(self.module_scope.vars) - self.walrus
        shared: set[str] = set()
        for fi in self.func_order:
            assert fi.scope is not None
            referenced = {
                n.id for n in ast.walk(fi.node) if isinstance(n, ast.Name)
            }
            shared |= (referenced & module_vars) - set(fi.scope.vars)
            shared |= fi.scope.global_names & module_vars
        for ci in self.classes.values():
            shared |= {
                n.id
                for st in ci.body_stmts
                for n in ast.walk(st)
                if isinstance(n, ast.Name)
            } & module_vars
        self.split_region(
            self.module_stmts, self.module_scope, module_vars - shared, {}
        )
        for fi in self.func_order:
            assert fi.scope is not None
            names = set(fi.scope.vars) - fi.scope.global_names - self.walrus
            if fi.children:  # variables referenced by nested functions are not split (cross-function flow is not tracked)
                # However, names that are locals (including parameters) of nested functions are different variables and are excluded (nonlocal names refer to outer variables)
                for c in fi.children:
                    assert c.scope is not None
                    own = set(c.scope.vars) - c.scope.nonlocal_names
                    names -= {
                        n.id
                        for n in ast.walk(c.node)
                        if isinstance(n, ast.Name)
                    } - own
            params = {p.name: p for p in fi.params if p.name in names}
            self.split_region(fi.node.body, fi.scope, names, params)

    def split_region(
        self,
        body: list[ast.stmt],
        scope: Scope,
        splittable: set[str],
        params: dict[str, Var],
    ) -> None:
        if not splittable:
            return
        wa = WebAnalysis(splittable, list(params)).run(body)
        load_web, store_web = wa.result()
        # Order webs (representative assignment ids) by definition per variable name
        first_def: dict[int, int] = {}
        for d in range(len(wa.parent)):
            r = wa.find(d)
            first_def[r] = min(first_def.get(r, d), d)
        roots = sorted(
            set(load_web.values()) | set(store_web.values()),
            key=lambda r: first_def[r],
        )
        param_root = {wa.find(d): n for d, n in wa.param_def.items()}
        store_roots = set(store_web.values())
        by_name: dict[str, list[int]] = {}
        for r in roots:
            by_name.setdefault(wa.def_name[r], []).append(r)
        taken = (
            set(scope.vars)
            | set(self.module_scope.vars)
            | set(self.funcs)
            | set(params)
        )
        web_var: dict[int, Var] = {}
        for name, rs in by_name.items():
            if name in wa.captured:
                continue  # Late-bound reads must see subsequent assignments.
            base: Var | None = scope.vars[name]
            if (
                scope.kind == "module"
                and self.has_module_fallback(name)
                and wa.find(wa.undef[name]) in rs
                and wa.find(wa.undef[name]) not in store_roots
            ):
                # Reads before the first assignment refer to the builtin,
                # import, function, or class binding that the variable shadows.
                undef_root = wa.find(wa.undef[name])
                rs = [r for r in rs if r != undef_root]
                scope.vars.pop(name, None)
                base = None
            used_base = False
            for r in rs:
                is_param_web = r in param_root
                if base is not None and (
                    is_param_web or (not used_base and name not in params)
                ):
                    v = base
                    used_base = True
                else:
                    kind = "global" if scope.kind == "module" else "local"
                    v = Var(name, kind)
                    cand, i = name, 1
                    while cand in taken:
                        i += 1
                        cand = f"{name}_{i}"
                    taken.add(cand)
                    v.cname = cand
                    scope.web_vars.append(v)
                web_var[r] = v
        for nid, r in load_web.items():
            if r in web_var:
                self.load_var[nid] = web_var[r]
        for nid, r in store_web.items():
            if r in web_var:
                self.store_var[nid] = web_var[r]

    def has_module_fallback(self, name: str) -> bool:
        """Whether a module name is bound to a builtin, import, function, or class before a variable assignment."""
        return (
            name in BUILTINS
            or name in self.native
            or self.func_of(name, self.module_scope) is not None
            or name in self.classes
        )

    # ------------------------------------------------------------ collection
    def collect(self) -> None:
        bindings = module_binding_counts(self.tree)
        for n in ast.walk(self.tree):
            if isinstance(n, ast.Await):
                raise CompileError("await is not supported", n.lineno)
        for s in self.tree.body:
            if (
                isinstance(s, ast.Assign)
                and len(s.targets) == 1
                and isinstance(s.targets[0], ast.Name)
                and isinstance(s.value, ast.Lambda)
            ):
                # `f = lambda x: ...` is the same as `def f(x): return ...`
                fd = ast.FunctionDef(
                    name=s.targets[0].id,
                    args=s.value.args,
                    body=[ast.Return(value=s.value.body)],
                    decorator_list=[],
                    returns=None,
                    type_comment=None,
                    type_params=[],
                )
                ast.copy_location(fd, s)
                ast.copy_location(fd.body[0], s)
                s = fd
            if isinstance(s, ast.FunctionDef):
                if s.name in self.funcs:
                    raise CompileError(
                        f"function {s.name} is defined more than once", s.lineno
                    )
                self.funcs[s.name] = FuncInfo(s)
                self.func_order.append(self.funcs[s.name])
                self.func_by_node[id(s)] = self.funcs[s.name]
            elif isinstance(s, (ast.Import, ast.ImportFrom)):
                self.collect_import(s)
                if isinstance(s, ast.ImportFrom) and s.module == "sys":
                    for alias in s.names:
                        name = alias.asname or alias.name
                        path = f"sys.{alias.name}"
                        if path not in STREAM_SLOTS or bindings[name] < 2:
                            continue
                        # Rebinding turns the imported name into a variable.
                        # Snapshot the stream at import time, even if a later
                        # assignment only runs on some control-flow paths.
                        self.native[path] = path
                        init = ast.Assign(
                            targets=[ast.Name(id=name, ctx=ast.Store())],
                            value=ast.Name(id=path, ctx=ast.Load()),
                        )
                        self.module_stmts.append(
                            ast.fix_missing_locations(
                                ast.copy_location(init, s)
                            )
                        )
            elif self.is_native_alias(s, bindings):
                continue
            elif is_typevar_decl(s):
                continue  # `T = TypeVar("T")`: used only in annotations, so skip it
            elif isinstance(s, ast.ClassDef):
                self.collect_class(s)
                self.module_stmts.append(
                    s
                )  # keep class-variable assignments at their execution position
            else:
                self.module_stmts.append(s)
        cond_nested: list[ast.FunctionDef] = []
        names, _ = collect_assigned(
            self.module_stmts, cond_nested, at_module=True
        )
        for n in names:
            self.module_scope.vars[n] = Var(n, "global")
        for fi in list(
            self.func_order
        ):  # nested functions are registered by the enclosing function's setup_func
            self.setup_func(fi)
        for nd in (
            cond_nested
        ):  # definitions inside module-level branches (conditional definitions)
            self.add_cond_func(self.module_scope, None, nd)
        self.check_annotation_names()

    def check_annotation_names(self) -> None:
        """Compile error when a name in a runtime-evaluated annotation (def parameters/return, variables outside functions) is not defined anywhere.

        Annotations are only hints and unusable ones are ignored. However, CPython raises NameError when an evaluated annotation name is undefined,
        so leaving it would change the output.
        """
        import builtins

        tree = self.tree
        if any(
            isinstance(n, ast.ImportFrom)
            and n.module == "__future__"
            and any(a.name == "annotations" for a in n.names)
            for n in ast.walk(tree)
        ):
            return  # annotations are not evaluated
        bound = set(dir(builtins))
        for n in ast.walk(tree):
            if isinstance(n, ast.Name) and isinstance(
                n.ctx, (ast.Store, ast.Del)
            ):
                bound.add(n.id)
            elif isinstance(
                n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
            ):
                bound.add(n.name)
            elif isinstance(n, ast.arg):
                bound.add(n.arg)
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                for a in n.names:
                    bound.add(a.asname or a.name.split(".")[0])
            elif isinstance(n, ast.ExceptHandler) and n.name:
                bound.add(n.name)
        exprs: list[ast.expr] = []

        def signature(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
            a = fn.args
            for arg in (
                a.posonlyargs
                + a.args
                + a.kwonlyargs
                + [x for x in (a.vararg, a.kwarg) if x]
            ):
                if arg.annotation is not None:
                    exprs.append(arg.annotation)
            if fn.returns is not None:
                exprs.append(fn.returns)

        def walk(stmts: list[ast.stmt], in_func: bool) -> None:
            for s in stmts:
                if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    signature(s)
                    walk(s.body, True)
                elif isinstance(s, ast.ClassDef):
                    walk(s.body, in_func)
                elif isinstance(s, ast.AnnAssign) and not in_func:
                    exprs.append(s.annotation)
                if not isinstance(
                    s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
                ):
                    for sub in stmt_lists(s):
                        walk(sub, in_func)

        walk(tree.body, False)
        for e in exprs:
            for n in ast.walk(e):
                if (
                    isinstance(n, ast.Name)
                    and isinstance(n.ctx, ast.Load)
                    and n.id not in bound
                ):
                    raise CompileError(
                        f"name {n.id} is not defined (type annotations are evaluated at runtime)",
                        n.lineno,
                    )

    def collect_import(self, s: ast.Import | ast.ImportFrom) -> None:
        supported = ", ".join(SUPPORTED_MODULES)
        if isinstance(s, ast.Import):
            for a in s.names:
                if a.name in IGNORED_MODULES:
                    continue
                if a.name not in SUPPORTED_MODULES:
                    raise CompileError(
                        f"import {a.name} is not supported (supported modules: {supported})",
                        s.lineno,
                    )
                self.native[a.asname or a.name] = a.name
                if a.asname is None and "." in a.name:
                    top = a.name.split(".", 1)[0]
                    self.native[top] = top  # import os.path binds os as well
            return
        if s.level or s.module is None:
            raise CompileError("relative imports are not supported", s.lineno)
        if s.module in IGNORED_MODULES:
            return
        if s.module not in SUPPORTED_MODULES:
            raise CompileError(
                f"from {s.module} import ... is not supported (supported modules: {supported})",
                s.lineno,
            )
        for a in s.names:
            if a.name == "*":  # from M import *: bring in all supported names
                for n in star_names(s.module):
                    self.native[n] = f"{s.module}.{n}"
                continue
            path = f"{s.module}.{a.name}"
            if not is_known(path):
                raise CompileError(f"{path} is not supported", s.lineno)
            self.native[a.asname or a.name] = path

    def is_native_alias(self, s: ast.stmt, bindings: dict[str, int]) -> bool:
        """If this assigns an alias of a standard-library function (e.g. `input = sys.stdin.readline`), register it and return True."""
        if not isinstance(s, ast.Assign):
            return False
        names: list[str] = []
        for t in s.targets:
            if not isinstance(t, ast.Name):
                return False
            names.append(t.id)
        path = self.native_path(s.value, None)
        if path is None or not is_known(path) or path in DECORATOR_ONLY:
            return False
        # A name bound elsewhere (including inside module-level control flow)
        # becomes a real variable, so its initial alias assignment must run.
        if any(bindings.get(name, 0) != 1 for name in names):
            return False
        if self.rebinds_stdio and (
            path in STDIO_METHOD_RECEIVERS or path in STREAM_SLOTS
        ):
            return False
        # Chained assignments like `a = b = bisect_left` also become aliases.
        for name in names:
            self.native[name] = path
        return True

    def add_cond_func(
        self, scope: Scope, parent: FuncInfo | None, nd: ast.FunctionDef
    ) -> FuncInfo:
        """Register one conditional definition (a def inside a branch).

        Definitions of the same name form a
        group; the first member represents calls. When the name is also assigned in another branch, the
        definition assigns to that variable instead.
        """
        child = FuncInfo(nd)
        child.parent = parent
        var = scope.vars.get(nd.name)
        if (
            var is not None
            and nd.name not in scope.cond_funcs
            and nd.name not in scope.local_funcs
        ):
            child.target_var = var
            child.called = True  # calls go through the variable, so this definition is always emitted
            if parent is not None:
                parent.children.append(child)
            self.func_order.append(child)
            self.func_by_node[id(nd)] = child
            self.setup_func(child)
            return child
        group = scope.cond_funcs.get(nd.name)
        if group is None:
            group = [child]
            scope.cond_funcs[nd.name] = group
            self.cond_groups.append(group)
        else:
            group.append(child)
        child.group = group
        if parent is not None:
            parent.children.append(child)
        self.func_order.append(child)
        self.func_by_node[id(nd)] = child
        self.setup_func(child)
        if len(child.params) != len(group[0].params):
            raise CompileError(
                f"conditional definitions of {nd.name} must have the same number of parameters",
                nd.lineno,
            )
        return child

    def setup_func(self, fi: FuncInfo) -> None:
        node = fi.node
        a = node.args
        positional = (
            a.posonlyargs + a.args
        )  # treat positional-only parameters like positional ones (slightly widens what can be passed by keyword)
        for d in a.defaults + [d for d in a.kw_defaults if d is not None]:
            if not is_const_expr(d):
                raise CompileError(
                    "default arguments must be constant expressions (list values are not supported in a nested def)",
                    d.lineno,
                )
        fi.defaults = (
            [None] * (len(positional) - len(a.defaults))
            + list(a.defaults)
            + list(a.kw_defaults)
            + [None] * (int(a.vararg is not None) + int(a.kwarg is not None))
        )
        if node.decorator_list:
            raise CompileError("decorators are not supported", node.lineno)
        scope = Scope(
            "func",
            fi.parent.scope if fi.parent is not None else self.module_scope,
        )
        fi.scope = scope
        for arg in positional + a.kwonlyargs:
            v = Var(arg.arg, "param")
            if arg.annotation is not None:
                v.ann = self.ann_to_type(arg.annotation)
            scope.vars[arg.arg] = v
            fi.params.append(v)
        fi.n_pos = len(positional)
        fi.kwonly_names = [arg.arg for arg in a.kwonlyargs]
        for arg, kind in ((a.vararg, "vararg"), (a.kwarg, "kwarg")):
            if arg is None:
                continue
            v = Var(arg.arg, "param")
            elem = (
                self.ann_to_type(arg.annotation)
                if arg.annotation is not None
                else None
            )
            if kind == "vararg":  # *args is a variable-length tuple
                v.raw = TVTuple(BOTTOM)
                v.ann = TVTuple(elem) if elem is not None else None
                fi.vararg = v
            else:  # **kwargs is a dict keyed by str
                v.raw = TDict(STR, BOTTOM)
                v.ann = TDict(STR, elem) if elem is not None else None
                fi.kwarg = v
            scope.vars[arg.arg] = v
            fi.params.append(v)
        if fi.cls is not None:
            if fi.kind in ("method", "getter", "setter"):
                fi.params[0].ty = TClass(fi.cls.name)
            elif fi.kind == "classmethod":
                if not fi.params:
                    raise CompileError(
                        f"classmethod {node.name} has no cls (the first argument)",
                        node.lineno,
                    )
                fi.params[0].ty = TClassObj(fi.cls.name)
        nested: list[ast.FunctionDef] = []
        nonlocals: set[str] = set()
        assigned, globals_ = collect_assigned(node.body, nested, nonlocals)
        scope.global_names = globals_
        scope.nonlocal_names = nonlocals
        for n in assigned:
            if n in globals_ or n in nonlocals or n in scope.vars:
                continue
            scope.vars[n] = Var(n, "local")
        for n in sorted(nonlocals):
            outer = scope.parent.lookup(n) if scope.parent is not None else None
            if fi.parent is None or outer is None or outer.kind == "global":
                raise CompileError(
                    f"nonlocal {n} does not refer to a variable in an enclosing function",
                    node.lineno,
                )
        for n in sorted(
            globals_
        ):  # sort because set order depends on the hash seed (keep output deterministic)
            if n not in self.module_scope.vars:
                self.module_scope.vars[n] = Var(n, "global")
        fi.has_value_return = has_value_return(node.body)
        fi.is_gen = has_yield(node.body)
        if fi.is_gen:
            if fi.has_value_return:
                raise CompileError(
                    "returning a value from a generator is not supported",
                    node.lineno,
                )
            if nonlocals:
                raise CompileError(
                    "nonlocal inside a generator is not supported", node.lineno
                )
            fi.ret = TIter(
                BOTTOM
            )  # ignore the return annotation (decide from yielded value types)
        else:
            if node.returns is not None:
                fi.ret_ann = self.ann_to_type(node.returns)
            if not fi.has_value_return:
                fi.ret = NONE
        for nd in nested:  # nested functions (registered after the enclosing variables are decided)
            if nd.name in scope.cond_funcs:
                self.add_cond_func(scope, fi, nd)
            elif nd.name in scope.local_funcs:
                # A second definition of the same name (in another branch): group them as conditional definitions.
                first = scope.local_funcs.pop(nd.name)
                group = [first]
                first.group = group
                scope.cond_funcs[nd.name] = group
                self.cond_groups.append(group)
                self.add_cond_func(scope, fi, nd)
            else:
                child = FuncInfo(nd)
                child.parent = fi
                scope.local_funcs[nd.name] = child
                fi.children.append(child)
                self.func_order.append(child)
                self.func_by_node[id(nd)] = child
                self.setup_func(child)

    def ann_to_type(self, a: ast.expr) -> Type | None:
        """Turn a type annotation into a type hint. Annotations are not checked at runtime and may be wrong, so unusable ones are ignored (None).

        Hints are used only to fill positions inference could not decide (fill_holes).
        """
        if isinstance(a, ast.Constant):
            if a.value is None:
                return NONE
            if isinstance(a.value, str):  # string annotation "list[int]"
                try:
                    return self.ann_to_type(
                        ast.parse(a.value, mode="eval").body
                    )
                except SyntaxError:
                    return None
            return None
        if (
            isinstance(a, ast.Attribute)
            and isinstance(a.value, ast.Name)
            and a.value.id in ("typing", "t", "tp")
        ):
            return self.ann_to_type(
                ast.Name(id=a.attr, ctx=ast.Load())
            )  # e.g. typing.List
        if isinstance(a, ast.BinOp) and isinstance(a.op, ast.BitOr):  # X | None
            left, right = self.ann_to_type(a.left), self.ann_to_type(a.right)
            if right == NONE and left not in (None, NONE):
                return opt_of(left)
            if left == NONE and right not in (None, NONE):
                return opt_of(right)
            return None
        if isinstance(a, ast.Name):
            m = {
                "int": INT,
                "float": FLOAT,
                "complex": COMPLEX,
                "bool": BOOL,
                "str": STR,
            }
            if a.id in m:
                return m[a.id]
            if a.id in self.classes:
                return TClass(a.id)
            return None  # list, Any, type variables, object, etc.: not useful as hints
        if isinstance(a, ast.Subscript) and isinstance(a.value, ast.Name):
            name = a.value.id
            sl = a.slice
            elts = sl.elts if isinstance(sl, ast.Tuple) else [sl]
            parts = [self.ann_to_type(e) for e in elts]
            hole = lambda t: BOTTOM if t is None else t  # noqa: E731  unusable inner annotations stay undecided
            if name in ("list", "List") and len(parts) == 1:
                return TList(hole(parts[0]))
            if name in ("set", "Set") and len(parts) == 1:
                return TSet(hole(parts[0]))
            if name in ("dict", "Dict") and len(parts) == 2:
                return TDict(hole(parts[0]), hole(parts[1]))
            if name in ("tuple", "Tuple") and not any(
                isinstance(e, ast.Constant) and e.value is Ellipsis
                for e in elts
            ):
                return TTuple(tuple(hole(p) for p in parts))
            if (
                name == "Optional"
                and len(parts) == 1
                and parts[0] not in (None, NONE)
            ):
                return opt_of(parts[0])
        return None

    # ------------------------------------------------------------ iteration
    def defer_pending(self) -> bool:
        """Request another inference pass unless fallbacks are already active."""
        if self.open_pending or self.final:
            return False
        self.had_pending = True
        return True

    def run(self) -> None:
        for _ in range(200):
            self.changed = False
            self.had_pending = False
            self.analyze_all()
            if not self.changed:
                if self.had_pending and not self.open_pending:
                    # Analyze both branches of undecided conditions and allow container defaults.
                    self.open_pending = True
                    continue
                break
        else:
            raise CompileError("type inference did not converge")
        for group in (
            self.cond_groups
        ):  # conditional definitions share the joined return type
            joined = group[0].ret_raw
            for m in group[1:]:
                try:
                    joined = join(
                        joined,
                        m.ret_raw,
                        self.lossy_cb(
                            group[0].node,
                            "return value of a conditional function",
                        ),
                    )
                except JoinError:
                    raise CompileError(
                        f"conditional definitions of {group[0].name} return incompatible types",
                        group[0].node.lineno,
                    )
            for m in group:
                m.ret_raw = joined
        self.final = True
        self.expr_types.clear()
        self.analyze_all()
        self.check_stdio_mixing()

    def analyze_all(self) -> None:
        self.cur_func = None
        self.format_placeholder_types.clear()
        self.stmts(self.module_stmts, self.module_scope)
        done: set[int] = set()
        progress = True
        while progress:
            progress = False
            for fi in self.func_order:
                if fi.called and id(fi) not in done:
                    done.add(id(fi))
                    progress = True
                    self.cur_func = fi
                    assert fi.scope is not None
                    if fi.cls is not None:
                        self.scope_class[id(fi.scope)] = fi.cls.name
                    self.stmts(fi.node.body, fi.scope)
                    if (
                        fi.has_value_return
                        and not self.final
                        and self.can_fall_through(fi.node.body, fi.scope)
                    ):
                        self.join_none_ret(fi, fi.node)
                    self.cur_func = None
        if not self.final:
            # A default is evaluated even if every call supplies the argument.
            # Its callable value still needs the parameter's observed signature.
            for fi in self.func_order:
                if not fi.called:
                    continue
                for param, default in zip(fi.params, fi.defaults):
                    pt = self.resolve_funcs(param.ty)
                    if (
                        default is None
                        or not isinstance(pt, TFunc)
                        or pt.params is None
                    ):
                        continue
                    dt = self.ty(default, self.module_scope)
                    if isinstance(dt, TFunc) and dt.params is None:
                        sig = TFunc(frozenset(), pt.params, pt.ret)
                        self.refine(default, sig, self.module_scope)
                        if isinstance(default, ast.Name):
                            initializer = self.default_initializers.get(
                                default.id
                            )
                            if isinstance(initializer, (ast.Name, ast.Call)):
                                self.refine(initializer, sig, self.module_scope)

    # ------------------------------------------------------------ flow into variables
    def mark_changed(self) -> None:
        self.changed = True

    def lossy_cb(self, node: ast.AST, what: str):
        def cb() -> None:
            self.diag.warn(
                f"{what}: int and float are mixed; values are unified to float, so an int may print "
                "differently from Python",
                getattr(node, "lineno", None),
            )

        return cb

    def widen(
        self,
        old: Type,
        new: Type,
        node: ast.AST,
        label: str,
        error: str,
        note: str = "",
    ) -> Type:
        """Return the join of old and new. If the type changes, mark that iteration must continue (mark_changed). The caller writes the result.

        The post-convergence scan does not update types and returns old unchanged. If the join fails, raise a compile error `error: {old} and {new}{note}`.
        label names the target for lossy-join warnings (e.g. "variable x").
        """
        if self.final:
            return old
        if {unopt(old), unopt(new)} == {INT, FLOAT}:
            # A variable (or parameter/return) that holds both int and float
            # values keeps them as separate arms so that printing preserves
            # the Python type.  Expression results still follow Python's
            # int/float promotion (see join).
            t = union_of(INT, FLOAT)
            if isinstance(old, TOpt) or isinstance(new, TOpt):
                t = opt_of(t)
        else:
            try:
                t = join(old, new, self.lossy_cb(node, label))
            except JoinError:
                try:  # container element mismatches widen to a union (list[int] and list[str] become list[union[int | str]])
                    t = join(
                        old, new, self.lossy_cb(node, label), elem_union=True
                    )
                except JoinError:
                    if not (self.union_ok(old) and self.union_ok(new)):
                        raise CompileError(
                            f"{error}: {old} and {new}{note}",
                            getattr(node, "lineno", None),
                        )
                    t = join(
                        old, new, self.lossy_cb(node, label), union=True
                    )  # may be any of several value types (a union)
                    self.union_seen = True
        if titer_depth(t) > 2:
            t = cap_titer_depth(
                t
            )  # recursive generators nest iterator types; truncate so inference reaches a fixed point
        if (
            type_depth(t) > MAX_TYPE_DEPTH
        ):  # types growing one level per iteration (e.g. D = [f(x) for x in D]) never converge
            raise CompileError(
                f"type inference did not converge because the type nesting kept growing: {label}",
                getattr(node, "lineno", None),
            )
        if t != old:
            self.mark_changed()
        if not self.union_seen and self.has_union(t):
            self.union_seen = (
                True  # operations on union values are typed per arm
            )
        return t

    def join_var(self, var: Var, t: Type, node: ast.AST) -> None:
        var.raw = self.widen(
            var.raw,
            t,
            node,
            f"variable {var.name}",
            f"type conflict for variable {var.name}",
        )

    @staticmethod
    def holds_reference(t: Type) -> bool:
        return is_shared_ref(t) or (
            isinstance(t, TTuple)
            and any(Infer.holds_reference(a) for a in t.elems)
        )

    @classmethod
    def has_shared_ref(cls, t: Type) -> bool:
        """Whether t holds a mutable container, possibly behind Optional or a union."""
        if isinstance(t, TOpt):
            return cls.has_shared_ref(t.inner)
        if isinstance(t, TUnion):
            return any(cls.has_shared_ref(a) for a in t.arms)
        return is_shared_ref(t)

    def refine_shared(
        self, expr: ast.expr, src: Type, dst: Type, scope: Scope
    ) -> None:
        """Only propagate widening of an existing handle, not a change of value type."""
        if self.final or src == dst or type(src) is not type(dst):
            return
        if not self.holds_reference(src):
            return
        try:
            widened = join(src, dst, elem_union=True)
        except JoinError:
            return
        if widened == dst:
            self.refine(expr, dst, scope)

    def refine(self, expr: ast.expr, t: Type, scope: Scope) -> None:
        """Require the type of expr to be at least t (e.g. deciding an empty container's element type)."""
        if self.final:
            return
        if isinstance(expr, ast.Name):
            v = self.var_of(expr, scope)
            if v is not None:
                self.join_var(v, t, expr)
        elif isinstance(expr, ast.List) and isinstance(t, TList):
            if self.holds_reference(t.elem):
                for item in expr.elts:
                    if not isinstance(item, ast.Starred):
                        self.refine_shared(
                            item, self.ty(item, scope), t.elem, scope
                        )
        elif isinstance(expr, ast.Dict) and isinstance(t, TDict):
            if self.holds_reference(t.val):
                for item in expr.values:
                    self.refine_shared(item, self.ty(item, scope), t.val, scope)
        elif isinstance(expr, ast.Tuple) and isinstance(t, TTuple):
            if len(expr.elts) == len(t.elems):
                for item, want in zip(expr.elts, t.elems):
                    if self.holds_reference(want):
                        self.refine_shared(
                            item, self.ty(item, scope), want, scope
                        )
        elif (
            isinstance(t, TList)
            and isinstance(expr, ast.BinOp)
            and isinstance(expr.op, (ast.Mult, ast.Add))
        ):
            # Concatenation and repetition copy the outer list, not its items.
            if self.holds_reference(t.elem):
                for part in (expr.left, expr.right):
                    self.refine_shared(part, self.ty(part, scope), t, scope)
        elif isinstance(expr, ast.Subscript) and isinstance(
            expr.slice, ast.Slice
        ):
            if isinstance(t, TList) and self.holds_reference(t.elem):
                self.refine_shared(
                    expr.value, self.ty(expr.value, scope), t, scope
                )
        elif (
            isinstance(expr, ast.Call)
            and isinstance(expr.func, ast.Name)
            and (fi := self.func_of(expr.func.id, scope)) is not None
            and self.var_of(expr.func, scope) is None
            and (
                is_shared_ref(t)
                or isinstance(t, TFunc)
                or (
                    isinstance(fi.ret, TUnion)
                    and not is_complete(fi.ret)
                    and fill_holes(fi.ret, t) == t
                )
            )
        ):
            # Propagate the required container or callable type to the function return.
            fi.ret_raw = self.widen(
                fi.ret_raw,
                t,
                expr,
                f"return value of {fi.name}",
                f"return type conflict for {fi.name}",
            )
        elif (
            isinstance(expr, ast.Call)
            and isinstance(expr.func, ast.Attribute)
            and expr.func.attr == "setdefault"
            and len(expr.args) == 2
        ):
            # Propagate the value type to d, as in d.setdefault(k, []).append(x)
            kt = self.ty(expr.args[0], scope)
            self.refine(expr.func.value, TDict(kt, t), scope)
        elif isinstance(expr, ast.Attribute):
            v = self.field_var(expr, scope)
            if v is not None:
                self.join_var(v, t, expr)
        elif isinstance(expr, ast.Subscript) and not isinstance(
            expr.slice, ast.Slice
        ):
            bt = self.ty(expr.value, scope)
            if self.tyv(expr.slice, scope) == LIBS.slice_type():
                if isinstance(bt, TList) and isinstance(t, TList):
                    self.refine(expr.value, t, scope)
            elif isinstance(bt, TDict):
                self.refine(expr.value, TDict(bt.key, t), scope)
            elif isinstance(bt, TDeque):
                self.refine(expr.value, TDeque(t), scope)
            elif isinstance(bt, TTuple):
                # Propagate that t[k] has type t as the type of tuple element k
                k = self.const_index(expr.slice)
                if k is not None and -len(bt.elems) <= k < len(bt.elems):
                    k %= len(bt.elems)
                    elems = tuple(
                        t if i == k else e for i, e in enumerate(bt.elems)
                    )
                    self.refine(expr.value, TTuple(elems), scope)
            else:
                self.refine(expr.value, self.like_list(bt, t), scope)

    @staticmethod
    def like_list(like: Type, elem: Type) -> Type:
        """The same kind as like (list or array) with element type elem."""
        like = unopt(like)
        return (
            TArray(elem, like.code) if isinstance(like, TArray) else TList(elem)
        )

    def is_user_text_stream(
        self, t: Type, slot: str, node: ast.AST | None = None
    ) -> bool:
        """Whether a user-defined class provides the text-stream methods a stdio slot needs."""
        if not isinstance(t, TClass):
            return False
        ci = self.classes.get(t.name)
        if ci is None:
            return False

        names = ("read", "readline") if slot == "Stdin" else ("write", "flush")
        found = False
        args: list[Type]
        for name in names:
            if name not in ci.methods:
                if name in ci.fields:
                    f = ci.fields[name]
                    field_type = f.ty
                    ft = unopt(field_type)
                    if isinstance(ft, TFunc):
                        refs = ft.refs
                        lam = next(
                            (
                                r
                                for r in refs
                                if isinstance(r, FuncRef)
                                and isinstance(r.node, ast.Lambda)
                            ),
                            None,
                        )
                        if lam is not None:
                            # Only supply missing parameter types. Bound methods
                            # such as BytesIO.write already have a signature.
                            default = STR if name == "write" else INT
                            args = [
                                default if p == BOTTOM else p
                                for p in ft.params or ()
                            ]
                            ret = self.lambda_ty(lam.node, args, lam.scope)
                            callback = TFunc(refs, tuple(args), ret)
                            f.raw = (
                                opt_of(callback)
                                if isinstance(field_type, TOpt)
                                else callback
                            )
                    found = True
                continue
            fi = ci.methods[name]
            args = []
            if name != "flush" and fi.n_pos > 1:
                args.append(STR if name == "write" else INT)
            self.use_method(fi, args, node)
            found = True
        if found:
            self.user_stream = True
        return found

    def assign_target(
        self, target: ast.expr, t: Type, scope: Scope, node: ast.AST
    ) -> None:
        if isinstance(target, ast.Name):
            v = self.var_of(target, scope, store=True)
            if v is None:
                raise CompileError(
                    f"cannot resolve name {target.id}", target.lineno
                )
            self.join_var(v, t, node)
        elif isinstance(target, (ast.Tuple, ast.List)):
            t = value_type(t)
            n = len(target.elts)
            stars = [
                i
                for i, e in enumerate(target.elts)
                if isinstance(e, ast.Starred)
            ]
            if len(stars) > 1:
                raise CompileError(
                    "only one starred assignment target is allowed",
                    target.lineno,
                )
            if stars:
                if t != BOTTOM and not isinstance(
                    t, (TList, TIter, TTuple, TVTuple, TSet)
                ):
                    if not (isinstance(t, TOpaque) and t.name == "file"):
                        raise CompileError(
                            f"starred assignment only supports unpacking a list ({t})",
                            target.lineno,
                        )
                if t == BOTTOM:
                    elem = BOTTOM
                elif isinstance(t, TTuple):
                    elem = union_of(*t.elems) if t.elems else BOTTOM
                elif isinstance(t, TOpaque) and t.name == "file":
                    elem = STR  # a file expands to a list of lines
                else:
                    elem = t.elem  # type: ignore[union-attr]
                for i, e in enumerate(target.elts):
                    if i == stars[0]:
                        self.assign_target(e.value, TList(elem), scope, node)  # type: ignore[attr-defined]
                    else:
                        self.assign_target(e, elem, scope, node)
                return
            if isinstance(t, TTuple):
                if len(t.elems) != n:
                    raise CompileError(
                        f"tuple unpacking count mismatch ({n} targets for {len(t.elems)} values)",
                        target.lineno,
                    )
                for e, et in zip(target.elts, t.elems):
                    self.assign_target(e, et, scope, node)
            elif isinstance(t, (TList, TVTuple, TIter)):
                for e in target.elts:
                    self.assign_target(e, t.elem, scope, node)
            elif isinstance(t, TOpaque) and t.name == "file":
                for e in target.elts:
                    self.assign_target(
                        e, STR, scope, node
                    )  # a file expands to a list of lines
            elif t == BOTTOM:
                for e in target.elts:
                    self.assign_target(e, BOTTOM, scope, node)
            elif (
                isinstance(t, TClass)
                and (fields := self.classes[t.name].nt_fields) is not None
            ):
                ci = self.classes[t.name]
                if len(fields) != n:
                    raise CompileError(
                        f"namedtuple unpacking count mismatch ({n} targets for {len(fields)} values)",
                        target.lineno,
                    )
                for e, fname in zip(target.elts, fields):
                    self.assign_target(e, ci.fields[fname].ty, scope, node)
            else:
                raise CompileError(f"{t} cannot be unpacked", target.lineno)
        elif isinstance(target, ast.Attribute):
            path = self.native_path(target, scope)
            if path is not None and path in STREAM_SLOTS:
                slot = STREAM_SLOTS[path]
                if not is_text_stream_type(t) and not self.is_user_text_stream(
                    t, slot, node
                ):
                    raise CompileError(
                        "Standard streams must be text streams or None",
                        target.lineno,
                    )
                return
            self.assign_attr(target, t, scope, node)
        elif isinstance(target, ast.Subscript):
            if isinstance(target.slice, ast.Slice):
                sl = target.slice
                for part in (sl.lower, sl.upper, sl.step):
                    if part is not None:
                        self.expect_int(self.ty(part, scope), part)
                bt = self.tyv(target.value, scope)
                if bt == MEMORYVIEW:
                    return
                if bt != BOTTOM and not isinstance(bt, TList):
                    raise CompileError(
                        f"slice assignment to {bt} is supported only for lists",
                        target.lineno,
                    )
                vt = value_type(t)
                lv = None if vt == BOTTOM else self.as_list_type(vt)
                if vt != BOTTOM and lv is None:
                    raise CompileError(
                        f"the value assigned to a slice must be iterable ({vt})",
                        target.lineno,
                    )
                if lv is not None:
                    if bt == BOTTOM and self.defer_pending():
                        return
                    self.refine(
                        target.value,
                        self.like_list(self.tyv(target.value, scope), lv.elem),
                        scope,
                    )
                return
            bt = self.tyv(target.value, scope)
            it_raw = self.ty(target.slice, scope)  # dict keys stay Optional
            it = value_type(it_raw)
            if bt == MEMORYVIEW:
                return
            if isinstance(bt, TClass):
                self.class_setitem(bt, it, t, node)
                return
            if isinstance(bt, TDict):
                self.refine(target.value, TDict(it_raw, t), scope)
                return
            if bt == BOTTOM and self.defer_pending():
                # The container kind is not decided yet; defer instead of assuming a list.
                return
            self.expect_int(it, target.slice, "index")
            if bt == STR:
                raise CompileError("str is immutable", target.lineno)
            if bt != BOTTOM and not isinstance(bt, (TList, TDeque)):
                raise CompileError(
                    f"item assignment to {bt} is not supported", target.lineno
                )
            self.refine(
                target.value,
                TDeque(t) if isinstance(bt, TDeque) else self.like_list(bt, t),
                scope,
            )
        else:
            raise unsupported(target, "assignment target")

    def declare_targets(self, target: ast.expr, scope: Scope) -> None:
        for n in target_names(target):
            if n not in scope.vars:
                v = Var(n, "comp")
                # Give comprehension variables unique C++ names, so the first iterable (referring to the outer variable)
                # and conditions do not hide same-named outer variables (e.g. [m for m in range(m)]).
                self.comp_counter += 1
                v.cname = f"{n}_c{self.comp_counter}"
                scope.vars[n] = v

    # ------------------------------------------------------------ statements
    def stmts(self, body: list[ast.stmt], scope: Scope) -> None:
        for s in body:
            self.stmt(s, scope)

    def stmt(self, s: ast.stmt, scope: Scope) -> None:
        if (
            isinstance(s, ast.Assign)
            and (class_name := getattr(s, "narrow_class_else", None))
            is not None
        ):
            raw = self.ty(s.value, scope)
            narrow = self.nullable_class_else_type(raw, class_name)
            if narrow is not None:
                self.union_narrow[id(s.value)] = (
                    raw,
                    narrow,
                    f"class_else:{class_name}",
                )
        if self.union_seen and isinstance(s, (ast.Assign, ast.AugAssign)):
            if (
                self.union_store_dispatch(s, scope) is not None
            ):  # item assignment to a union is typed per arm
                return
        if isinstance(s, ast.Assign) and getattr(s, "narrow", None) is not None:
            self.narrow_assign(s, scope)
        try:
            m = getattr(self, "st_" + type(s).__name__, None)
            if m is None:
                raise unsupported(s, "statement")
            m(s, scope)
        except JoinError as e:
            raise CompileError(
                f"type conflict: {e}", getattr(s, "lineno", None)
            )

    def st_Expr(self, s: ast.Expr, scope: Scope) -> None:
        if isinstance(s.value, ast.Constant):
            return  # docstrings, etc.
        if isinstance(s.value, (ast.Yield, ast.YieldFrom)):
            self.yield_stmt(s.value, scope)
            return
        self.ty(s.value, scope, as_stmt=True)

    def yield_stmt(self, y: ast.Yield | ast.YieldFrom, scope: Scope) -> None:
        """Yield and yield from (statement form only). Join the value type into the generator element type."""
        fi = self.cur_func
        if fi is None or not fi.is_gen:
            raise CompileError("yield outside a function", y.lineno)
        if isinstance(y, ast.YieldFrom):
            t = self.iter_elem(y.value, scope)
        else:
            t = NONE if y.value is None else self.ty(y.value, scope)
        if self.final:
            return
        assert isinstance(fi.ret, TIter)
        new = self.widen(
            fi.ret.elem,
            t,
            y,
            f"yield of {fi.name}",
            f"yielded value type conflict for {fi.name}",
        )
        if new != fi.ret.elem:
            fi.ret = TIter(new)

    def ty_Yield(self, e: ast.Yield, scope: Scope) -> Type:
        self.yield_stmt(e, scope)
        fi = self.cur_func
        return (
            fi.ret.elem
            if fi is not None and isinstance(fi.ret, TIter)
            else BOTTOM
        )  # type: ignore[union-attr]

    def ty_YieldFrom(self, e: ast.YieldFrom, scope: Scope) -> Type:
        self.yield_stmt(e, scope)
        return (
            NONE  # the delegated generator returns no value in this transpiler
        )

    def st_Pass(self, s, scope) -> None:
        pass

    def st_FunctionDef(self, s, scope) -> None:
        pass  # a nested function body is handled when that function is analyzed on call

    def st_Nonlocal(self, s, scope) -> None:
        pass

    def st_Break(self, s, scope) -> None:
        pass

    def st_Continue(self, s, scope) -> None:
        pass

    def st_Global(self, s, scope) -> None:
        pass

    def st_Assign(self, s: ast.Assign, scope: Scope) -> None:
        if len(s.targets) == 1 and isinstance(s.targets[0], ast.Attribute):
            target = s.targets[0]
            cls = self.class_of_scope(scope)
            path = self.native_path(s.value, scope)
            if (
                cls is not None
                and isinstance(target.value, ast.Name)
                and target.value.id == "self"
                and (cls, target.attr) in self.module_fields
                and path not in MODULE_PATHS
            ):
                raise CompileError(
                    f"module alias field {target.attr} is reassigned",
                    target.lineno,
                )
            if (
                cls is not None
                and isinstance(target.value, ast.Name)
                and target.value.id == "self"
                and path in MODULE_PATHS
            ):
                self.module_fields[(cls, target.attr)] = path
                return
        hint = self.facts.generic_container_hints.get(id(s))
        if hint is not None:
            for target in s.targets:
                if isinstance(target, ast.Name):
                    v = self.var_of(target, scope, store=True)
                    if v is not None and v.ann is None:
                        v.ann = self.ann_to_type(hint)
        escapes = scope.kind != "module" and any(
            isinstance(target, ast.Name)
            and (
                target.id in scope.global_names
                or target.id in scope.nonlocal_names
            )
            for target in s.targets
        )
        if len(s.targets) == 1 and isinstance(s.targets[0], ast.Attribute):
            s.value = self.rewrite_bound_method(s.value, scope)
            escapes = True
        if escapes:  # the lambda outlives this frame (a module or enclosing frame owns it)
            for node in ast.walk(s.value):
                if isinstance(node, ast.Lambda):
                    node._py_escape = True  # type: ignore[attr-defined]
        t = self.ty(s.value, scope)
        for target in s.targets:
            self.assign_target(target, t, scope, s)
            self.alias_back(s.value, target, t, scope)
        self.share_targets(s.value, s.targets, scope)

    def target_type(self, target: ast.expr, scope: Scope) -> Type | None:
        if isinstance(target, ast.Name):
            v = self.var_of(target, scope, store=True)
            return None if v is None else v.ty
        if isinstance(target, ast.Attribute):
            v = self.field_var(target, scope)
            return None if v is None else v.ty
        return None

    def share_targets(
        self, value: ast.expr, targets: list[ast.expr], scope: Scope
    ) -> None:
        """Targets of a chained assignment share one container and its type."""
        if self.final or len(targets) < 2:
            return
        common = BOTTOM
        try:
            for target in targets:
                ty = self.target_type(target, scope)
                # Share the container's element type, not a target's other
                # possible bindings (e.g. a string in a different branch).
                if ty is None or not is_shared_ref(unopt(ty)):
                    return
                common = join(common, unopt(ty), elem_union=True)
        except JoinError:
            return
        for target in targets:
            self.refine(target, common, scope)
        self.refine(value, common, scope)

    def rewrite_bound_method(self, e: ast.expr, scope: Scope) -> ast.expr:
        """Turn a method bound to an instance into an equivalent lambda."""
        if isinstance(e, ast.IfExp):
            e.body = self.rewrite_bound_method(e.body, scope)
            e.orelse = self.rewrite_bound_method(e.orelse, scope)
            return e
        if not isinstance(e, ast.Attribute):
            return e
        if self.native_path(e, scope) is not None:
            return e
        recv = self.ty(e.value, scope)
        params: list[str] | None = None
        anns: list[ast.expr | None] = []
        arg_types: list[Type | None] = []
        if isinstance(recv, TClass):
            ci = self.classes.get(recv.name)
            fi = ci.methods.get(e.attr) if ci is not None else None
            if fi is not None:
                params = [p.name for p in fi.params[1:]]
                anns = [a.annotation for a in fi.node.args.args[1:]]
                arg_types = [None] * len(params)
        elif isinstance(recv, TOpaque):
            spec = LIBS.methods.get((recv, e.attr))
            if spec is not None:
                params = [p.name for p in spec.params]
                anns = [None] * len(params)
                arg_types = [self.kind_type(p.kind) for p in spec.params]
        if params is None:
            return e
        args = []
        for name, ann, at in zip(params, anns, arg_types):
            arg = ast.arg(arg=name, annotation=ann)
            if at is not None:
                arg._py_type = at  # type: ignore[attr-defined]
            args.append(arg)
        call = ast.Call(
            func=ast.copy_location(
                ast.Attribute(value=e.value, attr=e.attr, ctx=ast.Load()), e
            ),
            args=[ast.Name(id=name, ctx=ast.Load()) for name in params],
            keywords=[],
        )
        lam = ast.Lambda(
            args=ast.arguments(
                posonlyargs=[],
                args=args,
                vararg=None,
                kwonlyargs=[],
                kw_defaults=[],
                kwarg=None,
                defaults=[],
            ),
            body=ast.copy_location(call, e),
        )
        lam._py_escape = True  # type: ignore[attr-defined]
        return ast.copy_location(lam, e)

    @staticmethod
    def kind_type(kind) -> Type | None:
        return {
            "int": INT,
            "str": STR,
            "bytes": BYTES,
            "bool": BOOL,
            "float": FLOAT,
            "complex": COMPLEX,
        }.get(kind.name)

    def st_AnnAssign(self, s: ast.AnnAssign, scope: Scope) -> None:
        at = self.ann_to_type(s.annotation)
        if isinstance(s.target, ast.Name):
            v = self.var_of(s.target, scope, store=True)
            if v is not None:
                v.ann = at
        if s.value is not None:
            if (
                scope.kind != "module"
                and isinstance(s.target, ast.Name)
                and (
                    s.target.id in scope.global_names
                    or s.target.id in scope.nonlocal_names
                )
            ):
                for node in ast.walk(s.value):
                    if isinstance(node, ast.Lambda):
                        node._py_escape = True  # type: ignore[attr-defined]
            t = self.ty(s.value, scope)
            self.assign_target(s.target, t, scope, s)
            self.alias_back(s.value, s.target, t, scope)

    @classmethod
    def pure_expr(cls, e: ast.expr) -> bool:
        """An expression with no side effects that yields the same value twice (names, constants, attribute chains, and their arithmetic/subscripts)."""
        if isinstance(e, (ast.Name, ast.Constant)):
            return True
        if isinstance(e, ast.Attribute):
            return cls.pure_expr(e.value)
        if isinstance(e, ast.BinOp):
            return cls.pure_expr(e.left) and cls.pure_expr(e.right)
        if isinstance(e, ast.UnaryOp):
            return cls.pure_expr(e.operand)
        if isinstance(e, ast.Subscript) and not isinstance(e.slice, ast.Slice):
            return cls.pure_expr(e.value) and cls.pure_expr(e.slice)
        return False

    def union_chain(self, e: ast.Compare, scope: Scope) -> ast.expr | None:
        operands = [e.left] + list(e.comparators)
        if not any(
            isinstance(unopt(self.ty(c, scope)), TUnion) for c in operands
        ):
            return None
        if not all(self.pure_expr(c) for c in operands[1:-1]):
            raise CompileError(
                "in a chained comparison involving a union, intermediate operands must be side-effect-free expressions",
                e.lineno,
            )
        low = self.chain_lowered.get(id(e))
        if low is None:
            parts: list[ast.expr] = [
                ast.copy_location(
                    ast.Compare(
                        left=operands[i],
                        ops=[e.ops[i]],
                        comparators=[operands[i + 1]],
                    ),
                    e,
                )
                for i in range(len(e.ops))
            ]
            low = ast.copy_location(ast.BoolOp(op=ast.And(), values=parts), e)
            self.chain_lowered[id(e)] = low
        return low

    @classmethod
    def pure_target(cls, t: ast.expr) -> bool:
        return cls.pure_expr(t)

    def st_AugAssign(self, s: ast.AugAssign, scope: Scope) -> None:
        lt = self.ty(s.target, scope)
        rt = self.ty(s.value, scope)
        if isinstance(unopt(lt), TUnion) or isinstance(
            unopt(rt), TUnion
        ):  # union operand: rewrite `x op= y` as `x = x op y` and type per arm
            if not self.pure_target(s.target):
                raise CompileError(
                    "augmented assignment to a union value supports only variables, attributes, and subscriptions (side-effect-free expressions)",
                    s.lineno,
                )
            memo: dict = {}
            load = copy.deepcopy(
                s.target, memo
            )  # evaluating twice is safe because the target has no side effects
            self.copy_webs(
                memo, load
            )  # the cloned name refers to the same variable as the original (after splitting)
            for n in ast.walk(load):
                if isinstance(
                    n,
                    (
                        ast.Name,
                        ast.Attribute,
                        ast.Subscript,
                        ast.Starred,
                        ast.List,
                        ast.Tuple,
                    ),
                ):
                    n.ctx = ast.Load()
            node = ast.copy_location(
                ast.Assign(
                    targets=[s.target],
                    value=ast.copy_location(
                        ast.BinOp(left=load, op=s.op, right=s.value), s
                    ),
                ),
                s,
            )
            self.aug_extend[id(s)] = node  # codegen emits the same statement
            self.stmt(node, scope)
            return
        if (
            isinstance(s.op, ast.Add)
            and isinstance(unopt(lt), TList)
            and not isinstance(unopt(lt), TArray)
            and rt != BOTTOM
            and not isinstance(unopt(rt), TList)
            and self.as_list_type(rt) is not None
        ):
            # list += iterable (tuple, str, set, dict, etc.) is the same as extend
            call = ast.copy_location(
                ast.Call(
                    func=ast.copy_location(
                        ast.Attribute(
                            value=s.target, attr="extend", ctx=ast.Load()
                        ),
                        s,
                    ),
                    args=[s.value],
                    keywords=[],
                ),
                s,
            )
            node = ast.copy_location(ast.Expr(value=call), s)
            self.aug_extend[id(s)] = node
            self.stmt(node, scope)
            return
        t = (
            self.class_inplace(s.op, lt, rt, s)
            if isinstance(lt, TClass)
            else None
        )
        if t is None:
            t = self.binop_ty(s.op, lt, rt, s)
        if self.final:
            self.aug_results[s] = t
        self.assign_target(s.target, t, scope, s)

    # ---- statically decided conditions ----
    NEVER_NONE = (TList, TDict, TSet, TDeque, TTuple, TVTuple)
    PENDING = "pending"  # record_static_cond result: wait for the type before analyzing branches

    def record_static_cond(
        self, node: ast.AST, test: ast.expr, scope: Scope
    ) -> bool | Literal["pending"] | None:
        """If an if/conditional condition is statically decided, its result (untaken sides are neither checked nor emitted), or None."""
        self.pending_cond = False
        r = self.static_truth(test, scope)
        if r is None:
            self.static_conds.pop(id(node), None)
            if self.pending_cond and not self.open_pending:
                self.had_pending = True
                return self.PENDING  # condition type undecided: analyze neither branch until the taken side is known
        else:
            self.static_conds[id(node)] = r
        return r

    def static_truth(self, test: ast.expr, scope: Scope) -> bool | None:
        """The truth value of test if types alone decide it, or None (undecidable or side effects cannot be removed).

        Targets: `x is None` / `x is not None` / `x == None` / `x != None` (x is always None or can never be None), `if x:` (x is always None),
        isinstance(x, type) and type(x) == type (when x's type is known to match or not match the name), and combinations with not, and, or.
        x must be a name or an attribute chain (so skipping evaluation removes no side effects).
        """
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            r = self.static_truth(test.operand, scope)
            return None if r is None else not r
        if isinstance(test, ast.BoolOp):
            decisive = isinstance(
                test.op, ast.Or
            )  # or is decided by True, and by False
            pure_before = True
            all_known = True
            for v in test.values:
                r = self.static_truth(v, scope)
                if r is decisive and pure_before:
                    return decisive
                if r is None:
                    all_known = False
                    if not self.is_pure_ref(v):
                        pure_before = False
            return (not decisive) if all_known else None
        if (
            isinstance(test, ast.Compare)
            and len(test.ops) == 1
            and isinstance(test.comparators[0], ast.Constant)
            and test.comparators[0].value is None
            and isinstance(test.ops[0], (ast.Is, ast.IsNot, ast.Eq, ast.NotEq))
            and self.is_pure_ref(test.left)
        ):
            t = self.ty(test.left, scope)
            if not is_complete(
                t
            ):  # part of the type is undecided: another flow may add None
                self.pending_cond = True
                return None
            if t == NONE:
                is_none = True
            elif t in (INT, FLOAT, BOOL, STR, BYTES) or isinstance(
                t, self.NEVER_NONE
            ):
                is_none = False
            else:
                return None
            return (
                is_none
                if isinstance(test.ops[0], (ast.Is, ast.Eq))
                else not is_none
            )
        if (
            isinstance(test, ast.Call)
            and isinstance(test.func, ast.Name)
            and len(test.args) == 2
            and not test.keywords
            and self.is_pure_ref(test.args[0])
            and test.func.id in ("isinstance", "__type_is")
            and self.var_of(test.func, scope) is None
            and test.func.id not in self.funcs
        ):
            return self.static_type_test(test, scope)
        if self.is_pure_ref(test) and not isinstance(test, ast.Constant):
            tt = self.ty(test, scope)
            if tt == NONE:  # None is false
                return False
            if not is_complete(tt):
                self.pending_cond = True
        return None

    def static_type_test(self, call: ast.Call, scope: Scope) -> bool | None:
        raw = self.ty(call.args[0], scope)
        st = unopt(raw)
        if not is_complete(st):
            self.pending_cond = True
            return None
        assert isinstance(call.func, ast.Name)
        exact = (
            call.func.id == "__type_is"
        )  # type(x) is T: exact match (bool is not int)
        try:
            specs = self.isinstance_specs(call.args[1], scope, call)
        except CompileError:
            return None
        if isinstance(
            st, TUnion
        ):  # union: decided if all arms agree; otherwise decided by the runtime arm
            tests = self.union_type_tests(st, specs, exact)
            if any(r is None for r in tests) and not isinstance(raw, TOpt):
                return None
            if isinstance(raw, TOpt):
                return False if all(r is False for r in tests) else None
            return (
                True
                if all(r is True for r in tests)
                else False
                if all(r is False for r in tests)
                else None
            )
        return self.type_test(st, raw, specs, exact)

    def st_If(self, s: ast.If, scope: Scope) -> None:
        if is_main_guard(s):
            self.stmts(s.body, scope)
            return
        self.cond_ty(s.test, scope)
        self.narrow_nullable_class_else(s, scope)
        self.narrow_branches(s, scope)
        live = self.record_static_cond(s, s.test, scope)
        if live == self.PENDING:
            return
        if live is not False:
            self.stmts(s.body, scope)
        if live is not True:
            self.stmts(s.orelse, scope)

    NARROW_FORBIDDEN = (
        ast.FunctionDef,
        ast.AsyncFunctionDef,
        ast.ClassDef,
        ast.Lambda,
        ast.Global,
        ast.Nonlocal,
        ast.NamedExpr,
        ast.Delete,
        ast.Match,
    )

    def nullable_class_else_type(self, raw: Type, cls: str) -> Type | None:
        inner = unopt(raw)
        arms = inner.arms if isinstance(inner, TUnion) else (inner,)
        if not any(
            isinstance(a, TClass) and a.name == cls and a.nullable for a in arms
        ):
            return None
        result: Type = NONE if isinstance(raw, TOpt) else BOTTOM
        for arm in arms:
            if isinstance(arm, TClass) and arm.name == cls:
                if not arm.nullable:
                    continue
                arm = NONE
            result = arm if result == BOTTOM else union_merge(result, arm)
        return result

    def narrow_nullable_class_else(self, stmt: ast.If, scope: Scope) -> None:
        test = stmt.test
        if not (
            scope.kind in ("module", "func")
            and stmt.orelse
            and isinstance(test, ast.Call)
            and isinstance(test.func, ast.Name)
            and test.func.id == "__type_is"
            and len(test.args) == 2
            and not test.keywords
            and isinstance(test.args[0], ast.Name)
            and isinstance(test.args[1], ast.Name)
        ):
            return
        name, cls = test.args[0].id, test.args[1].id
        info = self.classes.get(cls)
        if (
            info is None
            or info.children
            or self.var_of(test.args[0], scope) is None
        ):
            return
        if any(
            name in n.names
            for n in ast.walk(self.tree)
            if isinstance(n, (ast.Global, ast.Nonlocal))
        ):
            return
        if (
            self.nullable_class_else_type(self.ty(test.args[0], scope), cls)
            is None
        ):
            return
        branch = stmt.orelse
        if getattr(branch[0], "narrow_class_else", None) is not None:
            return
        nodes = [n for st in branch for n in ast.walk(st)]
        if any(isinstance(n, self.NARROW_FORBIDDEN) for n in nodes):
            return
        uses = [n for n in nodes if isinstance(n, ast.Name) and n.id == name]
        if not uses or any(not isinstance(n.ctx, ast.Load) for n in uses):
            return
        new = f"__n{self.union_counter}"
        self.union_counter += 1
        scope.vars[new] = Var(
            new, "global" if scope.kind == "module" else "local"
        )
        for n in uses:
            n.id = new
            self.load_var.pop(id(n), None)
        assign = ast.Assign(
            targets=[ast.Name(id=new, ctx=ast.Store())],
            value=ast.Name(id=name, ctx=ast.Load()),
        )
        ast.copy_location(assign, branch[0])
        ast.fix_missing_locations(assign)
        assign.narrow_class_else = cls  # type: ignore[attr-defined]
        branch.insert(0, assign)

    def narrow_branches(self, s: ast.If, scope: Scope) -> None:
        """Narrow a union variable when an isinstance branch selects one arm.

        Place `__nK = x` at the start of that branch (extracting the arm) and rewrite reads of x in the branch to `__nK`.
        """
        if not self.union_seen or scope.kind not in ("module", "func"):
            return
        test, neg = s.test, False
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            test, neg = test.operand, True
        if not (
            isinstance(test, ast.Call)
            and isinstance(test.func, ast.Name)
            and test.func.id in ("isinstance", "__type_is")
            and len(test.args) == 2
            and not test.keywords
            and isinstance(test.args[0], ast.Name)
            and self.var_of(test.func, scope) is None
            and test.func.id not in self.funcs
        ):
            return
        name = test.args[0].id
        if self.var_of(test.args[0], scope) is None:
            return
        raw = self.ty(test.args[0], scope)
        if not isinstance(raw, TUnion):
            return
        try:
            specs = self.isinstance_specs(test.args[1], scope, test)
        except CompileError:
            return
        exact = test.func.id == "__type_is"
        tests = self.union_type_tests(raw, specs, exact)
        if any(r is None for r in tests):
            return
        if not hasattr(self, "declared_global"):
            self.declared_global = {
                n
                for x in ast.walk(self.tree)
                if isinstance(x, (ast.Global, ast.Nonlocal))
                for n in x.names
            }
        if name in self.declared_global:
            return
        for branch, want in ((s.body, not neg), (s.orelse, neg)):
            if not branch or getattr(branch[0], "narrow", None) is not None:
                continue
            if sum(1 for r in tests if r is want) != 1:
                continue
            nodes = [n for st in branch for n in ast.walk(st)]
            if any(isinstance(n, self.NARROW_FORBIDDEN) for n in nodes):
                continue
            uses = [
                n for n in nodes if isinstance(n, ast.Name) and n.id == name
            ]
            if any(not isinstance(n.ctx, ast.Load) for n in uses):
                # Narrow reads up to the first simple assignment. Later reads use
                # the merged variable, which may hold the newly assigned value.
                first_write = next(
                    (
                        i
                        for i, st in enumerate(branch)
                        if any(
                            isinstance(n, ast.Name)
                            and n.id == name
                            and not isinstance(n.ctx, ast.Load)
                            for n in ast.walk(st)
                        )
                    ),
                    None,
                )
                if first_write is None:
                    continue
                first = branch[first_write]
                if not (
                    isinstance(first, ast.Assign)
                    and len(first.targets) == 1
                    and isinstance(first.targets[0], ast.Name)
                    and first.targets[0].id == name
                ):
                    continue
                before = [*branch[:first_write], first.value]
                uses = [
                    n
                    for st in before
                    for n in ast.walk(st)
                    if isinstance(n, ast.Name)
                    and n.id == name
                    and isinstance(n.ctx, ast.Load)
                ]
            if (
                not uses
                or any(
                    isinstance(n, ast.ExceptHandler) and n.name == name
                    for n in nodes
                )
                or any(
                    isinstance(n, ast.alias) and (n.asname or n.name) == name
                    for n in nodes
                )
            ):
                continue
            new = f"__n{self.union_counter}"
            self.union_counter += 1
            scope.vars[new] = Var(
                new, "global" if scope.kind == "module" else "local"
            )
            for n in uses:
                n.id = new
                self.load_var.pop(id(n), None)
            asg = ast.Assign(
                targets=[ast.Name(id=new, ctx=ast.Store())],
                value=ast.Name(id=name, ctx=ast.Load()),
            )
            ast.copy_location(asg, branch[0])
            ast.fix_missing_locations(asg)
            asg.narrow = (test.args[1], exact, want)  # type: ignore[attr-defined]
            branch.insert(0, asg)

    def narrow_assign(self, s: ast.Assign, scope: Scope) -> None:
        """An assignment placed by narrow_branches: if exactly one arm matches, extract the value as that arm."""
        spec, exact, want = s.narrow  # type: ignore[attr-defined]
        self.union_narrow.pop(id(s.value), None)
        raw = self.ty(s.value, scope)
        if isinstance(raw, TUnion):
            try:
                tests = self.union_type_tests(
                    raw, self.isinstance_specs(spec, scope, s), exact
                )
            except CompileError:
                tests = []
            picks = [i for i, r in enumerate(tests) if r is want]
            if len(picks) == 1 and None not in tests:
                self.union_narrow[id(s.value)] = (
                    raw,
                    raw.arms[picks[0]],
                    f"pick{picks[0]}",
                )

    def st_While(self, s: ast.While, scope: Scope) -> None:
        self.cond_ty(s.test, scope)
        self.stmts(s.body, scope)
        self.stmts(s.orelse, scope)

    def st_For(self, s: ast.For, scope: Scope) -> None:
        et = self.iter_elem(s.iter, scope)
        if (
            isinstance(unopt(et), TUnion)
            and isinstance(s.target, (ast.Tuple, ast.List))
            and scope.kind in ("module", "func")
        ):
            # Union elements: rewrite `for a, b in xs:` as `for __fe in xs: a, b = __fe` and unpack per arm in the assignment
            name = f"__fe{self.union_counter}"
            self.union_counter += 1
            scope.vars[name] = Var(
                name, "global" if scope.kind == "module" else "local"
            )
            unpack = ast.Assign(
                targets=[s.target], value=ast.Name(id=name, ctx=ast.Load())
            )
            ast.copy_location(unpack, s)
            ast.fix_missing_locations(unpack)
            s.target = ast.copy_location(ast.Name(id=name, ctx=ast.Store()), s)
            s.body.insert(0, unpack)
        self.assign_target(s.target, et, scope, s)
        self.stmts(s.body, scope)
        if (
            not self.final
            and isinstance(s.target, ast.Name)
            and is_shared_ref(et)
        ):
            v = self.var_of(s.target, scope, store=True)
            if v is not None and v.ty != et:
                seq = self.ty(s.iter, scope)
                if isinstance(seq, TList):
                    self.refine_shared(s.iter, seq, TList(v.ty), scope)
                elif isinstance(seq, TDeque):
                    self.refine_shared(s.iter, seq, TDeque(v.ty), scope)
        self.stmts(s.orelse, scope)

    def st_Return(self, s: ast.Return, scope: Scope) -> None:
        fi = self.cur_func
        if fi is None:
            raise CompileError("return outside a function", s.lineno)
        if s.value is None:
            if fi.has_value_return and not self.final:
                self.join_none_ret(
                    fi, s
                )  # a bare return in a value-returning function returns None
            return
        t = self.ty(s.value, scope)
        if self.final:
            return
        fi.ret_raw = self.widen(
            fi.ret_raw,
            t,
            s,
            f"return value of {fi.name}",
            f"return type conflict for {fi.name}",
        )
        # Returned list/dict/set are references, so when the return type widens, propagate it to the returned variable
        if is_shared_ref(fi.ret):
            self.refine(s.value, fi.ret, scope)

    def join_none_ret(self, fi: FuncInfo, node: ast.AST) -> None:
        fi.ret_raw = self.widen(
            fi.ret_raw,
            NONE,
            node,
            f"return value of {fi.name}",
            f"return type conflict for {fi.name}",
        )

    def alias_back(
        self, value: ast.expr, target: ast.expr, t: Type, scope: Scope
    ) -> None:
        """list/dict/set are references, so when the target variable type widens, propagate it back to the source."""
        if self.final:
            return
        if (
            isinstance(target, (ast.List, ast.Tuple))
            and isinstance(value, ast.Tuple)
            and isinstance(t, TTuple)
            and len(target.elts) == len(value.elts) == len(t.elems)
            and not any(isinstance(x, ast.Starred) for x in target.elts)
        ):
            for item, dest, part in zip(value.elts, target.elts, t.elems):
                if self.holds_reference(part):
                    self.alias_back(item, dest, part, scope)
            return
        if isinstance(t, TTuple) and isinstance(target, ast.Name):
            v = self.var_of(target, scope, store=True)
            if v is not None:
                self.refine_shared(value, t, v.ty, scope)
            return
        if not self.has_shared_ref(t):
            return
        if isinstance(target, ast.Subscript) and not isinstance(
            target.slice, ast.Slice
        ):
            base = self.ty(target.value, scope)
            if isinstance(base, TDict):
                self.refine_shared(value, t, base.val, scope)
            elif isinstance(base, (TList, TDeque)):
                self.refine_shared(value, t, base.elem, scope)
            return
        if isinstance(
            target, ast.Attribute
        ):  # self.items = items: when the attribute type widens, propagate it back to the source
            fv = self.field_var(target, scope)
            if fv is not None and fv.ty != t:
                self.refine(value, fv.ty, scope)
            return
        if not isinstance(target, ast.Name):
            return
        v = self.var_of(target, scope, store=True)
        if v is not None and v.ty != t:
            self.refine(value, v.ty, scope)

    def st_Delete(self, s: ast.Delete, scope: Scope) -> None:
        for t in s.targets:
            if isinstance(t, ast.Name):
                if self.var_of(t, scope) is None:
                    raise CompileError(f"name {t.id} is not defined", s.lineno)
                continue
            if not isinstance(t, ast.Subscript):
                raise CompileError(
                    "del supports only deleting dict or list items", s.lineno
                )
            bt = self.ty(t.value, scope)
            if isinstance(t.slice, ast.Slice):
                for part in (t.slice.lower, t.slice.upper, t.slice.step):
                    if part is not None:
                        self.expect_int(self.ty(part, scope), part)
                if bt != BOTTOM and not isinstance(bt, TList):
                    raise CompileError(
                        f"a slice of {bt} cannot be deleted", s.lineno
                    )
                continue
            it = self.ty(t.slice, scope)
            if isinstance(bt, TDict):
                continue
            if bt != BOTTOM and not isinstance(bt, TList):
                raise CompileError(f"items of {bt} cannot be deleted", s.lineno)
            self.expect_int(it, t.slice, "index")

    def st_Assert(self, s: ast.Assert, scope: Scope) -> None:
        self.cond_ty(s.test, scope)
        if s.msg is not None:
            self.ty(s.msg, scope)

    # ------------------------------------------------------------ expressions
    def name_type(self, e: ast.Name, scope: Scope) -> Type:
        v = self.var_of(e, scope)
        if v is not None:
            return v.ty
        path = self.native_path(e, scope)
        if path in LIBS.consts:
            return LIBS.consts[path][0]
        if qualified_builtin(path) in self.FUNC_BUILTINS:
            return TFunc(frozenset({FuncRef(e, scope)}))
        spec = LIBS.funcs.get(path or "")
        if spec is not None and spec.callable_type is not None:
            return spec.callable_type
        if e.id in self.classes:
            return CLASS_REF
        fi = self.func_of(e.id, scope)
        if fi is not None:  # use a def function as a value
            if fi.parent is not None:
                fi.escapes = True  # captured by value in codegen, so it stays valid after the enclosing function returns
            if not fi.called:
                fi.called = True
                self.mark_changed()
            return TFunc(
                frozenset({FuncRef(e, scope)}),
                tuple(p.ty for p in fi.params),
                fi.ret,
            )
        if (
            e.id in self.FUNC_BUILTINS
        ):  # argument count and types are decided at the call site
            if e.id == "range":
                return TRangeFunc()
            return TFunc(frozenset({FuncRef(e, scope)}))
        if e.id in BUILTINS or path is not None:
            raise CompileError(
                f"using function {e.id} as a value is not supported", e.lineno
            )
        raise CompileError(f"name {e.id} is not defined", e.lineno)

    def ty_Lambda(self, e: ast.Lambda, scope: Scope) -> Type:
        """Use a lambda as a value. Argument types are decided at call sites."""
        cs = self.lambda_scope(e, scope)
        for a in e.args.args:
            at = getattr(a, "_py_type", None)
            if at is None and a.annotation is not None:
                at = self.ann_to_type(a.annotation)
            if at is not None and a.arg in cs.vars:
                cs.vars[a.arg].raw = at
        if all(cs.vars[a.arg].ty != BOTTOM for a in e.args.args):
            self.ty(e.body, cs)
        return TFunc(
            frozenset({FuncRef(e, scope)}),
            tuple(cs.vars[a.arg].ty for a in e.args.args),
        )

    def ty(self, e: ast.expr, scope: Scope, as_stmt: bool = False) -> Type:
        if isinstance(e, ast.Name):
            placeholder_type = self.format_placeholder_types.get(e)
            if placeholder_type is not None:
                if self.final:
                    self.expr_types[id(e)] = placeholder_type
                return placeholder_type
        if self.union_seen and isinstance(e, ast.Compare) and len(e.ops) > 1:
            lowered = self.union_chain(
                e, scope
            )  # rewrite chained comparisons involving a union as comparisons joined by `and`
            if lowered is not None:
                t = self.ty(lowered, scope)
                if self.final:
                    self.expr_types[id(e)] = t
                return t
        ud = None
        if self.union_seen and isinstance(
            e,
            (
                ast.Call,
                ast.Subscript,
                ast.Attribute,
                ast.BinOp,
                ast.UnaryOp,
                ast.Compare,
            ),
        ):
            ud = self.union_dispatch(
                e, scope, as_stmt
            )  # type union operands per arm
        if ud is not None:
            t = ud.rtype
        else:
            m = getattr(self, "ty_" + type(e).__name__, None)
            if m is None:
                raise unsupported(e, "expression")
            if isinstance(e, ast.Call):
                t = m(e, scope, as_stmt)
            else:
                t = m(e, scope)
        n = self.union_narrow.get(id(e))
        if (
            n is not None and t == n[0]
        ):  # the use site decides the type (e.g. using a union value as int)
            t = n[1]
            if self.final:
                self.union_applied.add(id(e))
        if self.final:
            self.expr_types[id(e)] = t
        return t

    def narrow_union(
        self, e: ast.expr, t: Type, raw: Type, want: Type, what: str
    ) -> Type:
        """Use expression e of type t as the wanted type when t is raw (e.g. a union). Codegen checks and extracts it at runtime (what: use site)."""
        if t != raw:
            return t
        self.union_narrow[id(e)] = (raw, want, what)
        return want

    def cond_ty(self, e: ast.expr, scope: Scope) -> Type:
        """The type of an expression used as a condition (if, while, assert, conditional expression, comprehension if, operand of not).

        For and/or in a condition only truthiness is used, so operand types need not match.
        """
        if isinstance(e, ast.BoolOp):
            for v in e.values:
                self.cond_ty(v, scope)
            if self.final:
                self.expr_types[id(e)] = BOOL
            return BOOL
        return self.ty(e, scope)

    def tyv(self, e: ast.expr, scope: Scope, as_stmt: bool = False) -> Type:
        """The expression type. Optional values are used as non-None (checked at runtime), so use the inner type."""
        return value_type(self.ty(e, scope, as_stmt))

    def expect_int(self, t: Type, node: ast.AST, what: str = "int") -> None:
        t = value_type(t)
        if (
            isinstance(t, TUnion)
            and isinstance(node, ast.expr)
            and any(a in (INT, BOOL) for a in t.arms)
        ):
            self.union_narrow[id(node)] = (
                t,
                INT,
                what,
            )  # read the int arm as int (other arms raise TypeError at runtime)
            return
        if t not in (INT, BOOL, BOTTOM):
            raise CompileError(
                f"integer required, but got {t}", getattr(node, "lineno", None)
            )

    def ty_Constant(self, e: ast.Constant, scope: Scope) -> Type:
        v = e.value
        if isinstance(v, bool):
            return BOOL
        if isinstance(v, int):
            if abs(v) > INT64_MAX and not self.bigint:
                raise CompileError(
                    "integer literals beyond 64 bits are not supported",
                    e.lineno,
                )
            return INT
        if isinstance(v, float):
            return FLOAT
        if isinstance(v, complex):
            return COMPLEX
        if isinstance(v, str):
            return STR
        if isinstance(v, bytes):
            if any(c > 127 for c in v):
                raise CompileError(
                    "bytes literals support only ASCII", e.lineno
                )
            return BYTES
        if v is None:
            return NONE
        raise unsupported(e, "constant")

    def ty_NamedExpr(self, e: ast.NamedExpr, scope: Scope) -> Type:
        """`(x := value)`: assign value to x; the value itself is the expression value."""
        if not isinstance(e.target, ast.Name):
            raise CompileError(
                "the target of an assignment expression must be a name",
                e.lineno,
            )
        t = self.ty(e.value, scope)
        self.assign_target(e.target, t, scope, e)
        return t

    def ty_Name(self, e: ast.Name, scope: Scope) -> Type:
        return self.name_type(e, scope)

    def ty_JoinedStr(self, e: ast.JoinedStr, scope: Scope) -> Type:
        for v in e.values:
            if isinstance(v, ast.FormattedValue):
                t = self.text_of(v.value, scope, e.lineno)
                dynamic = self.has_nested_spec(v.format_spec)
                if dynamic:
                    assert v.format_spec is not None
                    self.ty(
                        v.format_spec, scope
                    )  # type the {n} in f"{x:0{n}b}"
                spec = (
                    "d" if dynamic else self.format_spec_text(v.format_spec)
                )  # with nesting the content is decided at runtime (non-empty)
                if (
                    spec
                    and v.conversion == -1
                    and value_type(t) not in (BOTTOM, INT, BOOL, FLOAT, STR)
                    and value_type(t) not in LIBS.formattable_types
                    and scalar_arms(value_type(t)) is None
                ):
                    raise CompileError(
                        f"{t} cannot be used with a format spec", e.lineno
                    )
        return STR

    def ty_UnaryOp(self, e: ast.UnaryOp, scope: Scope) -> Type:
        t = (
            self.cond_ty(e.operand, scope)
            if isinstance(e.op, ast.Not)
            else self.tyv(e.operand, scope)
        )
        if isinstance(e.op, ast.Not):
            return BOOL
        if isinstance(t, TClass):
            return self.class_unary(e.op, t, e)
        if t == BOTTOM:
            return BOTTOM
        if LIBS.is_opaque(t):
            sym = {ast.USub: "-", ast.UAdd: "+"}.get(type(e.op))
            if sym is not None and (sym, t) in LIBS.unaries:
                return LIBS.unaries[(sym, t)].returns
            raise CompileError(
                f"unary operation is not supported for {t}", e.lineno
            )
        if isinstance(e.op, (ast.USub, ast.UAdd)):
            if is_intlike(t):
                return INT
            if t == FLOAT:
                return FLOAT
            if isinstance(t, TDict) and t.kind == "counter":
                return t
        if isinstance(e.op, ast.Invert) and is_intlike(t):
            return INT
        raise CompileError(
            f"unary operation is not supported for {t}", e.lineno
        )

    def ty_BinOp(self, e: ast.BinOp, scope: Scope) -> Type:
        lt = self.ty(e.left, scope)
        rt = self.ty(e.right, scope)
        if (
            isinstance(e.op, ast.Pow)
            and is_intlike(lt)
            and is_intlike(rt)
            and is_negative_int_literal(e.right)
        ):
            return FLOAT  # Python returns a float for a negative exponent
        if (
            self.final
            and (lt == NONE or rt == NONE)
            and not (isinstance(e.op, ast.Mod) and lt == STR)
        ):
            other = rt if lt == NONE else lt
            if (
                other != BOTTOM
                and not isinstance(unopt(other), (TClass, TUnion))
                and not LIBS.involves(lt, rt)
            ):
                self.none_binops[id(e)] = self.none_operand_error(
                    e.op, lt, rt
                )  # None cannot be an arithmetic operand: runtime TypeError
                return BOTTOM
        if isinstance(e.op, ast.Mod) and lt == STR:
            if not (
                isinstance(e.left, ast.Constant)
                and isinstance(e.left.value, str)
            ):
                raise CompileError(
                    "% formatting supports only a string literal on the left side",
                    e.lineno,
                )
            return self.percent_format(e, scope, rt)
        return self.binop_ty(e.op, lt, rt, e)

    @staticmethod
    def none_operand_error(op: ast.operator, lt: Type, rt: Type) -> str:
        """The Python TypeError message for a binary operation with None as an operand."""
        from .unions import OP_SYMBOLS, py_type_name

        def seq(t: Type) -> bool:
            return unopt(t) in (STR, BYTES) or isinstance(
                unopt(t), (TList, TTuple, TVTuple)
            )

        ln, rn = py_type_name(lt), py_type_name(rt)
        if isinstance(op, ast.Mult) and (seq(lt) or seq(rt)):
            return f"can't multiply sequence by non-int of type '{rn if seq(lt) else ln}'"
        return f"unsupported operand type(s) for {OP_SYMBOLS.get(type(op), '?')}: '{ln}' and '{rn}'"

    def binop_ty(
        self, op: ast.operator, lt: Type, rt: Type, node: ast.AST
    ) -> Type:
        ln = getattr(node, "lineno", None)
        lt, rt = value_type(lt), value_type(rt)
        if lt == BOTTOM or rt == BOTTOM:
            return BOTTOM
        if (
            isinstance(lt, TUnion) or isinstance(rt, TUnion)
        ):  # ty() types union operands per arm (st_AugAssign rewrites augmented assignments)
            raise CompileError(
                f"operation {type(op).__name__} is not supported for {lt} and {rt} here",
                ln,
            )
        if LIBS.involves(lt, rt):  # library-type operation (libs registry)
            r = LIBS.binop_type(SYMBOLS.get(type(op), "?"), lt, rt)
            if r is None:
                raise CompileError(
                    f"operation {type(op).__name__} is not supported for {lt} and {rt}",
                    ln,
                )
            return r
        if isinstance(lt, TClass) or isinstance(rt, TClass):
            return self.class_binop(op, lt, rt, node)
        if (
            isinstance(op, ast.Add)
            and isinstance(lt, (TVTuple, TTuple))
            and isinstance(rt, (TVTuple, TTuple))
            and (isinstance(lt, TVTuple) or isinstance(rt, TVTuple))
        ):
            elems = [
                t.elem if isinstance(t, TVTuple) else None for t in (lt, rt)
            ]
            fixed = [
                x for t in (lt, rt) if isinstance(t, TTuple) for x in t.elems
            ]
            r = BOTTOM
            try:
                for x in [e for e in elems if e is not None] + fixed:
                    r = join(r, x, self.lossy_cb(node, "tuple concatenation"))
            except JoinError:
                raise CompileError(
                    f"tuple concatenation element types differ: {lt} and {rt}",
                    ln,
                )
            return TVTuple(r)
        if isinstance(op, ast.Mult) and (
            (isinstance(lt, (TVTuple, TTuple)) and rt in (INT, BOOL))
            or (isinstance(rt, (TVTuple, TTuple)) and lt in (INT, BOOL))
        ):
            t = lt if isinstance(lt, (TVTuple, TTuple)) else rt
            if isinstance(t, TVTuple):
                return t
            assert isinstance(t, TTuple)
            return TVTuple(union_of(*t.elems) if t.elems else INT)
        if isinstance(op, ast.Add) and lt == BYTES and rt == BYTES:
            return BYTES
        if isinstance(op, ast.Mult) and (
            (lt == BYTES and rt in (INT, BOOL))
            or (rt == BYTES and lt in (INT, BOOL))
        ):
            return BYTES
        if isinstance(op, ast.Add):
            if isinstance(lt, TArray) or isinstance(rt, TArray):
                if (
                    isinstance(lt, TArray)
                    and isinstance(rt, TArray)
                    and lt.code == rt.code
                ):
                    return TArray(
                        join(
                            lt.elem,
                            rt.elem,
                            self.lossy_cb(node, "array concatenation"),
                        ),
                        lt.code,
                    )
                raise CompileError(
                    f"{lt} and {rt} cannot be concatenated (arrays can be concatenated only with the same typecode)",
                    ln,
                )
            if isinstance(lt, TList) and isinstance(rt, TList):
                return TList(
                    self.concat_elem(
                        lt.elem, rt.elem, node, "list concatenation"
                    )
                )
            if isinstance(lt, TTuple) and isinstance(rt, TTuple):
                return TTuple(lt.elems + rt.elems)
            if lt == STR and rt == STR:
                return STR
        if isinstance(lt, TSet) and isinstance(rt, TSet):
            if isinstance(op, (ast.BitOr, ast.BitAnd, ast.Sub, ast.BitXor)):
                return TSet(
                    join(lt.elem, rt.elem, self.lossy_cb(node, "set operation"))
                )
        if (
            isinstance(lt, TDict)
            and isinstance(rt, TDict)
            and lt.kind == "counter"
            and rt.kind == "counter"
            and isinstance(op, (ast.Add, ast.Sub, ast.BitAnd, ast.BitOr))
        ):
            return TDict(
                join(lt.key, rt.key, self.lossy_cb(node, "Counter operation")),
                INT,
                "counter",
            )
        if isinstance(op, ast.Mult):
            if lt == STR and rt in (INT, BOOL):
                return STR
            if rt == STR and lt in (INT, BOOL):
                return STR
            if isinstance(lt, TList) and rt in (INT, BOOL):
                return lt
            if isinstance(rt, TList) and lt in (INT, BOOL):
                return rt
        if lt == BOTTOM or rt == BOTTOM:
            return BOTTOM
        if is_numeric(lt) and is_numeric(rt):
            both_int = is_intlike(lt) and is_intlike(rt)
            if isinstance(
                op, (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod, ast.Pow)
            ):
                return INT if both_int else FLOAT
            if isinstance(op, ast.Div):
                return FLOAT
            if isinstance(op, (ast.BitAnd, ast.BitOr, ast.BitXor)) and both_int:
                return BOOL if (lt == BOOL and rt == BOOL) else INT
            if isinstance(op, (ast.LShift, ast.RShift)) and both_int:
                return INT
        raise CompileError(
            f"operation {type(op).__name__} is not supported for {lt} and {rt}",
            ln,
        )

    def ty_BoolOp(self, e: ast.BoolOp, scope: Scope) -> Type:
        t = BOTTOM
        for v in e.values:
            vt = self.ty(v, scope)
            try:
                t = self.join_expr(t, vt, self.lossy_cb(e, "and/or"))
            except JoinError:
                raise CompileError(
                    f"and/or operands have incompatible types: {t} and {vt}",
                    e.lineno,
                )
        return t

    def ty_Compare(self, e: ast.Compare, scope: Scope) -> Type:
        identity = all(isinstance(op, (ast.Is, ast.IsNot)) for op in e.ops)

        def operand(node: ast.expr) -> Type:
            if identity:
                name = qualified_builtin(self.native_path(node, scope))
                if (
                    name is None
                    and isinstance(node, ast.Name)
                    and self.var_of(node, scope) is None
                    and node.id not in self.classes
                    and self.func_of(node.id, scope) is None
                ):
                    name = node.id
                if name in self.ISINSTANCE_BUILTINS:
                    if self.final:
                        self.builtin_class_refs[id(node)] = name
                        self.expr_types[id(node)] = CLASS_REF
                    return CLASS_REF
            return self.ty(node, scope)

        prev = operand(e.left)
        for op, c in zip(e.ops, e.comparators):
            ct = operand(c)
            left_t = prev
            union_membership = isinstance(op, (ast.In, ast.NotIn)) and (
                isinstance(unopt(left_t), TUnion)
                or isinstance(unopt(ct), TUnion)
            )
            if (
                (
                    isinstance(unopt(left_t), TUnion)
                    or isinstance(unopt(ct), TUnion)
                )
                and not isinstance(op, (ast.Eq, ast.NotEq, ast.Is, ast.IsNot))
                and not union_membership
            ):
                raise CompileError(
                    f"comparison {type(op).__name__} on a union value is not supported ({left_t} and {ct})",
                    e.lineno,
                )
            if isinstance(op, (ast.Is, ast.IsNot)):
                containers = isinstance(prev, (TList, TDict, TSet)) and type(
                    prev
                ) is type(ct)
                containers = containers or (
                    isinstance(prev, TClass) and isinstance(ct, TClass)
                )
                stream_identity = supports_text_stream_identity(prev, ct)
                class_identity = CLASS_REF in (unopt(prev), unopt(ct)) and all(
                    unopt(t) in (CLASS_REF, NONE, BOTTOM) for t in (prev, ct)
                )
                text_identity = unopt(prev) == unopt(ct) == STR
                bool_identity = unopt(prev) == unopt(ct) == BOOL
                int_identity = unopt(prev) == unopt(ct) == INT
                unresolved = not self.final and BOTTOM in (prev, ct)
                if not (
                    containers
                    or stream_identity
                    or class_identity
                    or text_identity
                    or bool_identity
                    or int_identity
                    or unresolved
                    or (isinstance(c, ast.Constant) and c.value is None)
                ):
                    raise CompileError(
                        "is supports only comparison with None or between lists, dicts, and sets",
                        e.lineno,
                    )
            if isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) and (
                (isinstance(prev, TVTuple) and isinstance(ct, TTuple))
                or (isinstance(prev, TTuple) and isinstance(ct, TVTuple))
            ):
                raise CompileError(
                    "ordering comparisons between variable-length tuples (e.g. permutations) and fixed-length tuples are not supported",
                    e.lineno,
                )
            if isinstance(op, (ast.In, ast.NotIn)) and isinstance(
                unopt(ct), TUnion
            ):
                for arm in union_arms(unopt(ct)):
                    if arm != BOTTOM:
                        self.class_compare(op, prev, arm, e)
            else:
                self.class_compare(op, prev, ct, e)
            if isinstance(op, (ast.Eq, ast.NotEq)) and {
                eq_family(unopt(prev)),
                eq_family(unopt(ct)),
            } == {"list", "set"}:
                # dict.keys() and items() are treated as lists; == with a set can be True in Python
                raise CompileError(
                    "comparison between a list and a set is not supported (it may be a comparison of dict.keys()/items() with a set)",
                    e.lineno,
                )
            prev = ct
            if isinstance(op, (ast.In, ast.NotIn)):
                if (
                    not isinstance(unopt(ct), TUnion)
                    and ct not in (BOTTOM, STR, BYTES)
                    and not isinstance(ct, (TList, TDict, TSet, TClass))
                    and self.as_list_type(ct) is None
                ):
                    raise CompileError(
                        f"in supports only lists, str, dicts, sets, and tuples with a uniform element type ({ct})",
                        e.lineno,
                    )
        return BOOL

    def has_union(self, t: Type) -> bool:
        """Whether type t contains a union (including inside elements)."""
        t = unopt(t)
        if isinstance(t, TUnion):
            return True
        if isinstance(t, (TList, TSet, TDeque, TVTuple, TIter)):
            return self.has_union(t.elem)
        if isinstance(t, TDict):
            return self.has_union(t.key) or self.has_union(t.val)
        if isinstance(t, TTuple):
            return any(self.has_union(x) for x in t.elems)
        return False

    UNION_ARMS = (
        TList,
        TTuple,
        TVTuple,
        TDict,
        TSet,
        TDeque,
        TClass,
        TUnion,
        TRange,
    )

    @classmethod
    def union_ok(cls, t: Type) -> bool:
        """Whether type t can be a union arm (scalars, list, tuple, dict, set, deque, range, and class instances)."""
        t = unopt(t)
        return (
            isinstance(t, cls.UNION_ARMS)
            or t in (INT, FLOAT, BOOL, STR, BYTES)
            or t in LIBS.union_types
        )

    def join_value_elem(self, a: Type, b: Type, on_lossy=None) -> Type:
        """Join of list-element/dict-value types. int and float become a union, not float (each element keeps its type)."""
        if {unopt(a), unopt(b)} == {INT, FLOAT}:
            self.union_seen = True
            result = union_of(INT, FLOAT)
            if isinstance(a, TOpt) or isinstance(b, TOpt):
                return opt_of(result)
            return result
        return self.join_expr(a, b, on_lossy)

    def concat_elem(self, a: Type, b: Type, node: ast.AST, label: str) -> Type:
        """Element type after list concatenation; keep int and float as a union."""
        on_lossy = self.lossy_cb(node, label)
        if {unopt(a), unopt(b)} == {INT, FLOAT} or (
            isinstance(unopt(a), (TTuple, TVTuple))
            and isinstance(unopt(b), (TTuple, TVTuple))
        ):
            return self.join_value_elem(a, b, on_lossy)
        return join(a, b, on_lossy)

    def join_expr(self, a: Type, b: Type, on_lossy=None) -> Type:
        """Join of two value types inside an expression (conditional expression, and/or, list elements).

        Tuples of different lengths combine into tuple[T, ...] (tuples are immutable). Other incompatible types become a union (any of several value types).
        """
        try:
            return join(a, b, on_lossy)
        except JoinError:
            if isinstance(unopt(a), (TTuple, TVTuple)) and isinstance(
                unopt(b), (TTuple, TVTuple)
            ):
                return join(a, b, on_lossy, elem_union=True)
            if self.union_ok(a) and self.union_ok(b):
                self.union_seen = True
                return join(a, b, on_lossy, union=True)
            raise

    def ty_IfExp(self, e: ast.IfExp, scope: Scope) -> Type:
        self.cond_ty(e.test, scope)
        live = self.record_static_cond(e, e.test, scope)
        if live == self.PENDING:
            return BOTTOM
        if live is True:
            return self.ty(e.body, scope)
        if live is False:
            return self.ty(e.orelse, scope)
        a = self.ty(e.body, scope)
        b = self.ty(e.orelse, scope)
        try:
            return self.join_value_elem(
                a, b, self.lossy_cb(e, "conditional expression")
            )
        except JoinError:
            raise CompileError(
                f"conditional expression branches have incompatible types: {a} and {b}",
                e.lineno,
            )

    def ty_List(self, e: ast.List, scope: Scope) -> Type:
        t = BOTTOM
        incomplete: list[tuple[ast.expr, TUnion]] = []
        for x in e.elts:
            if isinstance(x, ast.Starred):
                st = self.ty(x.value, scope)
                lv = None if st == BOTTOM else self.as_list_type(st)
                if st != BOTTOM and lv is None:
                    raise CompileError(
                        f"[*{st}] is not supported (only iterable types)",
                        e.lineno,
                    )
                xt = BOTTOM if lv is None else lv.elem
            else:
                xt = self.ty(x, scope)
                if isinstance(xt, TUnion) and not is_complete(xt):
                    incomplete.append((x, xt))
            try:
                join_elem = (
                    self.join_expr
                    if getattr(e, "_float_elems", False)
                    else self.join_value_elem
                )
                t = join_elem(t, xt, self.lossy_cb(e, "list element"))
            except JoinError:
                raise CompileError(
                    f"list elements have incompatible types: {t} and {xt}",
                    e.lineno,
                )
        # A shared container in a union must have the same representation at
        # its source and in the list, even when a later element supplies its type.
        for expr, original in incomplete:
            filled = fill_holes(original, t)
            if filled != original:
                self.refine(expr, filled, scope)
        return TList(t)

    def ty_Tuple(self, e: ast.Tuple, scope: Scope) -> Type:
        if any(isinstance(x, ast.Starred) for x in e.elts):
            # A starred element makes the length dynamic: tuple[T, ...].
            t = BOTTOM
            for x in e.elts:
                if isinstance(x, ast.Starred):
                    st = self.ty(x.value, scope)
                    lv = None if st == BOTTOM else self.as_list_type(st)
                    if st != BOTTOM and lv is None:
                        raise CompileError(
                            f"(*{st}) is not supported (only iterable types)",
                            e.lineno,
                        )
                    xt = BOTTOM if lv is None else lv.elem
                else:
                    xt = self.ty(x, scope)
                try:
                    join_elem = (
                        self.join_expr
                        if getattr(e, "_float_elems", False)
                        else self.join_value_elem
                    )
                    t = join_elem(t, xt, self.lossy_cb(e, "tuple element"))
                except JoinError:
                    raise CompileError(
                        f"tuple elements have incompatible types: {t} and {xt}",
                        e.lineno,
                    )
            return TVTuple(t)
        return TTuple(tuple(self.ty(x, scope) for x in e.elts))

    def comp_generators(self, e, scope: Scope) -> Scope:
        """Analyze the for/if parts of a comprehension and return the inner scope."""
        cs = self.comp_scopes.setdefault(id(e), Scope("comp", scope))
        for i, g in enumerate(e.generators):
            if g.is_async:
                raise CompileError("async is not supported", e.lineno)
            it_scope = scope if i == 0 else cs
            et = self.iter_elem(g.iter, it_scope)
            self.declare_targets(g.target, cs)
            self.assign_target(g.target, et, cs, e)
            for c in g.ifs:
                self.cond_ty(c, cs)
        return cs

    def ty_ListComp(self, e: ast.ListComp, scope: Scope) -> Type:
        cs = self.comp_generators(e, scope)
        return TList(self.ty(e.elt, cs))

    def ty_SetComp(self, e: ast.SetComp, scope: Scope) -> Type:
        cs = self.comp_generators(e, scope)
        return TSet(self.ty(e.elt, cs))

    def ty_DictComp(self, e: ast.DictComp, scope: Scope) -> Type:
        cs = self.comp_generators(e, scope)
        kt = self.ty(e.key, cs)
        self.check_hashable(kt, e, "dict key")
        return TDict(kt, self.ty(e.value, cs))

    def check_hashable(self, t: Type, node: ast.AST, what: str) -> None:
        """list/dict/set cannot be dict keys or set elements (TypeError in Python)."""
        if (
            t == LIBS.slice_type()
        ):  # hashing slice (Python 3.12+) is not supported
            raise CompileError(
                f"using a slice as {what} is not supported",
                getattr(node, "lineno", None),
            )
        if isinstance(t, TRange):
            raise CompileError(
                f"using a range as {what} is not supported (range hashing is not implemented)",
                getattr(node, "lineno", None),
            )
        bad = is_unhashable(t)
        self.touch_cmp(
            t, "__eq__", node
        )  # using a class value as a key uses __eq__ and __hash__
        if isinstance(t, TClass):
            self.touch(self.classes[t.name], "__hash__")
        if bad:
            raise CompileError(
                f"{t} cannot be {what} (unhashable type)",
                getattr(node, "lineno", None),
            )

    def ty_Set(self, e: ast.Set, scope: Scope) -> Type:
        t = BOTTOM
        elements = []
        for x in e.elts:
            if isinstance(x, ast.Starred):
                xt = self.ty(x.value, scope)
                lv = self.as_list_type(xt)
                if lv is None:
                    raise CompileError(
                        f"cannot unpack a starred element in a set ({xt})",
                        e.lineno,
                    )
                xt = lv.elem
            else:
                xt = self.ty(x, scope)
            elements.append(xt)
        preserve = COMPLEX in elements
        for xt in elements:
            try:
                t = (
                    self.join_value_elem(t, xt)
                    if preserve
                    else join(t, xt, self.lossy_cb(e, "set element"))
                )
            except JoinError:
                raise CompileError(
                    f"set elements have incompatible types: {t} and {xt}",
                    e.lineno,
                )
        self.check_hashable(t, e, "set element")
        return TSet(t)

    def ty_Dict(self, e: ast.Dict, scope: Scope) -> Type:
        kt = BOTTOM
        vt = BOTTOM
        entries = []
        for k, v in zip(e.keys, e.values):
            if k is None:
                raise CompileError(
                    "** expansion in a dict is not supported", e.lineno
                )
            a = self.ty(k, scope)
            b = self.ty(v, scope)
            entries.append((a, b))
        preserve = any(k == COMPLEX for k, _ in entries)
        for a, b in entries:
            try:
                kt = (
                    self.join_value_elem(kt, a)
                    if preserve
                    else join(kt, a, self.lossy_cb(e, "dict key"))
                )
                vt = self.join_value_elem(vt, b, self.lossy_cb(e, "dict value"))
            except JoinError:
                raise CompileError(
                    f"dict keys or values have incompatible types: {kt}/{vt} and {a}/{b}",
                    e.lineno,
                )
        self.check_hashable(kt, e, "dict key")
        return TDict(kt, vt)

    def ty_GeneratorExp(self, e: ast.GeneratorExp, scope: Scope) -> Type:
        # evaluate eagerly as a list, without laziness
        lc = getattr(e, "_lc", None)
        if lc is None:
            lc = ast.ListComp(elt=e.elt, generators=e.generators)
            ast.copy_location(lc, e)
            e._lc = lc  # type: ignore[attr-defined]
        return self.ty(lc, scope)

    def ty_Subscript(self, e: ast.Subscript, scope: Scope) -> Type:
        bt = self.tyv(e.value, scope)
        sl = e.slice
        if bt == MEMORYVIEW:
            if isinstance(sl, ast.Slice):
                for part in (sl.lower, sl.upper, sl.step):
                    if part is not None:
                        self.expect_int(self.ty(part, scope), part)
                return MEMORYVIEW
            if self.tyv(sl, scope) == LIBS.slice_type():
                return MEMORYVIEW
            self.expect_int(self.tyv(sl, scope), sl, "index")
            return INT
        if LIBS.is_opaque(bt) and not isinstance(
            sl, ast.Slice
        ):  # library-type subscript (e.g. m[1] on a Match)
            spec = LIBS.methods.get((bt, "__getitem__"))
            if spec is None:
                raise CompileError(f"{bt} is not subscriptable", e.lineno)
            return LIBS.type_call(self, spec, LIBS.getitem_call(e), scope)
        if isinstance(sl, ast.Slice):
            for part in (sl.lower, sl.upper, sl.step):
                if part is not None:
                    self.expect_int(self.ty(part, scope), part)
            if isinstance(bt, TRange):
                return TRange()
            if isinstance(bt, TClass):
                self.used_libs.add("slice")
                slice_ty = LIBS.slice_type()
                assert slice_ty is not None
                return self.class_getitem(bt, slice_ty, e)
            if isinstance(bt, TTuple):
                indices = self.const_tuple_slice(sl, len(bt.elems))
                if indices is not None:
                    return TTuple(tuple(bt.elems[i] for i in indices))
                if bt.elems and all(t == bt.elems[0] for t in bt.elems):
                    return TVTuple(bt.elems[0])
            if (
                bt == BOTTOM
                or bt == STR
                or bt == BYTES
                or isinstance(bt, (TList, TVTuple))
            ):
                return bt
            if isinstance(bt, TDeque):
                raise CompileError(
                    "deque cannot be sliced (TypeError in Python)", e.lineno
                )
            raise CompileError(f"slicing {bt} is not supported", e.lineno)
        if (
            not isinstance(sl, ast.Slice)
            and self.tyv(sl, scope) == LIBS.slice_type()
        ):  # a[slice(1, 3)]
            if isinstance(bt, TRange):
                return TRange()
            if isinstance(bt, TClass):
                slice_ty = LIBS.slice_type()
                assert slice_ty is not None
                return self.class_getitem(bt, slice_ty, e)
            if (
                isinstance(bt, TTuple)
                and isinstance(sl, ast.Call)
                and (
                    (
                        isinstance(sl.func, ast.Name)
                        and sl.func.id == "slice"
                        and self.var_of(sl.func, scope) is None
                        and self.func_of("slice", scope) is None
                        and "slice" not in self.classes
                    )
                    or qualified_builtin(self.native_path(sl.func, scope))
                    == "slice"
                )
            ):
                indices = self.const_tuple_slice(sl, len(bt.elems))
                if indices is not None:
                    return TTuple(tuple(bt.elems[i] for i in indices))
            if (
                isinstance(bt, TTuple)
                and bt.elems
                and all(t == bt.elems[0] for t in bt.elems)
            ):
                return TVTuple(bt.elems[0])
            if (
                bt == BOTTOM
                or bt == STR
                or bt == BYTES
                or isinstance(bt, (TList, TVTuple))
            ):
                return bt
            raise CompileError(
                f"reading {bt} with a slice object is not supported", e.lineno
            )
        it_raw = self.ty(sl, scope)  # dict keys stay Optional
        it = value_type(it_raw)
        if (
            isinstance(bt, TDict)
            and isinstance(it, TUnion)
            and bt.key != BOTTOM
            and not (
                isinstance(bt.key, TUnion)
                and all(a in bt.key.arms for a in it.arms)
            )
        ):
            raise CompileError(
                f"a union value cannot be a key of {bt} (dicts with a fixed key type are not supported)",
                e.lineno,
            )
        if (
            isinstance(bt, TClass)
            and (fields := self.classes[bt.name].nt_fields) is not None
        ):
            k = self.const_index(sl)
            if k is not None and -len(fields) <= k < len(
                fields
            ):  # constant indices keep field types
                return self.classes[bt.name].fields[fields[k]].ty
        if isinstance(bt, TClass):
            return self.class_getitem(bt, it, e)
        if isinstance(bt, TDict):
            if bt.key == BOTTOM and it_raw != BOTTOM:
                self.refine(
                    e.value, TDict(it_raw, BOTTOM), scope
                )  # e.g. defaultdict d[k].append(x) when the first use is a read
            return bt.val
        if isinstance(bt, TTuple):
            k = self.const_index(sl)
            if (
                k is None
            ):  # dynamic indices unify element types (different types become poly)
                if not bt.elems:
                    raise CompileError(
                        "indexing an empty tuple is not supported", e.lineno
                    )
                r: Type = BOTTOM
                try:
                    for x in bt.elems:
                        r = join(r, x, self.lossy_cb(e, "tuple element"))
                except JoinError:
                    raise CompileError(
                        "tuple element types do not unify when the index is not constant",
                        e.lineno,
                    )
                return r
            n = len(bt.elems)
            if not -n <= k < n:
                raise CompileError("tuple index out of range", e.lineno)
            return bt.elems[k]
        self.expect_int(it, sl, "index")
        if bt == BOTTOM:
            return BOTTOM
        if bt == STR:
            return STR
        if bt == BYTES:
            return INT  # indexing bytes yields int
        if isinstance(bt, TRange):
            return INT
        if isinstance(bt, (TList, TDeque, TVTuple)):
            return bt.elem
        raise CompileError(f"subscription of {bt} is not supported", e.lineno)

    def ty_Attribute(self, e: ast.Attribute, scope: Scope) -> Type:
        if e.attr in ("start", "stop", "step"):
            bt = unopt(self.ty(e.value, scope))
            if isinstance(bt, TRange):
                return INT
        path = self.native_path(e, scope)
        if path in LIBS.consts:
            return LIBS.consts[path][0]
        if qualified_builtin(path) in self.FUNC_BUILTINS:
            return TFunc(frozenset({FuncRef(e, scope)}))
        spec = LIBS.funcs.get(path or "")
        if spec is not None and spec.callable_type is not None:
            return spec.callable_type
        if path is not None:
            raise CompileError(
                f"{path} is not supported (only constants and calls are supported)",
                e.lineno,
            )
        ci = self.class_ref(e.value, scope)
        if ci is not None:  # Class.variable
            if e.attr == "__name__" and e.attr not in ci.class_vars:
                return STR
            return self.attr_type(ci, e.attr, e, via_class=True)
        raw = self.ty(e.value, scope)
        bt = value_type(raw)
        if bt == CLASS_REF and e.attr == "__name__":
            return STR
        if e.attr == "__class__":
            if isinstance(bt, TClass):
                cls = self.classes[bt.name]
                if any(
                    e.attr in members
                    for members in (
                        cls.fields,
                        cls.props,
                        cls.class_vars,
                        cls.methods,
                    )
                ):
                    return self.attr_type(cls, e.attr, e)
            return self.class_reference_type(raw, e)
        if isinstance(bt, TIter) and e.attr == "__next__":
            return TFunc(frozenset(), (), bt.elem)
        if isinstance(bt, TClass):
            ci = self.classes[bt.name]
            t = self.attr_type(ci, e.attr, e)
            class_t = (
                ci.class_vars[e.attr].ty if e.attr in ci.class_vars else BOTTOM
            )
            if isinstance(class_t, TFunc):
                for descendant in self.cv_overriders(ci, e.attr):
                    class_t = join(class_t, descendant.class_vars[e.attr].ty)
            if self.class_callable_descriptor(class_t, e):
                assert isinstance(class_t, TFunc)
                if e.attr in ci.fields:
                    # An override decides at runtime whether it is a raw or bound function
                    raise CompileError(
                        f"overriding a function in class attribute {e.attr} with an instance attribute is not supported",
                        e.lineno,
                    )
                refs = {BoundFuncRef(ref, bt) for ref in class_t.refs}
                bound_t = TFunc(
                    frozenset(refs),
                    None if class_t.params is None else class_t.params[1:],
                    class_t.ret,
                )
                if self.final:
                    self.bound_class_attributes.add(id(e))
                return bound_t
            return t
        if (
            isinstance(bt, TArray)
            and bt.code != "bytearray"
            and e.attr in ("typecode", "itemsize")
        ):
            return STR if e.attr == "typecode" else INT
        if isinstance(bt, TQueue) and e.attr == "maxsize":
            return INT
        if bt == BOTTOM or bt == NONE:
            # NONE may widen to a class type during composition; if it stays None, raise AttributeError at runtime
            return BOTTOM
        if bt == EXC and e.attr == "args":
            return TVTuple(EXC_ARG)
        attr = LIBS.attrs.get((bt, e.attr))
        if attr is not None:
            return attr.returns
        if bt == STR and e.attr in (
            "index",
            "find",
            "rindex",
            "rfind",
            "count",
        ):
            # A bound str method used as a value; the argument types are
            # refined from the call sites.
            return TFunc(frozenset(), None, INT)
        raise CompileError(
            f"attribute access on {bt} is not supported (only method calls)",
            e.lineno,
        )

    def class_callable_descriptor(self, t: Type, e: ast.AST) -> bool:
        """Whether a class-attribute function is a Python function bound to an instance (not an already-bound callable)."""
        if not isinstance(t, TFunc):
            return False
        binding = set()
        for ref in t.refs:
            node = ref.node if isinstance(ref, FuncRef) else None
            binding.add(
                isinstance(node, ast.Lambda)
                or (
                    isinstance(node, ast.Name)
                    and self.var_of(node, ref.scope) is None
                    and self.func_of(node.id, ref.scope) is not None
                )
            )
        if len(binding) > 1:
            raise CompileError(
                "class attribute functions mix Python functions bound to an instance and already-bound callables",
                getattr(e, "lineno", None),
            )
        return binding == {True}

    # ------------------------------------------------------------ iteration element types
    def iter_elem(self, it: ast.expr, scope: Scope) -> Type:
        r = self._iter_elem(it, scope)
        if (
            self.final
            and isinstance(it, ast.Call)
            and isinstance(it.func, ast.Name)
            and it.func.id in ("range", "enumerate", "zip")
        ):
            # Record the types of these calls themselves for nested iterators (e.g. enumerate(zip(...)))
            self.call_targets[it] = NamedTarget(BUILTIN, it.func.id)
            if it.func.id == "range":
                self.expr_types[id(it)] = TRange()
            else:
                self.expr_types[id(it)] = (
                    TIter(r) if self.is_lazy_iter(it, scope) else TList(r)
                )
        return r

    def is_lazy_iter(self, it: ast.Call, scope: Scope) -> bool:
        """Whether a zip/enumerate argument is an iterator such as a generator; if so, consume it lazily instead of making a list first."""
        args = it.args[:1] if it.func.id == "enumerate" else it.args  # type: ignore[attr-defined]
        return it.func.id in ("zip", "enumerate") and any(  # type: ignore[attr-defined]
            isinstance(unopt(self.tyv(a, scope)), TIter) for a in args
        )

    def _iter_elem(self, it: ast.expr, scope: Scope) -> Type:
        if isinstance(it, ast.Call) and isinstance(it.func, ast.Name):
            n = it.func.id
            if n == "range":
                if not 1 <= len(it.args) <= 3 or it.keywords:
                    raise CompileError(
                        "range takes 1 to 3 arguments", it.lineno
                    )
                for a in it.args:
                    self.expect_int(self.tyv(a, scope), a)
                return INT
            if n == "enumerate":
                if not 1 <= len(it.args) <= 2 or it.keywords:
                    raise CompileError(
                        "enumerate takes 1 to 2 arguments", it.lineno
                    )
                if len(it.args) == 2:
                    self.expect_int(self.tyv(it.args[1], scope), it.args[1])
                return TTuple((INT, self.iter_elem(it.args[0], scope)))
            if n == "zip":
                if len(it.args) < 2 or it.keywords:
                    raise CompileError(
                        "zip takes at least 2 arguments", it.lineno
                    )
                return TTuple(tuple(self.iter_elem(a, scope) for a in it.args))
        t = self.tyv(it, scope)
        if t == BOTTOM:
            return BOTTOM
        lv = self.as_list_type(t)
        if lv is None:
            raise CompileError(
                f"{t} is not iterable", getattr(it, "lineno", None)
            )
        return lv.elem

    def as_list_type(self, t: Type) -> TList | None:
        """The type as a list of elements when the type is iterable, or None."""
        return iterable_type(t, self.class_iter)

    # ------------------------------------------------------------ calls
    def use_path(self, path: str, e: ast.Call) -> None:
        """Record called standard-library and builtin names with their first line number (for mixed-use checks)."""
        self.used_paths.setdefault(path, e.lineno)
        if path in ("os.read", "os.write", "os.close") and all(
            c is not e for _, c in self.os_calls
        ):
            self.os_calls.append((path, e))

    def pipe_names(self) -> set[str]:
        """Whether every assignment is of the form `r, w = os.pipe()` (descriptors that are not stdio)."""
        ok: dict[str, bool] = {}
        for n in ast.walk(self.tree):
            if isinstance(n, ast.Assign):
                piped = (
                    isinstance(n.value, ast.Call)
                    and self.native_path(n.value.func, None) == "os.pipe"
                    and len(n.targets) == 1
                    and isinstance(n.targets[0], ast.Tuple)
                    and all(isinstance(t, ast.Name) for t in n.targets[0].elts)
                )
                for t in n.targets:
                    for x in ast.walk(t):
                        if isinstance(x, ast.Name):
                            ok[x.id] = ok.get(x.id, True) and piped
            elif isinstance(
                n,
                (
                    ast.AugAssign,
                    ast.AnnAssign,
                    ast.For,
                    ast.NamedExpr,
                    ast.comprehension,
                ),
            ):
                for x in ast.walk(n.target):  # type: ignore[attr-defined]
                    if isinstance(x, ast.Name):
                        ok[x.id] = False
        return {k for k, v in ok.items() if v}

    def check_stdio_mixing(self) -> None:
        """Mixing os.read with another reader of stdin, or os.write with print etc. for stdout, is not supported.

        In CPython, sys.stdin and sys.stdout have internal buffers, so mixing them with raw os.read/os.write
        is decided by buffer sizes (implementation detail), not by the Python specification.
        A descriptor that is constant 0/1/2 or unknown is treated as possibly stdio
        (other constants and variables from `r, w = os.pipe()` are not stdio).
        """
        if self.user_stream:
            return  # a user-defined stream implements stdio itself (including its os.read/os.write calls)
        piped = self.pipe_names()

        def may_be(a: ast.expr, std: set[int]) -> bool:
            if isinstance(a, ast.Constant) and type(a.value) is int:
                return a.value in std
            return not (isinstance(a, ast.Name) and a.id in piped)

        used = self.used_paths
        readers = [
            p
            for p in used
            if not p.endswith(".fileno")
            and (
                p in ("builtins.input", "builtins.open(0)", "sys.__stdin__")
                or p == "sys.stdin"
                or p.startswith(("sys.stdin.", "sys.__stdin__."))
            )
        ]
        writers = [
            p
            for p in used
            if not p.endswith(".fileno")
            and (
                p == "builtins.print"
                or p in ("pprint.pprint", "pprint.pp")
                or p == "sys.stdout"
                or p.startswith("sys.stdout.")
                or p == "sys.stderr"
                or p.startswith("sys.stderr.")
            )
        ]
        for path, call in self.os_calls:
            fd = call.args[0] if call.args else None
            if fd is None:
                continue
            if path == "os.read" and may_be(fd, {0}) and readers:
                raise CompileError(
                    f"reading stdin with both os.read and {readers[0]} is not supported"
                    "(in CPython the result depends on internal buffer sizes, not on the specification)",
                    call.lineno,
                )
            if path == "os.write" and may_be(fd, {1, 2}) and writers:
                raise CompileError(
                    f"writing output with both os.write and {writers[0]} is not supported"
                    "(in CPython the order depends on buffer state, not on the specification)",
                    call.lineno,
                )
            if path == "os.close" and may_be(fd, {0, 1, 2}):
                raise CompileError(
                    "os.close on stdio is not supported (constant 0/1/2 or an unknown descriptor)."
                    "Variables from `r, w = os.pipe()` are allowed.",
                    call.lineno,
                )

    def resolve_call(self, e: ast.Call, scope: Scope) -> CallTarget:
        """What a call invokes. Type inference and code generation share this decision."""
        f = e.func
        if isinstance(f, ast.Name):
            ci = self.class_ref(f, scope)
            if ci is not None:
                return ClassTarget(CLASS, ci)
        path = self.native_path(f, scope)
        if path == "io.UnsupportedOperation":
            return NamedTarget(EXCEPTION, "UnsupportedOperation")
        if path is not None:
            builtin = qualified_builtin(path)
            if builtin == "open" and self.is_open_stdin(e, scope):
                self.use_path("builtins.open(0)", e)
                return SimpleTarget(OPEN_STDIN)
            self.use_path(path, e)
            return (
                NamedTarget(BUILTIN, builtin)
                if builtin is not None
                else NamedTarget(NATIVE, path)
            )
        if isinstance(f, ast.Name):
            if (
                f.id == "open"
                and f.id not in self.funcs
                and self.var_of(f, scope) is None
            ):
                if self.is_open_stdin(e, scope):
                    self.use_path("builtins.open(0)", e)
                    return SimpleTarget(OPEN_STDIN)
                self.use_path("builtins.open", e)
                return NamedTarget(
                    BUILTIN, "open"
                )  # open a file (libs/file_lib.py)
            if (
                self.var_of(f, scope) is not None
            ):  # function held in a variable or parameter
                return SimpleTarget(VALUE)
            fi = self.func_of(f.id, scope)
            if fi is not None:
                return FunctionTarget(USER, fi)
            exc = self.exc_name(f, scope)
            if exc is not None:
                return NamedTarget(EXCEPTION, exc)
            if f.id in BUILTINS and self.var_of(f, scope) is None:
                self.use_path("builtins." + f.id, e)
                return NamedTarget(BUILTIN, f.id)
            raise CompileError(f"function {f.id} is not defined", e.lineno)
        if isinstance(f, ast.Attribute):
            if (
                isinstance(f.value, ast.Call)
                and isinstance(f.value.func, ast.Name)
                and f.value.func.id == "super"
                and self.var_of(f.value.func, scope) is None
            ):
                return NamedTarget(SUPER, f.attr)  # super().method(...)
            return SimpleTarget(METHOD)
        if isinstance(f, ast.Subscript):
            ft = self.ty(f, scope)
            if isinstance(ft, TFunc):
                return SimpleTarget(VALUE)
            raise CompileError(
                f"a non-function value ({ft}) cannot be called", e.lineno
            )
        raise unsupported(e, "call")

    def ty_Call(self, e: ast.Call, scope: Scope, as_stmt: bool = False) -> Type:
        expand_const_star_args(e)
        if (
            len(e.args) >= 2
            and isinstance(e.args[1], ast.List)
            and isinstance(e.args[0], ast.Constant)
            and e.args[0].value == "d"
            and (
                isinstance(e.func, ast.Name)
                and e.func.id == "array"
                or isinstance(e.func, ast.Attribute)
                and e.func.attr == "array"
            )
        ):
            e.args[1]._float_elems = True  # type: ignore[attr-defined]  # array("d", [1, 2.5]) unifies initial elements to float
        target = self.resolve_call(e, scope)
        if self.final:
            self.call_targets[e] = target
            if (
                target.kind == METHOD
                and e.args
                and isinstance(e.args[-1], ast.Starred)
                and isinstance(e.func, ast.Attribute)
                and self.class_ref(e.func.value, scope) is None
            ):
                self.star_receivers[e] = e.func.value
        if target.kind == CLASS:
            return self.construct(target.ref, e, scope)
        if target.kind == NATIVE:
            return self.call_native(target.ref, e, scope)
        if target.kind == OPEN_STDIN:
            if isinstance(e.args[0], ast.NamedExpr):
                self.ty(e.args[0], scope)  # the assignment x := 0
            self.used_libs.add(
                "builtins.open"
            )  # open stdin as a file (47_file)
            returns = LIBS.funcs["open"].returns
            assert isinstance(returns, Type)
            return returns
        if target.kind == USER:
            return self.call_user(target.ref, e, scope)
        if target.kind == BUILTIN:
            op = UNARY_CONVERSIONS.get(target.ref)
            if op is not None:
                self.args_exact(e, 1, target.ref)
                t = self.tyv(e.args[0], scope)
                if op.argument == INT:
                    self.expect_int(t, e.args[0])
                elif t not in (BOTTOM, op.argument):
                    raise CompileError(
                        f"{target.ref}({t}) is not supported (only a single-character str)",
                        e.lineno,
                    )
                return op.result
            return getattr(self, "bi_" + target.ref)(e, scope)
        if target.kind == VALUE:
            return self.call_value(e, scope)
        if target.kind == EXCEPTION:
            return self.call_exception(e, scope)
        if target.kind == SUPER:
            return self.call_super(e, scope, target.ref)
        return self.call_method(e, scope)

    def call_exception(self, e: ast.Call, scope: Scope) -> Type:
        """Creation of a built-in exception such as ValueError("msg", 1). Arguments are numbers, strings, or None."""
        if e.keywords or any(isinstance(a, ast.Starred) for a in e.args):
            raise CompileError(
                "exception arguments only support positional arguments",
                e.lineno,
            )
        for a in e.args:
            t = self.tyv(a, scope)
            if t not in (
                BOTTOM,
                INT,
                BOOL,
                FLOAT,
                STR,
                NONE,
            ) and not isinstance(t, TUnion):
                raise CompileError(
                    f"exception arguments only support numbers, strings, and None ({t})",
                    e.lineno,
                )
        return EXC

    def st_Try(self, s: ast.Try, scope: Scope) -> None:
        self.stmts(s.body, scope)
        for h in s.handlers:
            var_type: Type = EXC
            if h.type is not None:
                kinds = []
                for t in (
                    h.type.elts if isinstance(h.type, ast.Tuple) else [h.type]
                ):
                    c = self.exc_class(t, scope)
                    if c is not None:
                        kinds.append(TClass(c.name))
                    elif self.exc_name(t, scope) is not None:
                        kinds.append(EXC)
                    else:
                        raise CompileError(
                            "except requires an exception type name (built-in or user-defined) or a tuple of them",
                            h.lineno,
                        )
                var_type = kinds[0]
                for k in kinds[1:]:
                    if k == EXC or var_type == EXC:
                        var_type = EXC  # mixing built-in and user exceptions uses an exception value (attributes are unavailable)
                        continue
                    try:
                        var_type = join(var_type, k)
                    except JoinError:
                        var_type = (
                            EXC  # same when there is no common base class
                        )
            if h.name:
                v = scope.lookup(h.name)
                if v is not None:
                    self.join_var(v, var_type, h)
            self.stmts(h.body, scope)
        self.stmts(s.orelse, scope)
        self.stmts(s.finalbody, scope)

    def st_Raise(self, s: ast.Raise, scope: Scope) -> None:
        if s.exc is None:
            return  # re-raise inside exception handling
        if self.exc_name(s.exc, scope) is None:
            if (
                self.exc_class(s.exc, scope) is not None
            ):  # raise MyError (create an instance without arguments)
                s.exc = ast.copy_location(
                    ast.Call(func=s.exc, args=[], keywords=[]), s.exc
                )
            t = self.ty(s.exc, scope)
            is_exc_obj = isinstance(t, TClass) and self.classes[t.name].is_exc
            if t not in (BOTTOM, EXC) and not is_exc_obj:
                raise CompileError(
                    f"raise requires an exception type or an exception instance ({t})",
                    s.lineno,
                )
        if s.cause is not None and not (
            isinstance(s.cause, ast.Constant) and s.cause.value is None
        ):
            if self.exc_name(s.cause, scope) is None:
                self.ty(s.cause, scope)

    def call_value(self, e: ast.Call, scope: Scope) -> Type:
        """Call of a function held in a variable, parameter, or attribute; type every possible function as called with these arguments."""
        stars = [a for a in e.args if isinstance(a, ast.Starred)]
        if (
            e.keywords
            or len(stars) > 1
            or (stars and e.args[-1] is not stars[0])
        ):
            raise CompileError(
                "calling a function value supports positional arguments only",
                e.lineno,
            )
        ft = self.ty(e.func, scope)
        if stars:
            return self.call_value_star(e, scope, ft, stars[0])
        arg_types = [self.ty(a, scope) for a in e.args]
        return self.callable_value_ret(e.func, ft, arg_types, scope, e)

    def call_value_star(
        self, e: ast.Call, scope: Scope, ft: Type, star: ast.Starred
    ) -> Type:
        """A starred call through a function value whose signature is fixed (no variadic refs)."""
        ft_u = unopt(ft)
        has_variadic = False
        for ref in getattr(ft_u, "refs", ()):
            ref_node = (
                ref.function.node if isinstance(ref, BoundFuncRef) else ref.node
            )
            ref_fi = self.func_by_node.get(id(ref_node))
            if ref_fi is not None and (
                ref_fi.vararg is not None or ref_fi.kwarg is not None
            ):
                has_variadic = True
        if not isinstance(ft_u, TFunc) or ft_u.params is None or has_variadic:
            if not self.final:
                return BOTTOM  # the signature may be decided by other calls in a later iteration
            raise CompileError(
                "calling a function value with a starred argument requires a fixed signature",
                e.lineno,
            )
        params = ft_u.params
        prefix = list(e.args[:-1])
        prefix_types = [self.ty(a, scope) for a in prefix]
        if len(prefix) > len(params):
            raise CompileError(
                f"function value takes {len(params)} arguments but {len(prefix)} were passed",
                e.lineno,
            )

        def synth(node: ast.expr) -> ast.expr:
            ast.copy_location(node, e)
            ast.fix_missing_locations(node)
            return node

        val = star.value
        st = unopt(self.ty(val, scope))
        need = len(params) - len(prefix)
        if isinstance(st, TTuple):
            if len(st.elems) != need:
                raise CompileError(
                    f"function value takes {len(params)} arguments but {len(prefix) + len(st.elems)} were passed",
                    e.lineno,
                )
            expanded = prefix + [
                synth(
                    ast.Subscript(
                        value=val,
                        slice=synth(ast.Constant(value=i)),
                        ctx=ast.Load(),
                    )
                )
                for i in range(need)
            ]
            arg_types = prefix_types + list(st.elems)
        elif isinstance(st, (TList, TVTuple, TIter)) or st == BOTTOM:
            seq: ast.expr = val
            if isinstance(st, TIter):
                seq = synth(
                    ast.Call(
                        func=synth(ast.Name(id="list", ctx=ast.Load())),
                        args=[val],
                        keywords=[],
                    )
                )
                self.star_seq_nodes[id(e)] = seq
            self.star_arg_counts[id(e)] = (need, True)
            expanded = prefix + [
                synth(
                    ast.Subscript(
                        value=seq,
                        slice=synth(ast.Constant(value=j)),
                        ctx=ast.Load(),
                    )
                )
                for j in range(need)
            ]
            elem = (
                st.elem if isinstance(st, (TList, TVTuple, TIter)) else BOTTOM
            )
            arg_types = prefix_types + [elem] * need
        else:
            raise CompileError(
                f"starred arguments support only lists and tuples ({st})",
                e.lineno,
            )
        self.bound[id(e)] = expanded
        return self.callable_value_ret(e.func, ft, arg_types, scope, e)

    def callable_value_ret(
        self,
        func: ast.expr,
        ft: Type,
        arg_types: list[Type],
        scope: Scope,
        node: ast.Call,
    ) -> Type:
        if ft == BOTTOM:  # the function value is not decided yet
            self.refine(func, TFunc(frozenset(), tuple(arg_types)), scope)
            return BOTTOM
        if isinstance(unopt(ft), TRangeFunc):
            if not 1 <= len(arg_types) <= 3:
                raise CompileError(
                    f"range() takes 1 to 3 arguments but {len(arg_types)} were passed",
                    getattr(node, "lineno", None),
                )
            return TRange()
        if isinstance(ft, TOpt) and isinstance(ft.inner, TFunc):
            ft = ft.inner  # checked at the call: None raises AttributeError
        if not isinstance(ft, TFunc):
            raise CompileError(
                f"a non-function value ({ft}) cannot be called",
                getattr(node, "lineno", None),
            )
        if ft.params is not None and len(ft.params) != len(arg_types):
            raise CompileError(
                f"function value takes {len(ft.params)} arguments but {len(arg_types)} were passed",
                getattr(node, "lineno", None),
            )
        ret = ft.ret
        for ref in ft.refs:
            original = ref.function if isinstance(ref, BoundFuncRef) else ref
            args = (
                [ref.receiver, *arg_types]
                if isinstance(ref, BoundFuncRef)
                else arg_types
            )
            r = self.fn_ret(original.node, args, original.scope, node)
            if not self.final:
                self.note_ref_call(original, args, r, node)
            try:
                ret = join(
                    ret,
                    r,
                    self.lossy_cb(node, "return value of a function value"),
                )
            except JoinError:
                raise CompileError(
                    f"function values have different return types: {ret} and {r}",
                    getattr(node, "lineno", None),
                )
        self.refine(func, TFunc(frozenset(), tuple(arg_types), ret), scope)
        return ret

    def note_ref_call(
        self, ref: FuncRef, args: list[Type], ret: Type, node: ast.AST
    ) -> None:
        """Record that ref was called with these argument types and returned this type (shared regardless of the variable)."""
        old = self.ref_sigs.get(ref)
        try:
            if old is None:
                new = (tuple(args), ret)
            else:
                new = (
                    tuple(
                        join(
                            a,
                            b,
                            self.lossy_cb(node, "argument of a function value"),
                        )
                        for a, b in zip(old[0], args)
                    ),
                    join(
                        old[1],
                        ret,
                        self.lossy_cb(node, "return value of a function value"),
                    ),
                )
        except JoinError:
            raise CompileError(
                "the argument or return type of a function value differs between calls",
                getattr(node, "lineno", None),
            )
        if new != old:
            self.ref_sigs[ref] = new
            self.mark_changed()

    def call_reduce(self, e: ast.Call, scope: Scope) -> Type:
        if e.keywords or not 2 <= len(e.args) <= 3:
            raise CompileError(
                "reduce takes a function, an iterable, and an optional initial value",
                e.lineno,
            )
        elems = self.iter_elems([e.args[1]], scope, "reduce", e)
        init = self.ty(e.args[2], scope) if len(e.args) == 3 else None
        if elems is None:
            return BOTTOM if init is None else init
        acc = elems[0] if init is None else init
        for _ in range(
            2
        ):  # the return type may widen the accumulator type; check once more
            r = self.fn_ret(e.args[0], [acc, elems[0]], scope, e)
            try:
                acc = join(acc, r, self.lossy_cb(e, "reduce"))
            except JoinError:
                raise CompileError(
                    f"reduce accumulator types differ: {acc} and {r}", e.lineno
                )
        return acc

    def call_generic(self, path: str, e: ast.Call, scope: Scope) -> Type:
        """Functions depending on element types (functools.reduce, zip(*x))."""
        if path == "functools.reduce":
            return self.call_reduce(e, scope)
        if (
            path == "builtins.zip_star"
        ):  # zip(*x): x is an iterable of iterables; the result is a list of column tuples (runtime length)
            t = self.ty(e.args[0], scope)
            outer = None if t == BOTTOM else self.as_list_type(t)
            if t != BOTTOM and outer is None:
                raise CompileError(
                    f"zip(*x) requires x to be a list of iterables ({t})",
                    e.lineno,
                )
            inner = (
                None
                if outer is None or outer.elem == BOTTOM
                else self.as_list_type(outer.elem)
            )
            if outer is not None and outer.elem != BOTTOM and inner is None:
                raise CompileError(
                    f"zip(*x) requires iterable elements ({outer.elem})",
                    e.lineno,
                )
            return TList(TVTuple(BOTTOM if inner is None else inner.elem))
        raise CompileError(f"{path} is not supported", e.lineno)

    BUILTIN_FN_RET = {
        "int": INT,
        "float": FLOAT,
        "complex": COMPLEX,
        "str": STR,
        "bool": BOOL,
        "len": INT,
        **{name: op.result for name, op in UNARY_CONVERSIONS.items()},
        "round": INT,
        "repr": STR,
    }

    OP_NODES = {
        "Add": ast.Add,
        "Sub": ast.Sub,
        "Mult": ast.Mult,
        "Div": ast.Div,
        "FloorDiv": ast.FloorDiv,
        "Mod": ast.Mod,
        "BitAnd": ast.BitAnd,
        "BitOr": ast.BitOr,
        "BitXor": ast.BitXor,
        "LShift": ast.LShift,
        "RShift": ast.RShift,
    }

    def method_fn_ret(
        self, f: ast.expr, arg_types: list[Type], scope: Scope, node: ast.AST
    ) -> Type | None:
        """The return type when passing a method or module function such as d.get, operator.add, or operator.itemgetter(1)."""
        line = getattr(node, "lineno", None)
        if isinstance(f, ast.Call):  # operator.itemgetter(i)
            if self.native_path(f.func, scope) != "operator.itemgetter":
                return None
            if len(f.args) != 1 or f.keywords or len(arg_types) != 1:
                raise CompileError(
                    "operator.itemgetter supports only a single index", line
                )
            it = self.ty(f.args[0], scope)
            self.expect_int(it, f.args[0]) if not isinstance(
                self.ty(f.args[0], scope), type(STR)
            ) else None
            t = arg_types[0]
            if self.final:
                self.fn_arg_types[id(f)] = t
            if t == BOTTOM:
                return BOTTOM
            if isinstance(t, TTuple):
                k = self.const_index(f.args[0])
                if k is None or not -len(t.elems) <= k < len(t.elems):
                    raise CompileError(
                        "itemgetter indices for tuples must be constants within range",
                        line,
                    )
                return t.elems[k]
            if isinstance(t, TDict):
                return t.val
            if t == STR:
                return STR
            lv = self.as_list_type(t)
            if lv is None:
                raise CompileError(
                    f"operator.itemgetter cannot be used with {t}", line
                )
            return lv.elem
        path = self.native_path(f, scope)
        if path in OPERATOR_BINARY:
            if len(arg_types) != 2:
                raise CompileError(
                    f"{path} must be passed as a function of 2 arguments", line
                )
            return self.binop_ty(
                self.OP_NODES[OPERATOR_BINARY[path]](),
                arg_types[0],
                arg_types[1],
                node,
            )
        if path in OPERATOR_COMPARE:
            if len(arg_types) != 2:
                raise CompileError(
                    f"{path} must be passed as a function of 2 arguments", line
                )
            return BOOL
        if path == "operator.neg":
            if len(arg_types) != 1 or arg_types[0] not in (
                BOTTOM,
                INT,
                BOOL,
                FLOAT,
            ):
                raise CompileError(
                    "operator.neg must be passed as a function of one number",
                    line,
                )
            return (
                FLOAT
                if arg_types[0] == FLOAT
                else (BOTTOM if arg_types[0] == BOTTOM else INT)
            )
        if path is not None and path.startswith("operator."):
            raise CompileError(f"{path} is not supported", line)
        if (
            isinstance(f, ast.Attribute)
            and f.attr in ("get", "__getitem__")
            and isinstance(f.value, ast.Name)
        ):
            bt = self.ty(f.value, scope)
            if len(arg_types) != 1:
                raise CompileError(
                    f"{f.attr} must be passed as a function of 1 argument", line
                )
            if isinstance(bt, TDict):
                return bt.val  # d.get returns None for missing keys, but as a key= function the key exists
            if isinstance(bt, TList) and f.attr == "__getitem__":
                return bt.elem
            if bt == BOTTOM:
                return BOTTOM
            raise CompileError(
                f"{bt}.{f.attr} cannot be passed as a function", line
            )
        return None

    def lambda_ty(
        self, lam: ast.Lambda, param_types: list[Type], scope: Scope
    ) -> Type:
        """The lambda body type. Parameter types are decided at call sites (key=, map, etc.)."""
        a = lam.args
        if len(a.args) != len(param_types):
            raise CompileError(
                f"lambda takes {len(a.args)} arguments but {len(param_types)} values were passed",
                lam.lineno,
            )
        cs = self.lambda_scope(lam, scope)
        for arg, t in zip(a.args, param_types):
            self.join_var(cs.vars[arg.arg], t, lam)
        return self.ty(lam.body, cs)

    def lambda_scope(self, lam: ast.Lambda, scope: Scope) -> Scope:
        """The lambda body scope (including parameter variables); create it if absent."""
        a = lam.args
        if (
            a.vararg
            or a.kwarg
            or a.kwonlyargs
            or a.posonlyargs
            or a.defaults
            or a.kw_defaults
        ):
            raise CompileError(
                "lambda supports positional arguments only", lam.lineno
            )
        cs = self.comp_scopes.setdefault(id(lam), Scope("comp", scope))
        for arg in a.args:
            if arg.arg not in cs.vars:
                v = Var(arg.arg, "comp")
                self.comp_counter += 1
                v.cname = f"{arg.arg}_c{self.comp_counter}"
                cs.vars[arg.arg] = v
        return cs

    def fn_ret(
        self, f: ast.expr, arg_types: list[Type], scope: Scope, node: ast.Call
    ) -> Type:
        """The return type when calling f (lambda, builtin, or def) with arg_types."""
        if isinstance(f, ast.Lambda):
            return self.lambda_ty(f, arg_types, scope)
        if (
            isinstance(f, ast.Attribute)
            and self.native_path(f.value, scope) is None
            and f.attr in ("index", "find", "rindex", "rfind", "count")
            and unopt(self.ty(f.value, scope)) == STR
        ):
            if not 1 <= len(arg_types) <= 3:
                raise CompileError(
                    f"str.{f.attr} takes 1 to 3 arguments", node.lineno
                )
            return INT
        if isinstance(f, ast.Name) and self.var_of(f, scope) is not None:
            return self.callable_value_ret(
                f, self.ty(f, scope), arg_types, scope, node
            )
        if qualified_builtin(self.native_path(f, scope)) is not None:
            lam = self.eta_expand(f, len(arg_types), scope)
            if lam is not None:
                self.eta_nodes[id(f)] = lam
                return self.lambda_ty(lam, arg_types, scope)
        if self.is_cmp_key(f, scope):
            if len(arg_types) != 1:
                raise CompileError(
                    "cmp_to_key must be used as a key on one element",
                    node.lineno,
                )
            self.fn_ret(f.args[0], [arg_types[0], arg_types[0]], scope, node)
            return INT  # the key value itself is unused (ordering uses the comparison function)
        if (
            isinstance(f, ast.Name)
            and self.var_of(f, scope) is None
            and (path := self.native_path(f, scope)) is not None
            and path in LIBS.value_funcs
        ):
            if len(arg_types) != 1:
                raise CompileError(
                    "this function must be passed as a function of 1 argument",
                    node.lineno,
                )
            self.used_libs.add(
                LIBS.value_func_lib[path]
            )  # using it as a value still uses the library
            return LIBS.value_funcs[path][0]
        if (
            isinstance(f, ast.Attribute)
            or (isinstance(f, ast.Call) and isinstance(f.func, ast.Attribute))
            or (
                isinstance(f, ast.Name)
                and self.var_of(f, scope) is None
                and (self.native_path(f, scope) or "").startswith("operator.")
            )
        ):  # add from `from operator import add`
            r = self.method_fn_ret(f, arg_types, scope, node)
            if r is not None:
                return r
        if (
            isinstance(f, ast.Attribute)
            and self.native_path(f.value, scope) is None
        ):
            ci = self.class_ref(f.value, scope)
            if ci is None:
                vt = value_type(self.ty(f.value, scope))
                ci = self.classes[vt.name] if isinstance(vt, TClass) else None
            if (
                ci is not None and f.attr in ci.class_vars
            ):  # pass a class-attribute function as a value
                t = self.ty(f, scope)
                if isinstance(t, TFunc):
                    return self.callable_value_ret(f, t, arg_types, scope, node)
        if isinstance(f, ast.Name) and self.var_of(f, scope) is None:
            fi = self.func_of(f.id, scope)
            if fi is not None:
                if (
                    len(fi.params) != len(arg_types)
                    or any(d is not None for d in fi.defaults)
                    or fi.vararg is not None
                    or fi.kwarg is not None
                    or fi.kwonly_names
                ):
                    raise CompileError(
                        f"function {fi.name} cannot be passed as a function of {len(arg_types)} arguments",
                        node.lineno,
                    )
                if not self.final:
                    for p, at in zip(fi.params, arg_types):
                        p.raw = self.widen(
                            p.raw,
                            at,
                            node,
                            f"argument {p.name} of {fi.name}",
                            f"type of argument {p.name} of {fi.name} differs between calls",
                        )
                    if not fi.called:
                        fi.called = True
                        self.mark_changed()
                return fi.ret
            if f.id == "input" and len(arg_types) <= 1:
                return STR
            if f.id == "print":
                return NONE
            if f.id == "exit":
                return NONE
            if f.id in self.BUILTIN_FN_RET:
                if len(arg_types) != 1:
                    raise CompileError(
                        f"{f.id} must be passed as a function of 1 argument",
                        node.lineno,
                    )
                t = arg_types[0]
                if f.id == "int" and isinstance(t, TUnion):
                    if not any(
                        a in (INT, BOOL, FLOAT, STR, BYTES) for a in t.arms
                    ):
                        raise CompileError(
                            f"int({t}) is not supported", node.lineno
                        )
                elif (
                    f.id in ("int", "float")
                    and t not in (BOTTOM, INT, BOOL, FLOAT, STR, BYTES)
                    and (f.id, t) not in LIBS.unaries
                ):
                    raise CompileError(
                        f"{f.id}({t}) is not supported", node.lineno
                    )
                return self.BUILTIN_FN_RET[f.id]
            if f.id == "list" and len(arg_types) == 1:  # e.g. map(list, rows)
                t = arg_types[0]
                lv = None if t == BOTTOM else self.as_list_type(t)
                if t != BOTTOM and lv is None:
                    raise CompileError(
                        f"list({t}) is not supported", node.lineno
                    )
                return TList(BOTTOM if lv is None else lv.elem)
            if f.id == "tuple" and len(arg_types) == 1:  # e.g. map(tuple, rows)
                t = arg_types[0]
                if t == BOTTOM:
                    return TVTuple(BOTTOM)
                if isinstance(t, (TTuple, TVTuple)):
                    return t
                lv = self.as_list_type(t)
                if lv is None:
                    raise CompileError(
                        f"tuple({t}) is not supported", node.lineno
                    )
                return TVTuple(lv.elem)
            if f.id == "abs" and len(arg_types) == 1:
                t = arg_types[0]
                if ("abs", t) in LIBS.unaries:
                    return LIBS.unaries["abs", t].returns
                return t if t in (BOTTOM, FLOAT) else INT
            if f.id in ("max", "min") and len(arg_types) == 2:
                if {unopt(arg_types[0]), unopt(arg_types[1])} == {INT, FLOAT}:
                    return union_of(
                        INT, FLOAT
                    )  # Python returns one of the operands
                try:
                    return join(
                        arg_types[0], arg_types[1], self.lossy_cb(node, f.id)
                    )
                except JoinError:
                    raise CompileError(
                        f"{f.id} argument types differ: {arg_types[0]} and {arg_types[1]}",
                        node.lineno,
                    )
            if (
                f.id in ("sum", "max", "min", "any", "all")
                and len(arg_types) == 1
            ):
                t = arg_types[0]
                lv = None if t == BOTTOM else self.as_list_type(t)
                if t != BOTTOM and lv is None:
                    raise CompileError(
                        f"{f.id}({t}) is not supported", node.lineno
                    )
                if f.id in ("any", "all"):
                    return BOOL
                elem = BOTTOM if lv is None else lv.elem
                return (
                    FLOAT
                    if (f.id == "sum" and elem == FLOAT)
                    else (INT if f.id == "sum" else elem)
                )
            if f.id == "sum" and len(arg_types) == 2:
                t = value_type(arg_types[0])
                st = value_type(arg_types[1])
                if t == BOTTOM:
                    return st
                if self.as_list_type(t) is None and is_numeric(t):
                    # A numeric first argument raises TypeError when the
                    # function value is called; keep the signature usable.
                    if st == BOTTOM:
                        return BOTTOM
                    if is_numeric(st):
                        return st
        lam = self.eta_expand(f, len(arg_types), scope)
        if lam is not None:
            self.eta_nodes[id(f)] = lam
            return self.lambda_ty(lam, arg_types, scope)
        raise CompileError(
            "functions can be passed as lambda, def, int / float / str / len / abs / ord / chr, etc.",
            getattr(node, "lineno", None),
        )

    def eta_expand(
        self, f: ast.expr, n: int, scope: Scope
    ) -> ast.Lambda | None:
        """Turn a function name f passed as a value into an n-argument lambda (`lambda a0, a1: f(a0, a1)`), or None if not callable.

        Targets: library functions and types (decimal.Decimal, math.gcd), builtins and types (bytes), class names,
        methods of type names such as `str.upper` (first argument is the receiver), and methods of string constants such as `"-".join`.
        Return the same lambda for the same f so type records attach to the same node across iterations.
        """
        cached = self.eta_cache.get(id(f))
        if cached is not None:
            return cached
        if not 1 <= n <= 3:
            return None
        params = [f"__eta{i}" for i in range(n)]
        args: list[ast.expr] = [ast.Name(id=x, ctx=ast.Load()) for x in params]
        func: ast.expr | None = None
        if isinstance(f, ast.Name) and self.var_of(f, scope) is None:
            if (
                self.native_path(f, scope) is not None
                or f.id in self.classes
                or f.id in BUILTINS
            ):
                func = f
        elif isinstance(f, ast.Attribute):
            if self.native_path(f, scope) is not None:
                func = f
            elif (
                isinstance(f.value, ast.Name)
                and f.value.id in ("str", "bytes")
                and self.var_of(f.value, scope) is None
            ):
                func = ast.Attribute(
                    value=args[0], attr=f.attr, ctx=ast.Load()
                )  # str.upper: the first argument is the receiver
                args = args[1:]
            elif isinstance(f.value, ast.Constant) and isinstance(
                f.value.value, (str, bytes)
            ):
                func = f  # "-".join: the receiver is a constant
        if func is None:
            return None
        body = ast.Call(func=func, args=args, keywords=[])
        lam = ast.Lambda(
            args=ast.arguments(
                posonlyargs=[],
                args=[ast.arg(arg=x) for x in params],
                vararg=None,
                kwonlyargs=[],
                kw_defaults=[],
                kwarg=None,
                defaults=[],
            ),
            body=body,
        )
        ast.copy_location(lam, f)
        for sub in ast.walk(lam):
            if not hasattr(sub, "lineno"):
                ast.copy_location(sub, f)
        self.eta_cache[id(f)] = lam
        return lam

    DEFAULT_FACTORIES = {
        "int": INT,
        "float": FLOAT,
        "complex": COMPLEX,
        "str": STR,
        "bool": BOOL,
        "list": TList(BOTTOM),
        "set": TSet(BOTTOM),
        "dict": TDict(BOTTOM, BOTTOM),
    }

    def call_collection(self, path: str, e: ast.Call, scope: Scope) -> Type:
        """Collections defaultdict and Counter."""
        name = path.split(".")[1]
        if any(isinstance(a, ast.Starred) for a in e.args) or (
            e.keywords and name != "deque"
        ):
            raise CompileError(
                f"{name} does not support keyword or starred arguments",
                e.lineno,
            )
        if name == "defaultdict" and not e.args and not e.keywords:
            return TDict(BOTTOM, BOTTOM)  # no factory: a plain dict
        if (
            name == "defaultdict"
            and len(e.args) == 1
            and isinstance(e.args[0], ast.Lambda)
        ):
            return TDict(
                BOTTOM, self.lambda_ty(e.args[0], [], scope), "default"
            )
        if (
            name == "defaultdict"
            and len(e.args) == 1
            and self.native_path(e.args[0], scope) == "collections.deque"
        ):
            return TDict(
                BOTTOM, TDeque(BOTTOM), "default"
            )  # the initial value is an empty deque
        if name == "defaultdict":
            ok = (
                len(e.args) == 1
                and isinstance(e.args[0], ast.Name)
                and e.args[0].id in self.DEFAULT_FACTORIES
                and self.var_of(e.args[0], scope) is None
            )
            if not ok:
                raise CompileError(
                    "defaultdict takes int, float, str, bool, list, set, dict, deque, or a lambda with no arguments",
                    e.lineno,
                )
            assert isinstance(e.args[0], ast.Name)
            return TDict(
                BOTTOM, self.DEFAULT_FACTORIES[e.args[0].id], "default"
            )
        if name == "deque":
            maxlen = None
            for k in e.keywords:
                if k.arg != "maxlen":
                    raise CompileError(
                        f"deque does not support keyword argument {k.arg}",
                        e.lineno,
                    )
                maxlen = k.value
            if len(e.args) > 2:
                raise CompileError("deque takes 0 to 2 arguments", e.lineno)
            if len(e.args) == 2:
                maxlen = e.args[1]
            if maxlen is not None and not (
                isinstance(maxlen, ast.Constant) and maxlen.value is None
            ):
                self.expect_int(self.ty(maxlen, scope), maxlen)
            if not e.args:
                return TDeque(BOTTOM)
            t = self.ty(e.args[0], scope)
            if t == BOTTOM:
                return TDeque(BOTTOM)
            lv = None if isinstance(t, TDict) else self.as_list_type(t)
            if lv is None:
                raise CompileError(
                    f"deque({t}) is not supported (only iterable types)",
                    e.lineno,
                )
            return TDeque(lv.elem)
        if name == "Counter":
            if len(e.args) > 1:
                raise CompileError("Counter takes 0 or 1 arguments", e.lineno)
            if not e.args:
                return TDict(BOTTOM, INT, "counter")
            t = self.ty(e.args[0], scope)
            if t == BOTTOM:
                return TDict(BOTTOM, INT, "counter")
            if isinstance(t, TDict):
                if t.val not in (INT, BOOL):
                    raise CompileError(
                        f"Counter({t}) is not supported (only dicts with int values)",
                        e.lineno,
                    )
                return TDict(t.key, INT, "counter")
            lv = self.as_list_type(t)
            if lv is None:
                raise CompileError(
                    f"Counter({t}) is not supported (only iterable types)",
                    e.lineno,
                )
            return TDict(lv.elem, INT, "counter")
        raise CompileError(f"collections.{name} is not supported", e.lineno)

    def call_itertools(self, path: str, e: ast.Call, scope: Scope) -> Type:
        name = path.split(".", 1)[1]
        if name in ("starmap", "takewhile"):
            self.args_exact(e, 2, path)
            elems = self.iter_elems(e.args[1:], scope, path, e)
            if elems is None:
                return BOTTOM
            if name == "takewhile":
                self.fn_ret(e.args[0], elems, scope, e)
                return TIter(elems[0])
            row = elems[0]
            if not isinstance(row, TTuple):
                raise CompileError(
                    "starmap requires fixed-length tuples", e.lineno
                )
            return TIter(self.fn_ret(e.args[0], list(row.elems), scope, e))
        if (
            name == "product"
            and len(e.args) == 1
            and isinstance(e.args[0], ast.Starred)
            and not e.keywords
        ):
            # product(*x): x is an iterable of iterables; the count is decided at runtime
            outer = self.as_list_type(self.ty(e.args[0].value, scope))
            elem_t: Type = outer.elem if outer is not None else BOTTOM
            inner = None if elem_t == BOTTOM else self.as_list_type(elem_t)
            if outer is not None and elem_t != BOTTOM and inner is None:
                raise CompileError(
                    f"product(*x) requires iterable elements ({outer})",
                    e.lineno,
                )
            elem = BOTTOM if inner is None else inner.elem
            return TList(TVTuple(elem))
        if (
            name == "chain"
            and len(e.args) == 1
            and isinstance(e.args[0], ast.Starred)
            and not e.keywords
        ):
            outer = self.as_list_type(self.ty(e.args[0].value, scope))
            if outer is None or outer.elem == BOTTOM:
                return TList(BOTTOM)
            inner = self.as_list_type(outer.elem)
            if inner is None:
                raise CompileError(
                    f"chain(*x) requires x to be an iterable of iterables ({outer.elem})",
                    e.lineno,
                )
            return TList(inner.elem)
        if any(isinstance(a, ast.Starred) for a in e.args) or any(
            k.arg is None for k in e.keywords
        ):
            raise CompileError(
                f"{path} does not support starred arguments", e.lineno
            )
        kw = {k.arg: k.value for k in e.keywords}
        args = list(e.args)

        def elem_of(a: ast.expr) -> Type:
            t = self.ty(a, scope)
            if t == BOTTOM:
                return BOTTOM
            lv = self.as_list_type(t)
            if lv is None:
                raise CompileError(
                    f"cannot iterate the target of {path}: {t}", e.lineno
                )
            return lv.elem

        if name == "compress":
            if kw or len(args) != 2:
                raise CompileError(
                    "compress takes data and selectors", e.lineno
                )
            self.ty(args[1], scope)
            return TList(elem_of(args[0]))
        if name == "zip_longest":
            kw.pop("fillvalue", None)
            if kw or len(args) < 2:
                raise CompileError(
                    "zip_longest takes 2 or more iterables and an optional fillvalue",
                    e.lineno,
                )
            return TList(TTuple(tuple(elem_of(a) for a in args)))
        if name in (
            "permutations",
            "combinations",
            "combinations_with_replacement",
        ):
            r = kw.pop("r", None) if len(args) < 2 else args.pop()
            if (
                kw
                or not args
                or len(args) > 1
                or (r is None and name != "permutations")
            ):
                raise CompileError(f"{name} takes an iterable and r", e.lineno)
            if r is not None and not (
                isinstance(r, ast.Constant) and r.value is None
            ):
                self.expect_int(self.ty(r, scope), r)
            return TList(TVTuple(elem_of(args[0])))
        if name == "product":
            repeat = kw.pop("repeat", None)
            if kw or not args:
                raise CompileError(
                    "product takes one or more iterables and repeat", e.lineno
                )
            elems = [elem_of(a) for a in args]
            if repeat is None:
                return TList(TTuple(tuple(elems)))
            if (
                isinstance(repeat, ast.Constant)
                and type(repeat.value) is int
                and repeat.value >= 1
            ):
                return TList(TTuple(tuple(elems * repeat.value)))
            self.expect_int(self.ty(repeat, scope), repeat)
            if len(args) != 1:
                raise CompileError(
                    "product with a non-constant repeat supports only a single iterable",
                    e.lineno,
                )
            return TList(TVTuple(elems[0]))
        if name == "accumulate":
            func = kw.pop("func", None) if len(args) < 2 else args.pop()
            init = kw.pop("initial", None)
            if kw or len(args) != 1:
                raise CompileError(
                    "accumulate takes an iterable, an optional function, and an optional initial value",
                    e.lineno,
                )
            elem = elem_of(args[0])
            acc = (
                elem
                if init is None
                or (isinstance(init, ast.Constant) and init.value is None)
                else self.ty(init, scope)
            )
            if elem == BOTTOM:
                return TList(BOTTOM)
            if func is None:
                if acc not in (BOTTOM, INT, BOOL, FLOAT, STR) or elem not in (
                    INT,
                    BOOL,
                    FLOAT,
                    STR,
                ):
                    raise CompileError(
                        f"accumulate's default addition supports only numbers and str ({elem})",
                        e.lineno,
                    )
                try:
                    acc = join(
                        INT if acc == BOOL else acc,
                        INT if elem == BOOL else elem,
                        self.lossy_cb(e, "accumulate"),
                    )
                except JoinError:
                    raise CompileError(
                        f"accumulate accumulator types differ: {acc} and {elem}",
                        e.lineno,
                    )
                return TList(acc)
            for _ in range(2):
                r = self.fn_ret(func, [acc, elem], scope, e)
                try:
                    acc = join(acc, r, self.lossy_cb(e, "accumulate"))
                except JoinError:
                    raise CompileError(
                        f"accumulate accumulator types differ: {acc} and {r}",
                        e.lineno,
                    )
            return TList(acc)
        if name == "groupby":
            key = kw.pop("key", None) if len(args) < 2 else args.pop()
            if kw or len(args) != 1:
                raise CompileError(
                    "groupby takes an iterable and an optional key", e.lineno
                )
            elem = elem_of(args[0])
            if elem == BOTTOM:
                return TList(BOTTOM)
            kt = (
                elem
                if key is None
                or (isinstance(key, ast.Constant) and key.value is None)
                else self.fn_ret(key, [elem], scope, e)
            )
            return TList(TTuple((kt, TList(elem))))
        if name in ("chain", "merge"):
            if kw or not args:
                raise CompileError(
                    f"{name} takes one or more iterables", e.lineno
                )
            t = BOTTOM
            for a in args:
                et = elem_of(a)
                try:
                    t = join(t, et, self.lossy_cb(e, name))
                except JoinError:
                    raise CompileError(
                        f"{name} element types differ: {t} and {et}", e.lineno
                    )
            return TList(t)
        if name == "chain.from_iterable":
            if kw or len(args) != 1:
                raise CompileError(
                    "chain.from_iterable takes 1 argument", e.lineno
                )
            t = self.ty(args[0], scope)
            if t == BOTTOM:
                return TList(BOTTOM)
            outer = self.as_list_type(t)
            inner = (
                None
                if outer is None or outer.elem == BOTTOM
                else self.as_list_type(outer.elem)
            )
            if outer is None or (outer.elem != BOTTOM and inner is None):
                raise CompileError(
                    f"chain.from_iterable({t}) is not supported (only an iterable of iterables)",
                    e.lineno,
                )
            return TList(BOTTOM if inner is None else inner.elem)
        if name == "pairwise":
            if kw or len(args) != 1:
                raise CompileError("pairwise takes 1 argument", e.lineno)
            elem = elem_of(args[0])
            return TList(TTuple((elem, elem)))
        if name in ("count", "repeat"):
            names = (
                ("start", "step") if name == "count" else ("object", "times")
            )
            what = (
                "count takes start and step"
                if name == "count"
                else "repeat takes an object and an optional times"
            )
            if len(args) > 2 or any(k.arg not in names for k in e.keywords):
                raise CompileError(what, e.lineno)
            bound: dict[str, ast.expr] = {}
            for i, a in enumerate(args):
                bound[names[i]] = a
            for k in e.keywords:
                if k.arg in bound:
                    raise CompileError(
                        f"{name} got multiple values for argument {k.arg}",
                        e.lineno,
                    )
                assert k.arg is not None
                bound[k.arg] = k.value
            if name == "count":
                start_expr = bound.get("start")
                step_expr = bound.get("step")
                start = (
                    INT if start_expr is None else self.ty(start_expr, scope)
                )
                step = INT if step_expr is None else self.ty(step_expr, scope)
                if start == BOTTOM or step == BOTTOM:
                    return TIter(BOTTOM)
                start = INT if start == BOOL else start
                if step_expr is None:
                    step = start
                else:
                    step = INT if step == BOOL else step
                if start not in (INT, FLOAT) or step not in (INT, FLOAT):
                    raise CompileError(
                        "count supports int and float start and step",
                        e.lineno,
                    )
                if start != step:
                    raise CompileError(
                        f"count requires start and step of the same number type ({start} and {step})",
                        e.lineno,
                    )
                return TIter(start)
            if "object" not in bound:
                raise CompileError("repeat requires an object", e.lineno)
            elem = self.ty(bound["object"], scope)
            times = bound.get("times")
            if times is not None:
                tt = self.ty(times, scope)
                if tt not in (INT, BOOL, BOTTOM):
                    raise CompileError(
                        "repeat times must be an integer", e.lineno
                    )
            return TIter(elem)
        if name == "cycle":
            if kw or len(args) != 1:
                raise CompileError("cycle takes 1 argument", e.lineno)
            return TIter(elem_of(args[0]))
        if name == "islice":
            if kw or not 2 <= len(args) <= 4:
                raise CompileError(
                    "islice takes an iterable and 1 to 3 bounds", e.lineno
                )
            elem = elem_of(args[0])
            for bound_expr in args[1:]:
                if (
                    isinstance(bound_expr, ast.Constant)
                    and bound_expr.value is None
                ):
                    continue
                t = self.ty(bound_expr, scope)
                if isinstance(t, TOpt):
                    if t.inner not in (INT, BOOL):
                        raise CompileError(
                            "islice bounds must be int or None", e.lineno
                        )
                else:
                    self.expect_int(t, bound_expr)
            return TIter(elem)
        raise CompileError(f"{path} is not supported", e.lineno)

    def call_operator(self, path: str, e: ast.Call, scope: Scope) -> Type:
        if e.keywords or any(isinstance(a, ast.Starred) for a in e.args):
            raise CompileError(
                f"{path} does not support keyword or starred arguments",
                e.lineno,
            )
        if path in OPERATOR_BINARY or path in OPERATOR_COMPARE:
            if len(e.args) != 2:
                raise CompileError(f"{path} takes 2 arguments", e.lineno)
            lt, rt = self.ty(e.args[0], scope), self.ty(e.args[1], scope)
            if path in OPERATOR_COMPARE:
                return BOOL
            return self.binop_ty(
                self.OP_NODES[OPERATOR_BINARY[path]](), lt, rt, e
            )
        raise CompileError(
            f"{path} is supported only as a key= argument", e.lineno
        )

    def sorted_slice_call(self, path: str, e: ast.Call) -> ast.expr:
        """An expression rewriting heapq.nsmallest(n, it, key=k) to sorted(it, key=k)[:max(n, 0)], and nlargest to sorted(it, key=k, reverse=True)[:max(n, 0)]."""
        key = [k for k in e.keywords if k.arg == "key"]
        if (
            len(e.args) != 2
            or len(key) != len(e.keywords)
            or any(isinstance(a, ast.Starred) for a in e.args)
        ):
            raise CompileError(
                f"{path} is supported only as n and an iterable (optionally key=)",
                e.lineno,
            )
        loc = lambda n: ast.copy_location(n, e)  # noqa: E731
        name = lambda s: loc(ast.Name(id=s, ctx=ast.Load()))  # noqa: E731
        kws = [loc(ast.keyword(arg="key", value=key[0].value))] if key else []
        if path == "heapq.nlargest":
            kws.append(
                loc(
                    ast.keyword(
                        arg="reverse", value=loc(ast.Constant(value=True))
                    )
                )
            )
        ordered = loc(
            ast.Call(func=name("sorted"), args=[e.args[1]], keywords=kws)
        )
        upper = loc(
            ast.Call(
                func=name("max"),
                args=[e.args[0], loc(ast.Constant(value=0))],
                keywords=[],
            )
        )
        return loc(
            ast.Subscript(
                value=ordered,
                slice=loc(ast.Slice(lower=None, upper=upper, step=None)),
                ctx=ast.Load(),
            )
        )

    # Functions using only ordering, independent of element type: union values (comparable arms) can be passed
    UNION_OK_NATIVES = {
        "collections.Counter",
        "collections.deque",
        "copy.copy",
        "copy.deepcopy",
        "builtins.zip_star",
        "heapq.heappush",
        "heapq.heappop",
        "heapq.heapify",
        "heapq.heappushpop",
        "heapq.heapreplace",
        "itertools.chain",
        "itertools.chain.from_iterable",
        "itertools.combinations",
        "itertools.combinations_with_replacement",
        "itertools.compress",
        "itertools.pairwise",
        "itertools.permutations",
        "itertools.product",
        "itertools.zip_longest",
        "queue.deque",
    }
    COMPARING_NATIVES = {
        "heapq.heappush",
        "heapq.heappop",
        "heapq.heapify",
        "heapq.heappushpop",
        "heapq.heapreplace",
        "bisect.bisect_left",
        "bisect.bisect_right",
        "bisect.bisect",
        "bisect.insort",
        "bisect.insort_left",
        "bisect.insort_right",
    }

    def type_exit_callback(self, e: ast.Call, scope: Scope) -> Type:
        if len(e.args) != 1 or e.keywords or isinstance(e.args[0], ast.Starred):
            raise CompileError(
                "atexit.register expects one callback and no callback arguments",
                e.lineno,
            )
        callback = e.args[0]
        if isinstance(callback, ast.Lambda):
            for node in ast.walk(callback.body):
                if isinstance(node, ast.Name) and isinstance(
                    node.ctx, ast.Load
                ):
                    var = self.var_of(node, scope)
                    if var is not None and var.kind != "global":
                        raise CompileError(
                            "An exit callback cannot capture a local variable",
                            node.lineno,
                        )
                    if (
                        fi := self.func_of(node.id, scope)
                    ) is not None and fi.parent is not None:
                        raise CompileError(
                            "An exit callback cannot capture a nested function",
                            node.lineno,
                        )
            ret = self.lambda_ty(callback, [], scope)
        elif isinstance(callback, (ast.Name, ast.Attribute)):
            if isinstance(callback, ast.Name):
                fi = self.func_of(callback.id, scope)
                if fi is not None and fi.parent is not None:
                    raise CompileError(
                        "An exit callback cannot be a nested function",
                        callback.lineno,
                    )
            call = self.exit_callback_calls.setdefault(
                id(e),
                ast.copy_location(
                    ast.Call(func=callback, args=[], keywords=[]), callback
                ),
            )
            ret = self.ty(call, scope, as_stmt=True)
        else:
            ft = self.ty(callback, scope)
            if ft == BOTTOM:
                return BOTTOM
            if not isinstance(ft, TFunc) or ft.params != ():
                raise CompileError(
                    "An exit callback must be callable without arguments",
                    callback.lineno,
                )
            ret = ft.ret
        return TFunc(frozenset(), (), ret)

    def call_native(self, path: str, e: ast.Call, scope: Scope) -> Type:
        if path == "atexit.register":
            return self.type_exit_callback(e, scope)
        if (
            self.union_seen
            and path not in ("builtins.input", "collections.defaultdict")
            and path.partition(".")[0] not in LIBS.union_checked_modules
            and path not in self.UNION_OK_NATIVES
            and any(
                self.has_union(self.ty(a, scope))
                for a in list(e.args) + [k.value for k in e.keywords]
            )
        ):
            raise CompileError(
                f"passing a union value to {path} is not supported", e.lineno
            )
        if (
            path in self.COMPARING_NATIVES and e.args
        ):  # functions comparing elements with `<` in the runtime: class elements use __lt__
            lv = self.as_list_type(self.tyv(e.args[0], scope))
            if lv is not None:
                self.touch_cmp(lv.elem, "__lt__", e, required=True)
            for a in e.args[1:2]:
                self.touch_cmp(self.tyv(a, scope), "__lt__", e, required=True)
        if path in SORTED_SLICE_FUNCS:
            node = self.sorted_slice_call(path, e)
            self.dunder_calls[id(e)] = node  # codegen emits the same expression
            return self.ty(node, scope)
        if path == "sys.exit":
            if len(e.args) > 1 or e.keywords:
                raise CompileError("sys.exit takes 0 or 1 arguments", e.lineno)
            if e.args:
                t = self.ty(e.args[0], scope)
                if t not in (BOTTOM, INT, BOOL, STR, NONE):
                    raise CompileError(
                        f"sys.exit takes int, str, or None ({t})", e.lineno
                    )
            return NONE
        if path == OS_GETENV:
            if e.keywords or not 1 <= len(e.args) <= 2:
                raise CompileError(
                    "os.getenv takes a key and an optional default", e.lineno
                )
            if self.tyv(e.args[0], scope) not in (BOTTOM, STR):
                raise CompileError("os.getenv key must be str", e.lineno)
            if len(e.args) == 1:
                return opt_of(STR)
            try:
                return join(
                    STR,
                    self.ty(e.args[1], scope),
                    self.lossy_cb(e, "os.getenv"),
                )
            except JoinError:
                raise CompileError(
                    "the os.getenv default type cannot be combined with str",
                    e.lineno,
                )
        if path in COPYFUNCS:
            if len(e.args) != 1 or e.keywords:
                raise CompileError(f"{path} takes 1 argument", e.lineno)
            return self.ty(e.args[0], scope)
        if path.startswith("operator."):
            return self.call_operator(path, e, scope)
        if (
            path in LIBS.funcs
        ):  # library functions and constructors (libs registry)
            return LIBS.type_call(self, LIBS.funcs[path], e, scope)
        if path in ITERTOOLS:
            return self.call_itertools(path, e, scope)
        if path in CTORS:
            return self.call_collection(path, e, scope)
        if path in GENERIC:
            return self.call_generic(path, e, scope)
        raise CompileError(
            f"{path} is not supported (not a function or not implemented)",
            e.lineno,
        )

    def bind_args(
        self, fi: FuncInfo, e: ast.Call, scope: Scope, skip: int = 0
    ) -> list[ast.expr]:
        """Rearrange actual arguments (positional, keyword, defaults) to the parameter order (params after skip; skip covers self/cls).

        Pass leftover positional arguments to *args as `tuple([...])`, and leftover keyword arguments to **kwargs as `{"name": value}`.
        For `f(*seq)`, index the sequence after evaluating it once at the call site.
        """
        if any(k.arg is None for k in e.keywords):
            raise CompileError("** expansion is not supported", e.lineno)
        n_pos = fi.n_pos - skip
        pos_names = [p.name for p in fi.params[skip : fi.n_pos]]

        def synth(node: ast.expr) -> ast.expr:
            ast.copy_location(node, e)
            ast.fix_missing_locations(node)
            return node

        def const(v) -> ast.expr:
            return synth(ast.Constant(value=v))

        args = list(e.args)
        star: ast.Starred | None = None
        if args and isinstance(args[-1], ast.Starred):
            star = args[-1]
            args.pop()
        if any(isinstance(a, ast.Starred) for a in args):
            raise CompileError(
                "starred arguments are supported only as the last positional argument",
                e.lineno,
            )
        rest_expr: ast.expr | None = (
            None  # remainder of a starred argument for *args (expression expanded into a tuple)
        )
        if star is not None:
            val = star.value
            st = unopt(self.ty(val, scope))
            if isinstance(
                st, TTuple
            ):  # length is known, so use elements as positional arguments
                args += [
                    synth(
                        ast.Subscript(value=val, slice=const(i), ctx=ast.Load())
                    )
                    for i in range(len(st.elems))
                ]
            elif isinstance(st, (TList, TVTuple, TIter)) or st == BOTTOM:
                seq = val
                if isinstance(st, TIter):
                    # An iterator cannot be subscripted; subscript and slice a
                    # synthesized list(...) expression instead.
                    seq = synth(
                        ast.Call(
                            func=synth(ast.Name(id="list", ctx=ast.Load())),
                            args=[val],
                            keywords=[],
                        )
                    )
                    self.star_seq_nodes[id(e)] = seq
                need = max(
                    n_pos - len(args), 0
                )  # positional arguments to take from the starred argument
                self.star_arg_counts[id(e)] = (need, fi.vararg is None)
                if need and any(
                    fi.defaults[skip + len(args) + j] is not None
                    for j in range(need)
                ):
                    raise CompileError(
                        "a starred argument followed by a parameter with a default is not supported",
                        e.lineno,
                    )
                args += [
                    synth(
                        ast.Subscript(value=seq, slice=const(j), ctx=ast.Load())
                    )
                    for j in range(need)
                ]
                if fi.vararg is not None:
                    rest_expr = synth(
                        ast.Subscript(
                            value=seq,
                            slice=synth(
                                ast.Slice(
                                    lower=const(need), upper=None, step=None
                                )
                            ),
                            ctx=ast.Load(),
                        )
                    )
            else:
                raise CompileError(
                    f"starred arguments support only lists and tuples ({st})",
                    e.lineno,
                )
        bound_pos: list[ast.expr | None] = [None] * n_pos
        extras: list[ast.expr] = []
        for i, a in enumerate(args):
            if i < n_pos:
                bound_pos[i] = a
            else:
                extras.append(a)
        if extras and fi.vararg is None:
            raise CompileError(
                f"function {fi.name} takes {n_pos} arguments but {len(args)} were passed",
                e.lineno,
            )
        kw_bound: dict[str, ast.expr] = {}
        kw_extra: list[tuple[str, ast.expr]] = []
        for k in e.keywords:
            if k.arg in pos_names:
                i = pos_names.index(k.arg)
                if bound_pos[i] is not None:
                    raise CompileError(
                        f"function {fi.name} argument {k.arg} is passed twice",
                        e.lineno,
                    )
                bound_pos[i] = k.value
            elif k.arg in fi.kwonly_names:
                if k.arg in kw_bound:
                    raise CompileError(
                        f"function {fi.name} argument {k.arg} is passed twice",
                        e.lineno,
                    )
                kw_bound[k.arg] = k.value
            elif fi.kwarg is not None:
                assert k.arg is not None
                kw_extra.append((k.arg, k.value))
            else:
                raise CompileError(
                    f"function {fi.name} has no argument {k.arg}", e.lineno
                )
        bound: list[ast.expr] = []
        for i, b in enumerate(bound_pos):
            if b is None:
                b = fi.defaults[skip + i]
                if b is None:
                    if not e.keywords:
                        raise CompileError(
                            f"function {fi.name} takes {n_pos} arguments but {len(args)} were passed",
                            e.lineno,
                        )
                    raise CompileError(
                        f"function {fi.name} argument {pos_names[i]} is missing",
                        e.lineno,
                    )
            bound.append(b)
        for j, name in enumerate(fi.kwonly_names):
            b = kw_bound.get(name)
            if b is None:
                b = fi.defaults[fi.n_pos + j]
                if b is None:
                    raise CompileError(
                        f"function {fi.name} argument {name} is missing",
                        e.lineno,
                    )
            bound.append(b)
        if fi.vararg is not None:
            elts: list[ast.expr] = list(extras)
            if rest_expr is not None:
                elts.append(synth(ast.Starred(value=rest_expr, ctx=ast.Load())))
            bound.append(
                synth(
                    ast.Call(
                        func=synth(ast.Name(id="tuple", ctx=ast.Load())),
                        args=[synth(ast.List(elts=elts, ctx=ast.Load()))],
                        keywords=[],
                    )
                )
            )
        if fi.kwarg is not None:
            bound.append(
                synth(
                    ast.Dict(
                        keys=[const(name) for name, _ in kw_extra],
                        values=[v for _, v in kw_extra],
                    )
                )
            )
        return bound

    def call_user(
        self, fi: FuncInfo, e: ast.Call, scope: Scope, skip: int = 0
    ) -> Type:
        bound = self.bind_args(fi, e, scope, skip)
        self.bound[id(e)] = bound
        for a, p in zip(bound, fi.params[skip:]):
            at = self.ty(a, scope)
            if self.final and isinstance(a, ast.Name):
                var = self.var_of(a, scope)
                if var is not None:
                    self.argument_vars[a] = var
            if fi.kwarg is not None and p is fi.kwarg:
                if isinstance(p.raw, TDict) and isinstance(at, TDict):
                    try:
                        val = join(
                            p.raw.val, at.val, self.lossy_cb(e, "**kwargs")
                        )
                    except JoinError:
                        val = union_of(p.raw.val, at.val)
                    new = TDict(
                        p.raw.key if p.raw.key != BOTTOM else at.key, val
                    )
                    if new != p.raw:
                        p.raw = new
                        self.mark_changed()
                elif p.raw == BOTTOM:
                    p.raw = at
                    self.mark_changed()
                continue  # the call-site dict is converted to the parameter's value union when emitted
            if not self.final:
                p.raw = self.widen(
                    p.raw,
                    at,
                    e,
                    f"argument {p.name} of {fi.name}",
                    f"type of argument {p.name} of {fi.name} differs between calls",
                    " (calls with different types are not supported)",
                )
                # list/dict/set are passed by reference, so propagate types decided inside the function to caller variables
                if is_shared_ref(p.ty):
                    self.refine(a, p.ty, scope)
        if fi.group:
            for other in fi.group[1:]:
                for a, p in zip(bound, other.params[skip:]):
                    if p is other.kwarg or self.final:
                        continue
                    p.raw = self.widen(
                        p.raw,
                        self.ty(a, scope),
                        e,
                        f"argument {p.name} of {fi.name}",
                        f"type of argument {p.name} of {fi.name} differs between calls",
                        " (calls with different types are not supported)",
                    )
                if not other.called:
                    other.called = True
                    self.mark_changed()
        if not fi.called:
            fi.called = True
            self.mark_changed()
        return fi.ret

    def args_exact(self, e: ast.Call, n: int, what: str) -> None:
        if len(e.args) != n or e.keywords:
            raise CompileError(f"{what} takes {n} arguments", e.lineno)

    # --- builtins ---
    @staticmethod
    def contains_array(t: Type) -> bool:
        if isinstance(t, TArray):
            return True
        if isinstance(t, TOpt):
            return Infer.contains_array(t.inner)
        if isinstance(t, (TList, TSet, TDeque, TVTuple, TIter)):
            return Infer.contains_array(t.elem)
        if isinstance(t, TDict):
            return Infer.contains_array(t.key) or Infer.contains_array(t.val)
        if isinstance(t, TTuple):
            return any(Infer.contains_array(x) for x in t.elems)
        return False

    @staticmethod
    def array_codes(t: Type) -> set:
        """The typecode of array (and range, bytearray) inside the type."""
        if isinstance(t, TArray):
            return {t.code} | Infer.array_codes(t.elem)
        if isinstance(t, TOpt):
            return Infer.array_codes(t.inner)
        if isinstance(t, (TList, TSet, TDeque, TVTuple, TIter)):
            return Infer.array_codes(t.elem)
        if isinstance(t, TDict):
            return Infer.array_codes(t.key) | Infer.array_codes(t.val)
        if isinstance(t, TTuple):
            return set().union(*(Infer.array_codes(x) for x in t.elems))
        return set()

    def text_of(self, e: ast.expr, scope: Scope, line: int | None) -> Type:
        """The type of a displayed value (print, str, repr, format, f-strings). array is unsupported because its display differs from list (array('i', ...))."""
        t = self.ty(e, scope)
        if isinstance(t, TRange):
            return t
        if self.contains_array(t):
            if "range" in self.array_codes(t):
                raise CompileError(
                    "printing a range is not supported (use list(range(...)) or extract its elements)",
                    line,
                )
            raise CompileError(
                "printing an array is not supported (use tolist() or extract its elements)",
                line,
            )
        return t

    def bi_print(self, e: ast.Call, scope: Scope) -> Type:
        for a in e.args:
            if isinstance(a, ast.Starred):
                t = self.ty(a.value, scope)
                if t != BOTTOM and self.as_list_type(t) is None:
                    raise CompileError(
                        f"print(*{t}) is not supported (only iterable types)",
                        e.lineno,
                    )
                continue
            self.text_of(a, scope, e.lineno)
        for k in e.keywords:
            if k.arg == "file":
                path = self.native_path(k.value, scope)
                if path in ("sys.stdout", "sys.stderr"):
                    continue
                if path == "sys.__stdin__" or (
                    path == "sys.stdin" and not self.rebinds_stdio
                ):
                    raise CompileError(
                        "print() cannot write to the original standard input stream",
                        e.lineno,
                    )
                if not is_text_stream_type(self.ty(k.value, scope)):
                    raise CompileError(
                        "print() file must be a text stream or None", e.lineno
                    )
                continue
            if k.arg == "flush":
                self.ty(k.value, scope)
                continue
            if k.arg not in ("sep", "end"):
                raise CompileError(
                    f"print does not support keyword {k.arg}", e.lineno
                )
            t = self.ty(k.value, scope)
            if t != STR:
                raise CompileError(f"print's {k.arg} must be str", e.lineno)
        return NONE

    def bi_open(self, e: ast.Call, scope: Scope) -> Type:
        return LIBS.type_call(
            self, LIBS.funcs["open"], e, scope
        )  # declared in libs/file_lib.py

    def bi_format(self, e: ast.Call, scope: Scope) -> Type:
        if e.keywords or not 1 <= len(e.args) <= 2:
            raise CompileError("format takes 1 or 2 arguments", e.lineno)
        t = self.text_of(e.args[0], scope, e.lineno)
        if len(e.args) == 2:
            if self.ty(e.args[1], scope) != STR:
                raise CompileError("format spec must be str", e.lineno)
            if (
                t not in (BOTTOM, INT, BOOL, FLOAT, STR)
                and t not in LIBS.formattable_types
                and scalar_arms(t) is None
            ):
                raise CompileError(
                    f"{t} cannot be used with a format spec", e.lineno
                )
        return STR

    def bi_repr(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "repr")
        self.text_of(e.args[0], scope, e.lineno)
        return STR

    def bi_slice(self, e: ast.Call, scope: Scope) -> Type:
        return LIBS.type_call(
            self, LIBS.funcs["slice"], e, scope
        )  # declared in libs/slice_lib.py

    def bi_ascii(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "ascii")
        self.text_of(e.args[0], scope, e.lineno)
        return STR

    def bi_pow(self, e: ast.Call, scope: Scope) -> Type:
        if e.keywords or any(isinstance(a, ast.Starred) for a in e.args):
            raise CompileError(
                "pow does not support keyword or starred arguments", e.lineno
            )
        if len(e.args) == 2:
            lt, rt = self.tyv(e.args[0], scope), self.tyv(e.args[1], scope)
            if (
                is_intlike(lt)
                and is_intlike(rt)
                and is_negative_int_literal(e.args[1])
            ):
                return FLOAT
            return self.binop_ty(ast.Pow(), lt, rt, e)
        if len(e.args) != 3:
            raise CompileError("pow takes 2 or 3 arguments", e.lineno)
        for a in e.args:
            self.expect_int(self.ty(a, scope), a)
        return INT

    def bi_input(self, e: ast.Call, scope: Scope) -> Type:
        if (
            len(e.args) > 1
            or e.keywords
            or any(isinstance(a, ast.Starred) for a in e.args)
        ):
            raise CompileError(
                "input supports only one positional prompt argument", e.lineno
            )
        for a in e.args:
            self.text_of(
                a, scope, e.lineno
            )  # convert the prompt with str() and write it to stdout
        return STR

    def bi_int(self, e: ast.Call, scope: Scope) -> Type:
        if not e.args and not e.keywords:
            return INT
        base = self.int_base_arg(e)
        if base is not None:
            t0 = self.tyv(e.args[0], scope)
            if isinstance(t0, TUnion):
                if not any(a in (STR, BYTES) for a in t0.arms):
                    raise CompileError(
                        f"int({t0}, base) is not supported (only str accepts base)",
                        e.lineno,
                    )
            elif t0 not in (BOTTOM, STR, BYTES):
                raise CompileError(
                    f"int({t0}, base) is not supported (only str accepts base)",
                    e.lineno,
                )
            self.expect_int(self.tyv(base, scope), base)
            return INT
        self.args_exact(e, 1, "int")
        t = self.tyv(e.args[0], scope)
        if isinstance(t, TClass):
            return self.class_conversion(
                e, t, ("__int__", "__index__"), INT, scope
            )
        if isinstance(t, TUnion):
            if not any(
                a in (INT, BOOL, FLOAT, STR, BYTES)
                or ("int", a) in LIBS.unaries
                for a in t.arms
            ):
                raise CompileError(f"int({t}) is not supported", e.lineno)
            return INT
        if (
            t not in (BOTTOM, INT, BOOL, FLOAT, STR, BYTES)
            and ("int", t) not in LIBS.unaries
        ):
            raise CompileError(f"int({t}) is not supported", e.lineno)
        return INT

    def class_conversion(
        self,
        e: ast.Call,
        t: TClass,
        names: tuple[str, ...],
        result: Type,
        scope: Scope,
    ) -> Type:
        """When x in int(x)/float(x) is a class instance, call x.__int__() (or __index__)."""
        for name in names:
            if self.dunder(t, name) is not None:
                call = ast.copy_location(
                    ast.Call(
                        func=ast.copy_location(
                            ast.Attribute(
                                value=e.args[0], attr=name, ctx=ast.Load()
                            ),
                            e,
                        ),
                        args=[],
                        keywords=[],
                    ),
                    e,
                )
                self.dunder_calls[id(e)] = call
                r = self.ty(call, scope)
                if r not in (BOTTOM, INT, BOOL, FLOAT) or (
                    result == INT and r == FLOAT
                ):
                    raise CompileError(
                        f"{t}.{name} returned {r}, not {result} (TypeError in Python)",
                        e.lineno,
                    )
                return result
        raise CompileError(
            f"{t} cannot be passed to {'int' if result == INT else 'float'}() (neither {names[0]} nor {names[1]} exists)",
            e.lineno,
        )

    def bi_callable(self, e: ast.Call, scope: Scope) -> Type:
        """callable(x): decided statically from x's type."""
        self.args_exact(e, 1, "callable")
        a = e.args[0]
        if (
            isinstance(a, ast.Name)
            and self.var_of(a, scope) is None
            and a.id in BUILTINS
            and a.id not in self.classes
            and a.id not in self.funcs
        ):
            self.callable_results[id(e)] = (
                True  # builtins and types such as len, int
            )
            return BOOL
        if (
            isinstance(a, ast.Name)
            and self.var_of(a, scope) is None
            and (a.id in self.classes or a.id in self.funcs)
        ):
            self.callable_results[id(e)] = True  # classes and def functions
            return BOOL
        t = self.ty(a, scope)
        if t == BOTTOM:
            return BOOL
        if t == CLASS_REF or isinstance(t, (TFunc, TClassObj)):
            r = True
        elif isinstance(t, TClass):
            r = self.dunder(t, "__call__") is not None
        elif isinstance(t, TOpt):
            raise CompileError("the callable argument may be None", e.lineno)
        else:
            r = False
        self.callable_results[id(e)] = r
        return BOOL

    def bi_complex(self, e: ast.Call, scope: Scope) -> Type:
        if (
            len(e.args) == 1
            and isinstance(e.args[0], ast.Starred)
            and not e.keywords
        ):
            items = self.as_list_type(self.tyv(e.args[0].value, scope))
            if items is None or any(
                arm not in (BOTTOM, INT, BOOL, FLOAT, COMPLEX, STR)
                for arm in (
                    items.elem.arms
                    if isinstance(items.elem, TUnion)
                    else (items.elem,)
                )
            ):
                raise CompileError(
                    "complex expects a sequence of numbers", e.lineno
                )
            return COMPLEX
        names = ("real", "imag")
        if len(e.args) > 2 or any(isinstance(a, ast.Starred) for a in e.args):
            raise CompileError("complex takes at most two arguments", e.lineno)
        args = dict(zip(names, e.args))
        for kw in e.keywords:
            if kw.arg not in names or kw.arg in args:
                raise CompileError("invalid complex arguments", e.lineno)
            args[kw.arg] = kw.value
        for name, arg in args.items():
            t = self.tyv(arg, scope)
            if t == STR and name == "real" and len(args) == 1:
                continue
            if t not in (BOTTOM, INT, BOOL, FLOAT, COMPLEX):
                raise CompileError(f"complex expects a number ({t})", e.lineno)
        return COMPLEX

    def bi_float(self, e: ast.Call, scope: Scope) -> Type:
        if not e.args and not e.keywords:
            return FLOAT
        self.args_exact(e, 1, "float")
        t = self.tyv(e.args[0], scope)
        if isinstance(t, TClass):
            return self.class_conversion(
                e, t, ("__float__", "__index__"), FLOAT, scope
            )
        if (
            t not in (BOTTOM, INT, BOOL, FLOAT, STR, BYTES)
            and ("float", t) not in LIBS.unaries
        ):
            raise CompileError(f"float({t}) is not supported", e.lineno)
        return FLOAT

    def bi_str(self, e: ast.Call, scope: Scope) -> Type:
        if not e.args and not e.keywords:
            return STR
        if e.keywords:
            if e.args or len(e.keywords) != 1 or e.keywords[0].arg != "object":
                raise CompileError("str takes 1 argument", e.lineno)
            self.text_of(e.keywords[0].value, scope, e.lineno)
            return STR
        self.args_exact(e, 1, "str")
        self.text_of(e.args[0], scope, e.lineno)
        return STR

    def bi_bool(self, e: ast.Call, scope: Scope) -> Type:
        if not e.args and not e.keywords:
            return BOOL
        self.args_exact(e, 1, "bool")
        self.ty(e.args[0], scope)
        return BOOL

    def bi_len(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "len")
        t = self.tyv(e.args[0], scope)
        if isinstance(t, TClass):
            return self.class_len(t, e)
        if t not in (BOTTOM, STR, BYTES, MEMORYVIEW) and not isinstance(
            t, (TRange, TList, TTuple, TDict, TSet, TDeque, TVTuple)
        ):
            raise CompileError(f"len({t}) is not supported", e.lineno)
        return INT

    def bi_abs(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "abs")
        t = self.tyv(e.args[0], scope)
        if t == BOTTOM:
            return BOTTOM
        if is_intlike(t):
            return INT
        if t == FLOAT:
            return t
        if ("abs", t) in LIBS.unaries:
            return LIBS.unaries[("abs", t)].returns
        raise CompileError(f"abs({t}) is not supported", e.lineno)

    def bi_round(self, e: ast.Call, scope: Scope) -> Type:
        if e.keywords or not 1 <= len(e.args) <= 2:
            raise CompileError(
                "round takes a number and an optional number of digits",
                e.lineno,
            )
        t = self.tyv(e.args[0], scope)
        if isinstance(t, TUnion):
            results: list[Type] = []
            for arm in t.arms:
                if arm in (INT, BOOL):
                    results.append(INT)
                elif arm == FLOAT:
                    results.append(FLOAT if len(e.args) == 2 else INT)
                elif len(e.args) == 1 and ("round", arm) in LIBS.unaries:
                    results.append(LIBS.unaries[("round", arm)].returns)
            if not results:
                raise CompileError(f"round({t}) is not supported", e.lineno)
            if len(e.args) == 2:
                self.expect_int(self.tyv(e.args[1], scope), e.args[1])
            return union_of(*results)
        lib_round = LIBS.unaries.get(
            ("round", t)
        )  # library-type round (one argument only)
        if t not in (BOTTOM, INT, BOOL, FLOAT) and lib_round is None:
            raise CompileError(f"round({t}) is not supported", e.lineno)
        if lib_round is not None and len(e.args) == 2:
            raise CompileError(
                f"round({t}, ndigits) is not supported", e.lineno
            )
        if len(e.args) == 2:
            self.expect_int(self.tyv(e.args[1], scope), e.args[1])
            return (
                FLOAT if t == FLOAT else INT
            )  # round(x, n) yields float for float and int for int
        return INT if lib_round is None else lib_round.returns

    def bi_divmod(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 2, "divmod")
        ts = [self.tyv(x, scope) for x in e.args]
        for t in ts:
            if t not in (BOTTOM, INT, BOOL, FLOAT):
                raise CompileError(
                    f"divmod({', '.join(str(x) for x in ts)}) is not supported",
                    e.lineno,
                )
        if BOTTOM in ts:
            return BOTTOM
        return (
            TTuple((INT, INT))
            if all(is_intlike(t) for t in ts)
            else TTuple((FLOAT, FLOAT))
        )

    def _minmax(self, e: ast.Call, scope: Scope, name: str) -> Type:
        keys = [k for k in e.keywords if k.arg == "key"]
        defaults = [k for k in e.keywords if k.arg == "default"]
        if len(keys) + len(defaults) != len(e.keywords) or (keys and defaults):
            raise CompileError(
                f"{name} supports only one of key= or default=", e.lineno
            )
        if defaults:
            if len(e.args) != 1:
                raise CompileError(
                    f"{name} supports default= only with a single iterable",
                    e.lineno,
                )
            t = self.tyv(e.args[0], scope)
            dt = self.ty(
                defaults[0].value, scope
            )  # default flows into the result type, so keep Optional
            lv = None if t == BOTTOM else self.as_list_type(t)
            if t != BOTTOM and lv is None:
                raise CompileError(f"{name}({t}) is not supported", e.lineno)
            if lv is None:
                return dt
            try:
                return join(lv.elem, dt, self.lossy_cb(e, name))
            except JoinError:
                raise CompileError(
                    f"{name} default type differs from the element type: {lv.elem} and {dt}",
                    e.lineno,
                )
        if keys:
            if len(e.args) < 1:
                raise CompileError(f"{name} is missing arguments", e.lineno)
            source = e.args[0]
            if len(e.args) > 1:
                # Multiple positional arguments with key= are evaluated as a
                # list and share the single-iterable path. The key is evaluated
                # once and the first element wins ties.
                source = getattr(e, "_key_list", None)
                if source is None:
                    source = ast.copy_location(
                        ast.List(elts=list(e.args), ctx=ast.Load()), e
                    )
                    e._key_list = source  # type: ignore[attr-defined]
                self.dunder_calls[id(e)] = source
            t = self.tyv(source, scope)
            if t == BOTTOM:
                return BOTTOM
            lv = self.as_list_type(t)
            if lv is None:
                raise CompileError(f"{name}({t}) is not supported", e.lineno)
            self.fn_ret(keys[0].value, [lv.elem], scope, e)
            return lv.elem
        if len(e.args) == 1:
            t = self.tyv(e.args[0], scope)
            if t == BOTTOM:
                return BOTTOM
            lv = self.as_list_type(t)
            if lv is not None:
                return lv.elem
            raise CompileError(f"{name}({t}) is not supported", e.lineno)
        if len(e.args) < 2:
            raise CompileError(f"{name} is missing arguments", e.lineno)
        nary_mixed = False
        if len(e.args) >= 3:
            arg_types = [unopt(self.tyv(a, scope)) for a in e.args]
            nary_mixed = len(set(arg_types)) > 1 and all(
                t in (INT, FLOAT) for t in arg_types
            )
        if len(e.args) >= 3 and (
            nary_mixed or any(self.has_union(self.ty(a, scope)) for a in e.args)
        ):
            # 3+ arguments including a union rewrite to nested 2-argument calls (max(a,b,c) is max(max(a,b),c); first-on-tie is preserved)
            node = getattr(e, "_nary", None)
            if node is None:
                node = e.args[0]
                for a in e.args[1:]:
                    func = ast.copy_location(
                        ast.Name(id=name, ctx=ast.Load()), e
                    )
                    node = ast.copy_location(
                        ast.Call(func=func, args=[node, a], keywords=[]), e
                    )
                e._nary = node  # type: ignore[attr-defined]  # do not rebuild each iteration (types are recorded per node id)
            self.dunder_calls[id(e)] = node
            return self.ty(node, scope)
        if len(e.args) == 2:
            a0, a1 = (
                unopt(self.tyv(e.args[0], scope)),
                unopt(self.tyv(e.args[1], scope)),
            )
            if {a0, a1} == {INT, FLOAT}:
                return union_of(
                    INT, FLOAT
                )  # Python returns one of the operands
        t = BOTTOM
        for a in e.args:
            at = self.tyv(a, scope)
            try:
                t = join(t, at, self.lossy_cb(e, name))
            except JoinError:
                raise CompileError(
                    f"{name} argument types differ: {t} and {at}", e.lineno
                )
        return t

    def bi_min(self, e: ast.Call, scope: Scope) -> Type:
        return self._minmax(e, scope, "min")

    def bi_max(self, e: ast.Call, scope: Scope) -> Type:
        return self._minmax(e, scope, "max")

    def bi_sum(self, e: ast.Call, scope: Scope) -> Type:
        starts = [k.value for k in e.keywords if k.arg == "start"]
        if (
            len(e.keywords) != len(starts)
            or not 1 <= len(e.args) + len(starts) <= 2
            or len(e.args) > 2
        ):
            raise CompileError(
                "sum takes an iterable and an optional start", e.lineno
            )
        if len(e.args) == 2 or starts:
            t = self.tyv(e.args[0], scope)
            st = self.tyv(e.args[1] if len(e.args) == 2 else starts[0], scope)
            lv = None if t == BOTTOM else self.as_list_type(t)
            if t != BOTTOM and lv is None:
                raise CompileError(f"sum({t}) is not supported", e.lineno)
            if lv is None or lv.elem == BOTTOM:
                return st
            if lv.elem == COMPLEX and st in (INT, BOOL, FLOAT):
                return COMPLEX
            if isinstance(lv.elem, TUnion):
                return self.union_sum_type(
                    st, lv.elem, e
                )  # sum of list[union] (union of possible addition result types)
            if (
                LIBS.is_opaque(st) and LIBS.binop_type("+", st, lv.elem) == st
            ):  # e.g. sum(list_of_timedelta, timedelta())
                return st
            try:
                if isinstance(st, TList):
                    return join(
                        st,
                        lv.elem
                        if isinstance(lv.elem, TList)
                        else TList(lv.elem),
                        self.lossy_cb(e, "sum"),
                    )
                if (
                    st in (BOTTOM, INT, BOOL, FLOAT) or LIBS.is_numeric(st)
                ) and (
                    lv.elem in (INT, BOOL, FLOAT) or LIBS.is_numeric(lv.elem)
                ):
                    return join(
                        INT if st == BOOL else st,
                        INT if lv.elem == BOOL else lv.elem,
                        self.lossy_cb(e, "sum"),
                    )
            except JoinError:
                pass
            raise CompileError(
                f"sum does not support element type {lv.elem} with start type {st}",
                e.lineno,
            )
        t = self.tyv(e.args[0], scope)
        if t == BOTTOM:
            return BOTTOM
        lv = self.as_list_type(t)
        if lv is not None and t != STR:
            if is_intlike(lv.elem):
                return INT
            if lv.elem == FLOAT or LIBS.is_numeric(lv.elem):
                return lv.elem
            if isinstance(lv.elem, TUnion):
                return self.union_sum_type(
                    None, lv.elem, e
                )  # sum of list[union]: union of addition results starting from 0
            if lv.elem == BOTTOM:
                return BOTTOM
            if (
                LIBS.is_opaque(lv.elem)
                and LIBS.binop_type("+", INT, lv.elem) == lv.elem
            ):  # sum(list_of_Decimal): 0 + element
                return lv.elem
        raise CompileError(f"sum({t}) is not supported", e.lineno)

    def union_sum_type(
        self, start: Type | None, elem: Type, e: ast.Call
    ) -> Type:
        """Result type of sum over list[union]: union of possible types when adding each arm to the accumulator (start, or int 0)."""
        from .types import union_merge

        cur: Type = INT if start is None else start
        for _ in range(8):
            new = cur
            for a in cur.arms if isinstance(cur, TUnion) else (cur,):
                for b in elem.arms:  # type: ignore[attr-defined]
                    try:
                        r = self.binop_ty(ast.Add(), a, b, e)
                    except CompileError:
                        continue  # that pair raises TypeError at runtime
                    new = union_merge(new, r)
            if new == cur:
                return cur
            cur = new
        raise CompileError(
            "cannot determine the result type of sum over a union", e.lineno
        )

    def bi_sorted(self, e: ast.Call, scope: Scope) -> Type:
        if len(e.args) != 1:
            raise CompileError("sorted takes 1 argument", e.lineno)
        key = None
        for k in e.keywords:
            if k.arg == "key":
                key = k.value
                continue
            if k.arg != "reverse":
                raise CompileError(
                    f"sorted does not support keyword {k.arg}", e.lineno
                )
            self.tyv(k.value, scope)
        t = self.tyv(e.args[0], scope)
        if t == BOTTOM:
            return t
        lv = self.as_list_type(t)
        if lv is None:
            raise CompileError(f"sorted({t}) is not supported", e.lineno)
        if key is not None and not (
            isinstance(key, ast.Constant) and key.value is None
        ):
            self.fn_ret(key, [lv.elem], scope, e)
        else:
            self.touch_cmp(lv.elem, "__lt__", e, required=True)
        return lv

    def bi_reversed(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "reversed")
        t = self.tyv(e.args[0], scope)
        if t == BOTTOM or isinstance(t, TList):
            return t
        if isinstance(t, TRange):
            return TIter(INT)
        if t == STR:
            return TList(STR)  # list of one-character strings in reverse order
        if isinstance(t, TVTuple):
            return TList(t.elem)
        if (
            isinstance(t, TTuple)
            and t.elems
            and all(e == t.elems[0] for e in t.elems)
        ):
            return TList(t.elems[0])
        raise CompileError(f"reversed({t}) is not supported", e.lineno)

    def bi_bytearray(self, e: ast.Call, scope: Scope) -> Type:
        """bytearray(), bytearray(n), bytearray(bytes), bytearray(sequence of ints), bytearray(str, encoding)."""
        self.used_libs.add("array")  # runtime/44_array.h
        out = TArray(INT, "bytearray")
        if (
            e.keywords
            or any(isinstance(x, ast.Starred) for x in e.args)
            or len(e.args) > 2
        ):
            raise CompileError(
                "bytearray takes 0 to 2 positional arguments (keyword arguments are not supported)",
                e.lineno,
            )
        if not e.args:
            return out
        t = self.tyv(e.args[0], scope)
        if len(e.args) == 2:
            if t not in (BOTTOM, STR) or self.tyv(e.args[1], scope) not in (
                BOTTOM,
                STR,
            ):
                raise CompileError(
                    "bytearray(s, encoding) requires str for s and encoding",
                    e.lineno,
                )
            return out
        if t == BOTTOM or is_intlike(t) or t == BYTES:
            return out
        if t == STR:
            raise CompileError(
                "bytearray requires an encoding when given str (bytearray(s, 'ascii'))",
                e.lineno,
            )
        lv = self.as_list_type(t)
        if lv is None or (lv.elem != BOTTOM and not is_intlike(lv.elem)):
            raise CompileError(
                f"bytearray({t}) is not supported (int, bytes, or a sequence of ints)",
                e.lineno,
            )
        return out

    def bi_bytes(self, e: ast.Call, scope: Scope) -> Type:
        """bytes(), bytes(n), bytes(bytes), bytes(sequence of ints), bytes(str, encoding)."""
        if (
            e.keywords
            or any(isinstance(x, ast.Starred) for x in e.args)
            or len(e.args) > 2
        ):
            raise CompileError(
                "bytes takes 0 to 2 positional arguments (keyword arguments are not supported)",
                e.lineno,
            )
        if not e.args:
            return BYTES
        t = self.tyv(e.args[0], scope)
        if len(e.args) == 2:
            if t not in (BOTTOM, STR) or self.tyv(e.args[1], scope) not in (
                BOTTOM,
                STR,
            ):
                raise CompileError(
                    "bytes(s, encoding) requires str for s and encoding",
                    e.lineno,
                )
            return BYTES
        if t == BOTTOM or is_intlike(t) or t in (BYTES, MEMORYVIEW):
            return BYTES
        if t == STR:
            raise CompileError(
                "bytes requires an encoding when given str (bytes(s, 'ascii'))",
                e.lineno,
            )
        if (
            isinstance(t, TArray) and len(t.code) == 1 and t.code != "B"
        ):  # bytes(array) is raw array memory (not a sequence of element ints)
            raise CompileError(
                f"bytes(array('{t.code}')) is not supported (raw array memory is not exposed; use bytes(list(a)))",
                e.lineno,
            )
        lv = self.as_list_type(t)
        if lv is None or (lv.elem != BOTTOM and not is_intlike(lv.elem)):
            raise CompileError(
                f"bytes({t}) is not supported (int, bytes, or a sequence of ints)",
                e.lineno,
            )
        return BYTES

    def bi_memoryview(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "memoryview")
        t = self.tyv(e.args[0], scope)
        if t not in (BOTTOM, BYTES, MEMORYVIEW):
            raise CompileError(
                "memoryview currently supports bytes and read-only memoryviews",
                e.lineno,
            )
        return MEMORYVIEW

    def bi_list(self, e: ast.Call, scope: Scope) -> Type:
        if not e.args:
            raise CompileError(
                "cannot determine the type of list(); use an annotated [] instead",
                e.lineno,
            )
        self.args_exact(e, 1, "list")
        t = self.tyv(e.args[0], scope)
        if t == BOTTOM:
            return t
        lv = self.as_list_type(t)
        if lv is None:
            raise CompileError(f"list({t}) is not supported", e.lineno)
        return lv

    def bi_set(self, e: ast.Call, scope: Scope) -> Type:
        if not e.args and not e.keywords:
            return TSet(BOTTOM)
        self.args_exact(e, 1, "set")
        t = self.tyv(e.args[0], scope)
        if t == BOTTOM:
            return BOTTOM
        lv = self.as_list_type(t)
        if lv is None:
            raise CompileError(f"set({t}) is not supported", e.lineno)
        return TSet(lv.elem)

    def bi_frozenset(self, e: ast.Call, scope: Scope) -> Type:
        if not e.args and not e.keywords:
            return TFrozenSet(BOTTOM)
        self.args_exact(e, 1, "frozenset")
        t = self.tyv(e.args[0], scope)
        if t == BOTTOM:
            return BOTTOM
        lv = self.as_list_type(t)
        if lv is None:
            raise CompileError(
                f"frozenset({t}) supports only iterable values", e.lineno
            )
        return TFrozenSet(lv.elem)

    def bi_dict(self, e: ast.Call, scope: Scope) -> Type:
        if not e.args and not e.keywords:
            return TDict(BOTTOM, BOTTOM)
        if len(e.args) == 1 and not e.keywords:
            t = self.tyv(e.args[0], scope)
            if t == BOTTOM or isinstance(t, TDict):
                return t  # dict(d) is a shallow copy of d
            lv = self.as_list_type(
                t
            )  # dict(pair sequence): list of tuples, zip, items(), generator expression
            elem_t = lv.elem if lv is not None else None
            if elem_t == BOTTOM:
                return TDict(BOTTOM, BOTTOM)
            if isinstance(elem_t, TTuple) and len(elem_t.elems) == 2:
                self.check_hashable(elem_t.elems[0], e, "dict key")
                return TDict(elem_t.elems[0], elem_t.elems[1])
        raise CompileError(
            "dict() supports no arguments, copying one dict, or a sequence of (key, value) pairs"
            "(use an annotation such as {} or dict[K, V])",
            e.lineno,
        )

    def bi_range(self, e: ast.Call, scope: Scope) -> Type:
        if not 1 <= len(e.args) <= 3 or e.keywords:
            raise CompileError("range takes 1 to 3 arguments", e.lineno)
        for a in e.args:
            self.expect_int(self.tyv(a, scope), a)
        return TRange()

    def bi_any(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "any")
        t = self.tyv(e.args[0], scope)
        if t != BOTTOM and self.as_list_type(t) is None:
            raise CompileError(f"any({t}) is not supported", e.lineno)
        return BOOL

    def bi_all(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "all")
        t = self.tyv(e.args[0], scope)
        if t != BOTTOM and self.as_list_type(t) is None:
            raise CompileError(f"all({t}) is not supported", e.lineno)
        return BOOL

    def iter_elems(
        self, args: list[ast.expr], scope: Scope, what: str, node: ast.Call
    ) -> list[Type] | None:
        """The element type of the iterables, or None if any is undecided."""
        elems: list[Type] = []
        for a in args:
            t = self.tyv(a, scope)
            if t == BOTTOM:
                elems.append(BOTTOM)
                continue
            lv = self.as_list_type(t)
            if lv is None:
                raise CompileError(
                    f"cannot iterate the target of {what}: {t}", node.lineno
                )
            elems.append(lv.elem)
        return None if BOTTOM in elems else elems

    def bi_map(self, e: ast.Call, scope: Scope) -> Type:
        if len(e.args) < 2 or e.keywords:
            raise CompileError(
                "map takes a function and one or more iterables", e.lineno
            )
        elems = self.iter_elems(e.args[1:], scope, "map", e)
        if elems is None:
            return BOTTOM
        return TIter(self.fn_ret(e.args[0], elems, scope, e))

    def class_reference_type(self, t: Type, node: ast.AST) -> Type:
        t = unopt(t)
        if t == BOTTOM:
            return BOTTOM
        if isinstance(t, TUnion):
            for arm in t.arms:
                self.class_reference_type(arm, node)
        elif t not in (
            INT,
            FLOAT,
            COMPLEX,
            BOOL,
            STR,
            BYTES,
            NONE,
            CLASS_REF,
            EXC,
        ) and not isinstance(
            t,
            (
                TClass,
                TRange,
                TRangeFunc,
                TList,
                TDict,
                TSet,
                TTuple,
                TVTuple,
                TDeque,
                TIter,
                TFunc,
            ),
        ):
            raise CompileError(
                f"Class references for {t} are not supported",
                getattr(node, "lineno", None),
            )
        return CLASS_REF

    def bi_type(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "type")
        return self.class_reference_type(self.ty(e.args[0], scope), e)

    def bi_iter(self, e: ast.Call, scope: Scope) -> Type:
        if len(e.args) == 2 and not e.keywords:
            f = e.args[0]
            self.ty(e.args[1], scope)
            if (
                isinstance(f, ast.Name)
                and self.var_of(f, scope) is None
                and self.func_of(f.id, scope) is None
                and f.id == "input"
            ):
                return TIter(STR)
            if isinstance(f, ast.Lambda):
                return TIter(self.lambda_ty(f, [], scope))
            ft = self.ty(f, scope)
            if isinstance(ft, TFunc):
                if ft.params is None or len(ft.params) != 0:
                    raise CompileError(
                        "the iter two-argument form requires a callable that takes no arguments",
                        e.lineno,
                    )
                if ft.ret == BOTTOM:
                    raise CompileError(
                        "cannot determine the return type of the iter two-argument callable",
                        e.lineno,
                    )
                return TIter(ft.ret)
            raise CompileError(
                "the iter two-argument form supports only callables that take no arguments",
                e.lineno,
            )
        self.args_exact(e, 1, "iter")
        t = self.tyv(e.args[0], scope)
        if t == BOTTOM:
            return TIter(BOTTOM)
        if isinstance(t, TIter):
            return t
        lv = self.as_list_type(t)
        if lv is None:
            raise CompileError(
                f"iter({t}) is not supported (only iterable types; callable objects are not supported)",
                e.lineno,
            )
        return TIter(lv.elem)

    def bi_next(self, e: ast.Call, scope: Scope) -> Type:
        if e.keywords or not 1 <= len(e.args) <= 2:
            raise CompileError(
                "next takes an iterator and an optional default", e.lineno
            )
        t = value_type(self.ty(e.args[0], scope))
        if isinstance(e.args[0], ast.GeneratorExp) and isinstance(t, TList):
            t = TIter(
                t.elem
            )  # next(generator): the first element (codegen stops after it)
        if is_text_stream_type(t):
            elem = STR  # next(text stream): the next line, including its trailing newline
        elif t != BOTTOM and not isinstance(t, TIter):
            raise CompileError(
                f"next takes an iterator from iter(...) or a generator expression ({t})",
                e.lineno,
            )
        else:
            elem = BOTTOM if t == BOTTOM else t.elem  # type: ignore[union-attr]
        if len(e.args) == 1:
            return elem
        dt = self.ty(e.args[1], scope)
        try:
            return join(elem, dt, self.lossy_cb(e, "next"))
        except JoinError:
            raise CompileError(
                f"next default type differs from the element type: {elem} and {dt}",
                e.lineno,
            )

    def bi___nn(self, e: ast.Call, scope: Scope) -> Type:
        """Extract a value known not to be None (inserted into the AST by optional.py)."""
        self.args_exact(e, 1, "__nn")
        return self.tyv(e.args[0], scope)

    def bi___type_is(self, e: ast.Call, scope: Scope) -> Type:
        """type(x) is T: exact type match (unlike isinstance, bool is not int and a derived class is not its base)."""
        self.args_exact(e, 2, "type")
        self.ty(e.args[0], scope)
        try:
            specs = self.isinstance_specs(e.args[1], scope, e)
        except CompileError:
            raise CompileError(
                "type(x) can be compared with a class name or int / float / str / bool / list / dict / set / tuple / bytes / slice",
                e.lineno,
            )
        if len(specs) != 1:
            raise CompileError("type(x) is compared with one type", e.lineno)
        return BOOL

    def bi_isinstance(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 2, "isinstance")
        self.ty(e.args[0], scope)
        self.isinstance_specs(e.args[1], scope, e)
        return BOOL

    def bi_hash(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "hash")
        t = self.ty(e.args[0], scope)
        self.check_hashable(t, e, "hash argument")
        return INT

    def bi_tuple(self, e: ast.Call, scope: Scope) -> Type:
        if e.keywords or len(e.args) > 1:
            raise CompileError("tuple takes 0 or 1 arguments", e.lineno)
        if not e.args:
            return TVTuple(BOTTOM)
        t = self.tyv(e.args[0], scope)
        if t == BOTTOM or isinstance(t, TVTuple):
            return t if t != BOTTOM else TVTuple(BOTTOM)
        lv = self.as_list_type(t)
        if lv is None:
            raise CompileError(
                f"tuple({t}) is not supported (only iterable types)", e.lineno
            )
        return TVTuple(lv.elem)

    def bi_filter(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 2, "filter")
        elems = self.iter_elems(e.args[1:], scope, "filter", e)
        if elems is None:
            return BOTTOM
        f = e.args[0]
        if not (isinstance(f, ast.Constant) and f.value is None):
            self.fn_ret(f, elems, scope, e)
        return TIter(elems[0])

    def bi_enumerate(self, e: ast.Call, scope: Scope) -> Type:
        """Enumerate outside a for statement is treated as a list of (index, element) tuples."""
        if not 1 <= len(e.args) <= 2 or e.keywords:
            raise CompileError("enumerate takes 1 to 2 arguments", e.lineno)
        if len(e.args) == 2:
            self.expect_int(self.tyv(e.args[1], scope), e.args[1])
        elem = TTuple((INT, self.iter_elem(e.args[0], scope)))
        return TIter(elem) if self.is_lazy_iter(e, scope) else TList(elem)

    def bi_zip(self, e: ast.Call, scope: Scope) -> Type:
        """Zip outside a for statement is treated as a list of element tuples."""
        if len(e.args) < 2 or e.keywords:
            raise CompileError("zip takes at least 2 arguments", e.lineno)
        elem = TTuple(tuple(self.iter_elem(a, scope) for a in e.args))
        return TIter(elem) if self.is_lazy_iter(e, scope) else TList(elem)

    # --- methods ---
    # bytes methods: name -> (min args, max args, return type). Arguments are bytes (split and strip also accept None),
    # the second argument of split and the third of replace are int
    BYTES_METHODS = {
        "split": (0, 2, TList(BYTES)),
        "rsplit": (0, 2, TList(BYTES)),
        "splitlines": (0, 1, TList(BYTES)),
        "strip": (0, 1, BYTES),
        "lstrip": (0, 1, BYTES),
        "rstrip": (0, 1, BYTES),
        "decode": (0, 2, STR),
        "hex": (0, 0, STR),
        "startswith": (1, 1, BOOL),
        "endswith": (1, 1, BOOL),
        "find": (1, 3, INT),
        "rfind": (1, 3, INT),
        "count": (1, 3, INT),
        "replace": (2, 3, BYTES),
        "upper": (0, 0, BYTES),
        "lower": (0, 0, BYTES),
        "isdigit": (0, 0, BOOL),
        "isalpha": (0, 0, BOOL),
        "isalnum": (0, 0, BOOL),
        "isspace": (0, 0, BOOL),
        "join": (1, 1, BYTES),
    }

    def bytes_method(self, e: ast.Call, scope: Scope, name: str) -> Type:
        spec = self.BYTES_METHODS.get(name)
        if spec is None:
            raise CompileError(
                f"bytes method {name} is not supported", e.lineno
            )
        lo, hi, ret = spec
        if (
            e.keywords
            or any(isinstance(a, ast.Starred) for a in e.args)
            or not lo <= len(e.args) <= hi
        ):
            raise CompileError(
                f"bytes.{name} takes {lo} to {hi} positional arguments",
                e.lineno,
            )
        for i, a in enumerate(e.args):
            t = self.tyv(a, scope)
            if name == "decode" or t == BOTTOM:
                continue
            if name == "join":
                lv = self.as_list_type(t)
                if lv is None or lv.elem not in (BYTES, BOTTOM):
                    raise CompileError(
                        f"bytes.join takes a list of bytes ({t})", e.lineno
                    )
            elif (
                (name in ("split", "rsplit") and i == 1)
                or (name == "replace" and i == 2)
                or (name == "splitlines")
                or (name in ("find", "rfind", "count") and i >= 1)
            ):
                self.expect_int(t, a)
            elif t != BYTES and not (
                t == NONE
                and name in ("split", "rsplit", "strip", "lstrip", "rstrip")
            ):
                raise CompileError(f"bytes.{name} takes bytes ({t})", e.lineno)
        return ret

    # Replace explicit special-method calls on built-in values (x.__add__(y), etc.) with operator/builtin expressions.
    # Replace only when the result is the same as the original call (otherwise a compile error):
    #   - the method actually exists on the type (check with CPython types; list.__hash__ is None, str has no __bool__)
    #   - the argument types give the same result as the operator (int.__add__(float) returns NotImplemented, so do not replace)
    SPECIAL_UNARY_CALLS = {
        "__repr__": "repr",
        "__str__": "str",
        "__len__": "len",
        "__hash__": "hash",
        "__bool__": "bool",
        "__int__": "int",
        "__float__": "float",
        "__abs__": "abs",
    }
    SPECIAL_UNARY_OPS = {
        "__neg__": ast.USub,
        "__pos__": ast.UAdd,
        "__invert__": ast.Invert,
    }
    SPECIAL_BINOPS = {
        v: k for k, v in BINOP_DUNDERS.items() if k is not ast.MatMult
    }
    SPECIAL_COMPARES = {v: k for k, v in COMPARE_DUNDERS.items()}
    BIT_OPS = {"__and__", "__or__", "__xor__", "__lshift__", "__rshift__"}

    @staticmethod
    def python_type_of(t: Type):
        """The CPython type of values of type t (to check special methods), or None."""
        if isinstance(t, TPrim):
            return PYTHON_PRIMITIVES.get(t)
        if isinstance(t, TList) and not isinstance(t, TArray):
            return list
        return {TTuple: tuple, TVTuple: tuple, TDict: dict, TSet: set}.get(
            type(t)
        )

    def special_method_arg_ok(
        self, rtype: Type, atype: Type, name: str
    ) -> bool:
        """Whether x.__name__(y) with this argument type gives the same result as `x operator y`."""
        r, a = unopt(rtype), unopt(atype)
        if a == BOTTOM:
            return True
        if r in (INT, BOOL):
            return a in (INT, BOOL)
        if r == FLOAT:
            return a in (INT, BOOL, FLOAT) and name not in self.BIT_OPS
        if (
            name == "__mul__"
            and r in (STR, BYTES)
            or isinstance(r, (TList, TTuple, TVTuple))
            and name == "__mul__"
        ):
            return a in (INT, BOOL)
        return self.python_type_of(r) is not None and self.python_type_of(
            r
        ) is self.python_type_of(a)

    def special_method_call(
        self, e: ast.Call, rt: Type, name: str, scope: Scope
    ) -> ast.expr | None:
        """An expression replacing e (x.__name__(...)), or None if not replaceable (or an exception to make it a compile error)."""
        f = e.func
        assert isinstance(f, ast.Attribute)
        unary = (
            name in self.SPECIAL_UNARY_CALLS or name in self.SPECIAL_UNARY_OPS
        )
        binary = (
            name in self.SPECIAL_BINOPS
            or name in self.SPECIAL_COMPARES
            or name in ("__contains__", "__getitem__")
        )
        if (
            not (unary or binary)
            or isinstance(rt, (TClass, TQueue))
            or e.keywords
        ):
            return None
        pytype = self.python_type_of(rt)
        if pytype is None or getattr(pytype, name, None) is None:
            raise CompileError(
                f"method {name} of {rt} does not exist in Python (or is None)",
                e.lineno,
            )
        if len(e.args) != (0 if unary else 1):
            raise CompileError(
                f"{name} has the wrong number of arguments", e.lineno
            )
        loc = lambda n: ast.copy_location(n, e)  # noqa: E731
        if name in self.SPECIAL_UNARY_CALLS:
            builtin = self.SPECIAL_UNARY_CALLS[name]
            if self.func_of(builtin, scope) is not None:
                return None  # the user defines a function with the same name
            return loc(
                ast.Call(
                    func=loc(ast.Name(id=builtin, ctx=ast.Load())),
                    args=[f.value],
                    keywords=[],
                )
            )
        if name in self.SPECIAL_UNARY_OPS:
            return loc(
                ast.UnaryOp(op=self.SPECIAL_UNARY_OPS[name](), operand=f.value)
            )
        arg = e.args[0]
        if name not in (
            "__getitem__",
            "__contains__",
        ) and not self.special_method_arg_ok(rt, self.ty(arg, scope), name):
            raise CompileError(
                f"{rt}.{name}({self.ty(arg, scope)}) is not supported because its result differs from the operator (it returns NotImplemented)",
                e.lineno,
            )
        if name == "__getitem__":
            return loc(ast.Subscript(value=f.value, slice=arg, ctx=ast.Load()))
        if name == "__contains__":
            return loc(
                ast.Compare(left=arg, ops=[ast.In()], comparators=[f.value])
            )
        if name in self.SPECIAL_BINOPS:
            return loc(
                ast.BinOp(
                    left=f.value, op=self.SPECIAL_BINOPS[name](), right=arg
                )
            )
        return loc(
            ast.Compare(
                left=f.value,
                ops=[self.SPECIAL_COMPARES[name]()],
                comparators=[arg],
            )
        )

    def dict_fromkeys(self, e: ast.Call, scope: Scope) -> Type:
        """dict.fromkeys(iterable, value): a dict whose keys all share the same value object."""
        if (
            len(e.args) != 2
            or e.keywords
            or any(isinstance(a, ast.Starred) for a in e.args)
        ):
            raise CompileError(
                "dict.fromkeys supports only an iterable and a value as two positional arguments",
                e.lineno,
            )
        t = self.tyv(e.args[0], scope)
        lv = None if t == BOTTOM else self.as_list_type(t)
        if t != BOTTOM and lv is None:
            raise CompileError(
                f"dict.fromkeys first argument is not iterable: {t}", e.lineno
            )
        vt = self.ty(e.args[1], scope)
        key = BOTTOM if lv is None else lv.elem
        self.check_hashable(key, e, "dict key")
        return TDict(key, vt)

    def call_method(self, e: ast.Call, scope: Scope) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        if is_str_maketrans(f, scope, self.var_of, self.funcs, self.classes):
            return self.str_maketrans(e, scope)
        if self.is_dict_fromkeys(e, scope):
            return self.dict_fromkeys(e, scope)
        if (
            isinstance(f.value, ast.Name)
            and f.value.id == "int"
            and self.var_of(f.value, scope) is None
            and "int" not in self.funcs
            and "int" not in self.classes
            and f.attr in ("bit_length", "bit_count")
        ):
            self.args_exact(e, 1, f.attr)
            self.expect_int(self.tyv(e.args[0], scope), e.args[0])
            return INT
        r = self.class_call(e, scope)
        if r is not None:
            return r
        cached, self.recv_ty = self.recv_ty, None
        rt = (
            value_type(cached[1])
            if cached is not None and cached[0] is f.value
            else self.tyv(f.value, scope)
        )
        name = f.attr
        if rt == BOTTOM:
            for a in e.args:
                self.ty(a, scope)
            return BOTTOM
        if isinstance(rt, TIter) and name == "__next__":
            self.args_exact(e, 0, "__next__")
            return rt.elem
        if isinstance(rt, TIter) and name == "send":
            self.args_exact(e, 1, name)
            return rt.elem
        node = self.special_method_call(e, rt, name, scope)
        if node is not None:
            self.dunder_calls[id(e)] = node
            return self.ty(node, scope)
        if isinstance(rt, TQueue):
            return self.queue_method(e, scope, rt, name)
        if isinstance(rt, TRange):
            if name not in ("count", "index"):
                raise CompileError(
                    f"method {name} of range is not supported", e.lineno
                )
            self.args_exact(e, 1, name)
            self.expect_int(self.tyv(e.args[0], scope), e.args[0])
            return INT
        if isinstance(rt, TList):
            return self.list_method(e, scope, rt, name)
        if isinstance(rt, TDict):
            return self.dict_method(e, scope, rt, name)
        if isinstance(rt, TSet):
            return self.set_method(e, scope, rt, name)
        if isinstance(rt, TDeque):
            return self.deque_method(e, scope, rt, name)
        if rt == STR:
            return self.str_method(e, scope, name)
        if rt == BYTES:
            return self.bytes_method(e, scope, name)
        if LIBS.is_opaque(rt) or (rt, name) in LIBS.methods:
            mspec = LIBS.methods.get((rt, name))
            if mspec is None:
                raise CompileError(
                    f"method {name} of {rt} is not supported", e.lineno
                )
            return LIBS.type_call(self, mspec, e, scope)
        if is_intlike(rt) and name in ("bit_length", "bit_count"):
            self.args_exact(e, 0, name)
            return INT
        if rt == FLOAT:
            return self.float_method(e, scope, name)
        if isinstance(rt, (TTuple, TVTuple)) and name in ("count", "index"):
            self.args_exact(e, 1, name)
            return INT
        raise CompileError(f"method {name} of {rt} is not supported", e.lineno)

    def float_method(self, e: ast.Call, scope: Scope, name: str) -> Type:
        if name == "is_integer":
            self.args_exact(e, 0, name)
            return BOOL
        if name == "hex":
            self.args_exact(e, 0, name)
            return STR
        if name == "as_integer_ratio":
            self.args_exact(e, 0, name)
            return TTuple((INT, INT))
        raise CompileError(f"method {name} of float is not supported", e.lineno)

    ARRAY_METHODS = {
        "append",
        "extend",
        "insert",
        "pop",
        "remove",
        "reverse",
        "count",
        "index",
        "tolist",
        "fromlist",
    }
    BYTEARRAY_METHODS = {
        "append",
        "extend",
        "insert",
        "pop",
        "remove",
        "reverse",
        "count",
        "index",
        "clear",
        "copy",
        "decode",
        "hex",
    }

    def list_method(
        self, e: ast.Call, scope: Scope, rt: TList, name: str
    ) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        a = e.args
        if isinstance(rt, TArray):
            what = {"bytearray": "bytearray", "range": "range"}.get(
                rt.code, "array"
            )
            methods = {
                "bytearray": self.BYTEARRAY_METHODS,
                "range": {"count", "index"},
            }.get(rt.code, self.ARRAY_METHODS)
            if name not in methods:
                raise CompileError(
                    f"method {name} of {what} is not supported (methods missing from {what}, or not implemented, are rejected)",
                    e.lineno,
                )
            if name in ("decode", "hex"):
                if e.keywords or len(a) > (2 if name == "decode" else 0):
                    raise CompileError(
                        f"bytearray.{name} takes {'an encoding and error handling as positional arguments' if name == 'decode' else 'no arguments'}",
                        e.lineno,
                    )
                for x in a:
                    if self.tyv(x, scope) not in (BOTTOM, STR):
                        raise CompileError(
                            "bytearray.decode arguments must be str", e.lineno
                        )
                return STR
            if name == "tolist":
                self.args_exact(e, 0, name)
                return TList(rt.elem)
            if name == "fromlist":
                self.args_exact(e, 1, name)
                t = self.tyv(a[0], scope)
                if t != BOTTOM and not (
                    isinstance(t, TList) and not isinstance(t, TArray)
                ):
                    raise CompileError(f"fromlist takes a list ({t})", e.lineno)
                if isinstance(t, TList):
                    self.refine(f.value, TArray(t.elem, rt.code), scope)
                return NONE
        mk = (lambda t: TArray(t, rt.code)) if isinstance(rt, TArray) else TList
        if name == "__iter__":
            self.args_exact(e, 0, "__iter__")
            return TIter(rt.elem)
        if name == "append":
            self.args_exact(e, 1, "append")
            item = self.ty(a[0], scope)
            self.refine(f.value, mk(item), scope)
            self.refine_shared(a[0], item, rt.elem, scope)
            return NONE
        if name == "extend":
            self.args_exact(e, 1, "extend")
            t = self.tyv(a[0], scope)
            lv = None if t == BOTTOM else self.as_list_type(t)
            if t != BOTTOM and lv is None:
                raise CompileError(
                    f"extend argument is not iterable: {t}", e.lineno
                )
            if lv is not None:
                self.refine(
                    f.value, mk(lv.elem), scope
                )  # use only the element type even if the argument is range/array/tuple/str
            return NONE
        if name == "insert":
            self.args_exact(e, 2, "insert")
            self.expect_int(self.ty(a[0], scope), a[0])
            item = self.ty(a[1], scope)
            self.refine(f.value, mk(item), scope)
            self.refine_shared(a[1], item, rt.elem, scope)
            return NONE
        if name == "pop":
            if len(a) > 1 or e.keywords:
                raise CompileError("pop takes 0 or 1 arguments", e.lineno)
            if a:
                self.expect_int(self.ty(a[0], scope), a[0])
            return rt.elem
        if name == "sort":
            if a:
                raise CompileError(
                    "sort does not support positional arguments", e.lineno
                )
            for k in e.keywords:
                if k.arg == "key":
                    if not (
                        isinstance(k.value, ast.Constant)
                        and k.value.value is None
                    ):
                        self.fn_ret(k.value, [rt.elem], scope, e)
                    continue
                if k.arg != "reverse":
                    raise CompileError(
                        f"sort does not support keyword {k.arg}", e.lineno
                    )
                self.ty(k.value, scope)
            if not any(k.arg == "key" for k in e.keywords):
                self.touch_cmp(rt.elem, "__lt__", e, required=True)
            return NONE
        if name in ("reverse", "clear"):
            self.args_exact(e, 0, name)
            return NONE
        if name == "copy":
            self.args_exact(e, 0, name)
            return rt
        if name == "count":
            self.args_exact(e, 1, name)
            self.ty(a[0], scope)
            return INT
        if name == "index":
            if e.keywords or not 1 <= len(a) <= 3:
                raise CompileError(
                    "index takes a value and optional start and stop", e.lineno
                )
            self.ty(a[0], scope)
            for x in a[1:]:
                self.expect_int(self.ty(x, scope), x)
            return INT
        if name == "remove":
            self.args_exact(e, 1, name)
            self.touch_cmp(self.ty(a[0], scope), "__eq__", e)
            return NONE
        raise CompileError(f"list method {name} is not supported", e.lineno)

    QUEUE_ARITY = {
        "put": 1,
        "put_nowait": 1,
        "get": 0,
        "get_nowait": 0,
        "empty": 0,
        "qsize": 0,
        "full": 0,
        "task_done": 0,
        "join": 0,
    }

    def queue_method(
        self, e: ast.Call, scope: Scope, rt: TQueue, name: str
    ) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        if name not in self.QUEUE_ARITY:
            raise CompileError(
                f"method {name} of {rt} is not supported (only put, get, empty, qsize, full, task_done, join, put_nowait, and get_nowait)",
                e.lineno,
            )
        if (
            e.keywords
            or len(e.args) != self.QUEUE_ARITY[name]
            or any(isinstance(a, ast.Starred) for a in e.args)
        ):
            raise CompileError(
                f"{rt}.{name} takes {self.QUEUE_ARITY[name]} positional arguments (block and timeout are not supported)",
                e.lineno,
            )
        if name in ("put", "put_nowait"):
            self.refine(
                f.value, TQueue(self.ty(e.args[0], scope), rt.kind), scope
            )
            return NONE
        if name in ("get", "get_nowait"):
            return rt.elem
        if name in ("empty", "full"):
            return BOOL
        if name == "qsize":
            return INT
        return NONE  # task_done, join

    def deque_method(
        self, e: ast.Call, scope: Scope, rt: TDeque, name: str
    ) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        a = e.args
        if e.keywords:
            raise CompileError(
                f"deque.{name} does not support keyword arguments", e.lineno
            )
        if name in ("append", "appendleft"):
            self.args_exact(e, 1, name)
            self.refine(f.value, TDeque(self.ty(a[0], scope)), scope)
            return NONE
        if name in ("pop", "popleft"):
            self.args_exact(e, 0, name)
            return rt.elem
        if name in ("extend", "extendleft"):
            self.args_exact(e, 1, name)
            t = self.ty(a[0], scope)
            lv = None if t == BOTTOM else self.as_list_type(t)
            if t != BOTTOM and lv is None:
                raise CompileError(
                    f"deque.{name}({t}) is not supported (only iterable types)",
                    e.lineno,
                )
            if lv is not None:
                self.refine(f.value, TDeque(lv.elem), scope)
            return NONE
        if name in ("clear", "reverse"):
            self.args_exact(e, 0, name)
            return NONE
        if name == "rotate":
            if len(a) > 1:
                raise CompileError("rotate takes 0 or 1 arguments", e.lineno)
            if a:
                self.expect_int(self.ty(a[0], scope), a[0])
            return NONE
        if name == "copy":
            self.args_exact(e, 0, name)
            return rt
        if name in ("count", "index", "remove"):
            self.args_exact(e, 1, name)
            self.ty(a[0], scope)
            return NONE if name == "remove" else INT
        if name == "insert":
            self.args_exact(e, 2, name)
            self.expect_int(self.ty(a[0], scope), a[0])
            self.refine(f.value, TDeque(self.ty(a[1], scope)), scope)
            return NONE
        raise CompileError(f"deque method {name} is not supported", e.lineno)

    def counter_method(
        self, e: ast.Call, scope: Scope, rt: TDict, name: str
    ) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        a = e.args
        if e.keywords:
            raise CompileError(
                f"Counter.{name} does not support keyword arguments", e.lineno
            )
        if name == "most_common":
            if len(a) > 1:
                raise CompileError(
                    "most_common takes 0 or 1 arguments", e.lineno
                )
            if a:
                self.expect_int(self.ty(a[0], scope), a[0])
            return TList(TTuple((rt.key, INT)))
        if name == "elements":
            self.args_exact(e, 0, name)
            return TList(rt.key)
        if name == "total":
            self.args_exact(e, 0, name)
            return INT
        self.args_exact(e, 1, name)  # update / subtract
        t = self.ty(a[0], scope)
        if t == BOTTOM:
            return NONE
        if isinstance(t, TDict):
            self.refine(f.value, TDict(t.key, INT, "counter"), scope)
        else:
            lv = self.as_list_type(t)
            if lv is None:
                raise CompileError(
                    f"Counter.{name}({t}) is not supported (only an iterable, dict, or Counter)",
                    e.lineno,
                )
            self.refine(f.value, TDict(lv.elem, INT, "counter"), scope)
        return NONE

    def dict_method(
        self, e: ast.Call, scope: Scope, rt: TDict, name: str
    ) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        a = e.args
        if e.keywords:
            raise CompileError(
                f"dict.{name} does not support keyword arguments", e.lineno
            )
        if rt.kind == "counter" and name in (
            "most_common",
            "elements",
            "update",
            "subtract",
            "total",
        ):
            return self.counter_method(e, scope, rt, name)
        if name == "get":
            if len(a) == 1:
                self.ty(a[0], scope)
                return opt_of(rt.val)  # None for a missing key
            if len(a) != 2:
                raise CompileError(
                    "dict.get takes a key and an optional default", e.lineno
                )
            self.ty(a[0], scope)
            dt = self.ty(a[1], scope)
            try:
                return join(rt.val, dt, self.lossy_cb(e, "dict.get"))
            except JoinError:
                raise CompileError(
                    f"dict.get default type differs from the value type: {rt.val} and {dt}",
                    e.lineno,
                )
        if name == "keys":
            self.args_exact(e, 0, name)
            return TList(rt.key)
        if name == "values":
            self.args_exact(e, 0, name)
            return TList(rt.val)
        if name == "items":
            self.args_exact(e, 0, name)
            return TList(TTuple((rt.key, rt.val)))
        if name == "pop":
            if len(a) not in (1, 2):
                raise CompileError("pop takes 1 or 2 arguments", e.lineno)
            ts = [self.ty(x, scope) for x in a]
            if (
                len(a) == 2
            ):  # return the default for a missing key (Optional result if the default is None)
                if (
                    self.is_kwargs_receiver(f.value, scope)
                    and isinstance(a[0], ast.Constant)
                    and isinstance(a[0].value, str)
                ):
                    default = ts[1]
                    self.kwargs_pops[id(e)] = default
                    if default != BOTTOM:
                        current = rt.val if rt.val != BOTTOM else default
                        try:
                            newval = join(
                                current, default, self.lossy_cb(e, "kwargs.pop")
                            )
                        except JoinError:
                            newval = union_of(current, default)
                        if isinstance(f.value, ast.Name):
                            v = self.var_of(f.value, scope)
                            if v is not None:
                                v.raw = TDict(rt.key, newval)
                    return default
                if rt.val == BOTTOM:
                    self.refine(f.value, TDict(rt.key, ts[1]), scope)
                    return ts[1]
                try:
                    result = join(rt.val, ts[1], self.lossy_cb(e, "dict.pop"))
                except JoinError:
                    result = union_of(rt.val, ts[1])
                if ts[1] == NONE:
                    # pop(key, None) only reads the value; the stored type stays
                    return result
                self.refine(f.value, TDict(rt.key, result), scope)
                return result
            return rt.val

        if name == "setdefault":
            self.args_exact(e, 2, name)
            kt = self.ty(a[0], scope)
            vt = self.ty(a[1], scope)
            self.refine(f.value, TDict(kt, vt), scope)
            return rt.val if rt.val != BOTTOM else vt
        if name == "update":
            self.args_exact(e, 1, name)
            t = self.ty(a[0], scope)
            if t != BOTTOM and not isinstance(t, TDict):
                raise CompileError(
                    f"update argument is not a dict: {t}", e.lineno
                )
            if t != BOTTOM:
                self.refine(f.value, t, scope)
            return NONE
        if name == "clear":
            self.args_exact(e, 0, name)
            return NONE
        if name == "copy":
            self.args_exact(e, 0, name)
            return rt
        if name == "popitem":
            self.args_exact(e, 0, name)
            return TTuple((rt.key, rt.val))
        raise CompileError(f"dict method {name} is not supported", e.lineno)

    def is_kwargs_receiver(self, e: ast.expr, scope: Scope) -> bool:
        """Whether e is the **kwargs parameter of the current function."""
        if (
            not isinstance(e, ast.Name)
            or self.cur_func is None
            or self.cur_func.kwarg is None
        ):
            return False
        return self.var_of(e, scope) is self.cur_func.kwarg

    def set_method(
        self, e: ast.Call, scope: Scope, rt: TSet, name: str
    ) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        a = e.args
        if e.keywords:
            raise CompileError(
                f"set.{name} does not support keyword arguments", e.lineno
            )
        if name == "add":
            self.args_exact(e, 1, name)
            self.refine(f.value, TSet(self.ty(a[0], scope)), scope)
            return NONE
        if name in ("remove", "discard"):
            self.args_exact(e, 1, name)
            self.ty(a[0], scope)
            return NONE
        if name == "pop":
            self.args_exact(e, 0, name)
            return rt.elem
        if name in ("clear",):
            self.args_exact(e, 0, name)
            return NONE
        if name == "copy":
            self.args_exact(e, 0, name)
            return rt
        if name in (
            "update",
            "difference_update",
            "intersection_update",
            "symmetric_difference_update",
        ):
            if not a or (name == "symmetric_difference_update" and len(a) != 1):
                raise CompileError(
                    f"{name} has the wrong number of arguments", e.lineno
                )
            for x in a:
                t = self.ty(x, scope)
                lv = self.as_list_type(t) if t != BOTTOM else None
                if t != BOTTOM and lv is None:
                    raise CompileError(
                        f"{name} argument is not iterable: {t}", e.lineno
                    )
                if lv is not None and name == "update":
                    self.refine(f.value, TSet(lv.elem), scope)
            return NONE
        if name in (
            "union",
            "intersection",
            "difference",
            "symmetric_difference",
        ):
            if not a or (name == "symmetric_difference" and len(a) != 1):
                raise CompileError(
                    f"{name} has the wrong number of arguments", e.lineno
                )
            for x in a:
                t = self.ty(x, scope)
                lv = self.as_list_type(t) if t != BOTTOM else None
                if t != BOTTOM and lv is None:
                    raise CompileError(
                        f"{name} argument is not iterable: {t}", e.lineno
                    )
                if (
                    lv is not None
                    and rt.elem != BOTTOM
                    and lv.elem not in (BOTTOM, rt.elem)
                ):
                    raise CompileError(
                        f"{name} does not support operations with a set of a different element type: {rt} and {t}",
                        e.lineno,
                    )
            return rt
        if name in ("issubset", "issuperset", "isdisjoint"):
            self.args_exact(e, 1, name)
            t = self.ty(a[0], scope)
            if t != BOTTOM and self.as_list_type(t) is None:
                raise CompileError(
                    f"{name} argument is not iterable: {t}", e.lineno
                )
            return BOOL
        raise CompileError(f"set method {name} is not supported", e.lineno)
