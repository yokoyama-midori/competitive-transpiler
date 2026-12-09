"""型推論。

方式: プログラム全体を、型の表が変化しなくなるまで繰り返し解析する（不動点反復）。
- 変数の型 = その変数に代入されるすべての値の型の join
- 関数の引数の型 = すべての呼び出し元の引数の型の join
- 関数の戻り値の型 = すべての return の値の型の join
- 空のコンテナ `[]` の要素型は、後続の append などから決まる（refine）

収束後にもう 1 回走査し（final パス）、各式の型を記録する。コード生成はこの記録を使う。
"""

from __future__ import annotations

import ast
import copy
import re

from .ast_utils import is_const_expr, is_main_guard
from .errors import CompileError, Diagnostics
from .classes import EXC_ALIASES, EXC_NAMES, SYMBOLS, ClassInfer
from .strings import STR_SPECS, StrInfer
from .unions import UnionInfer
from .libs import LIBS
from .iowrap import rebinds_standard_stream
from .inference_model import FuncInfo, Scope, Var
from .libs.memoryview_lib import MEMORYVIEW
from .libs.sys_lib import STREAM_SLOTS, STDIO_METHOD_RECEIVERS
from .passes_facts import PassFacts
from .calls import BUILTIN, CLASS, EXCEPTION, SUPER, METHOD, NATIVE, OPEN_STDIN, USER, VALUE, CallTarget
from .stdlib import (
    OS_GETENV, COPYFUNCS, CTORS, SORTED_SLICE_FUNCS, GENERIC, IGNORED_MODULES, ITERTOOLS, MODULE_PATHS, star_names, OPERATOR_BINARY, OPERATOR_COMPARE,
    BUILTINS, DECORATOR_ONLY, SUPPORTED_MODULES, is_known, qualified_builtin,
)
from .scopes import stmt_lists
from .stream_types import is_text_stream_type, supports_text_stream_identity
from .webs import WebAnalysis
from .classes import BINOP_DUNDERS, COMPARE_DUNDERS
from .types import (
    MAX_TYPE_DEPTH, TArray, TQueue, BOOL, BOTTOM, BYTES, CLASS_BASE, CLASS_REF, EXC, FLOAT, FRACTION, INT, NONE, EXC_ARG, SCALAR_TYPES, STR, BoundFuncRef, FuncRef, JoinError, TClass, TClassObj, TDeque, TDict, TFunc, TFrozenSet, TIter, TList, TOpt, TOpaque, TSet, TTuple, TUnion, TVTuple, Type, is_shared_ref, is_unhashable, opt_of, scalar_arms, unopt, union_of, value_type,
    eq_family, is_complete, is_intlike, is_numeric, is_subclass, type_depth, join, union_merge,
)

INT64_MAX = 2**63 - 1


def is_negative_int_literal(e: ast.expr) -> bool:
    """True for a negative integer literal (-1 is parsed as UnaryOp(USub, 1))."""
    if isinstance(e, ast.Constant) and type(e.value) is int:
        return e.value < 0
    return (isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.USub)
            and isinstance(e.operand, ast.Constant) and type(e.operand.value) is int
            and e.operand.value > 0)


def expand_const_star_args(e: ast.Call) -> None:
    """Expand a starred constant, such as f(*(1, 2)) or s.replace(*"ab")."""
    out = []
    changed = False
    for a in e.args:
        if isinstance(a, ast.Starred) and isinstance(a.value, ast.Constant):
            v = a.value.value
            if isinstance(v, (str, bytes, tuple, list)) and all(
                    x is None or isinstance(x, (int, float, bool, str, bytes)) for x in v):
                for x in v:
                    out.append(ast.copy_location(ast.Constant(value=x), a))
                changed = True
                continue
        out.append(a)
    if changed:
        e.args = out




def is_typevar_decl(s: ast.stmt) -> bool:
    """`T = TypeVar("T")`（型変数の宣言）か。"""
    if not (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
            and isinstance(s.value, ast.Call)):
        return False
    f = s.value.func
    return (isinstance(f, ast.Name) and f.id == "TypeVar") or (
        isinstance(f, ast.Attribute) and f.attr == "TypeVar" and isinstance(f.value, ast.Name) and f.value.id == "typing")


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
    return []  # Subscript など。変数は増えない


def unsupported(node: ast.AST, what: str) -> CompileError:
    return CompileError(f"未対応の{what}: {type(node).__name__}", getattr(node, "lineno", None))


def collect_assigned(stmts: list[ast.stmt], nested: list[ast.FunctionDef] | None = None,
                     nonlocals: set[str] | None = None) -> tuple[list[str], set[str]]:
    """関数（またはモジュール）の直下で代入される名前と、global 宣言された名前。

    nested、nonlocals を渡すと、入れ子の関数の定義と、nonlocal 宣言された名前を、そこに集める
    （渡さないモジュール直下では、入れ子の関数は未対応のエラー）。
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
                    raise CompileError("nonlocal は、関数の中でのみ使えます", s.lineno)
                nonlocals.update(s.names)
            elif isinstance(s, ast.FunctionDef):
                if nested is None:
                    raise CompileError("入れ子の関数は未対応です", s.lineno)
                nested.append(s)  # 関数の名前は変数ではない。本体は、その関数の解析で扱う
            elif isinstance(s, ast.ClassDef):
                if nested is not None:
                    raise CompileError("関数の中の class は未対応です", s.lineno)

    walk(stmts)
    return assigned, globals_


def walrus_names(s: ast.stmt) -> list[str]:
    """文 s の式の中の `(x := ...)` が代入する名前（入れ子の関数と lambda の中は、それ自身のもの）。"""
    out: list[str] = []

    def walk(n: ast.AST) -> None:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            return
        if isinstance(n, ast.NamedExpr) and isinstance(n.target, ast.Name):
            out.append(n.target.id)
        for c in ast.iter_child_nodes(n):
            if not isinstance(c, ast.stmt):  # 入れ子の文は、collect_assigned が別に歩く
                walk(c)

    for c in ast.iter_child_nodes(s):
        if not isinstance(c, ast.stmt):
            walk(c)
    return out


def has_yield(stmts: list[ast.stmt]) -> bool:
    """関数の本体が yield を含むか（入れ子の関数、lambda、クラスの中は、それ自身のもの）。"""
    def walk(n: ast.AST) -> bool:
        if isinstance(n, (ast.Yield, ast.YieldFrom)):
            return True
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            return False
        return any(walk(c) for c in ast.iter_child_nodes(n))
    return any(walk(s) for s in stmts)


def has_value_return(stmts: list[ast.stmt]) -> bool:
    for s in stmts:
        if isinstance(s, ast.FunctionDef):
            continue  # 入れ子の関数の return は、その関数のもの
        if isinstance(s, ast.Return) and s.value is not None:
            return True
        if any(has_value_return(sub) for sub in stmt_lists(s)):
            return True
    return False


class Infer(ClassInfer, StrInfer, UnionInfer):
    int_overflow = "check"  # --int-overflow（compiler が、実行の前に設定する）

    def __init__(self, tree: ast.Module, diag: Diagnostics, facts: PassFacts | None = None):
        self.tree = tree
        self.default_initializers = {
            s.targets[0].id: s.value for s in tree.body
            if isinstance(s, ast.Assign) and len(s.targets) == 1
            and isinstance(s.targets[0], ast.Name) and s.targets[0].id.startswith("__default_")
        }
        self.callable_results: dict[int, bool] = {}  # callable(x) の、型から決まる結果
        self.eta_nodes: dict[int, ast.Lambda] = {}  # 関数として渡された名前を、lambda に直したもの（コード生成が、同じ lambda を使う）
        self.eta_cache: dict[int, ast.Lambda] = {}
        self.union_narrow: dict[int, tuple[Type, Type, str]] = {}  # 式（id）-> (今の型, 取り出す型, 使われ方): ユニオン型の要素などを、型が決まる場所で使う（実行時に検査して取り出す）
        self.union_applied: set[int] = set()  # 最後の周回で、取り出しが必要だった式（id）
        self.recv_ty: tuple[ast.expr, Type] | None = None  # class_call が求めた、メソッド呼び出しの受け手の式と型（call_method が使う）
        self.bound_class_attributes: set[int] = set()  # 最後の周回で、インスタンスに束縛した、クラス属性の関数を読む式（id）
        self.union_seen = False  # ユニオン型を作ったか（作らなければ、振り分けの検査を、行わない）
        self.union_memo: dict[int, tuple[tuple[Type, ...], object]] = {}  # 操作（id）-> (ユニオン型の arm、UnionDispatch)
        self.union_keep: list[object] = []  # 作り直して使わなくなった UnionDispatch（id を再利用させないため、保持する）
        self.union_counter = 0
        self.chain_lowered: dict[int, ast.expr] = {}  # ユニオン型を含む、連鎖した比較（id）-> `a < b and b < c` の形に書き換えた式
        self.pending_cond = False  # static_truth が、まだ型が決まらない値に出会ったか（record_static_cond が読む）
        self.had_pending = False  # 今回の反復で、型の決定を待って、分岐の解析を見送った条件があったか
        self.open_pending = False  # True: 型が決まらないまま残った条件も、両方の分岐を解析する
        self.static_conds: dict[int, bool] = {}  # 型から真偽が決まる if、条件式の、検査の結果（通らない側は、型の検査も、出力もしない）
        self.aug_extend: dict[int, ast.stmt] = {}  # `x += 反復できる値`（x は list）を、x.extend(...) に置き換えた文
        self.dunder_calls: dict[int, ast.Call] = {}  # x.__repr__() など（組み込み型の値）を、repr(x) などの呼び出しに置き換えた式
        self.facts = facts or PassFacts()  # 書き換えのパスが、渡す情報（passes.py）
        CLASS_BASE.clear()
        self.diag = diag
        self.module_scope = Scope("module")
        self.funcs: dict[str, FuncInfo] = {}
        self.func_order: list[FuncInfo] = []
        self.module_stmts: list[ast.stmt] = []
        self.comp_scopes: dict[int, Scope] = {}
        self.expr_types: dict[int, Type] = {}
        self.changed = False
        self.final = False
        self.cur_func: FuncInfo | None = None
        # 変数の分割の結果。Name ノードの id -> その位置での変数（読み出しと書き込みは別に持つ）
        self.load_var: dict[int, Var] = {}
        self.store_var: dict[int, Var] = {}
        self.comp_counter = 0
        self.classes: dict[str, object] = {}  # クラス名 -> ClassInfo
        self.str_args: dict[int, tuple] = {}  # str のメソッドの呼び出し（id）-> (位置に並べた引数, 引数の種類)
        self.format_plans: dict[int, object] = {}  # str.format の呼び出し（id）-> 分解した書式
        self.none_binops: dict[int, str] = {}  # None を被演算子に持つ二項演算（id）-> TypeError のメッセージ
        self.percent_plans: dict[int, tuple] = {}  # `%` 書式の式（id）-> (分解した書式, 引数)
        self.func_by_node: dict[int, FuncInfo] = {}  # 関数定義のノード（id）-> 関数情報
        self.ref_sigs: dict[FuncRef, tuple[tuple, Type]] = {}  # 値として使う関数 -> 呼び出された引数の型と戻り値の型
        self.fn_arg_types: dict[int, Type] = {}  # operator.itemgetter(...) の呼び出し（id）-> 渡される値の型
        self.star_arg_counts: dict[int, tuple[int, bool]] = {}
        self.star_seq_nodes: dict[int, ast.expr] = {}  # call (id) -> synthesized list(...) expr for an iterator starred argument
        self.builtin_class_refs: dict[int, str] = {}
        self.bound: dict[int, list[ast.expr]] = {}  # 呼び出し（id）-> 仮引数の並びに直した実引数（既定値を含む）
        self.os_calls: list[tuple[str, ast.Call]] = []  # os.read、os.write、os.close の呼び出し
        self.rebinds_stdio = rebinds_standard_stream(tree)
        self.exit_callback_calls: dict[int, ast.Call] = {}
        self.used_libs: set[str] = set()  # 使った libs のライブラリ（出力するランタイムのファイルを決める）
        self.used_paths: dict[str, int] = {}  # 呼び出される標準ライブラリ、組み込み関数の名前 -> 最初の行番号
        self.native: dict[str, str] = {"exit": "sys.exit", "quit": "sys.exit", "__zip_star": "builtins.zip_star",
                                     "__dec_set_prec": "decimal.set_prec", "__dec_set_rounding": "decimal.set_rounding",
                                     "__dec_set_emax": "decimal.set_emax", "__dec_set_emin": "decimal.set_emin"}  # import や別名の代入で導入された名前 -> 標準ライブラリのパス（"math.sqrt" など）
        self.collect()
        self.split_variables()

    def func_of(self, name: str, scope: Scope | None) -> FuncInfo | None:
        """名前が指す関数。内側の関数から順に、外側の関数、モジュールの関数を探す。"""
        sc = scope
        while sc is not None:
            if name in sc.local_funcs:
                return sc.local_funcs[name]
            sc = sc.parent
        return self.funcs.get(name)

    def var_of(self, node: ast.Name, scope: Scope, store: bool = False) -> Var | None:
        """Name ノードが指す変数。分割された変数は、位置（ノード）ごとに決まっている。"""
        v = (self.store_var if store else self.load_var).get(id(node))
        if v is not None:
            return v
        return scope.lookup(node.id)

    def split_variables(self) -> None:
        """関数ごと、およびモジュール直下の、変数を web ごとに分ける。"""
        # 関数から参照されるモジュールの変数は、1 つの変数のままにする（関数をまたぐ流れは追わない）
        self.walrus = {n.target.id for n in ast.walk(self.tree) if isinstance(n, ast.NamedExpr)
                       and isinstance(n.target, ast.Name)}  # 式の中で代入される変数は、分割しない
        # try 文の中に現れる変数も、分割しない（本体のどこで例外が起きても、except へ移るので、流れを追えない）
        self.walrus |= {n.id for t in ast.walk(self.tree) if isinstance(t, ast.Try) for n in ast.walk(t)
                        if isinstance(n, ast.Name)} | {h.name for t in ast.walk(self.tree) if isinstance(t, ast.Try)
                                                       for h in t.handlers if h.name}
        module_vars = set(self.module_scope.vars) - self.walrus
        shared: set[str] = set()
        for fi in self.func_order:
            referenced = {n.id for n in ast.walk(fi.node) if isinstance(n, ast.Name)}
            shared |= (referenced & module_vars) - set(fi.scope.vars)
            shared |= fi.scope.global_names & module_vars
        for ci in self.classes.values():
            shared |= {n.id for st in ci.body_stmts for n in ast.walk(st) if isinstance(n, ast.Name)} & module_vars
        self.split_region(self.module_stmts, self.module_scope, module_vars - shared, {})
        for fi in self.func_order:
            names = set(fi.scope.vars) - fi.scope.global_names - self.walrus
            if fi.children:  # 入れ子の関数が参照する変数は、関数をまたぐ流れを追わないので、分割しない
                # ただし、入れ子の関数が、自分の局所変数（引数を含む）として持つ名前は、別の変数なので、含めない（nonlocal 宣言された名前は、外側の変数）
                for c in fi.children:
                    own = set(c.scope.vars) - c.scope.nonlocal_names
                    names -= {n.id for n in ast.walk(c.node) if isinstance(n, ast.Name)} - own
            params = {p.name: p for p in fi.params if p.name in names}
            self.split_region(fi.node.body, fi.scope, names, params)

    def split_region(self, body: list[ast.stmt], scope: Scope, splittable: set[str],
                     params: dict[str, Var]) -> None:
        if not splittable:
            return
        wa = WebAnalysis(splittable, list(params)).run(body)
        load_web, store_web = wa.result()
        # web（代表の代入 ID）を、変数名ごとに、定義順に並べる
        first_def: dict[int, int] = {}
        for d in range(len(wa.parent)):
            r = wa.find(d)
            first_def[r] = min(first_def.get(r, d), d)
        roots = sorted(set(load_web.values()) | set(store_web.values()), key=lambda r: first_def[r])
        param_root = {wa.find(d): n for d, n in wa.param_def.items()}
        by_name: dict[str, list[int]] = {}
        for r in roots:
            by_name.setdefault(wa.def_name[r], []).append(r)
        taken = set(scope.vars) | set(self.module_scope.vars) | set(self.funcs) | set(params)
        web_var: dict[int, Var] = {}
        for name, rs in by_name.items():
            base = scope.vars.get(name)
            used_base = False
            for r in rs:
                is_param_web = r in param_root
                if is_param_web or (not used_base and name not in params):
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

    # ------------------------------------------------------------ 収集
    def collect(self) -> None:
        for n in ast.walk(self.tree):
            if isinstance(n, ast.Await):
                raise CompileError("await は未対応です", n.lineno)
        for s in self.tree.body:
            if (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
                    and isinstance(s.value, ast.Lambda)):
                # `f = lambda x: ...` は `def f(x): return ...` と同じ
                fd = ast.FunctionDef(name=s.targets[0].id, args=s.value.args, body=[ast.Return(value=s.value.body)],
                                     decorator_list=[], returns=None, type_comment=None)
                ast.copy_location(fd, s)
                ast.copy_location(fd.body[0], s)
                s = fd
            if isinstance(s, ast.FunctionDef):
                if s.name in self.funcs:
                    raise CompileError(f"関数 {s.name} が二重に定義されています", s.lineno)
                self.funcs[s.name] = FuncInfo(s)
                self.func_order.append(self.funcs[s.name])
                self.func_by_node[id(s)] = self.funcs[s.name]
            elif isinstance(s, (ast.Import, ast.ImportFrom)):
                self.collect_import(s)
            elif self.is_native_alias(s):
                continue
            elif is_typevar_decl(s):
                continue  # `T = TypeVar("T")`: 型注釈にしか使われないので、読み飛ばす
            elif isinstance(s, ast.ClassDef):
                self.collect_class(s)
                self.module_stmts.append(s)  # クラス変数の代入を、実行する位置に残す
            else:
                self.module_stmts.append(s)
        names, _ = collect_assigned(self.module_stmts)
        for n in names:
            self.module_scope.vars[n] = Var(n, "global")
        for fi in list(self.func_order):  # 入れ子の関数は、外側の関数の setup_func が登録する
            self.setup_func(fi)
        self.check_annotation_names()

    def check_annotation_names(self) -> None:
        """実行時に評価される型注釈（def の引数と戻り値、関数の外の変数）の名前が、どこにも定義されていなければ、変換エラー。

        型注釈は、目安としてしか使わず、使えないものは無視する。ただし CPython は、評価した注釈の名前が未定義だと
        NameError で終了するので、そのままにすると、出力が変わってしまう。
        """
        import builtins
        tree = self.tree
        if any(isinstance(n, ast.ImportFrom) and n.module == "__future__"
               and any(a.name == "annotations" for a in n.names) for n in ast.walk(tree)):
            return  # 注釈は評価されない
        bound = set(dir(builtins))
        for n in ast.walk(tree):
            if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
                bound.add(n.id)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                bound.add(n.name)
            elif isinstance(n, ast.arg):
                bound.add(n.arg)
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                for a in n.names:
                    bound.add(a.asname or a.name.split(".")[0])
            elif isinstance(n, ast.ExceptHandler) and n.name:
                bound.add(n.name)
        exprs: list[ast.expr] = []

        def signature(fn: ast.FunctionDef) -> None:
            a = fn.args
            for arg in a.posonlyargs + a.args + a.kwonlyargs + [x for x in (a.vararg, a.kwarg) if x]:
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
                if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    for sub in stmt_lists(s):
                        walk(sub, in_func)

        walk(tree.body, False)
        for e in exprs:
            for n in ast.walk(e):
                if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in bound:
                    raise CompileError(f"名前 {n.id} が定義されていません（型注釈は実行時に評価されます）", n.lineno)

    def collect_import(self, s: ast.Import | ast.ImportFrom) -> None:
        supported = "、".join(SUPPORTED_MODULES)
        if isinstance(s, ast.Import):
            for a in s.names:
                if a.name in IGNORED_MODULES:
                    continue
                if a.name not in SUPPORTED_MODULES:
                    raise CompileError(f"import {a.name} は未対応です（対応しているモジュール: {supported}）", s.lineno)
                self.native[a.asname or a.name] = a.name
                if a.asname is None and "." in a.name:
                    top = a.name.split(".", 1)[0]
                    self.native[top] = top  # import os.path binds os as well
            return
        if s.level or s.module is None:
            raise CompileError("相対 import は未対応です", s.lineno)
        if s.module in IGNORED_MODULES:
            return
        if s.module not in SUPPORTED_MODULES:
            raise CompileError(f"from {s.module} import ... は未対応です（対応しているモジュール: {supported}）", s.lineno)
        for a in s.names:
            if a.name == "*":  # from M import *: 対応済みの名前をすべて持ち込む
                for n in star_names(s.module):
                    self.native[n] = f"{s.module}.{n}"
                continue
            path = f"{s.module}.{a.name}"
            if not is_known(path):
                raise CompileError(f"{path} は未対応です", s.lineno)
            self.native[a.asname or a.name] = path

    def is_native_alias(self, s: ast.stmt) -> bool:
        """`input = sys.stdin.readline` のような、標準ライブラリの関数への別名の代入なら、別名を登録して True を返す。"""
        if not (isinstance(s, ast.Assign) and all(isinstance(t, ast.Name) for t in s.targets)):
            return False
        path = self.native_path(s.value, None)
        if path is None or not is_known(path) or path in DECORATOR_ONLY:
            return False
        if self.rebinds_stdio and (path in STDIO_METHOD_RECEIVERS or path in STREAM_SLOTS):
            return False
        for t in s.targets:  # `a = b = bisect_left` のような連鎖の代入も、すべて別名にする
            self.native[t.id] = path  # type: ignore[attr-defined]
        return True

    def is_open_stdin(self, e: ast.Call, scope: Scope | None) -> bool:
        """`open(0)`（標準入力を開く）かどうか。"""
        f = e.func
        path = self.native_path(f, scope)
        if path != "builtins.open":
            if path is not None or not (isinstance(f, ast.Name) and f.id == "open" and f.id not in self.funcs):
                return False
            if scope is not None and self.var_of(f, scope) is not None:
                return False
        a = e.args[0] if len(e.args) == 1 and not e.keywords else None
        if isinstance(a, ast.NamedExpr) and isinstance(a.target, ast.Name):  # open(x := 0): x に 0 を代入して、標準入力を開く
            a = a.value
        return isinstance(a, ast.Constant) and a.value == 0 and type(a.value) is int

    def native_path(self, e: ast.expr, scope: Scope | None) -> str | None:
        """式が標準ライブラリの名前（`math.sqrt`、`sys.stdin.readline`、`gcd` など）を指すなら、そのパス。"""
        if isinstance(e, ast.Name):
            if e.id not in self.native or e.id in self.funcs:
                return None
            if scope is not None and self.var_of(e, scope) is not None:
                return None  # 同名のユーザー変数がある
            return self.native[e.id]
        if isinstance(e, ast.Attribute):
            if isinstance(e.value, ast.Call) and self.is_open_stdin(e.value, scope):
                base: str | None = "sys.__stdin__"
            else:
                base = self.native_path(e.value, scope)
            if base is not None and base in MODULE_PATHS:
                return f"{base}.{e.attr}"
        return None

    def setup_func(self, fi: FuncInfo) -> None:
        node = fi.node
        a = node.args
        positional = a.posonlyargs + a.args  # 位置専用引数も、位置引数と同じに扱う（キーワードで渡せる範囲が、少し広がる）
        for d in a.defaults + [d for d in a.kw_defaults if d is not None]:
            if not is_const_expr(d):
                raise CompileError("引数の既定値は、定数式のみ対応しています（関数の中の def では、list などは未対応）", d.lineno)
        fi.defaults = ([None] * (len(positional) - len(a.defaults)) + list(a.defaults)
                       + list(a.kw_defaults) + [None] * (int(a.vararg is not None) + int(a.kwarg is not None)))
        if node.decorator_list:
            raise CompileError("デコレータは未対応です", node.lineno)
        scope = Scope("func", fi.parent.scope if fi.parent is not None else self.module_scope)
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
            elem = self.ann_to_type(arg.annotation) if arg.annotation is not None else None
            if kind == "vararg":  # *args は、可変長の tuple
                v.raw = TVTuple(BOTTOM)
                v.ann = TVTuple(elem) if elem is not None else None
                fi.vararg = v
            else:  # **kwargs は、str をキーにした dict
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
                    raise CompileError(f"classmethod {node.name} に cls（第 1 引数）がありません", node.lineno)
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
                raise CompileError(f"nonlocal {n} が指す、外側の関数の変数がありません", node.lineno)
        for n in sorted(globals_):  # 集合の順序は、ハッシュのシードで変わるので、並べる（出力を、毎回、同じにする）
            if n not in self.module_scope.vars:
                self.module_scope.vars[n] = Var(n, "global")
        fi.has_value_return = has_value_return(node.body)
        fi.is_gen = has_yield(node.body)
        if fi.is_gen:
            if fi.has_value_return:
                raise CompileError("ジェネレータの return に値を付ける形は未対応です", node.lineno)
            if nonlocals:
                raise CompileError("ジェネレータでの nonlocal は未対応です", node.lineno)
            fi.ret = TIter(BOTTOM)  # 戻り値の注釈は使わない（yield する値の型から決める）
        else:
            if node.returns is not None:
                fi.ret_ann = self.ann_to_type(node.returns)
            if not fi.has_value_return:
                fi.ret = NONE
        for nd in nested:  # 入れ子の関数（外側の関数の変数が決まったあとに登録する）
            if nd.name in scope.local_funcs:
                raise CompileError(f"関数 {nd.name} が二重に定義されています", nd.lineno)
            child = FuncInfo(nd)
            child.parent = fi
            scope.local_funcs[nd.name] = child
            fi.children.append(child)
            self.func_order.append(child)
            self.func_by_node[id(nd)] = child
            self.setup_func(child)

    def ann_to_type(self, a: ast.expr) -> Type | None:
        """型注釈を、型の目安にする。注釈は実行時に検査されず、間違っていてもよいので、使えない注釈は無視する（None）。

        目安は、推論が決められなかった位置を補うためだけに使う（fill_holes）。
        """
        if isinstance(a, ast.Constant):
            if a.value is None:
                return NONE
            if isinstance(a.value, str):  # 文字列の注釈 "list[int]"
                try:
                    return self.ann_to_type(ast.parse(a.value, mode="eval").body)
                except SyntaxError:
                    return None
            return None
        if isinstance(a, ast.Attribute) and isinstance(a.value, ast.Name) and a.value.id in ("typing", "t", "tp"):
            return self.ann_to_type(ast.Name(id=a.attr, ctx=ast.Load()))  # typing.List など
        if isinstance(a, ast.BinOp) and isinstance(a.op, ast.BitOr):  # X | None
            left, right = self.ann_to_type(a.left), self.ann_to_type(a.right)
            if right == NONE and left not in (None, NONE):
                return opt_of(left)
            if left == NONE and right not in (None, NONE):
                return opt_of(right)
            return None
        if isinstance(a, ast.Name):
            m = {"int": INT, "float": FLOAT, "bool": BOOL, "str": STR}
            if a.id in m:
                return m[a.id]
            if a.id in self.classes:
                return TClass(a.id)
            return None  # list、Any、型変数、object など: 目安にならない
        if isinstance(a, ast.Subscript) and isinstance(a.value, ast.Name):
            name = a.value.id
            sl = a.slice
            elts = sl.elts if isinstance(sl, ast.Tuple) else [sl]
            parts = [self.ann_to_type(e) for e in elts]
            hole = lambda t: BOTTOM if t is None else t  # noqa: E731  中身が使えない注釈は、未決定の位置のまま
            if name in ("list", "List") and len(parts) == 1:
                return TList(hole(parts[0]))
            if name in ("set", "Set") and len(parts) == 1:
                return TSet(hole(parts[0]))
            if name in ("dict", "Dict") and len(parts) == 2:
                return TDict(hole(parts[0]), hole(parts[1]))
            if name in ("tuple", "Tuple") and not any(isinstance(e, ast.Constant) and e.value is Ellipsis for e in elts):
                return TTuple(tuple(hole(p) for p in parts))
            if name == "Optional" and len(parts) == 1 and parts[0] not in (None, NONE):
                return opt_of(parts[0])
        return None

    # ------------------------------------------------------------ 反復
    def run(self) -> None:
        for _ in range(200):
            self.changed = False
            self.had_pending = False
            self.analyze_all()
            if not self.changed:
                if self.had_pending and not self.open_pending:
                    # 型が決まるのを待っていた条件が、収束しても残った（型が決まらない変数の検査など）: 両方の分岐を解析する
                    self.open_pending = True
                    continue
                break
        else:
            raise CompileError("型推論が収束しませんでした")
        self.final = True
        self.expr_types.clear()
        self.analyze_all()
        self.check_stdio_mixing()

    def analyze_all(self) -> None:
        self.cur_func = None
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
                    self.stmts(fi.node.body, fi.scope)
                    if fi.has_value_return and not self.final and self.can_fall_through(fi.node.body, fi.scope):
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
                    if default is None or not isinstance(pt, TFunc) or pt.params is None:
                        continue
                    dt = self.ty(default, self.module_scope)
                    if isinstance(dt, TFunc) and dt.params is None:
                        sig = TFunc(frozenset(), pt.params, pt.ret)
                        self.refine(default, sig, self.module_scope)
                        if isinstance(default, ast.Name):
                            initializer = self.default_initializers.get(default.id)
                            if isinstance(initializer, (ast.Name, ast.Call)):
                                self.refine(initializer, sig, self.module_scope)

    # ------------------------------------------------------------ 変数への流入
    def mark_changed(self) -> None:
        self.changed = True

    def lossy_cb(self, node: ast.AST, what: str):
        def cb() -> None:
            self.diag.warn(
                f"{what} に int と float が混在しています。float に統一するため、"
                "int の値が Python と異なる表示になる場合があります",
                getattr(node, "lineno", None),
            )
        return cb

    def widen(self, old: Type, new: Type, node: ast.AST, label: str, error: str, note: str = "") -> Type:
        """old に new を合成した型を返す。型が変われば、反復を続ける印（mark_changed）を付ける。書き込み先への代入は、呼び出し側が行う。

        収束後の走査では、型を更新しないので、old をそのまま返す。合成できなければ、`error: {old} と {new}{note}` の変換エラー。
        label は、情報が落ちる合成の警告に使う、対象の名前（「変数 x」など）。
        """
        if self.final:
            return old
        if {old, new} == {INT, FLOAT}:
            # A variable (or parameter/return) that holds both int and float
            # values keeps them as separate arms so that printing preserves
            # the Python type.  Expression results still follow Python's
            # int/float promotion (see join).
            t = union_of(INT, FLOAT)
        else:
            try:
                t = join(old, new, self.lossy_cb(node, label))
            except JoinError:
                try:  # コンテナの要素の型の食い違いは、要素をユニオン型に広げる（list[int] と list[str] は list[union[int | str]]）
                    t = join(old, new, self.lossy_cb(node, label), elem_union=True)
                except JoinError:
                    if not (self.union_ok(old) and self.union_ok(new)):
                        raise CompileError(f"{error}: {old} と {new}{note}", getattr(node, "lineno", None))
                    t = join(old, new, self.lossy_cb(node, label), union=True)  # 型の違う値のどれかを取り得る（ユニオン型）
                    self.union_seen = True
        if t != old:
            self.mark_changed()
            if type_depth(t) > MAX_TYPE_DEPTH:  # 反復のたびに、型が 1 段ずつ深くなる（D = [f(x) for x in D] で、要素の型が変わり続けるなど）形は、収束しない
                raise CompileError(f"型の入れ子が深くなり続けるため、型推論が収束しません: {label}", getattr(node, "lineno", None))
        if not self.union_seen and self.has_union(t):
            self.union_seen = True  # ユニオン型の値の操作は、arm ごとに型付けする
        return t

    def join_var(self, var: Var, t: Type, node: ast.AST) -> None:
        var.raw = self.widen(var.raw, t, node, f"変数 {var.name}", f"変数 {var.name} の型が衝突しています")

    def refine(self, expr: ast.expr, t: Type, scope: Scope) -> None:
        """expr の型が、少なくとも t であることを要求する（空コンテナの要素型の決定など）。"""
        if self.final:
            return
        if isinstance(expr, ast.Name):
            v = self.var_of(expr, scope)
            if v is not None:
                self.join_var(v, t, expr)
        elif (isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name)
              and self.func_of(expr.func.id, scope) is not None and self.var_of(expr.func, scope) is None
              and (is_shared_ref(t) or isinstance(t, TFunc))):
            # Propagate the required container or callable type to the function return.
            fi = self.func_of(expr.func.id, scope)
            fi.ret_raw = self.widen(fi.ret_raw, t, expr, f"関数 {fi.name} の戻り値", f"関数 {fi.name} の戻り値の型が衝突しています")
        elif (isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute)
              and expr.func.attr == "setdefault" and len(expr.args) == 2):
            # d.setdefault(k, []).append(x) のように、値の型を d に伝える
            kt = self.ty(expr.args[0], scope)
            self.refine(expr.func.value, TDict(kt, t), scope)
        elif isinstance(expr, ast.Attribute):
            v = self.field_var(expr, scope)
            if v is not None:
                self.join_var(v, t, expr)
        elif isinstance(expr, ast.Subscript) and not isinstance(expr.slice, ast.Slice):
            bt = self.ty(expr.value, scope)
            if self.tyv(expr.slice, scope) == LIBS.slice_type():
                if isinstance(bt, TList) and isinstance(t, TList):
                    self.refine(expr.value, t, scope)
            elif isinstance(bt, TDict):
                self.refine(expr.value, TDict(bt.key, t), scope)
            elif isinstance(bt, TDeque):
                self.refine(expr.value, TDeque(t), scope)
            elif isinstance(bt, TTuple):
                # t[k] の型が t であることを、タプルの k 番目の要素の型として伝える
                k = self.const_index(expr.slice)
                if k is not None and -len(bt.elems) <= k < len(bt.elems):
                    k %= len(bt.elems)
                    elems = tuple(t if i == k else e for i, e in enumerate(bt.elems))
                    self.refine(expr.value, TTuple(elems), scope)
            else:
                self.refine(expr.value, self.like_list(bt, t), scope)

    @staticmethod
    def like_list(like: Type, elem: Type) -> Type:
        """like と同じ種類（list か array）で、要素の型が elem の型。"""
        like = unopt(like)
        return TArray(elem, like.code) if isinstance(like, TArray) else TList(elem)

    def assign_target(self, target: ast.expr, t: Type, scope: Scope, node: ast.AST) -> None:
        if isinstance(target, ast.Name):
            v = self.var_of(target, scope, store=True)
            if v is None:
                raise CompileError(f"名前 {target.id} を解決できません", target.lineno)
            self.join_var(v, t, node)
        elif isinstance(target, (ast.Tuple, ast.List)):
            t = value_type(t)
            n = len(target.elts)
            stars = [i for i, e in enumerate(target.elts) if isinstance(e, ast.Starred)]
            if len(stars) > 1:
                raise CompileError("星付きの代入先は 1 つだけ使えます", target.lineno)
            if stars:
                if t != BOTTOM and not isinstance(t, (TList, TIter, TTuple, TVTuple, TSet)):
                    if not (isinstance(t, TOpaque) and t.name == "file"):
                        raise CompileError(f"星付きの代入は list の展開のみ対応しています（{t}）", target.lineno)
                if t == BOTTOM:
                    elem = BOTTOM
                elif isinstance(t, TTuple):
                    elem = union_of(*t.elems) if t.elems else BOTTOM
                elif isinstance(t, TOpaque) and t.name == "file":
                    elem = STR  # ファイルは、行の list として展開する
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
                    raise CompileError(f"タプルの展開の個数が合いません（{n} 個に {len(t.elems)} 個）", target.lineno)
                for e, et in zip(target.elts, t.elems):
                    self.assign_target(e, et, scope, node)
            elif isinstance(t, (TList, TVTuple, TIter)):
                for e in target.elts:
                    self.assign_target(e, t.elem, scope, node)
            elif isinstance(t, TOpaque) and t.name == "file":
                for e in target.elts:
                    self.assign_target(e, STR, scope, node)  # ファイルは、行の list として展開する
            elif t == BOTTOM:
                for e in target.elts:
                    self.assign_target(e, BOTTOM, scope, node)
            elif isinstance(t, TClass) and self.classes[t.name].nt_fields is not None:
                ci = self.classes[t.name]
                if len(ci.nt_fields) != n:  # type: ignore[arg-type]
                    raise CompileError(f"名前つきタプルの展開の個数が合いません（{n} 個に {len(ci.nt_fields)} 個）", target.lineno)  # type: ignore[arg-type]
                for e, fname in zip(target.elts, ci.nt_fields):  # type: ignore[arg-type]
                    self.assign_target(e, ci.fields[fname].ty, scope, node)
            else:
                raise CompileError(f"{t} は展開できません", target.lineno)
        elif isinstance(target, ast.Attribute):
            if self.native_path(target, scope) in STREAM_SLOTS:
                if not is_text_stream_type(t):
                    raise CompileError("Standard streams must be text streams or None", target.lineno)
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
                    raise CompileError(f"{bt} へのスライス代入は、list のみ対応しています", target.lineno)
                vt = value_type(t)
                lv = None if vt == BOTTOM else self.as_list_type(vt)
                if vt != BOTTOM and lv is None:
                    raise CompileError(f"スライスへ代入する値は、反復できる型です（{vt}）", target.lineno)
                if lv is not None:
                    self.refine(target.value, self.like_list(self.tyv(target.value, scope), lv.elem), scope)
                return
            bt = self.tyv(target.value, scope)
            it_raw = self.ty(target.slice, scope)  # dict のキーは、Optional のまま
            it = value_type(it_raw)
            if bt == MEMORYVIEW:
                return
            if isinstance(bt, TClass):
                self.class_setitem(bt, it, t, node)
                return
            if isinstance(bt, TDict):
                self.refine(target.value, TDict(it_raw, t), scope)
                return
            self.expect_int(it, target.slice, "index")
            if bt == STR:
                raise CompileError("str は要素を変更できません", target.lineno)
            if bt != BOTTOM and not isinstance(bt, (TList, TDeque)):
                raise CompileError(f"{bt} への添字代入は未対応です", target.lineno)
            self.refine(target.value, TDeque(t) if isinstance(bt, TDeque) else self.like_list(bt, t), scope)
        else:
            raise unsupported(target, "代入先")

    def declare_targets(self, target: ast.expr, scope: Scope) -> None:
        for n in target_names(target):
            if n not in scope.vars:
                v = Var(n, "comp")
                # 内包表記の変数は、C++ では一意な名前にする。最初の反復対象（外側の変数を指す）や
                # 条件の中で、同名の外側の変数を隠さないため（[m for m in range(m)] など）。
                self.comp_counter += 1
                v.cname = f"{n}_c{self.comp_counter}"
                scope.vars[n] = v

    # ------------------------------------------------------------ 文
    def stmts(self, body: list[ast.stmt], scope: Scope) -> None:
        for s in body:
            self.stmt(s, scope)

    def stmt(self, s: ast.stmt, scope: Scope) -> None:
        if isinstance(s, ast.Assign) and getattr(s, "narrow_class_else", None) is not None:
            raw = self.ty(s.value, scope)
            narrow = self.nullable_class_else_type(raw, s.narrow_class_else)  # type: ignore[attr-defined]
            if narrow is not None:
                self.union_narrow[id(s.value)] = (raw, narrow, f"class_else:{s.narrow_class_else}")  # type: ignore[attr-defined]
        if self.union_seen and isinstance(s, (ast.Assign, ast.AugAssign)):
            if self.union_store_dispatch(s, scope) is not None:  # ユニオン型の値の添字への代入は、arm ごとに型付けする
                return
        if isinstance(s, ast.Assign) and getattr(s, "narrow", None) is not None:
            self.narrow_assign(s, scope)
        try:
            m = getattr(self, "st_" + type(s).__name__, None)
            if m is None:
                raise unsupported(s, "文")
            m(s, scope)
        except JoinError as e:
            raise CompileError(f"型が衝突しています: {e}", getattr(s, "lineno", None))

    def st_Expr(self, s: ast.Expr, scope: Scope) -> None:
        if isinstance(s.value, ast.Constant):
            return  # docstring など
        if isinstance(s.value, (ast.Yield, ast.YieldFrom)):
            self.yield_stmt(s.value, scope)
            return
        self.ty(s.value, scope, as_stmt=True)

    def yield_stmt(self, y: ast.Yield | ast.YieldFrom, scope: Scope) -> None:
        """yield と yield from（文として使う形のみ）。ジェネレータの要素の型に、値の型を合成する。"""
        fi = self.cur_func
        if fi is None or not fi.is_gen:
            raise CompileError("関数の外の yield です", y.lineno)
        if isinstance(y, ast.YieldFrom):
            t = self.iter_elem(y.value, scope)
        else:
            t = NONE if y.value is None else self.ty(y.value, scope)
        if self.final:
            return
        new = self.widen(fi.ret.elem, t, y, f"関数 {fi.name} の yield", f"関数 {fi.name} の yield する値の型が衝突しています")  # type: ignore[union-attr]
        if new != fi.ret.elem:  # type: ignore[union-attr]
            fi.ret = TIter(new)

    def st_Pass(self, s, scope) -> None:
        pass

    def st_FunctionDef(self, s, scope) -> None:
        pass  # 入れ子の関数の本体は、呼び出されたときに、その関数の解析で扱う

    def st_Nonlocal(self, s, scope) -> None:
        pass

    def st_Break(self, s, scope) -> None:
        pass

    def st_Continue(self, s, scope) -> None:
        pass

    def st_Global(self, s, scope) -> None:
        pass

    def st_Assign(self, s: ast.Assign, scope: Scope) -> None:
        hint = self.facts.generic_container_hints.get(id(s))
        if hint is not None:
            for target in s.targets:
                if isinstance(target, ast.Name):
                    v = self.var_of(target, scope, store=True)
                    if v is not None and v.ann is None:
                        v.ann = self.ann_to_type(hint)
        t = self.ty(s.value, scope)
        for target in s.targets:
            self.assign_target(target, t, scope, s)
            self.alias_back(s.value, target, t, scope)

    def st_AnnAssign(self, s: ast.AnnAssign, scope: Scope) -> None:
        at = self.ann_to_type(s.annotation)
        if isinstance(s.target, ast.Name):
            v = self.var_of(s.target, scope, store=True)
            if v is not None:
                v.ann = at
        if s.value is not None:
            t = self.ty(s.value, scope)
            self.assign_target(s.target, t, scope, s)
            self.alias_back(s.value, s.target, t, scope)

    @classmethod
    def pure_expr(cls, e: ast.expr) -> bool:
        """評価しても副作用がなく、2 回評価しても、同じ値になる式（名前、定数、属性の連なり、それらの算術と添字）。"""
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
        if not any(isinstance(unopt(self.ty(c, scope)), TUnion) for c in operands):
            return None
        if not all(self.pure_expr(c) for c in operands[1:-1]):
            raise CompileError("ユニオン型を含む、連鎖した比較の、中間の被演算子は、副作用のない式のみ対応しています", e.lineno)
        low = self.chain_lowered.get(id(e))
        if low is None:
            parts = [ast.copy_location(ast.Compare(left=operands[i], ops=[e.ops[i]], comparators=[operands[i + 1]]), e)
                     for i in range(len(e.ops))]
            low = ast.copy_location(ast.BoolOp(op=ast.And(), values=parts), e)
            self.chain_lowered[id(e)] = low
        return low

    @classmethod
    def pure_target(cls, t: ast.expr) -> bool:
        return cls.pure_expr(t)

    def st_AugAssign(self, s: ast.AugAssign, scope: Scope) -> None:
        lt = self.ty(s.target, scope)
        rt = self.ty(s.value, scope)
        if isinstance(unopt(lt), TUnion) or isinstance(unopt(rt), TUnion):  # ユニオン型の被演算子: `x op= y` を `x = x op y` にして、arm ごとに型付けする
            if not self.pure_target(s.target):
                raise CompileError("ユニオン型の値への複合代入は、変数、属性、添字（副作用のない式）のみ対応しています", s.lineno)
            memo: dict = {}
            load = copy.deepcopy(s.target, memo)  # 評価しても、結果が変わらない対象なので、2 回評価しても、同じ
            self.copy_webs(memo, load)  # 複製した名前が指す変数は、元の名前と同じ（変数の分割後）
            for n in ast.walk(load):
                if hasattr(n, "ctx"):
                    n.ctx = ast.Load()
            node = ast.copy_location(ast.Assign(targets=[s.target], value=ast.copy_location(
                ast.BinOp(left=load, op=s.op, right=s.value), s)), s)
            self.aug_extend[id(s)] = node  # コード生成が、同じ文を出力する
            self.stmt(node, scope)
            return
        if (isinstance(s.op, ast.Add) and isinstance(unopt(lt), TList) and not isinstance(unopt(lt), TArray)
                and rt != BOTTOM and not isinstance(unopt(rt), TList) and self.as_list_type(rt) is not None):
            # list += 反復できる値（tuple、str、set、dict など）は、extend と同じ
            call = ast.copy_location(ast.Call(func=ast.copy_location(
                ast.Attribute(value=s.target, attr="extend", ctx=ast.Load()), s), args=[s.value], keywords=[]), s)
            node = ast.copy_location(ast.Expr(value=call), s)
            self.aug_extend[id(s)] = node
            self.stmt(node, scope)
            return
        t = self.class_inplace(s.op, lt, rt, s) if isinstance(lt, TClass) else None
        if t is None:
            t = self.binop_ty(s.op, lt, rt, s)
        self.assign_target(s.target, t, scope, s)

    # ---- 型から真偽が決まる条件 ----
    NEVER_NONE = (TList, TDict, TSet, TDeque, TTuple, TVTuple)
    PENDING = "pending"  # record_static_cond の結果: 型が決まるまで、分岐を解析しない

    def record_static_cond(self, node: ast.AST, test: ast.expr, scope: Scope) -> bool | None:
        """if、条件式の条件が、型から決まるなら、その結果（通らない側は、型の検査にも、出力にも回さない）。決まらなければ None。"""
        self.pending_cond = False
        r = self.static_truth(test, scope)
        if r is None:
            self.static_conds.pop(id(node), None)
            if self.pending_cond and not self.open_pending:
                self.had_pending = True
                return self.PENDING  # 条件の型がまだ決まらない: 通る側が分かるまで、どちらの分岐も解析しない
        else:
            self.static_conds[id(node)] = r
        return r

    @staticmethod
    def is_pure_ref(e: ast.expr) -> bool:
        """評価しても副作用がなく、評価しなくても結果に影響しない式（名前、属性の連なり、定数）。"""
        if isinstance(e, ast.Constant):
            return True
        if isinstance(e, ast.Name):
            return True
        return isinstance(e, ast.Attribute) and Infer.is_pure_ref(e.value)

    def static_truth(self, test: ast.expr, scope: Scope) -> bool | None:
        """条件 test の真偽が、型だけから決まるなら、その値。決まらない（または、評価の副作用を消せない）なら None。

        対象: `x is None` / `x is not None` / `x == None` / `x != None`（x が常に None か、None になり得ない型）、`if x:`（x が常に None）、
        isinstance(x, 型) と type(x) == 型（x の型が、型の名前と一致するか、しないかが確定しているとき）と、not、and、or の組み合わせ。
        x は、名前か、属性の連なりに限る（評価を省いても、副作用がなくなるため）。
        """
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            r = self.static_truth(test.operand, scope)
            return None if r is None else not r
        if isinstance(test, ast.BoolOp):
            decisive = isinstance(test.op, ast.Or)  # or は True、and は False が、結果を決める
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
        if isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.comparators[0], ast.Constant) \
                and test.comparators[0].value is None and isinstance(test.ops[0], (ast.Is, ast.IsNot, ast.Eq, ast.NotEq)) \
                and self.is_pure_ref(test.left):
            t = self.ty(test.left, scope)
            if not is_complete(t):  # 型の一部が未決定: 他の流入で、None が加わるかもしれない
                self.pending_cond = True
                return None
            if t == NONE:
                is_none = True
            elif t in (INT, FLOAT, BOOL, STR, BYTES) or isinstance(t, self.NEVER_NONE):
                is_none = False
            else:
                return None
            return is_none if isinstance(test.ops[0], (ast.Is, ast.Eq)) else not is_none
        if isinstance(test, ast.Call) and isinstance(test.func, ast.Name) and len(test.args) == 2 and not test.keywords \
                and self.is_pure_ref(test.args[0]) and test.func.id in ("isinstance", "__type_is") \
                and self.var_of(test.func, scope) is None and test.func.id not in self.funcs:
            return self.static_type_test(test, scope)
        if self.is_pure_ref(test) and not isinstance(test, ast.Constant):
            tt = self.ty(test, scope)
            if tt == NONE:  # None は偽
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
        exact = call.func.id == "__type_is"  # type(x) is T: 完全一致（bool は int でない）
        try:
            specs = self.isinstance_specs(call.args[1], scope, call)
        except CompileError:
            return None
        if isinstance(st, TUnion):  # ユニオン型: arm ごとの答えが、すべて同じなら、決まる。そうでなければ、実行時に、値の arm で決まる
            tests = self.union_type_tests(st, specs, exact)
            if any(r is None for r in tests) and not isinstance(raw, TOpt):
                return None
            if isinstance(raw, TOpt):
                return False if all(r is False for r in tests) else None
            return True if all(r is True for r in tests) else False if all(r is False for r in tests) else None
        return self.type_test(st, raw, specs, exact)

    def union_type_tests(self, st: TUnion, specs, exact: bool) -> list[bool | None]:
        """ユニオン型の arm ごとの、isinstance（type(x) is T）の答え（クラスの継承で決まるものは None）。"""
        return [self.type_test(a, a, specs, exact, arm=True) for a in st.arms]

    def type_test(self, st: Type, raw: Type, specs, exact: bool, arm: bool = False) -> bool | None:
        results: list[bool | None] = []
        for kind, ref in specs:
            if kind == "class":
                if not isinstance(st, TClass):
                    results.append(False)  # クラスの値でなければ、クラスのインスタンスではない
                elif exact and st.name != ref.name and not is_subclass(ref.name, st.name):
                    results.append(False)
                elif exact and st.name == ref.name and not ref.children and not st.nullable:
                    results.append(True)
                elif not exact and is_subclass(st.name, ref.name) and not st.nullable:
                    results.append(True)
                elif not exact and not is_subclass(st.name, ref.name) and not is_subclass(ref.name, st.name):
                    results.append(False)
                else:
                    results.append(None)  # 継承関係と、null かどうかは、実行時に決まる
                continue
            if isinstance(st, TClass):
                results.append(False)
                continue
            m = {"int": st == INT or (not exact and st == BOOL), "float": st == FLOAT, "str": st == STR, "bool": st == BOOL,
                 "bytes": st == BYTES, "list": isinstance(st, TList) and not isinstance(st, TArray) or (not exact and isinstance(st, TArray)),
                 "dict": isinstance(st, TDict), "set": isinstance(st, TSet), "tuple": isinstance(st, (TTuple, TVTuple)),
                 "slice": st == LIBS.slice_type()}[ref]
            results.append(bool(m))
        if isinstance(raw, TOpt):  # Optional は、値があるときだけ真になり得る: 偽が確定するときだけ決まる
            return False if all(r is False for r in results) else None
        if any(r is True for r in results):
            return True
        return False if all(r is False for r in results) else None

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

    NARROW_FORBIDDEN = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda, ast.Global, ast.Nonlocal,
                        ast.NamedExpr, ast.Delete, ast.Match)

    def nullable_class_else_type(self, raw: Type, cls: str) -> Type | None:
        inner = unopt(raw)
        arms = inner.arms if isinstance(inner, TUnion) else (inner,)
        if not any(isinstance(a, TClass) and a.name == cls and a.nullable for a in arms):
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
        if not (scope.kind in ("module", "func") and stmt.orelse
                and isinstance(test, ast.Call) and isinstance(test.func, ast.Name)
                and test.func.id == "__type_is" and len(test.args) == 2 and not test.keywords
                and isinstance(test.args[0], ast.Name) and isinstance(test.args[1], ast.Name)):
            return
        name, cls = test.args[0].id, test.args[1].id
        info = self.classes.get(cls)
        if info is None or info.children or self.var_of(test.args[0], scope) is None:
            return
        if any(name in n.names for n in ast.walk(self.tree) if isinstance(n, (ast.Global, ast.Nonlocal))):
            return
        if self.nullable_class_else_type(self.ty(test.args[0], scope), cls) is None:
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
        scope.vars[new] = Var(new, "global" if scope.kind == "module" else "local")
        for n in uses:
            n.id = new
            self.load_var.pop(id(n), None)
        assign = ast.Assign(targets=[ast.Name(id=new, ctx=ast.Store())], value=ast.Name(id=name, ctx=ast.Load()))
        ast.copy_location(assign, branch[0])
        ast.fix_missing_locations(assign)
        assign.narrow_class_else = cls  # type: ignore[attr-defined]
        branch.insert(0, assign)

    def narrow_branches(self, s: ast.If, scope: Scope) -> None:
        """`if isinstance(x, T): ... else: ...` の x が、ユニオン型の変数で、枝に当たる arm が 1 つに決まるとき、
        その枝の先頭に `__nK = x`（その arm の値を取り出す代入）を置き、枝の中の x の読み出しを `__nK` に書き換える。"""
        if not self.union_seen or scope.kind not in ("module", "func"):
            return
        test, neg = s.test, False
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            test, neg = test.operand, True
        if not (isinstance(test, ast.Call) and isinstance(test.func, ast.Name) and test.func.id in ("isinstance", "__type_is")
                and len(test.args) == 2 and not test.keywords and isinstance(test.args[0], ast.Name)
                and self.var_of(test.func, scope) is None and test.func.id not in self.funcs):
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
            self.declared_global = {n for x in ast.walk(self.tree) if isinstance(x, (ast.Global, ast.Nonlocal)) for n in x.names}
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
            uses = [n for n in nodes if isinstance(n, ast.Name) and n.id == name]
            if any(not isinstance(n.ctx, ast.Load) for n in uses):
                # Narrow reads up to the first simple assignment. Later reads use
                # the merged variable, which may hold the newly assigned value.
                first_write = next((i for i, st in enumerate(branch) if any(
                    isinstance(n, ast.Name) and n.id == name and not isinstance(n.ctx, ast.Load)
                    for n in ast.walk(st))), None)
                if first_write is None:
                    continue
                first = branch[first_write]
                if not (isinstance(first, ast.Assign) and len(first.targets) == 1
                        and isinstance(first.targets[0], ast.Name) and first.targets[0].id == name):
                    continue
                before = [*branch[:first_write], first.value]
                uses = [n for st in before for n in ast.walk(st)
                        if isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Load)]
            if not uses \
                    or any(isinstance(n, ast.ExceptHandler) and n.name == name for n in nodes) \
                    or any(isinstance(n, ast.alias) and (n.asname or n.name) == name for n in nodes):
                continue
            new = f"__n{self.union_counter}"
            self.union_counter += 1
            scope.vars[new] = Var(new, "global" if scope.kind == "module" else "local")
            for n in uses:
                n.id = new
                self.load_var.pop(id(n), None)
            asg = ast.Assign(targets=[ast.Name(id=new, ctx=ast.Store())], value=ast.Name(id=name, ctx=ast.Load()))
            ast.copy_location(asg, branch[0])
            ast.fix_missing_locations(asg)
            asg.narrow = (test.args[1], exact, want)  # type: ignore[attr-defined]
            branch.insert(0, asg)

    def narrow_assign(self, s: ast.Assign, scope: Scope) -> None:
        """narrow_branches が置いた代入: 右辺のユニオン型の値の、当たる arm が 1 つなら、その arm として取り出す。"""
        spec, exact, want = s.narrow  # type: ignore[attr-defined]
        self.union_narrow.pop(id(s.value), None)
        raw = self.ty(s.value, scope)
        if isinstance(raw, TUnion):
            try:
                tests = self.union_type_tests(raw, self.isinstance_specs(spec, scope, s), exact)
            except CompileError:
                tests = []
            picks = [i for i, r in enumerate(tests) if r is want]
            if len(picks) == 1 and None not in tests:
                self.union_narrow[id(s.value)] = (raw, raw.arms[picks[0]], f"pick{picks[0]}")

    def st_While(self, s: ast.While, scope: Scope) -> None:
        self.cond_ty(s.test, scope)
        self.stmts(s.body, scope)
        self.stmts(s.orelse, scope)

    def st_For(self, s: ast.For, scope: Scope) -> None:
        et = self.iter_elem(s.iter, scope)
        if isinstance(unopt(et), TUnion) and isinstance(s.target, (ast.Tuple, ast.List)) and scope.kind in ("module", "func"):
            # 要素がユニオン型: `for a, b in xs:` を、`for __fe in xs: a, b = __fe` にして、代入の側で arm ごとに展開する
            name = f"__fe{self.union_counter}"
            self.union_counter += 1
            scope.vars[name] = Var(name, "global" if scope.kind == "module" else "local")
            unpack = ast.Assign(targets=[s.target], value=ast.Name(id=name, ctx=ast.Load()))
            ast.copy_location(unpack, s)
            ast.fix_missing_locations(unpack)
            s.target = ast.copy_location(ast.Name(id=name, ctx=ast.Store()), s)
            s.body.insert(0, unpack)
        self.assign_target(s.target, et, scope, s)
        self.stmts(s.body, scope)
        self.stmts(s.orelse, scope)

    def st_Return(self, s: ast.Return, scope: Scope) -> None:
        fi = self.cur_func
        if fi is None:
            raise CompileError("関数の外の return です", s.lineno)
        if s.value is None:
            if fi.has_value_return and not self.final:
                self.join_none_ret(fi, s)  # 値を返す関数の、値のない return は、None を返す
            return
        t = self.ty(s.value, scope)
        if self.final:
            return
        fi.ret_raw = self.widen(fi.ret_raw, t, s, f"関数 {fi.name} の戻り値", f"関数 {fi.name} の戻り値の型が衝突しています")
        # 返す list / dict / set は参照なので、戻り値の型が広がったら、返している変数にも戻す
        if is_shared_ref(fi.ret):
            self.refine(s.value, fi.ret, scope)

    def join_none_ret(self, fi: FuncInfo, node: ast.AST) -> None:
        fi.ret_raw = self.widen(fi.ret_raw, NONE, node, f"関数 {fi.name} の戻り値", f"関数 {fi.name} の戻り値の型が衝突しています")

    def terminates(self, s: ast.stmt, scope: Scope) -> bool:
        """文 s のあとに、実行が続かないか（return、raise、sys.exit、抜けられない無限ループなど）。"""
        if isinstance(s, (ast.Return, ast.Raise)):
            return True
        if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call):
            return self.native_path(s.value.func, scope) == "sys.exit"
        if isinstance(s, ast.If):
            return bool(s.orelse) and not self.can_fall_through(s.body, scope) \
                and not self.can_fall_through(s.orelse, scope)
        if isinstance(s, ast.Try):
            # 本体と else が終わり、すべての except も終わるか。または、finally が終わる
            body_ends = not self.can_fall_through(s.body + s.orelse, scope)
            handlers_end = all(not self.can_fall_through(h.body, scope) for h in s.handlers)
            return (body_ends and handlers_end) or (bool(s.finalbody) and not self.can_fall_through(s.finalbody, scope))
        if isinstance(s, ast.While):
            always = isinstance(s.test, ast.Constant) and bool(s.test.value)
            has_break = any(isinstance(n, ast.Break) for st in s.body for n in ast.walk(st)
                            if not isinstance(n, (ast.For, ast.While)))
            return always and not has_break
        return False

    def can_fall_through(self, stmts: list[ast.stmt], scope: Scope) -> bool:
        """文の並びを実行し終えて、最後の次へ進み得るか（関数なら、暗黙の None を返し得るか）。"""
        return not any(self.terminates(s, scope) for s in stmts)

    def alias_back(self, value: ast.expr, target: ast.expr, t: Type, scope: Scope) -> None:
        """list / dict / set は参照なので、代入先の変数の型が広がったら、代入元にも戻す。"""
        if self.final or not (is_shared_ref(t) or (isinstance(t, TUnion) and any(is_shared_ref(x) for x in t.arms))):
            return
        if isinstance(target, ast.Attribute):  # self.items = items: 属性の型が広がったら、代入元にも戻す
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
                    raise CompileError(f"名前 {t.id} が定義されていません", s.lineno)
                continue
            if not isinstance(t, ast.Subscript):
                raise CompileError("del は dict / list の要素の削除のみ対応しています", s.lineno)
            bt = self.ty(t.value, scope)
            if isinstance(t.slice, ast.Slice):
                for part in (t.slice.lower, t.slice.upper, t.slice.step):
                    if part is not None:
                        self.expect_int(self.ty(part, scope), part)
                if bt != BOTTOM and not isinstance(bt, TList):
                    raise CompileError(f"{bt} のスライスは削除できません", s.lineno)
                continue
            it = self.ty(t.slice, scope)
            if isinstance(bt, TDict):
                continue
            if bt != BOTTOM and not isinstance(bt, TList):
                raise CompileError(f"{bt} の要素は削除できません", s.lineno)
            self.expect_int(it, t.slice, "index")

    def st_Assert(self, s: ast.Assert, scope: Scope) -> None:
        self.cond_ty(s.test, scope)
        if s.msg is not None:
            self.ty(s.msg, scope)

    # ------------------------------------------------------------ 式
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
        if fi is not None:  # def で定義した関数を、値として使う
            if fi.parent is not None:
                raise CompileError(
                    f"入れ子の関数 {fi.name} を値として使うことは未対応です"
                    "（外側の変数を参照で捕捉するので、外側の関数より長く使われると、変数が無効になります）", e.lineno)
            if not fi.called:
                fi.called = True
                self.mark_changed()
            return TFunc(frozenset({FuncRef(e, scope)}), tuple(p.ty for p in fi.params), fi.ret)
        if e.id in self.FUNC_BUILTINS:  # 引数の個数と型は、呼び出す場所から決まる
            return TFunc(frozenset({FuncRef(e, scope)}))
        if e.id in BUILTINS or path is not None:
            raise CompileError(f"関数 {e.id} を値として使うことは未対応です", e.lineno)
        raise CompileError(f"名前 {e.id} が定義されていません", e.lineno)

    # 値として渡せる組み込み関数（fn_ret が、呼び出しの戻り値の型を決められるもの）
    FUNC_BUILTINS = {"int", "float", "str", "bool", "len", "ord", "chr", "round", "bin", "oct", "hex", "repr",
                     "abs", "max", "min", "sum", "any", "all", "list", "tuple", "input", "print", "exit"}

    def ty_Lambda(self, e: ast.Lambda, scope: Scope) -> Type:
        """lambda を値として使う。引数の型は、呼び出される場所から決まる。"""
        cs = self.lambda_scope(e, scope)
        return TFunc(frozenset({FuncRef(e, scope)}), tuple(cs.vars[a.arg].ty for a in e.args.args))

    def ty(self, e: ast.expr, scope: Scope, as_stmt: bool = False) -> Type:
        if self.union_seen and isinstance(e, ast.Compare) and len(e.ops) > 1:
            lowered = self.union_chain(e, scope)  # ユニオン型を含む、連鎖した比較は、`and` でつないだ比較にする
            if lowered is not None:
                t = self.ty(lowered, scope)
                if self.final:
                    self.expr_types[id(e)] = t
                return t
        if self.union_seen and isinstance(e, (ast.Call, ast.Subscript, ast.Attribute, ast.BinOp, ast.UnaryOp, ast.Compare)):
            ud = self.union_dispatch(e, scope, as_stmt)  # ユニオン型の被演算子は、arm ごとに型付けする
            if ud is not None:
                if self.final:
                    self.expr_types[id(e)] = ud.rtype
                return ud.rtype
        m = getattr(self, "ty_" + type(e).__name__, None)
        if m is None:
            raise unsupported(e, "式")
        if isinstance(e, ast.Call):
            t = m(e, scope, as_stmt)
        else:
            t = m(e, scope)
        n = self.union_narrow.get(id(e))
        if n is not None and t == n[0]:  # 使う側が、型を決めている（ユニオン型の値を int として使うなど）
            t = n[1]
            if self.final:
                self.union_applied.add(id(e))
        if self.final:
            self.expr_types[id(e)] = t
        return t

    def narrow_union(self, e: ast.expr, t: Type, raw: Type, want: Type, what: str) -> Type:
        """式 e の型 t が raw（ユニオン型など）のとき、使う側が必要とする型 want として使う。コード生成が、実行時に検査して取り出す（what: 使われ方）。"""
        if t != raw:
            return t
        self.union_narrow[id(e)] = (raw, want, what)
        return want

    def cond_ty(self, e: ast.expr, scope: Scope) -> Type:
        """条件として使う式（if、while、assert、条件式、内包表記の if、not の被演算子）の型。

        条件の and / or は真偽だけが使われ、値は使われないので、被演算子の型は揃わなくてよい。
        """
        if isinstance(e, ast.BoolOp):
            for v in e.values:
                self.cond_ty(v, scope)
            if self.final:
                self.expr_types[id(e)] = BOOL
            return BOOL
        return self.ty(e, scope)

    def tyv(self, e: ast.expr, scope: Scope, as_stmt: bool = False) -> Type:
        """式の型。Optional の値は、None でないものとして使う（実行時に検査する）ので、中身の型にする。"""
        return value_type(self.ty(e, scope, as_stmt))

    def expect_int(self, t: Type, node: ast.AST, what: str = "int") -> None:
        t = value_type(t)
        if isinstance(t, TUnion) and isinstance(node, ast.expr) and any(a in (INT, BOOL) for a in t.arms):
            self.union_narrow[id(node)] = (t, INT, what)  # ユニオン型の値は、int の arm を、int として読む（ほかの arm は、実行時の TypeError）
            return
        if t not in (INT, BOOL, BOTTOM):
            raise CompileError(f"整数が必要ですが {t} です", getattr(node, "lineno", None))

    def ty_Constant(self, e: ast.Constant, scope: Scope) -> Type:
        v = e.value
        if isinstance(v, bool):
            return BOOL
        if isinstance(v, int):
            if abs(v) > INT64_MAX and self.int_overflow != "promote":
                raise CompileError("64 ビットを超える整数リテラルは未対応です", e.lineno)
            return INT
        if isinstance(v, float):
            return FLOAT
        if isinstance(v, str):
            return STR
        if isinstance(v, bytes):
            if any(c > 127 for c in v):
                raise CompileError("bytes のリテラルは ASCII のみ対応しています", e.lineno)
            return BYTES
        if v is None:
            return NONE
        raise unsupported(e, "定数")

    def ty_NamedExpr(self, e: ast.NamedExpr, scope: Scope) -> Type:
        """`(x := 値)`: x に値を代入し、値そのものが式の値になる。"""
        if not isinstance(e.target, ast.Name):
            raise CompileError("代入式の代入先は、名前のみです", e.lineno)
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
                    self.ty(v.format_spec, scope)  # f"{x:0{n}b}" の {n} の型を決める
                spec = "d" if dynamic else self.format_spec_text(v.format_spec)  # 入れ子のときは、中身が実行時に決まる（空でない）
                if spec and v.conversion == -1 and value_type(t) not in (BOTTOM, INT, BOOL, FLOAT, STR) \
                        and value_type(t) not in LIBS.formattable_types and scalar_arms(value_type(t)) is None:
                    raise CompileError(f"{t} には書式指定を使えません", e.lineno)
        return STR

    @staticmethod
    def has_nested_spec(spec: ast.expr | None) -> bool:
        """f 文字列の書式指定が、入れ子の `{}`（`f"{x:0{n}b}"` の {n}）を含むか。"""
        return isinstance(spec, ast.JoinedStr) and any(isinstance(x, ast.FormattedValue) for x in spec.values)

    @staticmethod
    def format_spec_text(spec: ast.expr | None) -> str:
        """f 文字列の書式指定の文字列（`:.2f` なら ".2f"）。入れ子の `{}` を含むものは、has_nested_spec で判別する。"""
        if spec is None:
            return ""
        if isinstance(spec, ast.JoinedStr) and all(
                isinstance(x, ast.Constant) and isinstance(x.value, str) for x in spec.values):
            return "".join(x.value for x in spec.values)  # type: ignore[attr-defined]
        raise CompileError("書式指定の中の {} は未対応です", getattr(spec, "lineno", None))

    def ty_UnaryOp(self, e: ast.UnaryOp, scope: Scope) -> Type:
        t = self.cond_ty(e.operand, scope) if isinstance(e.op, ast.Not) else self.tyv(e.operand, scope)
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
            raise CompileError(f"単項演算は {t} に未対応です", e.lineno)
        if isinstance(e.op, (ast.USub, ast.UAdd)):
            if is_intlike(t):
                return INT
            if t == FLOAT:
                return FLOAT
        if isinstance(e.op, ast.Invert) and is_intlike(t):
            return INT
        raise CompileError(f"単項演算は {t} に未対応です", e.lineno)

    def ty_BinOp(self, e: ast.BinOp, scope: Scope) -> Type:
        lt = self.ty(e.left, scope)
        rt = self.ty(e.right, scope)
        if isinstance(e.op, ast.Pow) and is_intlike(lt) and is_intlike(rt) and is_negative_int_literal(e.right):
            return FLOAT  # Python returns a float for a negative exponent
        if self.final and (lt == NONE or rt == NONE) and not (isinstance(e.op, ast.Mod) and lt == STR):
            other = rt if lt == NONE else lt
            if other != BOTTOM and not isinstance(unopt(other), (TClass, TUnion)) and not LIBS.involves(lt, rt):
                self.none_binops[id(e)] = self.none_operand_error(e.op, lt, rt)  # None は、算術の被演算子にならない: 実行時の TypeError
                return BOTTOM
        if isinstance(e.op, ast.Mod) and lt == STR:
            if not (isinstance(e.left, ast.Constant) and isinstance(e.left.value, str)):
                raise CompileError("% による書式は、左辺が文字列リテラルの形のみ対応しています", e.lineno)
            return self.percent_format(e, scope, rt)
        return self.binop_ty(e.op, lt, rt, e)

    @staticmethod
    def none_operand_error(op: ast.operator, lt: Type, rt: Type) -> str:
        """被演算子に None を含む二項演算の、Python の TypeError のメッセージ。"""
        from .unions import OP_SYMBOLS, py_type_name
        def seq(t: Type) -> bool:
            return unopt(t) in (STR, BYTES) or isinstance(unopt(t), (TList, TTuple, TVTuple))
        ln, rn = py_type_name(lt), py_type_name(rt)
        if isinstance(op, ast.Mult) and (seq(lt) or seq(rt)):
            return f"can't multiply sequence by non-int of type '{rn if seq(lt) else ln}'"
        return f"unsupported operand type(s) for {OP_SYMBOLS.get(type(op), '?')}: '{ln}' and '{rn}'"

    def binop_ty(self, op: ast.operator, lt: Type, rt: Type, node: ast.AST) -> Type:
        ln = getattr(node, "lineno", None)
        lt, rt = value_type(lt), value_type(rt)
        if lt == BOTTOM or rt == BOTTOM:
            return BOTTOM
        if isinstance(lt, TUnion) or isinstance(rt, TUnion):  # ユニオン型の被演算子は、ty() が、arm ごとに型付けする（複合代入は、st_AugAssign が書き換える）
            raise CompileError(f"演算 {type(op).__name__} は {lt} と {rt} に、ここでは未対応です", ln)
        if LIBS.involves(lt, rt):  # ライブラリの型の演算（libs の登録表）
            r = LIBS.binop_type(SYMBOLS.get(type(op), "?"), lt, rt)
            if r is None:
                raise CompileError(f"演算 {type(op).__name__} は {lt} と {rt} に未対応です", ln)
            return r
        if isinstance(lt, TClass) or isinstance(rt, TClass):
            return self.class_binop(op, lt, rt, node)
        if isinstance(op, ast.Add) and isinstance(lt, (TVTuple, TTuple)) and isinstance(rt, (TVTuple, TTuple)) \
                and (isinstance(lt, TVTuple) or isinstance(rt, TVTuple)):
            elems = [t.elem if isinstance(t, TVTuple) else None for t in (lt, rt)]
            fixed = [x for t in (lt, rt) if isinstance(t, TTuple) for x in t.elems]
            r = BOTTOM
            try:
                for x in [e for e in elems if e is not None] + fixed:
                    r = join(r, x, self.lossy_cb(node, "tuple の連結"))
            except JoinError:
                raise CompileError(f"tuple の連結の要素の型が揃いません: {lt} と {rt}", ln)
            return TVTuple(r)
        if isinstance(op, ast.Mult) and ((isinstance(lt, (TVTuple, TTuple)) and rt in (INT, BOOL))
                                         or (isinstance(rt, (TVTuple, TTuple)) and lt in (INT, BOOL))):
            t = lt if isinstance(lt, (TVTuple, TTuple)) else rt
            if isinstance(t, TVTuple):
                return t
            return TVTuple(union_of(*t.elems) if t.elems else INT)
        if isinstance(op, ast.Add) and lt == BYTES and rt == BYTES:
            return BYTES
        if isinstance(op, ast.Mult) and ((lt == BYTES and rt in (INT, BOOL)) or (rt == BYTES and lt in (INT, BOOL))):
            return BYTES
        if isinstance(op, ast.Add):
            if isinstance(lt, TArray) or isinstance(rt, TArray):
                if any(isinstance(x, TArray) and x.code == "range" for x in (lt, rt)):
                    if isinstance(node, ast.AugAssign) and isinstance(lt, TList) and not isinstance(lt, TArray):
                        return TList(self.concat_elem(lt.elem, rt.elem, node, "リストの連結"))  # list += range は、extend
                    raise CompileError("range は連結できません（Python では TypeError です）", ln)
                if isinstance(lt, TArray) and isinstance(rt, TArray) and lt.code == rt.code:
                    return TArray(join(lt.elem, rt.elem, self.lossy_cb(node, "array の連結")), lt.code)
                raise CompileError(f"{lt} と {rt} は連結できません（array は、同じ型コードの array とだけ連結できます）", ln)
            if isinstance(lt, TList) and isinstance(rt, TList):
                return TList(self.concat_elem(lt.elem, rt.elem, node, "リストの連結"))
            if isinstance(lt, TTuple) and isinstance(rt, TTuple):
                return TTuple(lt.elems + rt.elems)
            if lt == STR and rt == STR:
                return STR
        if isinstance(lt, TSet) and isinstance(rt, TSet):
            if isinstance(op, (ast.BitOr, ast.BitAnd, ast.Sub, ast.BitXor)):
                return TSet(join(lt.elem, rt.elem, self.lossy_cb(node, "set の演算")))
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
            if isinstance(op, (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod, ast.Pow)):
                return INT if both_int else FLOAT
            if isinstance(op, ast.Div):
                return FLOAT
            if isinstance(op, (ast.BitAnd, ast.BitOr, ast.BitXor)) and both_int:
                return BOOL if (lt == BOOL and rt == BOOL) else INT
            if isinstance(op, (ast.LShift, ast.RShift)) and both_int:
                return INT
        raise CompileError(f"演算 {type(op).__name__} は {lt} と {rt} に未対応です", ln)

    def ty_BoolOp(self, e: ast.BoolOp, scope: Scope) -> Type:
        t = BOTTOM
        for v in e.values:
            vt = self.ty(v, scope)
            try:
                t = self.join_expr(t, vt, self.lossy_cb(e, "and/or"))
            except JoinError:
                raise CompileError(f"and/or の両辺の型が揃いません: {t} と {vt}", e.lineno)
        return t

    def ty_Compare(self, e: ast.Compare, scope: Scope) -> Type:
        identity = all(isinstance(op, (ast.Is, ast.IsNot)) for op in e.ops)

        def operand(node: ast.expr) -> Type:
            if identity:
                name = qualified_builtin(self.native_path(node, scope))
                if name is None and isinstance(node, ast.Name) and self.var_of(node, scope) is None \
                        and node.id not in self.classes and self.func_of(node.id, scope) is None:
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
            union_membership = (isinstance(op, (ast.In, ast.NotIn)) and isinstance(left_t, TUnion)
                                and isinstance(ct, (TList, TTuple, TVTuple, TSet, TDict)))
            if (isinstance(unopt(left_t), TUnion) or isinstance(unopt(ct), TUnion)) and not isinstance(
                    op, (ast.Eq, ast.NotEq, ast.Is, ast.IsNot)) and not union_membership:
                raise CompileError(f"ユニオン型の値の {type(op).__name__} の比較は未対応です（{left_t} と {ct}）", e.lineno)
            if isinstance(op, (ast.In, ast.NotIn)) and isinstance(unopt(left_t), TUnion) and not union_membership:
                lv = self.as_list_type(unopt(ct)) if not isinstance(unopt(ct), TDict) else TList(unopt(ct).key)
                if lv is not None and lv.elem not in (BOTTOM,) and not (isinstance(lv.elem, TUnion) and all(a in lv.elem.arms for a in unopt(left_t).arms)):
                    raise CompileError(f"ユニオン型の値は、{unopt(ct)} の in の左辺には使えません（要素の型が決まった container に対しては未対応です）", e.lineno)
            if isinstance(op, (ast.Is, ast.IsNot)):
                containers = isinstance(prev, (TList, TDict, TSet)) and type(prev) is type(ct)
                containers = containers or (isinstance(prev, TClass) and isinstance(ct, TClass))
                stream_identity = supports_text_stream_identity(prev, ct)
                class_identity = (CLASS_REF in (unopt(prev), unopt(ct))
                                  and all(unopt(t) in (CLASS_REF, NONE, BOTTOM) for t in (prev, ct)))
                text_identity = unopt(prev) == unopt(ct) == STR
                bool_identity = unopt(prev) == unopt(ct) == BOOL
                int_identity = unopt(prev) == unopt(ct) == INT
                unresolved = not self.final and BOTTOM in (prev, ct)
                if not (containers or stream_identity or class_identity or text_identity or bool_identity
                        or int_identity or unresolved or
                        (isinstance(c, ast.Constant) and c.value is None)):
                    raise CompileError("is は None との比較、または list / dict / set 同士の比較のみ対応しています", e.lineno)
            if isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) and (
                    (isinstance(prev, TVTuple) and isinstance(ct, TTuple))
                    or (isinstance(prev, TTuple) and isinstance(ct, TVTuple))):
                raise CompileError("可変長の tuple（permutations など）と、固定長の tuple の大小の比較は未対応です", e.lineno)
            self.class_compare(op, prev, ct, e)
            if isinstance(op, (ast.Eq, ast.NotEq)) and "range" in (self.array_codes(prev) | self.array_codes(ct)):
                raise CompileError("range の値の == と != は未対応です（list(range(...)) にして比べてください）", e.lineno)
            if isinstance(op, (ast.Eq, ast.NotEq)) and {eq_family(unopt(prev)), eq_family(unopt(ct))} == {"list", "set"}:
                # dict の keys() や items() は、list として扱っている。set との == は、Python では True になりうる
                raise CompileError("list と set の比較は未対応です（dict の keys() や items() と set の比較の可能性があります）",
                                   e.lineno)
            prev = ct
            if isinstance(op, (ast.In, ast.NotIn)):
                if ct not in (BOTTOM, STR, BYTES) and not isinstance(ct, (TList, TDict, TSet, TClass)) \
                        and self.as_list_type(ct) is None:
                    raise CompileError(
                        f"in は list / str / dict / set / 要素の型がそろった tuple のみ対応しています（{ct}）", e.lineno)
        return BOOL

    def has_union(self, t: Type) -> bool:
        """型 t が、ユニオン型を（要素などの中も含めて）含むか。"""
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

    UNION_ARMS = (TList, TTuple, TVTuple, TDict, TSet, TDeque, TClass, TUnion)

    @classmethod
    def union_ok(cls, t: Type) -> bool:
        """型 t を、ユニオン型の arm にできるか（スカラーと、list、tuple、dict、set、deque、クラスのインスタンス）。"""
        t = unopt(t)
        return isinstance(t, cls.UNION_ARMS) or t in (INT, FLOAT, BOOL, STR, BYTES) or t in LIBS.union_types

    def join_value_elem(self, a: Type, b: Type, on_lossy=None) -> Type:
        """リストの要素、dict の値の型の合成。int と float は、float にそろえずに、ユニオン型にする（要素ごとに、値の型が決まる）。"""
        if {a, b} == {INT, FLOAT}:
            self.union_seen = True
            return union_of(INT, FLOAT)
        return self.join_expr(a, b, on_lossy)

    def concat_elem(self, a: Type, b: Type, node: ast.AST, label: str) -> Type:
        """Element type after list concatenation; keep int and float as a union."""
        if {unopt(a), unopt(b)} == {INT, FLOAT}:
            self.union_seen = True
            return union_of(INT, FLOAT)
        return join(a, b, self.lossy_cb(node, label))

    def join_expr(self, a: Type, b: Type, on_lossy=None) -> Type:
        """式の中（条件式、and/or、リストの要素）の、2 つの値の型の合成。

        長さの違う tuple は、tuple[T, ...] にまとめる（tuple は不変）。それ以外の、合成できない型は、ユニオン型（型の違う値のどれか）にする。
        """
        try:
            return join(a, b, on_lossy)
        except JoinError:
            if isinstance(unopt(a), (TTuple, TVTuple)) and isinstance(unopt(b), (TTuple, TVTuple)):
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
        if {unopt(a), unopt(b)} == {INT, FLOAT}:
            self.union_seen = True
            return union_of(INT, FLOAT)  # the result is one of the branches, so preserve its type
        try:
            return self.join_expr(a, b, self.lossy_cb(e, "条件式"))
        except JoinError:
            raise CompileError(f"条件式の両辺の型が揃いません: {a} と {b}", e.lineno)

    def ty_List(self, e: ast.List, scope: Scope) -> Type:
        t = BOTTOM
        for x in e.elts:
            if isinstance(x, ast.Starred):
                st = self.ty(x.value, scope)
                lv = None if st == BOTTOM else self.as_list_type(st)
                if st != BOTTOM and lv is None:
                    raise CompileError(f"[*{st}] は未対応です（反復できる型のみ）", e.lineno)
                xt = BOTTOM if lv is None else lv.elem
            else:
                xt = self.ty(x, scope)
            try:
                join_elem = self.join_expr if getattr(e, "_float_elems", False) else self.join_value_elem
                t = join_elem(t, xt, self.lossy_cb(e, "リストの要素"))
            except JoinError:
                raise CompileError(f"リストの要素の型が揃いません: {t} と {xt}", e.lineno)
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
                        raise CompileError(f"(*{st}) は未対応です（反復できる型のみ）", e.lineno)
                    xt = BOTTOM if lv is None else lv.elem
                else:
                    xt = self.ty(x, scope)
                try:
                    join_elem = self.join_expr if getattr(e, "_float_elems", False) else self.join_value_elem
                    t = join_elem(t, xt, self.lossy_cb(e, "タプルの要素"))
                except JoinError:
                    raise CompileError(f"タプルの要素の型が揃いません: {t} と {xt}", e.lineno)
            return TVTuple(t)
        return TTuple(tuple(self.ty(x, scope) for x in e.elts))

    def comp_generators(self, e, scope: Scope) -> Scope:
        """内包表記の for / if の部分を解析し、内側のスコープを返す。"""
        cs = self.comp_scopes.setdefault(id(e), Scope("comp", scope))
        for i, g in enumerate(e.generators):
            if g.is_async:
                raise CompileError("async は未対応です", e.lineno)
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
        self.check_hashable(kt, e, "dict のキー")
        return TDict(kt, self.ty(e.value, cs))

    def check_hashable(self, t: Type, node: ast.AST, what: str) -> None:
        """list / dict / set は dict のキーや set の要素にできない（Python では TypeError）。"""
        if t == LIBS.slice_type():  # slice のハッシュ（Python 3.12 以降）は、未対応
            raise CompileError(f"slice を {what}にすることは未対応です", getattr(node, "lineno", None))
        bad = is_unhashable(t)
        self.touch_cmp(t, "__eq__", node)  # クラスの値をキーにするときは、__eq__ と __hash__ を使う
        if isinstance(t, TClass):
            self.touch(self.classes[t.name], "__hash__")
        if bad:
            raise CompileError(f"{t} は {what}にできません（ハッシュできない型です）", getattr(node, "lineno", None))

    def ty_Set(self, e: ast.Set, scope: Scope) -> Type:
        t = BOTTOM
        for x in e.elts:
            if isinstance(x, ast.Starred):
                xt = self.ty(x.value, scope)
                lv = self.as_list_type(xt)
                if lv is None:
                    raise CompileError(f"set の星付きの要素を展開できません（{xt}）", e.lineno)
                xt = lv.elem
            else:
                xt = self.ty(x, scope)
            try:
                t = join(t, xt, self.lossy_cb(e, "set の要素"))
            except JoinError:
                raise CompileError(f"set の要素の型が揃いません: {t} と {xt}", e.lineno)
        self.check_hashable(t, e, "set の要素")
        return TSet(t)

    def ty_Dict(self, e: ast.Dict, scope: Scope) -> Type:
        kt = BOTTOM
        vt = BOTTOM
        for k, v in zip(e.keys, e.values):
            if k is None:
                raise CompileError("dict の ** 展開は未対応です", e.lineno)
            a = self.ty(k, scope)
            b = self.ty(v, scope)
            try:
                kt = join(kt, a, self.lossy_cb(e, "dict のキー"))
                vt = self.join_value_elem(vt, b, self.lossy_cb(e, "dict の値"))
            except JoinError:
                raise CompileError(f"dict のキーまたは値の型が揃いません: {kt}/{vt} と {a}/{b}", e.lineno)
        self.check_hashable(kt, e, "dict のキー")
        return TDict(kt, vt)

    def ty_GeneratorExp(self, e: ast.GeneratorExp, scope: Scope) -> Type:
        # 遅延評価はせず、リストとして先に評価する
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
        if LIBS.is_opaque(bt) and not isinstance(sl, ast.Slice):  # ライブラリの型の添字（Match の m[1] など）
            spec = LIBS.methods.get((bt, "__getitem__"))
            if spec is None:
                raise CompileError(f"{bt} は添字で読めません", e.lineno)
            return LIBS.type_call(self, spec, LIBS.getitem_call(e), scope)
        if isinstance(sl, ast.Slice):
            for part in (sl.lower, sl.upper, sl.step):
                if part is not None:
                    self.expect_int(self.ty(part, scope), part)
            if isinstance(bt, TClass):
                self.used_libs.add("slice")
                return self.class_getitem(bt, LIBS.slice_type(), e)
            if isinstance(bt, TTuple):
                indices = self.const_tuple_slice(sl, len(bt.elems))
                if indices is not None:
                    return TTuple(tuple(bt.elems[i] for i in indices))
                if bt.elems and all(t == bt.elems[0] for t in bt.elems):
                    return TVTuple(bt.elems[0])
            if bt == BOTTOM or bt == STR or bt == BYTES or isinstance(bt, (TList, TVTuple)):
                return bt
            if isinstance(bt, TDeque):
                raise CompileError("deque はスライスできません（Python でも TypeError です）", e.lineno)
            raise CompileError(f"{bt} のスライスは未対応です", e.lineno)
        if not isinstance(sl, ast.Slice) and self.tyv(sl, scope) == LIBS.slice_type():  # a[slice(1, 3)]
            if isinstance(bt, TClass):
                return self.class_getitem(bt, LIBS.slice_type(), e)
            if (isinstance(bt, TTuple) and isinstance(sl, ast.Call)
                    and ((isinstance(sl.func, ast.Name) and sl.func.id == "slice"
                          and self.var_of(sl.func, scope) is None and self.func_of("slice", scope) is None
                          and "slice" not in self.classes)
                         or qualified_builtin(self.native_path(sl.func, scope)) == "slice")):
                indices = self.const_tuple_slice(sl, len(bt.elems))
                if indices is not None:
                    return TTuple(tuple(bt.elems[i] for i in indices))
            if isinstance(bt, TTuple) and bt.elems and all(t == bt.elems[0] for t in bt.elems):
                return TVTuple(bt.elems[0])
            if bt == BOTTOM or bt == STR or bt == BYTES or isinstance(bt, (TList, TVTuple)):
                return bt
            raise CompileError(f"{bt} を slice オブジェクトで読むことは未対応です", e.lineno)
        it_raw = self.ty(sl, scope)  # dict のキーは、Optional のまま
        it = value_type(it_raw)
        if isinstance(bt, TDict) and isinstance(it, TUnion) and bt.key != BOTTOM and not (
                isinstance(bt.key, TUnion) and all(a in bt.key.arms for a in it.arms)):
            raise CompileError(f"ユニオン型の値は、{bt} のキーには使えません（キーの型が決まった dict に対しては未対応です）", e.lineno)
        if isinstance(bt, TClass) and self.classes[bt.name].nt_fields is not None:
            k = self.const_index(sl)
            fields = self.classes[bt.name].nt_fields
            if k is not None and -len(fields) <= k < len(fields):  # 定数の添字は、フィールドの型のまま
                return self.classes[bt.name].fields[fields[k]].ty
        if isinstance(bt, TClass):
            return self.class_getitem(bt, it, e)
        if isinstance(bt, TDict):
            if bt.key == BOTTOM and it_raw != BOTTOM:
                self.refine(e.value, TDict(it_raw, BOTTOM), scope)  # defaultdict の d[k].append(x) など、最初の使用が読み出しの場合
            return bt.val
        if isinstance(bt, TTuple):
            k = self.const_index(sl)
            if k is None:  # 添字が実行時に決まるときは、要素の型を 1 つにまとめる（異なる型は poly）
                if not bt.elems:
                    raise CompileError("空のタプルの添字は未対応です", e.lineno)
                r: Type = BOTTOM
                try:
                    for x in bt.elems:
                        r = join(r, x, self.lossy_cb(e, "タプルの要素"))
                except JoinError:
                    raise CompileError("添字が定数でないタプルの要素の型が、1 つにまとまりません", e.lineno)
                return r
            n = len(bt.elems)
            if not -n <= k < n:
                raise CompileError("タプルの添字が範囲外です", e.lineno)
            return bt.elems[k]
        self.expect_int(it, sl, "index")
        if bt == BOTTOM:
            return BOTTOM
        if bt == STR:
            return STR
        if bt == BYTES:
            return INT  # bytes の添字は、int
        if isinstance(bt, (TList, TDeque, TVTuple)):
            return bt.elem
        raise CompileError(f"{bt} への添字は未対応です", e.lineno)

    @staticmethod
    def const_tuple_slice(node: ast.AST, length: int) -> range | None:
        if isinstance(node, ast.Slice):
            parts = [node.lower, node.upper, node.step]
        elif isinstance(node, ast.Call) and not node.keywords and 1 <= len(node.args) <= 3:
            parts = ([None, node.args[0], None] if len(node.args) == 1 else
                     [node.args[0], node.args[1], node.args[2] if len(node.args) == 3 else None])
        else:
            return None
        values = []
        for part in parts:
            if part is None or (isinstance(part, ast.Constant) and part.value is None):
                values.append(None)
            else:
                try:
                    value = ast.literal_eval(part)
                except (ValueError, TypeError):
                    return None
                if not isinstance(value, int):
                    return None
                values.append(value)
        if values[2] == 0:
            return None
        return range(*slice(*values).indices(length))

    @staticmethod
    def const_index(sl: ast.expr) -> int | None:
        if isinstance(sl, ast.Constant) and isinstance(sl.value, int) and not isinstance(sl.value, bool):
            return sl.value
        if (isinstance(sl, ast.UnaryOp) and isinstance(sl.op, ast.USub)
                and isinstance(sl.operand, ast.Constant) and isinstance(sl.operand.value, int)):
            return -sl.operand.value
        return None

    def ty_Attribute(self, e: ast.Attribute, scope: Scope) -> Type:
        path = self.native_path(e, scope)
        if path in LIBS.consts:
            return LIBS.consts[path][0]
        if qualified_builtin(path) in self.FUNC_BUILTINS:
            return TFunc(frozenset({FuncRef(e, scope)}))
        spec = LIBS.funcs.get(path or "")
        if spec is not None and spec.callable_type is not None:
            return spec.callable_type
        if path is not None:
            raise CompileError(f"{path} は未対応です（定数以外は呼び出しのみ対応）", e.lineno)
        ci = self.class_ref(e.value, scope)
        if ci is not None:  # クラス.変数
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
                if any(e.attr in members for members in (cls.fields, cls.props, cls.class_vars, cls.methods)):
                    return self.attr_type(cls, e.attr, e)
            return self.class_reference_type(raw, e)
        if isinstance(bt, TIter) and e.attr == "__next__":
            return TFunc(frozenset(), (), bt.elem)
        if isinstance(bt, TClass):
            ci = self.classes[bt.name]
            t = self.attr_type(ci, e.attr, e)
            class_t = ci.class_vars[e.attr].ty if e.attr in ci.class_vars else BOTTOM
            if isinstance(class_t, TFunc):
                for descendant in self.cv_overriders(ci, e.attr):
                    class_t = join(class_t, descendant.class_vars[e.attr].ty)
            if self.class_callable_descriptor(class_t, e):
                assert isinstance(class_t, TFunc)
                if e.attr in ci.fields:
                    # 上書きすると、生の関数と束縛された関数のどちらになるかが実行時に決まる
                    raise CompileError(
                        f"クラス属性 {e.attr} の関数を、インスタンスの属性で上書きする形は未対応です", e.lineno)
                refs = {BoundFuncRef(ref, bt) for ref in class_t.refs}
                bound_t = TFunc(frozenset(refs), None if class_t.params is None else class_t.params[1:], class_t.ret)
                if self.final:
                    self.bound_class_attributes.add(id(e))
                return bound_t
            return t
        if isinstance(bt, TArray) and bt.code != "bytearray" and e.attr in ("typecode", "itemsize"):
            return STR if e.attr == "typecode" else INT
        if isinstance(bt, TQueue) and e.attr == "maxsize":
            return INT
        if bt == BOTTOM or bt == NONE:
            # NONE は、型の合成の途中では、あとでクラスの型に広がり得る。最後まで None なら、実行時に AttributeError にする
            return BOTTOM
        if bt == EXC and e.attr == "args":
            return TVTuple(EXC_ARG)
        attr = LIBS.attrs.get((bt, e.attr))
        if attr is not None:
            return attr.returns
        if bt == STR and e.attr in ("index", "find", "rindex", "rfind", "count"):
            # A bound str method used as a value; the argument types are
            # refined from the call sites.
            return TFunc(frozenset(), None, INT)
        raise CompileError(f"{bt} の属性アクセスは未対応です（メソッド呼び出しのみ対応）", e.lineno)

    def class_callable_descriptor(self, t: Type, e: ast.AST) -> bool:
        """クラス属性の関数が、インスタンスへ束縛される Python の関数か（束縛済みの呼び出し可能な値ではないか）。"""
        if not isinstance(t, TFunc):
            return False
        binding = set()
        for ref in t.refs:
            node = ref.node if isinstance(ref, FuncRef) else None
            binding.add(isinstance(node, ast.Lambda) or (
                isinstance(node, ast.Name) and self.var_of(node, ref.scope) is None
                and self.func_of(node.id, ref.scope) is not None))
        if len(binding) > 1:
            raise CompileError(
                "クラス属性の関数に、インスタンスに束縛される Python の関数と、束縛済みの呼び出し可能な値が混在しています",
                getattr(e, "lineno", None))
        return binding == {True}

    # ------------------------------------------------------------ 反復の要素型
    def iter_elem(self, it: ast.expr, scope: Scope) -> Type:
        r = self._iter_elem(it, scope)
        if self.final and isinstance(it, ast.Call) and isinstance(it.func, ast.Name) \
                and it.func.id in ("range", "enumerate", "zip"):
            # 入れ子の反復子（enumerate(zip(...)) など）のため、これらの呼び出し自体の型も記録する
            self.expr_types[id(it)] = TIter(r) if self.is_lazy_iter(it, scope) else TList(r)
        return r

    def is_lazy_iter(self, it: ast.Call, scope: Scope) -> bool:
        """zip / enumerate の引数にジェネレータなどのイテレータがあるか。あれば、先に list にせず、逐次に取り出す。"""
        args = it.args[:1] if it.func.id == "enumerate" else it.args  # type: ignore[attr-defined]
        return it.func.id in ("zip", "enumerate") and any(  # type: ignore[attr-defined]
            isinstance(unopt(self.tyv(a, scope)), TIter) for a in args)

    def _iter_elem(self, it: ast.expr, scope: Scope) -> Type:
        if isinstance(it, ast.Call) and isinstance(it.func, ast.Name):
            n = it.func.id
            if n == "range":
                if not 1 <= len(it.args) <= 3 or it.keywords:
                    raise CompileError("range の引数は 1〜3 個です", it.lineno)
                for a in it.args:
                    self.expect_int(self.tyv(a, scope), a)
                return INT
            if n == "enumerate":
                if not 1 <= len(it.args) <= 2 or it.keywords:
                    raise CompileError("enumerate の引数は 1〜2 個です", it.lineno)
                if len(it.args) == 2:
                    self.expect_int(self.tyv(it.args[1], scope), it.args[1])
                return TTuple((INT, self.iter_elem(it.args[0], scope)))
            if n == "zip":
                if len(it.args) < 2 or it.keywords:
                    raise CompileError("zip の引数は 2 個以上です", it.lineno)
                return TTuple(tuple(self.iter_elem(a, scope) for a in it.args))
        t = self.tyv(it, scope)
        if t == BOTTOM:
            return BOTTOM
        lv = self.as_list_type(t)
        if lv is None:
            raise CompileError(f"{t} は反復できません", getattr(it, "lineno", None))
        return lv.elem

    def as_list_type(self, t: Type) -> TList | None:
        """反復できる型を、その要素の list として見たときの型。反復できなければ None。"""
        t = unopt(t)
        if isinstance(t, TUnion):
            return self.union_list_type(t)  # arm の要素の型の和の list（反復できない数の arm は、実行時の TypeError）
        if isinstance(t, TClass):
            return self.class_iter(t)
        if isinstance(t, TList):
            return TList(t.elem) if isinstance(t, TArray) else t  # array を反復した値や sorted(array) は、list
        if isinstance(t, (TSet, TDeque, TVTuple, TIter)):
            return TList(t.elem)
        if isinstance(t, TDict):
            return TList(t.key)
        if t == STR:
            return TList(STR)
        if t in LIBS.iterables:
            return TList(LIBS.iterables[t])  # ファイルオブジェクトなど（C++ では rt::AsList が list にする）
        if t == BYTES:
            return TList(INT)  # bytes を反復すると、int
        if isinstance(t, TTuple) and t.elems:
            if all(e == t.elems[0] for e in t.elems):
                return TList(t.elems[0])  # 要素の型がそろった tuple は、list のように反復できる
            known = [e for e in t.elems if e != BOTTOM]
            if len(known) < len(t.elems) and (not known or all(e == known[0] for e in known)):
                return TList(known[0] if known else BOTTOM)  # まだ型の決まっていない要素がある（途中の推論）
        return None

    # ------------------------------------------------------------ 呼び出し
    def use_path(self, path: str, e: ast.Call) -> None:
        """呼び出される標準ライブラリの名前と、組み込み関数の名前を、最初の行番号つきで記録する（併用の検査に使う）。"""
        self.used_paths.setdefault(path, e.lineno)
        if path in ("os.read", "os.write", "os.close") and all(c is not e for _, c in self.os_calls):
            self.os_calls.append((path, e))

    def pipe_names(self) -> set[str]:
        """代入が、すべて `r, w = os.pipe()` の形の名前（標準入出力ではない記述子）。"""
        ok: dict[str, bool] = {}
        for n in ast.walk(self.tree):
            if isinstance(n, ast.Assign):
                piped = (isinstance(n.value, ast.Call) and self.native_path(n.value.func, None) == "os.pipe"
                         and len(n.targets) == 1 and isinstance(n.targets[0], ast.Tuple)
                         and all(isinstance(t, ast.Name) for t in n.targets[0].elts))
                for t in n.targets:
                    for x in ast.walk(t):
                        if isinstance(x, ast.Name):
                            ok[x.id] = ok.get(x.id, True) and piped
            elif isinstance(n, (ast.AugAssign, ast.AnnAssign, ast.For, ast.NamedExpr, ast.comprehension)):
                for x in ast.walk(n.target):  # type: ignore[attr-defined]
                    if isinstance(x, ast.Name):
                        ok[x.id] = False
        return {k for k, v in ok.items() if v}

    def check_stdio_mixing(self) -> None:
        """標準入力を、os.read とほかの方法の両方で読む、標準出力を、os.write と print などの両方へ書く形は、未対応。

        CPython では、sys.stdin と sys.stdout が内部にバッファを持つので、記述子を直接読み書きする os.read と os.write と
        混ぜたときの結果は、バッファの大きさ（実装の細部）で決まり、Python の仕様では決まらない。
        記述子が、定数の 0、1、2 か、どの記述子か分からない式なら、標準入出力かもしれないとして扱う
        （定数のそれ以外の値と、`r, w = os.pipe()` の変数は、標準入出力ではない）。
        """
        piped = self.pipe_names()

        def may_be(a: ast.expr, std: set[int]) -> bool:
            if isinstance(a, ast.Constant) and type(a.value) is int:
                return a.value in std
            return not (isinstance(a, ast.Name) and a.id in piped)

        used = self.used_paths
        readers = [p for p in used if not p.endswith(".fileno") and (p in ("builtins.input", "builtins.open(0)", "sys.__stdin__")
                   or p == "sys.stdin" or p.startswith(("sys.stdin.", "sys.__stdin__.")))]
        writers = [p for p in used if not p.endswith(".fileno") and (p == "builtins.print" or p in ("pprint.pprint", "pprint.pp") or p == "sys.stdout" or p.startswith("sys.stdout.")
                   or p == "sys.stderr" or p.startswith("sys.stderr."))]
        for path, call in self.os_calls:
            fd = call.args[0] if call.args else None
            if fd is None:
                continue
            if path == "os.read" and may_be(fd, {0}) and readers:
                raise CompileError(
                    f"標準入力を、os.read と {readers[0]} の両方で読むことは未対応です"
                    "（CPython では、内部のバッファの大きさで結果が決まり、仕様では決まりません）", call.lineno)
            if path == "os.write" and may_be(fd, {1, 2}) and writers:
                raise CompileError(
                    f"出力を、os.write と {writers[0]} の両方へ書くことは未対応です"
                    "（CPython では、バッファの状態で順序が決まり、仕様では決まりません）", call.lineno)
            if path == "os.close" and may_be(fd, {0, 1, 2}):
                raise CompileError(
                    "標準入出力の os.close は未対応です（定数の 0、1、2 か、どの記述子か分からない式です。"
                    "`r, w = os.pipe()` の変数なら使えます）", call.lineno)

    def resolve_call(self, e: ast.Call, scope: Scope) -> CallTarget:
        """呼び出しが何を呼ぶか。型推論とコード生成が、同じ判定を共有する。"""
        f = e.func
        if isinstance(f, ast.Name):
            ci = self.class_ref(f, scope)
            if ci is not None:
                return CallTarget(CLASS, ci)
        path = self.native_path(f, scope)
        if path == "io.UnsupportedOperation":
            return CallTarget(EXCEPTION, "UnsupportedOperation")
        if path is not None:
            builtin = qualified_builtin(path)
            if builtin == "open" and self.is_open_stdin(e, scope):
                self.use_path("builtins.open(0)", e)
                return CallTarget(OPEN_STDIN)
            self.use_path(path, e)
            return CallTarget(BUILTIN, builtin) if builtin is not None else CallTarget(NATIVE, path)
        if isinstance(f, ast.Name):
            if f.id == "open" and f.id not in self.funcs and self.var_of(f, scope) is None:
                if self.is_open_stdin(e, scope):
                    self.use_path("builtins.open(0)", e)
                    return CallTarget(OPEN_STDIN)
                self.use_path("builtins.open", e)
                return CallTarget(BUILTIN, "open")  # ファイルを開く（libs/file_lib.py）
            if self.var_of(f, scope) is not None:  # 変数や引数に入っている関数
                return CallTarget(VALUE)
            fi = self.func_of(f.id, scope)
            if fi is not None:
                return CallTarget(USER, fi)
            exc = self.exc_name(f, scope)
            if exc is not None:
                return CallTarget(EXCEPTION, exc)
            if f.id in BUILTINS and self.var_of(f, scope) is None:
                self.use_path("builtins." + f.id, e)
                return CallTarget(BUILTIN, f.id)
            raise CompileError(f"関数 {f.id} が定義されていません", e.lineno)
        if isinstance(f, ast.Attribute):
            if (isinstance(f.value, ast.Call) and isinstance(f.value.func, ast.Name) and f.value.func.id == "super"
                    and self.var_of(f.value.func, scope) is None):
                return CallTarget(SUPER, f.attr)  # super().method(...)
            return CallTarget(METHOD)
        if isinstance(f, ast.Subscript):
            ft = self.ty(f, scope)
            if isinstance(ft, TFunc):
                return CallTarget(VALUE)
            raise CompileError(f"関数ではない値（{ft}）は呼べません", e.lineno)
        raise unsupported(e, "呼び出し")

    def ty_Call(self, e: ast.Call, scope: Scope, as_stmt: bool = False) -> Type:
        expand_const_star_args(e)
        if (len(e.args) >= 2 and isinstance(e.args[1], ast.List) and isinstance(e.args[0], ast.Constant) and e.args[0].value == "d"
                and (isinstance(e.func, ast.Name) and e.func.id == "array" or isinstance(e.func, ast.Attribute) and e.func.attr == "array")):
            e.args[1]._float_elems = True  # type: ignore[attr-defined]  # array("d", [1, 2.5]) の初期値は、要素を float にそろえる（array が float に変換する）
        target = self.resolve_call(e, scope)
        if target.kind == CLASS:
            return self.construct(target.ref, e, scope)
        if target.kind == NATIVE:
            return self.call_native(target.ref, e, scope)
        if target.kind == OPEN_STDIN:
            if isinstance(e.args[0], ast.NamedExpr):
                self.ty(e.args[0], scope)  # x := 0 の代入
            self.used_libs.add("builtins.open")  # 標準入力を、ファイルとして開く（47_file）
            return LIBS.funcs["open"].returns
        if target.kind == USER:
            return self.call_user(target.ref, e, scope)
        if target.kind == BUILTIN:
            return getattr(self, "bi_" + target.ref)(e, scope)
        if target.kind == VALUE:
            return self.call_value(e, scope)
        if target.kind == EXCEPTION:
            return self.call_exception(e, scope)
        if target.kind == SUPER:
            return self.call_super(e, scope, target.ref)
        return self.call_method(e, scope)

    def exc_class(self, e: ast.expr, scope: Scope):
        """ユーザー定義の例外のクラスを指す名前なら、そのクラス。"""
        if isinstance(e, ast.Name) and self.var_of(e, scope) is None:
            ci = self.classes.get(e.id)
            if ci is not None and ci.is_exc:
                return ci
        return None

    def exc_name(self, e: ast.expr, scope: Scope) -> str | None:
        """組み込みの例外の型を指す名前なら、その型名（別名は、本来の型名）。"""
        if self.native_path(e, scope) == "io.UnsupportedOperation":
            return "UnsupportedOperation"
        if (isinstance(e, ast.Name) and e.id in EXC_NAMES and self.var_of(e, scope) is None
                and e.id not in self.funcs and e.id not in self.classes):
            return EXC_ALIASES.get(e.id, e.id)
        return None

    def call_exception(self, e: ast.Call, scope: Scope) -> Type:
        """ValueError("msg", 1) などの、組み込みの例外の生成。引数は、数値、文字列、None。"""
        if e.keywords or any(isinstance(a, ast.Starred) for a in e.args):
            raise CompileError("例外の引数は、位置引数のみ対応しています", e.lineno)
        for a in e.args:
            t = self.tyv(a, scope)
            if t not in (BOTTOM, INT, BOOL, FLOAT, STR, NONE) and not isinstance(t, TUnion):
                raise CompileError(f"例外の引数は、数値、文字列、None のみ対応しています（{t}）", e.lineno)
        return EXC

    def st_Try(self, s: ast.Try, scope: Scope) -> None:
        self.stmts(s.body, scope)
        for h in s.handlers:
            var_type: Type = EXC
            if h.type is not None:
                kinds = []
                for t in (h.type.elts if isinstance(h.type, ast.Tuple) else [h.type]):
                    c = self.exc_class(t, scope)
                    if c is not None:
                        kinds.append(TClass(c.name))
                    elif self.exc_name(t, scope) is not None:
                        kinds.append(EXC)
                    else:
                        raise CompileError("except の型は、例外の型（組み込み、または、ユーザー定義）の名前か、その tuple です", h.lineno)
                var_type = kinds[0]
                for k in kinds[1:]:
                    if k == EXC or var_type == EXC:
                        var_type = EXC  # 組み込みとユーザー定義の例外が混ざるときは、例外の値（属性は使えない）として扱う
                        continue
                    try:
                        var_type = join(var_type, k)
                    except JoinError:
                        var_type = EXC  # 共通の基底クラスがないときも、同じ
            if h.name:
                v = scope.lookup(h.name)
                if v is not None:
                    self.join_var(v, var_type, h)
            self.stmts(h.body, scope)
        self.stmts(s.orelse, scope)
        self.stmts(s.finalbody, scope)

    def st_Raise(self, s: ast.Raise, scope: Scope) -> None:
        if s.exc is None:
            return  # 例外処理の中での再送出
        if self.exc_name(s.exc, scope) is None:
            if self.exc_class(s.exc, scope) is not None:  # raise MyError（引数なしで、インスタンスを作る）
                s.exc = ast.copy_location(ast.Call(func=s.exc, args=[], keywords=[]), s.exc)
            t = self.ty(s.exc, scope)
            is_exc_obj = isinstance(t, TClass) and self.classes[t.name].is_exc
            if t not in (BOTTOM, EXC) and not is_exc_obj:
                raise CompileError(f"raise できるのは、例外の型か、例外のインスタンスです（{t}）", s.lineno)
        if s.cause is not None and not (isinstance(s.cause, ast.Constant) and s.cause.value is None):
            if self.exc_name(s.cause, scope) is None:
                self.ty(s.cause, scope)

    def call_value(self, e: ast.Call, scope: Scope) -> Type:
        """変数、引数、属性に入っている関数の呼び出し。入り得るすべての関数を、この引数の型で呼ぶものとして型付けする。"""
        if e.keywords or any(isinstance(a, ast.Starred) for a in e.args):
            raise CompileError("関数の値の呼び出しは、位置引数のみ対応しています", e.lineno)
        ft = self.ty(e.func, scope)
        arg_types = [self.ty(a, scope) for a in e.args]
        return self.callable_value_ret(e.func, ft, arg_types, scope, e)

    def callable_value_ret(self, func: ast.expr, ft: Type, arg_types: list[Type], scope: Scope, node: ast.AST) -> Type:
        if ft == BOTTOM:  # 関数の値が、まだ決まっていない
            self.refine(func, TFunc(frozenset(), tuple(arg_types)), scope)
            return BOTTOM
        if not isinstance(ft, TFunc):
            raise CompileError(f"関数ではない値（{ft}）は呼べません", getattr(node, "lineno", None))
        if ft.params is not None and len(ft.params) != len(arg_types):
            raise CompileError(f"関数の引数は {len(ft.params)} 個ですが、{len(arg_types)} 個渡されています", getattr(node, "lineno", None))
        ret = ft.ret
        for ref in ft.refs:
            original = ref.function if isinstance(ref, BoundFuncRef) else ref
            args = [ref.receiver, *arg_types] if isinstance(ref, BoundFuncRef) else arg_types
            r = self.fn_ret(original.node, args, original.scope, node)
            if not self.final:
                self.note_ref_call(original, args, r, node)
            try:
                ret = join(ret, r, self.lossy_cb(node, "関数の値の戻り値"))
            except JoinError:
                raise CompileError(f"関数の値の戻り値の型が、関数ごとに異なります: {ret} と {r}", getattr(node, "lineno", None))
        self.refine(func, TFunc(frozenset(), tuple(arg_types), ret), scope)
        return ret

    def note_ref_call(self, ref: FuncRef, args: list[Type], ret: Type, node: ast.AST) -> None:
        """関数 ref が、この引数の型で呼ばれ、この型を返したことを記録する（どの変数に入っていても、同じ記録を使う）。"""
        old = self.ref_sigs.get(ref)
        try:
            if old is None:
                new = (tuple(args), ret)
            else:
                new = (tuple(join(a, b, self.lossy_cb(node, "関数の値の引数")) for a, b in zip(old[0], args)),
                       join(old[1], ret, self.lossy_cb(node, "関数の値の戻り値")))
        except JoinError:
            raise CompileError("関数の値の、引数または戻り値の型が、呼び出しごとに異なります", getattr(node, "lineno", None))
        if new != old:
            self.ref_sigs[ref] = new
            self.mark_changed()

    def ref_sig(self, ref: FuncRef) -> tuple[tuple | None, Type]:
        """関数 ref の引数の型と戻り値の型（呼び出しの記録と、def の宣言をまとめたもの）。"""
        params, ret = self.ref_sigs.get(ref, (None, BOTTOM))
        node = ref.node
        fi = self.func_of(node.id, ref.scope) if isinstance(node, ast.Name) else None
        if fi is not None:
            declared = tuple(p.ty for p in fi.params)
            try:
                params = declared if params is None else tuple(join(a, b) for a, b in zip(params, declared))
                ret = join(ret, fi.ret)
            except JoinError:
                pass
        return params, ret

    def resolve_funcs(self, t: Type) -> Type:
        """型の中の関数の値（TFunc）に、候補の関数すべての引数と戻り値の型を反映する。C++ の型にする前に使う。"""
        if isinstance(t, TFunc):
            params, ret = t.params, t.ret
            for ref in t.refs:
                p, r = self.ref_sig(ref.function if isinstance(ref, BoundFuncRef) else ref)
                if p is not None and isinstance(ref, BoundFuncRef):
                    p = p[1:]
                try:
                    if p is not None:
                        params = p if params is None else tuple(join(a, b) for a, b in zip(params, p))
                    ret = join(ret, r)
                except JoinError:
                    pass
            return TFunc(t.refs, params, ret)
        if isinstance(t, TFrozenSet):
            return TFrozenSet(self.resolve_funcs(t.elem))
        for kind in (TList, TSet, TDeque, TIter, TVTuple):
            if isinstance(t, kind):
                return kind(self.resolve_funcs(t.elem))
        if isinstance(t, TOpt):
            return TOpt(self.resolve_funcs(t.inner))
        if isinstance(t, TDict):
            return TDict(self.resolve_funcs(t.key), self.resolve_funcs(t.val), t.kind)
        if isinstance(t, TTuple):
            return TTuple(tuple(self.resolve_funcs(e) for e in t.elems))
        return t

    def call_reduce(self, e: ast.Call, scope: Scope) -> Type:
        if e.keywords or not 2 <= len(e.args) <= 3:
            raise CompileError("reduce の引数は、関数、反復対象、初期値（省略可）です", e.lineno)
        elems = self.iter_elems([e.args[1]], scope, "reduce", e)
        init = self.ty(e.args[2], scope) if len(e.args) == 3 else None
        if elems is None:
            return BOTTOM if init is None else init
        acc = elems[0] if init is None else init
        for _ in range(2):  # 戻り値の型が累積値の型を広げることがあるので、もう 1 回確かめる
            r = self.fn_ret(e.args[0], [acc, elems[0]], scope, e)
            try:
                acc = join(acc, r, self.lossy_cb(e, "reduce"))
            except JoinError:
                raise CompileError(f"reduce の累積値の型が揃いません: {acc} と {r}", e.lineno)
        return acc

    def call_generic(self, path: str, e: ast.Call, scope: Scope) -> Type:
        """要素の型に依存する関数（functools.reduce、zip(*x)）。"""
        if path == "functools.reduce":
            return self.call_reduce(e, scope)
        if path == "builtins.zip_star":  # zip(*x): x は、反復できるものの list。結果は、列ごとのタプル（長さは実行時に決まる）の list
            t = self.ty(e.args[0], scope)
            if isinstance(unopt(t), TUnion) or (isinstance(unopt(t), TList) and isinstance(unopt(unopt(t).elem), TUnion)):
                raise CompileError(f"zip(*x) の x が、ユニオン型を含む場合は未対応です（{t}）", e.lineno)
            outer = None if t == BOTTOM else self.as_list_type(t)
            if t != BOTTOM and outer is None:
                raise CompileError(f"zip(*x) の x は、反復できるものの list です（{t}）", e.lineno)
            inner = None if outer is None or outer.elem == BOTTOM else self.as_list_type(outer.elem)
            if outer is not None and outer.elem != BOTTOM and inner is None:
                raise CompileError(f"zip(*x) の x の要素は、反復できる型です（{outer.elem}）", e.lineno)
            return TList(TVTuple(BOTTOM if inner is None else inner.elem))
        raise CompileError(f"{path} は未対応です", e.lineno)

    BUILTIN_FN_RET = {
        "int": INT, "float": FLOAT, "str": STR, "bool": BOOL, "len": INT, "ord": INT, "chr": STR,
        "round": INT, "bin": STR, "oct": STR, "hex": STR, "repr": STR,
    }

    OP_NODES = {"Add": ast.Add, "Sub": ast.Sub, "Mult": ast.Mult, "Div": ast.Div, "FloorDiv": ast.FloorDiv,
                "Mod": ast.Mod, "BitAnd": ast.BitAnd, "BitOr": ast.BitOr, "BitXor": ast.BitXor, "LShift": ast.LShift,
                "RShift": ast.RShift}

    def method_fn_ret(self, f: ast.expr, arg_types: list[Type], scope: Scope, node: ast.AST) -> Type | None:
        """d.get、operator.add、operator.itemgetter(1) のような、メソッドやモジュールの関数を渡したときの戻り値の型。"""
        line = getattr(node, "lineno", None)
        if isinstance(f, ast.Call):  # operator.itemgetter(i)
            if self.native_path(f.func, scope) != "operator.itemgetter":
                return None
            if len(f.args) != 1 or f.keywords or len(arg_types) != 1:
                raise CompileError("operator.itemgetter は、添字 1 個の形のみ対応しています", line)
            it = self.ty(f.args[0], scope)
            self.expect_int(it, f.args[0]) if not isinstance(self.ty(f.args[0], scope), type(STR)) else None
            t = arg_types[0]
            if self.final:
                self.fn_arg_types[id(f)] = t
            if t == BOTTOM:
                return BOTTOM
            if isinstance(t, TTuple):
                k = self.const_index(f.args[0])
                if k is None or not -len(t.elems) <= k < len(t.elems):
                    raise CompileError("tuple に対する itemgetter の添字は、範囲内の定数のみ対応しています", line)
                return t.elems[k]
            if isinstance(t, TDict):
                return t.val
            if t == STR:
                return STR
            lv = self.as_list_type(t)
            if lv is None:
                raise CompileError(f"operator.itemgetter は {t} には使えません", line)
            return lv.elem
        path = self.native_path(f, scope)
        if path in OPERATOR_BINARY:
            if len(arg_types) != 2:
                raise CompileError(f"{path} は、引数 2 個の関数として渡します", line)
            return self.binop_ty(self.OP_NODES[OPERATOR_BINARY[path]](), arg_types[0], arg_types[1], node)
        if path in OPERATOR_COMPARE:
            if len(arg_types) != 2:
                raise CompileError(f"{path} は、引数 2 個の関数として渡します", line)
            return BOOL
        if path == "operator.neg":
            if len(arg_types) != 1 or arg_types[0] not in (BOTTOM, INT, BOOL, FLOAT):
                raise CompileError("operator.neg は、数値 1 個の関数として渡します", line)
            return FLOAT if arg_types[0] == FLOAT else (BOTTOM if arg_types[0] == BOTTOM else INT)
        if path is not None and path.startswith("operator."):
            raise CompileError(f"{path} は未対応です", line)
        if isinstance(f, ast.Attribute) and f.attr in ("get", "__getitem__") and isinstance(f.value, ast.Name):
            bt = self.ty(f.value, scope)
            if len(arg_types) != 1:
                raise CompileError(f"{f.attr} は、引数 1 個の関数として渡します", line)
            if isinstance(bt, TDict):
                return bt.val  # d.get は、存在しないキーに None を返すが、key= に渡す使い方では、キーは存在する
            if isinstance(bt, TList) and f.attr == "__getitem__":
                return bt.elem
            if bt == BOTTOM:
                return BOTTOM
            raise CompileError(f"{bt}.{f.attr} は、関数として渡せません", line)
        return None

    def lambda_ty(self, lam: ast.Lambda, param_types: list[Type], scope: Scope) -> Type:
        """lambda の本体の型。引数の型は、呼び出される場所（key=、map など）から決まる。"""
        a = lam.args
        if len(a.args) != len(param_types):
            raise CompileError(
                f"lambda の引数は {len(a.args)} 個ですが、{len(param_types)} 個の値が渡されます", lam.lineno)
        cs = self.lambda_scope(lam, scope)
        for arg, t in zip(a.args, param_types):
            self.join_var(cs.vars[arg.arg], t, lam)
        return self.ty(lam.body, cs)

    def lambda_scope(self, lam: ast.Lambda, scope: Scope) -> Scope:
        """lambda の本体の範囲（引数の変数を含む）。なければ作る。"""
        a = lam.args
        if a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs or a.defaults or a.kw_defaults:
            raise CompileError("lambda は位置引数のみ対応しています", lam.lineno)
        cs = self.comp_scopes.setdefault(id(lam), Scope("comp", scope))
        for arg in a.args:
            if arg.arg not in cs.vars:
                v = Var(arg.arg, "comp")
                self.comp_counter += 1
                v.cname = f"{arg.arg}_c{self.comp_counter}"
                cs.vars[arg.arg] = v
        return cs

    def is_cmp_key(self, f: ast.expr, scope: Scope | None) -> bool:
        """`cmp_to_key(比較関数)` の形のキーか。"""
        return (isinstance(f, ast.Call) and len(f.args) == 1 and not f.keywords
                and self.native_path(f.func, scope) == "functools.cmp_to_key")

    def fn_ret(self, f: ast.expr, arg_types: list[Type], scope: Scope, node: ast.AST) -> Type:
        """関数 f（lambda、組み込み関数、def で定義した関数）を、arg_types の引数で呼んだときの戻り値の型。"""
        if isinstance(f, ast.Lambda):
            return self.lambda_ty(f, arg_types, scope)
        if (isinstance(f, ast.Attribute) and self.native_path(f.value, scope) is None
                and f.attr in ("index", "find", "rindex", "rfind", "count")
                and unopt(self.ty(f.value, scope)) == STR):
            if not 1 <= len(arg_types) <= 3:
                raise CompileError(f"str.{f.attr} の引数は 1〜3 個です", node.lineno)  # type: ignore[attr-defined]
            return INT
        if isinstance(f, ast.Name) and self.var_of(f, scope) is not None:
            return self.callable_value_ret(f, self.ty(f, scope), arg_types, scope, node)
        if qualified_builtin(self.native_path(f, scope)) is not None:
            lam = self.eta_expand(f, len(arg_types), scope)
            if lam is not None:
                self.eta_nodes[id(f)] = lam
                return self.lambda_ty(lam, arg_types, scope)
        if self.is_cmp_key(f, scope):
            if len(arg_types) != 1:
                raise CompileError("cmp_to_key は、要素 1 個のキーとして使います", node.lineno)  # type: ignore[attr-defined]
            self.fn_ret(f.args[0], [arg_types[0], arg_types[0]], scope, node)  # type: ignore[attr-defined]
            return INT  # キーの値そのものは使わない（比較関数で並べる）
        if isinstance(f, ast.Name) and self.var_of(f, scope) is None and self.native_path(f, scope) in LIBS.value_funcs:
            if len(arg_types) != 1:
                raise CompileError("この関数は、引数 1 個の関数として渡します", node.lineno)  # type: ignore[attr-defined]
            self.used_libs.add(LIBS.value_func_lib[self.native_path(f, scope)])  # 値として渡しても、ライブラリを使う
            return LIBS.value_funcs[self.native_path(f, scope)][0]
        if (isinstance(f, ast.Attribute) or (isinstance(f, ast.Call) and isinstance(f.func, ast.Attribute))
                or (isinstance(f, ast.Name) and self.var_of(f, scope) is None
                    and (self.native_path(f, scope) or "").startswith("operator."))):  # from operator import add の add
            r = self.method_fn_ret(f, arg_types, scope, node)
            if r is not None:
                return r
        if isinstance(f, ast.Attribute) and self.native_path(f.value, scope) is None:
            ci = self.class_ref(f.value, scope)
            if ci is None:
                vt = value_type(self.ty(f.value, scope))
                ci = self.classes[vt.name] if isinstance(vt, TClass) else None
            if ci is not None and f.attr in ci.class_vars:  # クラス属性の関数を、値として渡す
                t = self.ty(f, scope)
                if isinstance(t, TFunc):
                    return self.callable_value_ret(f, t, arg_types, scope, node)
        if isinstance(f, ast.Name) and self.var_of(f, scope) is None:
            if self.func_of(f.id, scope) is not None:
                fi = self.func_of(f.id, scope)
                if (len(fi.params) != len(arg_types) or any(d is not None for d in fi.defaults)
                        or fi.vararg is not None or fi.kwarg is not None or fi.kwonly_names):
                    raise CompileError(
                        f"関数 {fi.name} は、引数 {len(arg_types)} 個の関数として渡せません", node.lineno)  # type: ignore[attr-defined]
                if not self.final:
                    for p, at in zip(fi.params, arg_types):
                        p.raw = self.widen(p.raw, at, node, f"関数 {fi.name} の引数 {p.name}",
                                           f"関数 {fi.name} の引数 {p.name} の型が呼び出しごとに異なります")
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
                    raise CompileError(f"{f.id} は、引数 1 個の関数として渡します", node.lineno)  # type: ignore[attr-defined]
                t = arg_types[0]
                if f.id in ("int", "float") and t not in (BOTTOM, INT, BOOL, FLOAT, STR, BYTES) and (f.id, t) not in LIBS.unaries:
                    raise CompileError(f"{f.id}({t}) は未対応です", node.lineno)  # type: ignore[attr-defined]
                return self.BUILTIN_FN_RET[f.id]
            if f.id == "list" and len(arg_types) == 1:  # map(list, rows) など
                t = arg_types[0]
                lv = None if t == BOTTOM else self.as_list_type(t)
                if t != BOTTOM and lv is None:
                    raise CompileError(f"list({t}) は未対応です", node.lineno)  # type: ignore[attr-defined]
                return TList(BOTTOM if lv is None else lv.elem)
            if f.id == "tuple" and len(arg_types) == 1:  # map(tuple, rows) など
                t = arg_types[0]
                if t == BOTTOM:
                    return TVTuple(BOTTOM)
                if isinstance(t, (TTuple, TVTuple)):
                    return t
                lv = self.as_list_type(t)
                if lv is None:
                    raise CompileError(f"tuple({t}) は未対応です", node.lineno)  # type: ignore[attr-defined]
                return TVTuple(lv.elem)
            if f.id == "abs" and len(arg_types) == 1:
                t = arg_types[0]
                return t if t in (BOTTOM, FLOAT) else INT
            if f.id in ("max", "min") and len(arg_types) == 2:
                if {unopt(arg_types[0]), unopt(arg_types[1])} == {INT, FLOAT}:
                    return union_of(INT, FLOAT)  # Python returns one of the operands
                try:
                    return join(arg_types[0], arg_types[1], self.lossy_cb(node, f.id))
                except JoinError:
                    raise CompileError(f"{f.id} の引数の型が揃いません: {arg_types[0]} と {arg_types[1]}",
                                       node.lineno)  # type: ignore[attr-defined]
            if f.id in ("sum", "max", "min", "any", "all") and len(arg_types) == 1:
                t = arg_types[0]
                lv = None if t == BOTTOM else self.as_list_type(t)
                if t != BOTTOM and lv is None:
                    raise CompileError(f"{f.id}({t}) は未対応です", node.lineno)  # type: ignore[attr-defined]
                if f.id in ("any", "all"):
                    return BOOL
                elem = BOTTOM if lv is None else lv.elem
                return FLOAT if (f.id == "sum" and elem == FLOAT) else (INT if f.id == "sum" else elem)
        lam = self.eta_expand(f, len(arg_types), scope)
        if lam is not None:
            self.eta_nodes[id(f)] = lam
            return self.lambda_ty(lam, arg_types, scope)
        raise CompileError(
            "関数として渡せるのは、lambda、def で定義した関数、int / float / str / len / abs / ord / chr などです",
            getattr(node, "lineno", None))

    def eta_expand(self, f: ast.expr, n: int, scope: Scope) -> ast.Lambda | None:
        """関数として渡された名前 f を、n 個の引数の lambda に直す（`lambda a0, a1: f(a0, a1)`）。呼び出せない形は None。

        対象: ライブラリの関数と型（decimal.Decimal、math.gcd）、組み込みの関数と型（bytes）、クラス名、
        `str.upper` のような、型の名前のメソッド（最初の引数が受け手）、`"-".join` のような、文字列の定数のメソッド。
        同じ f には、同じ lambda を返す（型の記録が、周回をまたいで、同じノードに付くように）。
        """
        cached = self.eta_cache.get(id(f))
        if cached is not None:
            return cached
        if not 1 <= n <= 3:
            return None
        params = [f"__eta{i}" for i in range(n)]
        args = [ast.Name(id=x, ctx=ast.Load()) for x in params]
        func: ast.expr | None = None
        if isinstance(f, ast.Name) and self.var_of(f, scope) is None:
            if self.native_path(f, scope) is not None or f.id in self.classes or f.id in BUILTINS:
                func = f
        elif isinstance(f, ast.Attribute):
            if self.native_path(f, scope) is not None:
                func = f
            elif isinstance(f.value, ast.Name) and f.value.id in ("str", "bytes") and self.var_of(f.value, scope) is None:
                func = ast.Attribute(value=args[0], attr=f.attr, ctx=ast.Load())  # str.upper: 最初の引数が、受け手
                args = args[1:]
            elif isinstance(f.value, ast.Constant) and isinstance(f.value.value, (str, bytes)):
                func = f  # "-".join: 受け手は、定数
        if func is None:
            return None
        body = ast.Call(func=func, args=args, keywords=[])
        lam = ast.Lambda(args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=x) for x in params], vararg=None,
                                            kwonlyargs=[], kw_defaults=[], kwarg=None, defaults=[]), body=body)
        ast.copy_location(lam, f)
        for sub in ast.walk(lam):
            if not hasattr(sub, "lineno"):
                ast.copy_location(sub, f)
        self.eta_cache[id(f)] = lam
        return lam

    DEFAULT_FACTORIES = {
        "int": INT, "float": FLOAT, "str": STR, "bool": BOOL,
        "list": TList(BOTTOM), "set": TSet(BOTTOM), "dict": TDict(BOTTOM, BOTTOM),
    }

    def call_collection(self, path: str, e: ast.Call, scope: Scope) -> Type:
        """collections の defaultdict、Counter。"""
        name = path.split(".")[1]
        if any(isinstance(a, ast.Starred) for a in e.args) or (e.keywords and name != "deque"):
            raise CompileError(f"{name} のキーワード引数と星付きの引数は未対応です", e.lineno)
        if name == "defaultdict" and not e.args and not e.keywords:
            return TDict(BOTTOM, BOTTOM)  # no factory: a plain dict
        if name == "defaultdict" and len(e.args) == 1 and isinstance(e.args[0], ast.Lambda):
            return TDict(BOTTOM, self.lambda_ty(e.args[0], [], scope), "default")
        if name == "defaultdict" and len(e.args) == 1 and self.native_path(e.args[0], scope) == "collections.deque":
            return TDict(BOTTOM, TDeque(BOTTOM), "default")  # 値の初期値は、空の deque
        if name == "defaultdict":
            ok = (len(e.args) == 1 and isinstance(e.args[0], ast.Name)
                  and e.args[0].id in self.DEFAULT_FACTORIES and self.var_of(e.args[0], scope) is None)
            if not ok:
                raise CompileError(
                    "defaultdict の引数は int、float、str、bool、list、set、dict、deque、または引数のない lambda です", e.lineno)
            return TDict(BOTTOM, self.DEFAULT_FACTORIES[e.args[0].id], "default")  # type: ignore[attr-defined]
        if name == "deque":
            maxlen = None
            for k in e.keywords:
                if k.arg != "maxlen":
                    raise CompileError(f"deque のキーワード {k.arg} は未対応です", e.lineno)
                maxlen = k.value
            if len(e.args) > 2:
                raise CompileError("deque の引数は 0〜2 個です", e.lineno)
            if len(e.args) == 2:
                maxlen = e.args[1]
            if maxlen is not None and not (isinstance(maxlen, ast.Constant) and maxlen.value is None):
                self.expect_int(self.ty(maxlen, scope), maxlen)
            if not e.args:
                return TDeque(BOTTOM)
            t = self.ty(e.args[0], scope)
            if t == BOTTOM:
                return TDeque(BOTTOM)
            lv = None if isinstance(t, TDict) else self.as_list_type(t)
            if lv is None:
                raise CompileError(f"deque({t}) は未対応です（反復できる型のみ）", e.lineno)
            return TDeque(lv.elem)
        if name == "Counter":
            if len(e.args) > 1:
                raise CompileError("Counter の引数は 0 個または 1 個です", e.lineno)
            if not e.args:
                return TDict(BOTTOM, INT, "counter")
            t = self.ty(e.args[0], scope)
            if t == BOTTOM:
                return TDict(BOTTOM, INT, "counter")
            if isinstance(t, TDict):
                if t.val not in (INT, BOOL):
                    raise CompileError(f"Counter({t}) は未対応です（値が int の dict のみ）", e.lineno)
                return TDict(t.key, INT, "counter")
            lv = self.as_list_type(t)
            if lv is None:
                raise CompileError(f"Counter({t}) は未対応です（反復できる型のみ）", e.lineno)
            return TDict(lv.elem, INT, "counter")
        raise CompileError(f"collections.{name} は未対応です", e.lineno)

    def call_itertools(self, path: str, e: ast.Call, scope: Scope) -> Type:
        name = path.split(".", 1)[1]
        if name == "product" and len(e.args) == 1 and isinstance(e.args[0], ast.Starred) and not e.keywords:
            # product(*リストのリスト): 個数が実行時に決まる。要素は、長さが実行時に決まるタプル
            outer = self.as_list_type(self.ty(e.args[0].value, scope))
            if outer is not None and outer.elem != BOTTOM and not (isinstance(outer.elem, TList)):
                raise CompileError(f"product(*x) の x は、list の list です（{outer}）", e.lineno)
            return TList(TVTuple(BOTTOM if outer is None or outer.elem == BOTTOM else outer.elem.elem))
        if name == "chain" and len(e.args) == 1 and isinstance(e.args[0], ast.Starred) and not e.keywords:
            outer = self.as_list_type(self.ty(e.args[0].value, scope))
            if outer is None or outer.elem == BOTTOM:
                return TList(BOTTOM)
            inner = self.as_list_type(outer.elem)
            if inner is None:
                raise CompileError(f"chain(*x) の x は、反復できる値の反復です（{outer.elem}）", e.lineno)
            return TList(inner.elem)
        if any(isinstance(a, ast.Starred) for a in e.args) or any(k.arg is None for k in e.keywords):
            raise CompileError(f"{path} の星付きの引数は未対応です", e.lineno)
        kw = {k.arg: k.value for k in e.keywords}
        args = list(e.args)

        def elem_of(a: ast.expr) -> Type:
            t = self.ty(a, scope)
            if t == BOTTOM:
                return BOTTOM
            lv = self.as_list_type(t)
            if lv is None:
                raise CompileError(f"{path} の対象を反復できません: {t}", e.lineno)
            return lv.elem

        if name == "compress":
            if kw or len(args) != 2:
                raise CompileError("compress の引数は、データとセレクタです", e.lineno)
            self.ty(args[1], scope)
            return TList(elem_of(args[0]))
        if name == "zip_longest":
            kw.pop("fillvalue", None)
            if kw or len(args) < 2:
                raise CompileError("zip_longest の引数は、反復対象（2 個以上）と fillvalue です", e.lineno)
            return TList(TTuple(tuple(elem_of(a) for a in args)))
        if name in ("permutations", "combinations", "combinations_with_replacement"):
            r = kw.pop("r", None) if len(args) < 2 else args.pop()
            if kw or not args or len(args) > 1 or (r is None and name != "permutations"):
                raise CompileError(f"{name} の引数は、反復対象と r です", e.lineno)
            if r is not None and not (isinstance(r, ast.Constant) and r.value is None):
                self.expect_int(self.ty(r, scope), r)
            return TList(TVTuple(elem_of(args[0])))
        if name == "product":
            repeat = kw.pop("repeat", None)
            if kw or not args:
                raise CompileError("product の引数は、反復対象（1 個以上）と repeat です", e.lineno)
            elems = [elem_of(a) for a in args]
            if repeat is None:
                return TList(TTuple(tuple(elems)))
            if isinstance(repeat, ast.Constant) and type(repeat.value) is int and repeat.value >= 1:
                return TList(TTuple(tuple(elems * repeat.value)))
            self.expect_int(self.ty(repeat, scope), repeat)
            if len(args) != 1:
                raise CompileError("repeat が定数でない product は、反復対象を 1 個渡す形のみ対応しています", e.lineno)
            return TList(TVTuple(elems[0]))
        if name == "accumulate":
            func = kw.pop("func", None) if len(args) < 2 else args.pop()
            init = kw.pop("initial", None)
            if kw or len(args) != 1:
                raise CompileError("accumulate の引数は、反復対象、関数（省略可）、initial（省略可）です", e.lineno)
            elem = elem_of(args[0])
            acc = elem if init is None or (isinstance(init, ast.Constant) and init.value is None) else self.ty(init, scope)
            if elem == BOTTOM:
                return TList(BOTTOM)
            if func is None:
                if acc not in (BOTTOM, INT, BOOL, FLOAT, STR) or elem not in (INT, BOOL, FLOAT, STR):
                    raise CompileError(f"accumulate の既定の足し算は、数値と str のみ対応しています（{elem}）", e.lineno)
                try:
                    acc = join(INT if acc == BOOL else acc, INT if elem == BOOL else elem, self.lossy_cb(e, "accumulate"))
                except JoinError:
                    raise CompileError(f"accumulate の累積値の型が揃いません: {acc} と {elem}", e.lineno)
                return TList(acc)
            for _ in range(2):
                r = self.fn_ret(func, [acc, elem], scope, e)
                try:
                    acc = join(acc, r, self.lossy_cb(e, "accumulate"))
                except JoinError:
                    raise CompileError(f"accumulate の累積値の型が揃いません: {acc} と {r}", e.lineno)
            return TList(acc)
        if name == "groupby":
            key = kw.pop("key", None) if len(args) < 2 else args.pop()
            if kw or len(args) != 1:
                raise CompileError("groupby の引数は、反復対象と key（省略可）です", e.lineno)
            elem = elem_of(args[0])
            if elem == BOTTOM:
                return TList(BOTTOM)
            kt = elem if key is None or (isinstance(key, ast.Constant) and key.value is None) \
                else self.fn_ret(key, [elem], scope, e)
            return TList(TTuple((kt, TList(elem))))
        if name in ("chain", "merge"):
            if kw or not args:
                raise CompileError(f"{name} の引数は、反復対象（1 個以上）です", e.lineno)
            t = BOTTOM
            for a in args:
                et = elem_of(a)
                try:
                    t = join(t, et, self.lossy_cb(e, name))
                except JoinError:
                    raise CompileError(f"{name} の要素の型が揃いません: {t} と {et}", e.lineno)
            return TList(t)
        if name == "chain.from_iterable":
            if kw or len(args) != 1:
                raise CompileError("chain.from_iterable の引数は 1 個です", e.lineno)
            t = self.ty(args[0], scope)
            if t == BOTTOM:
                return TList(BOTTOM)
            outer = self.as_list_type(t)
            inner = None if outer is None or outer.elem == BOTTOM else self.as_list_type(outer.elem)
            if outer is None or (outer.elem != BOTTOM and inner is None):
                raise CompileError(f"chain.from_iterable({t}) は未対応です（反復できる型の反復のみ）", e.lineno)
            return TList(BOTTOM if inner is None else inner.elem)
        if name == "pairwise":
            if kw or len(args) != 1:
                raise CompileError("pairwise の引数は 1 個です", e.lineno)
            elem = elem_of(args[0])
            return TList(TTuple((elem, elem)))
        raise CompileError(f"{path} は未対応です", e.lineno)

    def call_operator(self, path: str, e: ast.Call, scope: Scope) -> Type:
        if e.keywords or any(isinstance(a, ast.Starred) for a in e.args):
            raise CompileError(f"{path} のキーワード引数と星付きの引数は未対応です", e.lineno)
        if path in OPERATOR_BINARY or path in OPERATOR_COMPARE:
            if len(e.args) != 2:
                raise CompileError(f"{path} の引数は 2 個です", e.lineno)
            lt, rt = self.ty(e.args[0], scope), self.ty(e.args[1], scope)
            if path in OPERATOR_COMPARE:
                return BOOL
            return self.binop_ty(self.OP_NODES[OPERATOR_BINARY[path]](), lt, rt, e)
        raise CompileError(f"{path} は、key= などに渡す形のみ対応しています", e.lineno)

    def sorted_slice_call(self, path: str, e: ast.Call) -> ast.expr:
        """heapq.nsmallest(n, it, key=k) を sorted(it, key=k)[:max(n, 0)] に、nlargest を sorted(it, key=k, reverse=True)[:max(n, 0)] に書き換えた式。"""
        key = [k for k in e.keywords if k.arg == "key"]
        if len(e.args) != 2 or len(key) != len(e.keywords) or any(isinstance(a, ast.Starred) for a in e.args):
            raise CompileError(f"{path} は、n と反復できる値（と key=）の形のみ対応しています", e.lineno)
        loc = lambda n: ast.copy_location(n, e)  # noqa: E731
        name = lambda s: loc(ast.Name(id=s, ctx=ast.Load()))  # noqa: E731
        kws = [loc(ast.keyword(arg="key", value=key[0].value))] if key else []
        if path == "heapq.nlargest":
            kws.append(loc(ast.keyword(arg="reverse", value=loc(ast.Constant(value=True)))))
        ordered = loc(ast.Call(func=name("sorted"), args=[e.args[1]], keywords=kws))
        upper = loc(ast.Call(func=name("max"), args=[e.args[0], loc(ast.Constant(value=0))], keywords=[]))
        return loc(ast.Subscript(value=ordered, slice=loc(ast.Slice(lower=None, upper=upper, step=None)), ctx=ast.Load()))

    # 要素の型に依存せず、大小比較だけを使う関数: ユニオン型の値（arm どうしを比べられる）も渡せる
    UNION_OK_NATIVES = {"heapq.heappush", "heapq.heappop", "heapq.heapify", "heapq.heappushpop", "heapq.heapreplace"}
    COMPARING_NATIVES = {"heapq.heappush", "heapq.heappop", "heapq.heapify", "heapq.heappushpop", "heapq.heapreplace",
                         "bisect.bisect_left", "bisect.bisect_right", "bisect.bisect", "bisect.insort", "bisect.insort_left", "bisect.insort_right"}

    def type_exit_callback(self, e: ast.Call, scope: Scope) -> Type:
        if len(e.args) != 1 or e.keywords or isinstance(e.args[0], ast.Starred):
            raise CompileError("atexit.register expects one callback and no callback arguments", e.lineno)
        callback = e.args[0]
        if isinstance(callback, ast.Lambda):
            for node in ast.walk(callback.body):
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                    var = self.var_of(node, scope)
                    if var is not None and var.kind != "global":
                        raise CompileError("An exit callback cannot capture a local variable", node.lineno)
                    if (fi := self.func_of(node.id, scope)) is not None and fi.parent is not None:
                        raise CompileError("An exit callback cannot capture a nested function", node.lineno)
            ret = self.lambda_ty(callback, [], scope)
        elif isinstance(callback, (ast.Name, ast.Attribute)):
            if isinstance(callback, ast.Name):
                fi = self.func_of(callback.id, scope)
                if fi is not None and fi.parent is not None:
                    raise CompileError("An exit callback cannot be a nested function", callback.lineno)
            call = self.exit_callback_calls.setdefault(id(e), ast.copy_location(
                ast.Call(func=callback, args=[], keywords=[]), callback))
            ret = self.ty(call, scope, as_stmt=True)
        else:
            ft = self.ty(callback, scope)
            if ft == BOTTOM:
                return BOTTOM
            if not isinstance(ft, TFunc) or ft.params != ():
                raise CompileError("An exit callback must be callable without arguments", callback.lineno)
            ret = ft.ret
        return TFunc(frozenset(), (), ret)

    def call_native(self, path: str, e: ast.Call, scope: Scope) -> Type:
        if path == "atexit.register":
            return self.type_exit_callback(e, scope)
        if self.union_seen and path not in ("builtins.input", "collections.defaultdict") and path not in self.UNION_OK_NATIVES and any(  # ユニオン型の値は、標準ライブラリの関数には、渡せない（型を決められない）
                self.has_union(self.ty(a, scope)) for a in list(e.args) + [k.value for k in e.keywords]):
            raise CompileError(f"ユニオン型の値を、{path} に渡すことは未対応です", e.lineno)
        if path in self.COMPARING_NATIVES and e.args:  # 要素を、ランタイムの中の `<` で比べる関数: クラスの要素は、__lt__ を使う（呼ばれるメソッドにする）
            lv = self.as_list_type(self.tyv(e.args[0], scope))
            if lv is not None:
                self.touch_cmp(lv.elem, "__lt__", e, required=True)
            for a in e.args[1:2]:
                self.touch_cmp(self.tyv(a, scope), "__lt__", e, required=True)
        if path in SORTED_SLICE_FUNCS:
            node = self.sorted_slice_call(path, e)
            self.dunder_calls[id(e)] = node  # codegen が、同じ式を出力する
            return self.ty(node, scope)
        if path == "sys.exit":
            if len(e.args) > 1 or e.keywords:
                raise CompileError("sys.exit の引数は 0 個または 1 個です", e.lineno)
            if e.args:
                t = self.ty(e.args[0], scope)
                if t not in (BOTTOM, INT, BOOL, STR, NONE):
                    raise CompileError(f"sys.exit の引数は int、str、None のいずれかです（{t}）", e.lineno)
            return NONE
        if path == OS_GETENV:
            if e.keywords or not 1 <= len(e.args) <= 2:
                raise CompileError("os.getenv の引数は、キーと、既定値（省略可）です", e.lineno)
            if self.tyv(e.args[0], scope) not in (BOTTOM, STR):
                raise CompileError("os.getenv のキーは str です", e.lineno)
            if len(e.args) == 1:
                return opt_of(STR)
            try:
                return join(STR, self.ty(e.args[1], scope), self.lossy_cb(e, "os.getenv"))
            except JoinError:
                raise CompileError("os.getenv の既定値の型が、str と合成できません", e.lineno)
        if path in COPYFUNCS:
            if len(e.args) != 1 or e.keywords:
                raise CompileError(f"{path} の引数は 1 個です", e.lineno)
            return self.ty(e.args[0], scope)
        if path.startswith("operator."):
            return self.call_operator(path, e, scope)
        if path in LIBS.funcs:  # ライブラリの関数とコンストラクタ（libs の登録表）
            return LIBS.type_call(self, LIBS.funcs[path], e, scope)
        if path in ITERTOOLS:
            return self.call_itertools(path, e, scope)
        if path in CTORS:
            return self.call_collection(path, e, scope)
        if path in GENERIC:
            return self.call_generic(path, e, scope)
        raise CompileError(f"{path} は未対応です（関数ではない、または未実装です）", e.lineno)

    def bind_args(self, fi: FuncInfo, e: ast.Call, scope: Scope, skip: int = 0) -> list[ast.expr]:
        """実引数（位置、キーワード、既定値）を、仮引数の並び（params の、skip 以降）に直す。skip は、先頭の self / cls の分。

        *args には、余った位置引数を `tuple([...])` に、**kwargs には、余ったキーワード引数を `{"名前": 値}` に直した式を渡す。
        For `f(*seq)`, index the sequence after evaluating it once at the call site.
        """
        if any(k.arg is None for k in e.keywords):
            raise CompileError("** による展開は未対応です", e.lineno)
        n_pos = fi.n_pos - skip
        pos_names = [p.name for p in fi.params[skip:fi.n_pos]]
        n_kwonly = len(fi.kwonly_names)

        def synth(node: ast.expr) -> ast.expr:
            ast.copy_location(node, e)
            ast.fix_missing_locations(node)
            return node

        def const(v) -> ast.expr:
            return synth(ast.Constant(value=v))

        args = list(e.args)
        star = args.pop() if args and isinstance(args[-1], ast.Starred) else None
        if any(isinstance(a, ast.Starred) for a in args):
            raise CompileError("星付きの引数は、最後の位置引数としてのみ対応しています", e.lineno)
        rest_expr: ast.expr | None = None  # *args へ渡す、星付きの引数の残り（tuple へ展開する式）
        if star is not None:
            val = star.value
            st = unopt(self.ty(val, scope))
            if isinstance(st, TTuple):  # 長さが決まっているので、要素を位置引数にする
                args += [synth(ast.Subscript(value=val, slice=const(i), ctx=ast.Load())) for i in range(len(st.elems))]
            elif isinstance(st, (TList, TVTuple, TIter)) or st == BOTTOM:
                seq = val
                if isinstance(st, TIter):
                    # An iterator cannot be subscripted; subscript and slice a
                    # synthesized list(...) expression instead.
                    seq = synth(ast.Call(func=synth(ast.Name(id="list", ctx=ast.Load())),
                                         args=[val], keywords=[]))
                    self.star_seq_nodes[id(e)] = seq
                need = max(n_pos - len(args), 0)  # 位置引数のうち、星付きの引数から取る個数
                self.star_arg_counts[id(e)] = (need, fi.vararg is None)
                if need and any(fi.defaults[skip + len(args) + j] is not None for j in range(need)):
                    raise CompileError("星付きの引数に、既定値のある仮引数が続く形は未対応です", e.lineno)
                args += [synth(ast.Subscript(value=seq, slice=const(j), ctx=ast.Load())) for j in range(need)]
                if fi.vararg is not None:
                    rest_expr = synth(ast.Subscript(
                        value=seq, slice=synth(ast.Slice(lower=const(need), upper=None, step=None)), ctx=ast.Load()))
            else:
                raise CompileError(f"星付きの引数は、list と tuple のみ対応しています（{st}）", e.lineno)
        bound_pos: list[ast.expr | None] = [None] * n_pos
        extras: list[ast.expr] = []
        for i, a in enumerate(args):
            if i < n_pos:
                bound_pos[i] = a
            else:
                extras.append(a)
        if extras and fi.vararg is None:
            raise CompileError(
                f"関数 {fi.name} の引数は {n_pos} 個ですが {len(args)} 個渡されています", e.lineno)
        kw_bound: dict[str, ast.expr] = {}
        kw_extra: list[tuple[str, ast.expr]] = []
        for k in e.keywords:
            if k.arg in pos_names:
                i = pos_names.index(k.arg)
                if bound_pos[i] is not None:
                    raise CompileError(f"関数 {fi.name} の引数 {k.arg} が二重に渡されています", e.lineno)
                bound_pos[i] = k.value
            elif k.arg in fi.kwonly_names:
                if k.arg in kw_bound:
                    raise CompileError(f"関数 {fi.name} の引数 {k.arg} が二重に渡されています", e.lineno)
                kw_bound[k.arg] = k.value
            elif fi.kwarg is not None:
                kw_extra.append((k.arg, k.value))
            else:
                raise CompileError(f"関数 {fi.name} に引数 {k.arg} はありません", e.lineno)
        bound: list[ast.expr] = []
        for i, b in enumerate(bound_pos):
            if b is None:
                b = fi.defaults[skip + i]
                if b is None:
                    if not e.keywords:
                        raise CompileError(
                            f"関数 {fi.name} の引数は {n_pos} 個ですが {len(args)} 個渡されています", e.lineno)
                    raise CompileError(f"関数 {fi.name} の引数 {pos_names[i]} が渡されていません", e.lineno)
            bound.append(b)
        for j, name in enumerate(fi.kwonly_names):
            b = kw_bound.get(name)
            if b is None:
                b = fi.defaults[fi.n_pos + j]
                if b is None:
                    raise CompileError(f"関数 {fi.name} の引数 {name} が渡されていません", e.lineno)
            bound.append(b)
        if fi.vararg is not None:
            elts: list[ast.expr] = list(extras)
            if rest_expr is not None:
                elts.append(synth(ast.Starred(value=rest_expr, ctx=ast.Load())))
            bound.append(synth(ast.Call(func=synth(ast.Name(id="tuple", ctx=ast.Load())),
                                        args=[synth(ast.List(elts=elts, ctx=ast.Load()))], keywords=[])))
        if fi.kwarg is not None:
            bound.append(synth(ast.Dict(keys=[const(name) for name, _ in kw_extra],
                                        values=[v for _, v in kw_extra])))
        return bound

    def call_user(self, fi: FuncInfo, e: ast.Call, scope: Scope, skip: int = 0) -> Type:
        bound = self.bind_args(fi, e, scope, skip)
        self.bound[id(e)] = bound
        for a, p in zip(bound, fi.params[skip:]):
            at = self.ty(a, scope)
            if not self.final:
                p.raw = self.widen(p.raw, at, e, f"関数 {fi.name} の引数 {p.name}",
                                   f"関数 {fi.name} の引数 {p.name} の型が呼び出しごとに異なります", "（異なる型での呼び出しは未対応）")
                # list / dict / set は参照として渡るので、関数の中で決まった型を呼び出し側の変数にも戻す
                if is_shared_ref(p.ty):
                    self.refine(a, p.ty, scope)
        if not fi.called:
            fi.called = True
            self.mark_changed()
        return fi.ret

    def args_exact(self, e: ast.Call, n: int, what: str) -> None:
        if len(e.args) != n or e.keywords:
            raise CompileError(f"{what} の引数は {n} 個です", e.lineno)

    # --- 組み込み関数 ---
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
        """型の中にある、array（と range、bytearray）の型コード。"""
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
        """表示（print、str、repr、format、f 文字列）される値の型。array は、表示が list と違う（array('i', [...])）ので、未対応。"""
        t = self.ty(e, scope)
        if self.contains_array(t):
            if "range" in self.array_codes(t):
                raise CompileError("range の値を表示することは未対応です（list(range(...)) にするか、要素を取り出してください）", line)
            raise CompileError("array を表示することは未対応です（tolist() で list にするか、要素を取り出してください）", line)
        return t

    def bi_print(self, e: ast.Call, scope: Scope) -> Type:
        for a in e.args:
            if isinstance(a, ast.Starred):
                t = self.ty(a.value, scope)
                if t != BOTTOM and self.as_list_type(t) is None:
                    raise CompileError(f"print(*{t}) は未対応です（反復できる型のみ）", e.lineno)
                continue
            self.text_of(a, scope, e.lineno)
        for k in e.keywords:
            if k.arg == "file":
                path = self.native_path(k.value, scope)
                if path in ("sys.stdout", "sys.stderr"):
                    continue
                if path == "sys.__stdin__" or (path == "sys.stdin" and not self.rebinds_stdio):
                    raise CompileError("print() cannot write to the original standard input stream", e.lineno)
                if not is_text_stream_type(self.ty(k.value, scope)):
                    raise CompileError("print() file must be a text stream or None", e.lineno)
                continue
            if k.arg == "flush":
                self.ty(k.value, scope)
                continue
            if k.arg not in ("sep", "end"):
                raise CompileError(f"print のキーワード {k.arg} は未対応です", e.lineno)
            t = self.ty(k.value, scope)
            if t != STR:
                raise CompileError(f"print の {k.arg} は str です", e.lineno)
        return NONE

    def bi_open(self, e: ast.Call, scope: Scope) -> Type:
        return LIBS.type_call(self, LIBS.funcs["open"], e, scope)  # 宣言は、libs/file_lib.py

    def bi_format(self, e: ast.Call, scope: Scope) -> Type:
        if e.keywords or not 1 <= len(e.args) <= 2:
            raise CompileError("format の引数は 1 個または 2 個です", e.lineno)
        t = self.text_of(e.args[0], scope, e.lineno)
        if len(e.args) == 2:
            if self.ty(e.args[1], scope) != STR:
                raise CompileError("format の書式指定は str です", e.lineno)
            if t not in (BOTTOM, INT, BOOL, FLOAT, STR) and t not in LIBS.formattable_types and scalar_arms(t) is None:
                raise CompileError(f"{t} には書式指定を使えません", e.lineno)
        return STR

    def _base_conv(self, e: ast.Call, scope: Scope, name: str) -> Type:
        self.args_exact(e, 1, name)
        self.expect_int(self.tyv(e.args[0], scope), e.args[0])
        return STR

    def bi_bin(self, e: ast.Call, scope: Scope) -> Type:
        return self._base_conv(e, scope, "bin")

    def bi_oct(self, e: ast.Call, scope: Scope) -> Type:
        return self._base_conv(e, scope, "oct")

    def bi_hex(self, e: ast.Call, scope: Scope) -> Type:
        return self._base_conv(e, scope, "hex")

    def bi_ord(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "ord")
        t = self.tyv(e.args[0], scope)
        if t not in (BOTTOM, STR):
            raise CompileError(f"ord({t}) は未対応です（str の 1 文字のみ）", e.lineno)
        return INT

    def bi_chr(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "chr")
        self.expect_int(self.tyv(e.args[0], scope), e.args[0])
        return STR

    def bi_repr(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "repr")
        self.text_of(e.args[0], scope, e.lineno)
        return STR

    def bi_slice(self, e: ast.Call, scope: Scope) -> Type:
        return LIBS.type_call(self, LIBS.funcs["slice"], e, scope)  # 宣言は、libs/slice_lib.py

    def bi_ascii(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "ascii")
        self.text_of(e.args[0], scope, e.lineno)
        return STR

    def bi_pow(self, e: ast.Call, scope: Scope) -> Type:
        if e.keywords or any(isinstance(a, ast.Starred) for a in e.args):
            raise CompileError("pow のキーワード引数と星付きの引数は未対応です", e.lineno)
        if len(e.args) == 2:
            lt, rt = self.tyv(e.args[0], scope), self.tyv(e.args[1], scope)
            if is_intlike(lt) and is_intlike(rt) and is_negative_int_literal(e.args[1]):
                return FLOAT
            return self.binop_ty(ast.Pow(), lt, rt, e)
        if len(e.args) != 3:
            raise CompileError("pow の引数は 2 個または 3 個です", e.lineno)
        for a in e.args:
            self.expect_int(self.ty(a, scope), a)
        return INT

    def bi_input(self, e: ast.Call, scope: Scope) -> Type:
        if len(e.args) > 1 or e.keywords or any(isinstance(a, ast.Starred) for a in e.args):
            raise CompileError("input の引数は、プロンプト 1 個（位置引数）のみ対応しています", e.lineno)
        for a in e.args:
            self.text_of(a, scope, e.lineno)  # プロンプトは、str() で文字列にして、標準出力へ書く
        return STR

    def int_base_arg(self, e: ast.Call) -> ast.expr | None:
        """int(s, base) の base（位置引数か、base=）。なければ None。"""
        if len(e.args) == 2 and not e.keywords:
            return e.args[1]
        if len(e.args) == 1 and len(e.keywords) == 1 and e.keywords[0].arg == "base":
            return e.keywords[0].value
        return None

    def bi_int(self, e: ast.Call, scope: Scope) -> Type:
        base = self.int_base_arg(e)
        if base is not None:
            t0 = self.tyv(e.args[0], scope)
            if t0 not in (BOTTOM, STR, BYTES):
                raise CompileError(f"int({t0}, base) は未対応です（base を付けられるのは str のみ）", e.lineno)
            self.expect_int(self.tyv(base, scope), base)
            return INT
        self.args_exact(e, 1, "int")
        t = self.tyv(e.args[0], scope)
        if isinstance(t, TClass):
            return self.class_conversion(e, t, ("__int__", "__index__"), INT, scope)
        if t not in (BOTTOM, INT, BOOL, FLOAT, STR, BYTES) and ("int", t) not in LIBS.unaries:
            raise CompileError(f"int({t}) は未対応です", e.lineno)
        return INT

    def class_conversion(self, e: ast.Call, t: TClass, names: tuple[str, ...], result: Type, scope: Scope) -> Type:
        """int(x)、float(x) の x がクラスのインスタンス: x.__int__() など（なければ __index__）を呼ぶ。"""
        for name in names:
            if self.dunder(t, name) is not None:
                call = ast.copy_location(ast.Call(func=ast.copy_location(
                    ast.Attribute(value=e.args[0], attr=name, ctx=ast.Load()), e), args=[], keywords=[]), e)
                self.dunder_calls[id(e)] = call
                r = self.ty(call, scope)
                if r not in (BOTTOM, INT, BOOL, FLOAT) or (result == INT and r == FLOAT):
                    raise CompileError(f"{t} の {name} の戻り値が、{result} ではありません（{r}）。Python では TypeError です", e.lineno)
                return result
        raise CompileError(f"{t} は {'int' if result == INT else 'float'}() に渡せません（{names[0]} も {names[1]} もありません）", e.lineno)

    def bi_callable(self, e: ast.Call, scope: Scope) -> Type:
        """callable(x): x の型から、静的に決まる。"""
        self.args_exact(e, 1, "callable")
        a = e.args[0]
        if isinstance(a, ast.Name) and self.var_of(a, scope) is None and a.id in BUILTINS and a.id not in self.classes \
                and a.id not in self.funcs:
            self.callable_results[id(e)] = True  # len、int など、組み込みの関数と型
            return BOOL
        if isinstance(a, ast.Name) and self.var_of(a, scope) is None and (a.id in self.classes or a.id in self.funcs):
            self.callable_results[id(e)] = True  # クラスと、def で定義した関数
            return BOOL
        t = self.ty(a, scope)
        if t == BOTTOM:
            return BOOL
        if t == CLASS_REF or isinstance(t, (TFunc, TClassObj)):
            r = True
        elif isinstance(t, TClass):
            r = self.dunder(t, "__call__") is not None
        elif isinstance(t, TOpt):
            raise CompileError("callable の引数が、None になり得る値です", e.lineno)
        else:
            r = False
        self.callable_results[id(e)] = r
        return BOOL

    def bi_float(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "float")
        t = self.tyv(e.args[0], scope)
        if isinstance(t, TClass):
            return self.class_conversion(e, t, ("__float__", "__index__"), FLOAT, scope)
        if t not in (BOTTOM, INT, BOOL, FLOAT, STR, BYTES) and ("float", t) not in LIBS.unaries:
            raise CompileError(f"float({t}) は未対応です", e.lineno)
        return FLOAT

    def bi_str(self, e: ast.Call, scope: Scope) -> Type:
        if e.keywords:
            if e.args or len(e.keywords) != 1 or e.keywords[0].arg != "object":
                raise CompileError("str の引数は 1 個です", e.lineno)
            self.text_of(e.keywords[0].value, scope, e.lineno)
            return STR
        self.args_exact(e, 1, "str")
        self.text_of(e.args[0], scope, e.lineno)
        return STR

    def bi_bool(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "bool")
        self.ty(e.args[0], scope)
        return BOOL

    def bi_len(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "len")
        t = self.tyv(e.args[0], scope)
        if isinstance(t, TClass):
            return self.class_len(t, e)
        if t not in (BOTTOM, STR, BYTES, MEMORYVIEW) and not isinstance(t, (TList, TTuple, TDict, TSet, TDeque, TVTuple)):
            raise CompileError(f"len({t}) は未対応です", e.lineno)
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
        if (("abs", t) in LIBS.unaries):
            return LIBS.unaries[("abs", t)].returns
        raise CompileError(f"abs({t}) は未対応です", e.lineno)

    def bi_round(self, e: ast.Call, scope: Scope) -> Type:
        if e.keywords or not 1 <= len(e.args) <= 2:
            raise CompileError("round の引数は、数値と、桁数（省略可）です", e.lineno)
        t = self.tyv(e.args[0], scope)
        lib_round = LIBS.unaries.get(("round", t))  # ライブラリの型の round（1 引数のみ）
        if t not in (BOTTOM, INT, BOOL, FLOAT) and lib_round is None:
            raise CompileError(f"round({t}) は未対応です", e.lineno)
        if lib_round is not None and len(e.args) == 2:
            raise CompileError(f"round({t}, 桁数) は未対応です", e.lineno)
        if len(e.args) == 2:
            self.expect_int(self.tyv(e.args[1], scope), e.args[1])
            return FLOAT if t == FLOAT else INT  # round(x, n) は、float なら float、int なら int
        return INT if lib_round is None else lib_round.returns

    def bi_divmod(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 2, "divmod")
        ts = [self.tyv(x, scope) for x in e.args]
        for t in ts:
            if t not in (BOTTOM, INT, BOOL, FLOAT):
                raise CompileError(f"divmod({', '.join(str(x) for x in ts)}) は未対応です", e.lineno)
        if BOTTOM in ts:
            return BOTTOM
        return TTuple((INT, INT)) if all(is_intlike(t) for t in ts) else TTuple((FLOAT, FLOAT))

    def _minmax(self, e: ast.Call, scope: Scope, name: str) -> Type:
        keys = [k for k in e.keywords if k.arg == "key"]
        defaults = [k for k in e.keywords if k.arg == "default"]
        if len(keys) + len(defaults) != len(e.keywords) or (keys and defaults):
            raise CompileError(f"{name} のキーワード引数は key か default のどちらか 1 つのみ対応しています", e.lineno)
        if defaults:
            if len(e.args) != 1:
                raise CompileError(f"{name} の default は、反復対象を 1 個渡す形のみ対応しています", e.lineno)
            t = self.tyv(e.args[0], scope)
            dt = self.ty(defaults[0].value, scope)  # default は結果の型に流れるので、Optional のまま
            lv = None if t == BOTTOM else self.as_list_type(t)
            if t != BOTTOM and lv is None:
                raise CompileError(f"{name}({t}) は未対応です", e.lineno)
            if lv is None:
                return dt
            try:
                return join(lv.elem, dt, self.lossy_cb(e, name))
            except JoinError:
                raise CompileError(f"{name} の default の型が要素の型と揃いません: {lv.elem} と {dt}", e.lineno)
        if keys:
            if len(e.args) != 1:
                raise CompileError(f"{name} の key は、反復対象を 1 個渡す形のみ対応しています", e.lineno)
            t = self.tyv(e.args[0], scope)
            if t == BOTTOM:
                return BOTTOM
            lv = self.as_list_type(t)
            if lv is None:
                raise CompileError(f"{name}({t}) は未対応です", e.lineno)
            self.fn_ret(keys[0].value, [lv.elem], scope, e)
            return lv.elem
        if len(e.args) == 1:
            t = self.tyv(e.args[0], scope)
            if t == BOTTOM:
                return BOTTOM
            lv = self.as_list_type(t)
            if lv is not None:
                return lv.elem
            raise CompileError(f"{name}({t}) は未対応です", e.lineno)
        if len(e.args) < 2:
            raise CompileError(f"{name} の引数が足りません", e.lineno)
        nary_mixed = False
        if len(e.args) >= 3:
            arg_types = [unopt(self.tyv(a, scope)) for a in e.args]
            nary_mixed = len(set(arg_types)) > 1 and all(t in (INT, FLOAT) for t in arg_types)
        if len(e.args) >= 3 and (nary_mixed or any(self.has_union(self.ty(a, scope)) for a in e.args)):
            # ユニオン型の値を含む 3 個以上の引数は、2 引数の入れ子に書き換える（max(a, b, c) は max(max(a, b), c)。同点のとき先の値が残るのも同じ）
            node = getattr(e, "_nary", None)
            if node is None:
                node = e.args[0]
                for a in e.args[1:]:
                    func = ast.copy_location(ast.Name(id=name, ctx=ast.Load()), e)
                    node = ast.copy_location(ast.Call(func=func, args=[node, a], keywords=[]), e)
                e._nary = node  # type: ignore[attr-defined]  # 反復のたびに作り直さない（ノードの id で型を記録するため）
            self.dunder_calls[id(e)] = node
            return self.ty(node, scope)
        if len(e.args) == 2:
            a0, a1 = unopt(self.tyv(e.args[0], scope)), unopt(self.tyv(e.args[1], scope))
            if {a0, a1} == {INT, FLOAT}:
                return union_of(INT, FLOAT)  # Python returns one of the operands
        t = BOTTOM
        for a in e.args:
            at = self.tyv(a, scope)
            try:
                t = join(t, at, self.lossy_cb(e, name))
            except JoinError:
                raise CompileError(f"{name} の引数の型が揃いません: {t} と {at}", e.lineno)
        return t

    def bi_min(self, e: ast.Call, scope: Scope) -> Type:
        return self._minmax(e, scope, "min")

    def bi_max(self, e: ast.Call, scope: Scope) -> Type:
        return self._minmax(e, scope, "max")

    def bi_sum(self, e: ast.Call, scope: Scope) -> Type:
        starts = [k.value for k in e.keywords if k.arg == "start"]
        if len(e.keywords) != len(starts) or not 1 <= len(e.args) + len(starts) <= 2 or len(e.args) > 2:
            raise CompileError("sum の引数は、反復対象と、start（省略可）です", e.lineno)
        if len(e.args) == 2 or starts:
            t = self.tyv(e.args[0], scope)
            st = self.tyv(e.args[1] if len(e.args) == 2 else starts[0], scope)
            lv = None if t == BOTTOM else self.as_list_type(t)
            if t != BOTTOM and lv is None:
                raise CompileError(f"sum({t}) は未対応です", e.lineno)
            if lv is None or lv.elem == BOTTOM:
                return st
            if isinstance(lv.elem, TUnion):
                return self.union_sum_type(st, lv.elem, e)  # list[ユニオン型] の合計（足し算で、取り得る型の和）
            if LIBS.is_opaque(st) and LIBS.binop_type("+", st, lv.elem) == st:  # sum(list_of_timedelta, timedelta()) など
                return st
            try:
                if isinstance(st, TList):
                    return join(st, lv.elem if isinstance(lv.elem, TList) else TList(lv.elem), self.lossy_cb(e, "sum"))
                if (st in (BOTTOM, INT, BOOL, FLOAT) or LIBS.is_numeric(st)) and (lv.elem in (INT, BOOL, FLOAT) or LIBS.is_numeric(lv.elem)):
                    return join(INT if st == BOOL else st, INT if lv.elem == BOOL else lv.elem, self.lossy_cb(e, "sum"))
            except JoinError:
                pass
            raise CompileError(f"sum の要素の型 {lv.elem} と start の型 {st} の組は未対応です", e.lineno)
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
                return self.union_sum_type(None, lv.elem, e)  # list[ユニオン型] の合計: 0 から、足し算で取り得る型の和
            if lv.elem == BOTTOM:
                return BOTTOM
            if LIBS.is_opaque(lv.elem) and LIBS.binop_type("+", INT, lv.elem) == lv.elem:  # sum(list_of_Decimal): 0 + 要素
                return lv.elem
        raise CompileError(f"sum({t}) は未対応です", e.lineno)

    def union_sum_type(self, start: Type | None, elem: Type, e: ast.Call) -> Type:
        """list[ユニオン型] の sum の結果の型: 合計（最初は start、なければ int の 0）に、要素の各 arm を足して、取り得る型の和。"""
        from .types import union_merge
        cur: Type = INT if start is None else start
        for _ in range(8):
            new = cur
            for a in (cur.arms if isinstance(cur, TUnion) else (cur,)):
                for b in elem.arms:  # type: ignore[attr-defined]
                    try:
                        r = self.binop_ty(ast.Add(), a, b, e)
                    except CompileError:
                        continue  # その組は、実行時の TypeError
                    new = union_merge(new, r)
            if new == cur:
                return cur
            cur = new
        raise CompileError("ユニオン型の sum の結果の型が決まりません", e.lineno)

    def bi_sorted(self, e: ast.Call, scope: Scope) -> Type:
        if len(e.args) != 1:
            raise CompileError("sorted の引数は 1 個です", e.lineno)
        key = None
        for k in e.keywords:
            if k.arg == "key":
                key = k.value
                continue
            if k.arg != "reverse":
                raise CompileError(f"sorted のキーワード {k.arg} は未対応です", e.lineno)
            self.tyv(k.value, scope)
        t = self.tyv(e.args[0], scope)
        if t == BOTTOM:
            return t
        lv = self.as_list_type(t)
        if lv is None:
            raise CompileError(f"sorted({t}) は未対応です", e.lineno)
        if key is not None and not (isinstance(key, ast.Constant) and key.value is None):
            self.fn_ret(key, [lv.elem], scope, e)
        else:
            self.touch_cmp(lv.elem, "__lt__", e, required=True)
        return lv

    def bi_reversed(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "reversed")
        t = self.tyv(e.args[0], scope)
        if t == BOTTOM or isinstance(t, TList):
            return t
        if t == STR:
            return TList(STR)  # 1 文字ずつの文字列を、逆順に並べた list
        if isinstance(t, TVTuple):
            return TList(t.elem)
        if isinstance(t, TTuple) and t.elems and all(e == t.elems[0] for e in t.elems):
            return TList(t.elems[0])
        raise CompileError(f"reversed({t}) は未対応です", e.lineno)

    def bi_bytearray(self, e: ast.Call, scope: Scope) -> Type:
        """bytearray()、bytearray(n)、bytearray(bytes)、bytearray(整数の並び)、bytearray(str, encoding)。"""
        self.used_libs.add("array")  # runtime/44_array.h
        out = TArray(INT, "bytearray")
        if e.keywords or any(isinstance(x, ast.Starred) for x in e.args) or len(e.args) > 2:
            raise CompileError("bytearray の引数は、0〜2 個の位置引数です（キーワード引数は未対応）", e.lineno)
        if not e.args:
            return out
        t = self.tyv(e.args[0], scope)
        if len(e.args) == 2:
            if t not in (BOTTOM, STR) or self.tyv(e.args[1], scope) not in (BOTTOM, STR):
                raise CompileError("bytearray(s, encoding) の s と encoding は str です", e.lineno)
            return out
        if t == BOTTOM or is_intlike(t) or t == BYTES:
            return out
        if t == STR:
            raise CompileError("bytearray に str を渡すときは、エンコーディングが必要です（bytearray(s, 'ascii')）", e.lineno)
        lv = self.as_list_type(t)
        if lv is None or (lv.elem != BOTTOM and not is_intlike(lv.elem)):
            raise CompileError(f"bytearray({t}) は未対応です（整数、bytes、整数の並び）", e.lineno)
        return out

    def bi_bytes(self, e: ast.Call, scope: Scope) -> Type:
        """bytes()、bytes(n)、bytes(bytes)、bytes(整数の並び)、bytes(str, encoding)。"""
        if e.keywords or any(isinstance(x, ast.Starred) for x in e.args) or len(e.args) > 2:
            raise CompileError("bytes の引数は、0〜2 個の位置引数です（キーワード引数は未対応）", e.lineno)
        if not e.args:
            return BYTES
        t = self.tyv(e.args[0], scope)
        if len(e.args) == 2:
            if t not in (BOTTOM, STR) or self.tyv(e.args[1], scope) not in (BOTTOM, STR):
                raise CompileError("bytes(s, encoding) の s と encoding は str です", e.lineno)
            return BYTES
        if t == BOTTOM or is_intlike(t) or t in (BYTES, MEMORYVIEW):
            return BYTES
        if t == STR:
            raise CompileError("bytes に str を渡すときは、エンコーディングが必要です（bytes(s, 'ascii')）", e.lineno)
        if isinstance(t, TArray) and len(t.code) == 1 and t.code != "B":  # bytes(array) は、配列のメモリ上のバイト列（要素の整数の並びではない）
            raise CompileError(f"bytes(array('{t.code}')) は未対応です（配列のメモリ上のバイト列は扱いません。bytes(list(a)) にしてください）", e.lineno)
        lv = self.as_list_type(t)
        if lv is None or (lv.elem != BOTTOM and not is_intlike(lv.elem)):
            raise CompileError(f"bytes({t}) は未対応です（整数、bytes、整数の並び）", e.lineno)
        return BYTES

    def bi_memoryview(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "memoryview")
        t = self.tyv(e.args[0], scope)
        if t not in (BOTTOM, BYTES, MEMORYVIEW):
            raise CompileError("memoryview currently supports bytes and read-only memoryviews", e.lineno)
        return MEMORYVIEW

    def bi_list(self, e: ast.Call, scope: Scope) -> Type:
        if not e.args:
            raise CompileError("list() の型は決まりません（型注釈付きの [] を使ってください）", e.lineno)
        self.args_exact(e, 1, "list")
        t = self.tyv(e.args[0], scope)
        if t == BOTTOM:
            return t
        lv = self.as_list_type(t)
        if lv is None:
            raise CompileError(f"list({t}) は未対応です", e.lineno)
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
            raise CompileError(f"set({t}) は未対応です", e.lineno)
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
            raise CompileError(f"frozenset({t}) は、反復できる値のみ対応しています", e.lineno)
        return TFrozenSet(lv.elem)

    def bi_dict(self, e: ast.Call, scope: Scope) -> Type:
        if not e.args and not e.keywords:
            return TDict(BOTTOM, BOTTOM)
        if len(e.args) == 1 and not e.keywords:
            t = self.tyv(e.args[0], scope)
            if t == BOTTOM or isinstance(t, TDict):
                return t  # dict(d) は d の浅いコピー
            lv = self.as_list_type(t)  # dict(ペアの並び): タプルの list、zip、items()、ジェネレータ式
            if lv is not None and (lv.elem == BOTTOM or (isinstance(lv.elem, TTuple) and len(lv.elem.elems) == 2)):
                if lv.elem == BOTTOM:
                    return TDict(BOTTOM, BOTTOM)
                self.check_hashable(lv.elem.elems[0], e, "dict のキー")
                return TDict(lv.elem.elems[0], lv.elem.elems[1])
        raise CompileError("dict() は、引数なし、dict 1 個のコピー、または、(キー, 値) のペアの並びのみ対応しています"
                           "（{} または dict[K, V] の型注釈を使ってください）", e.lineno)

    def bi_range(self, e: ast.Call, scope: Scope) -> Type:
        if not 1 <= len(e.args) <= 3 or e.keywords:
            raise CompileError("range の引数は 1〜3 個です", e.lineno)
        for a in e.args:
            self.expect_int(self.tyv(a, scope), a)
        return TArray(INT, "range")  # 値としての range（list と同じ rt::List で表す。表示、比較、変更は、Python と違うので、使えない）

    def bi_any(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "any")
        t = self.tyv(e.args[0], scope)
        if t != BOTTOM and self.as_list_type(t) is None:
            raise CompileError(f"any({t}) は未対応です", e.lineno)
        return BOOL

    def bi_all(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "all")
        t = self.tyv(e.args[0], scope)
        if t != BOTTOM and self.as_list_type(t) is None:
            raise CompileError(f"all({t}) は未対応です", e.lineno)
        return BOOL

    def iter_elems(self, args: list[ast.expr], scope: Scope, what: str, node: ast.AST) -> list[Type] | None:
        """反復対象の要素の型。どれかが未決定なら None。"""
        elems: list[Type] = []
        for a in args:
            t = self.tyv(a, scope)
            if t == BOTTOM:
                elems.append(BOTTOM)
                continue
            lv = self.as_list_type(t)
            if lv is None:
                raise CompileError(f"{what} の対象を反復できません: {t}", node.lineno)  # type: ignore[attr-defined]
            elems.append(lv.elem)
        return None if BOTTOM in elems else elems

    def bi_map(self, e: ast.Call, scope: Scope) -> Type:
        if len(e.args) < 2 or e.keywords:
            raise CompileError("map の引数は、関数と 1 個以上の反復対象です", e.lineno)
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
        elif t not in (INT, FLOAT, BOOL, STR, BYTES, NONE, CLASS_REF, EXC) and not isinstance(
                t, (TClass, TList, TDict, TSet, TTuple, TVTuple, TDeque)):
            raise CompileError(f"Class references for {t} are not supported", getattr(node, "lineno", None))
        return CLASS_REF

    def bi_type(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "type")
        return self.class_reference_type(self.ty(e.args[0], scope), e)

    def bi_iter(self, e: ast.Call, scope: Scope) -> Type:
        if len(e.args) == 2 and not e.keywords:
            f = e.args[0]
            self.ty(e.args[1], scope)
            if (isinstance(f, ast.Name) and self.var_of(f, scope) is None
                    and self.func_of(f.id, scope) is None and f.id == "input"):
                return TIter(STR)
            if isinstance(f, ast.Lambda):
                return TIter(self.lambda_ty(f, [], scope))
            ft = self.ty(f, scope)
            if isinstance(ft, TFunc):
                if ft.params is None or len(ft.params) != 0:
                    raise CompileError("iter の 2 引数形式の関数は、引数なしで呼べる必要があります", e.lineno)
                if ft.ret == BOTTOM:
                    raise CompileError("iter の 2 引数形式の関数の戻り値の型を決定できません", e.lineno)
                return TIter(ft.ret)
            raise CompileError("iter の 2 引数形式は、引数なしで呼べる関数のみ対応しています", e.lineno)
        self.args_exact(e, 1, "iter")
        t = self.tyv(e.args[0], scope)
        if t == BOTTOM:
            return TIter(BOTTOM)
        if isinstance(t, TIter):
            return t
        lv = self.as_list_type(t)
        if lv is None:
            raise CompileError(f"iter({t}) は未対応です（反復できる型のみ。呼び出し可能なオブジェクトは未対応）", e.lineno)
        return TIter(lv.elem)

    def bi_next(self, e: ast.Call, scope: Scope) -> Type:
        if e.keywords or not 1 <= len(e.args) <= 2:
            raise CompileError("next の引数は、イテレータと、既定値（省略可）です", e.lineno)
        t = self.ty(e.args[0], scope)
        if isinstance(e.args[0], ast.GeneratorExp) and isinstance(t, TList):
            t = TIter(t.elem)  # next(ジェネレータ式): 最初の要素（コード生成が、最初の要素で止まる形で出力する）
        if t != BOTTOM and not isinstance(t, TIter):
            raise CompileError(f"next の引数は iter(...) で作ったイテレータと、ジェネレータ式です（{t}）", e.lineno)
        elem = BOTTOM if t == BOTTOM else t.elem  # type: ignore[union-attr]
        if len(e.args) == 1:
            return elem
        dt = self.ty(e.args[1], scope)
        try:
            return join(elem, dt, self.lossy_cb(e, "next"))
        except JoinError:
            raise CompileError(f"next の既定値の型が、要素の型と揃いません: {elem} と {dt}", e.lineno)

    def bi___nn(self, e: ast.Call, scope: Scope) -> Type:
        """None でないと分かっている値の取り出し（optional.py が構文木に挿入する）。"""
        self.args_exact(e, 1, "__nn")
        return self.tyv(e.args[0], scope)

    # isinstance の第 2 引数に書ける組み込みの型名
    ISINSTANCE_BUILTINS = {"int", "float", "str", "bool", "list", "dict", "set", "tuple", "bytes", "slice"}

    def isinstance_specs(self, spec: ast.expr, scope: Scope, node: ast.AST) -> list[tuple[str, object]]:
        """isinstance の第 2 引数（クラス名、組み込みの型名、またはその tuple）を、('class', ClassInfo) / ('builtin', 名前) の並びにする。"""
        items = spec.elts if isinstance(spec, ast.Tuple) else [spec]
        out: list[tuple[str, object]] = []
        for it in items:
            if isinstance(it, ast.Name) and it.id in self.classes and self.var_of(it, scope) is None:
                out.append(("class", self.classes[it.id]))
            elif isinstance(it, ast.Name) and it.id in self.ISINSTANCE_BUILTINS and self.var_of(it, scope) is None \
                    and it.id not in self.classes:
                out.append(("builtin", it.id))
            else:
                raise CompileError("isinstance の第 2 引数は、クラス名、int / float / str / bool / list / dict / set / tuple / bytes / slice、"
                                   "またはその tuple です", getattr(node, "lineno", None))
        return out

    def bi___type_is(self, e: ast.Call, scope: Scope) -> Type:
        """type(x) is T: 型が完全に一致するか（isinstance と違い、bool は int でなく、派生クラスは基底クラスでない）。"""
        self.args_exact(e, 2, "type")
        self.ty(e.args[0], scope)
        try:
            specs = self.isinstance_specs(e.args[1], scope, e)
        except CompileError:
            raise CompileError("type(x) と比べられるのは、クラス名、または int / float / str / bool / list / dict / set / tuple / bytes / slice です", e.lineno)
        if len(specs) != 1:
            raise CompileError("type(x) は、1 つの型と比べます", e.lineno)
        return BOOL

    def bi_isinstance(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 2, "isinstance")
        self.ty(e.args[0], scope)
        self.isinstance_specs(e.args[1], scope, e)
        return BOOL

    def bi_hash(self, e: ast.Call, scope: Scope) -> Type:
        self.args_exact(e, 1, "hash")
        t = self.ty(e.args[0], scope)
        self.check_hashable(t, e, "hash の引数")
        return INT

    def bi_tuple(self, e: ast.Call, scope: Scope) -> Type:
        if e.keywords or len(e.args) > 1:
            raise CompileError("tuple の引数は 0 個または 1 個です", e.lineno)
        if not e.args:
            return TVTuple(BOTTOM)
        t = self.tyv(e.args[0], scope)
        if t == BOTTOM or isinstance(t, TVTuple):
            return t if t != BOTTOM else TVTuple(BOTTOM)
        lv = self.as_list_type(t)
        if lv is None:
            raise CompileError(f"tuple({t}) は未対応です（反復できる型のみ）", e.lineno)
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
        """for 文の直下以外の enumerate は、(index, 要素) のタプルの list として扱う。"""
        if not 1 <= len(e.args) <= 2 or e.keywords:
            raise CompileError("enumerate の引数は 1〜2 個です", e.lineno)
        if len(e.args) == 2:
            self.expect_int(self.tyv(e.args[1], scope), e.args[1])
        elem = TTuple((INT, self.iter_elem(e.args[0], scope)))
        return TIter(elem) if self.is_lazy_iter(e, scope) else TList(elem)

    def bi_zip(self, e: ast.Call, scope: Scope) -> Type:
        """for 文の直下以外の zip は、要素のタプルの list として扱う。"""
        if len(e.args) < 2 or e.keywords:
            raise CompileError("zip の引数は 2 個以上です", e.lineno)
        elem = TTuple(tuple(self.iter_elem(a, scope) for a in e.args))
        return TIter(elem) if self.is_lazy_iter(e, scope) else TList(elem)

    # --- メソッド ---
    # bytes のメソッド: 名前 -> (最小の引数数, 最大の引数数, 戻り値の型)。引数は、bytes（split と strip は None も）、
    # split の 2 番目と replace の 3 番目は int
    BYTES_METHODS = {
        "split": (0, 2, TList(BYTES)), "rsplit": (0, 2, TList(BYTES)), "splitlines": (0, 1, TList(BYTES)),
        "strip": (0, 1, BYTES), "lstrip": (0, 1, BYTES), "rstrip": (0, 1, BYTES),
        "decode": (0, 2, STR), "hex": (0, 0, STR),
        "startswith": (1, 1, BOOL), "endswith": (1, 1, BOOL),
        "find": (1, 3, INT), "rfind": (1, 3, INT), "count": (1, 3, INT),
        "replace": (2, 3, BYTES), "upper": (0, 0, BYTES), "lower": (0, 0, BYTES),
        "isdigit": (0, 0, BOOL), "isalpha": (0, 0, BOOL), "isalnum": (0, 0, BOOL), "isspace": (0, 0, BOOL),
        "join": (1, 1, BYTES),
    }

    def bytes_method(self, e: ast.Call, scope: Scope, name: str) -> Type:
        spec = self.BYTES_METHODS.get(name)
        if spec is None:
            raise CompileError(f"bytes のメソッド {name} は未対応です", e.lineno)
        lo, hi, ret = spec
        if e.keywords or any(isinstance(a, ast.Starred) for a in e.args) or not lo <= len(e.args) <= hi:
            raise CompileError(f"bytes.{name} の引数は {lo}〜{hi} 個の位置引数です", e.lineno)
        for i, a in enumerate(e.args):
            t = self.tyv(a, scope)
            if name == "decode" or t == BOTTOM:
                continue
            if name == "join":
                lv = self.as_list_type(t)
                if lv is None or lv.elem not in (BYTES, BOTTOM):
                    raise CompileError(f"bytes.join の引数は、bytes の list です（{t}）", e.lineno)
            elif (name in ("split", "rsplit") and i == 1) or (name == "replace" and i == 2) or (
                    name == "splitlines") or (name in ("find", "rfind", "count") and i >= 1):
                self.expect_int(t, a)
            elif t != BYTES and not (t == NONE and name in ("split", "rsplit", "strip", "lstrip", "rstrip")):
                raise CompileError(f"bytes.{name} の引数は bytes です（{t}）", e.lineno)
        return ret

    # 組み込み型の値に対する、特殊メソッドの明示的な呼び出し（x.__add__(y) など）を、演算子や組み込み関数の式に置き換える。
    # 置き換えた式と、元の呼び出しが、同じ結果になるときだけ置き換える（そうでなければ、変換エラー）:
    #   - そのメソッドが、その型に、実際にある（CPython の型で調べる。list.__hash__ は None、str.__bool__ はない）
    #   - 引数の型が、演算子と同じ結果になる組み合わせ（int.__add__(float) は NotImplemented を返すので、置き換えない）
    SPECIAL_UNARY_CALLS = {"__repr__": "repr", "__str__": "str", "__len__": "len", "__hash__": "hash", "__bool__": "bool",
                           "__int__": "int", "__float__": "float", "__abs__": "abs"}
    SPECIAL_UNARY_OPS = {"__neg__": ast.USub, "__pos__": ast.UAdd, "__invert__": ast.Invert}
    SPECIAL_BINOPS = {v: k for k, v in BINOP_DUNDERS.items() if k is not ast.MatMult}
    SPECIAL_COMPARES = {v: k for k, v in COMPARE_DUNDERS.items()}
    BIT_OPS = {"__and__", "__or__", "__xor__", "__lshift__", "__rshift__"}

    @staticmethod
    def python_type_of(t: Type):
        """型 t の値が、CPython で持つ型（特殊メソッドの有無を調べるため）。なければ None。"""
        if t in (BOOL, INT, FLOAT, STR, BYTES):
            return {BOOL: bool, INT: int, FLOAT: float, STR: str, BYTES: bytes}[t]
        if isinstance(t, TList) and not isinstance(t, TArray):
            return list
        return {TTuple: tuple, TVTuple: tuple, TDict: dict, TSet: set}.get(type(t))

    def special_method_arg_ok(self, rtype: Type, atype: Type, name: str) -> bool:
        """x.__名前__(y) が、`x 演算子 y` と同じ結果になる、引数の型か。"""
        r, a = unopt(rtype), unopt(atype)
        if a == BOTTOM:
            return True
        if r in (INT, BOOL):
            return a in (INT, BOOL)
        if r == FLOAT:
            return a in (INT, BOOL, FLOAT) and name not in self.BIT_OPS
        if name == "__mul__" and r in (STR, BYTES) or isinstance(r, (TList, TTuple, TVTuple)) and name == "__mul__":
            return a in (INT, BOOL)
        return self.python_type_of(r) is not None and self.python_type_of(r) is self.python_type_of(a)

    def special_method_call(self, e: ast.Call, rt: Type, name: str, scope: Scope) -> ast.expr | None:
        """e（x.__名前__(...)）を置き換える式。置き換えの対象でなければ None（変換エラーにするときは、例外）。"""
        f = e.func
        assert isinstance(f, ast.Attribute)
        unary = name in self.SPECIAL_UNARY_CALLS or name in self.SPECIAL_UNARY_OPS
        binary = name in self.SPECIAL_BINOPS or name in self.SPECIAL_COMPARES or name in ("__contains__", "__getitem__")
        if not (unary or binary) or isinstance(rt, (TClass, TQueue)) or e.keywords:
            return None
        pytype = self.python_type_of(rt)
        if pytype is None or getattr(pytype, name, None) is None:
            raise CompileError(f"{rt} のメソッド {name} は、Python にありません（または、None です）", e.lineno)
        if len(e.args) != (0 if unary else 1):
            raise CompileError(f"{name} の引数の数が違います", e.lineno)
        loc = lambda n: ast.copy_location(n, e)  # noqa: E731
        if name in self.SPECIAL_UNARY_CALLS:
            builtin = self.SPECIAL_UNARY_CALLS[name]
            if self.func_of(builtin, scope) is not None:
                return None  # ユーザーが、同じ名前の関数を定義している
            return loc(ast.Call(func=loc(ast.Name(id=builtin, ctx=ast.Load())), args=[f.value], keywords=[]))
        if name in self.SPECIAL_UNARY_OPS:
            return loc(ast.UnaryOp(op=self.SPECIAL_UNARY_OPS[name](), operand=f.value))
        arg = e.args[0]
        if name not in ("__getitem__", "__contains__") and not self.special_method_arg_ok(rt, self.ty(arg, scope), name):
            raise CompileError(f"{rt}.{name}({self.ty(arg, scope)}) は、演算子と結果が違う（NotImplemented を返す）ので、未対応です", e.lineno)
        if name == "__getitem__":
            return loc(ast.Subscript(value=f.value, slice=arg, ctx=ast.Load()))
        if name == "__contains__":
            return loc(ast.Compare(left=arg, ops=[ast.In()], comparators=[f.value]))
        if name in self.SPECIAL_BINOPS:
            return loc(ast.BinOp(left=f.value, op=self.SPECIAL_BINOPS[name](), right=arg))
        return loc(ast.Compare(left=f.value, ops=[self.SPECIAL_COMPARES[name]()], comparators=[arg]))

    def is_dict_fromkeys(self, e: ast.Call, scope: Scope) -> bool:
        f = e.func
        if not (isinstance(f, ast.Attribute) and f.attr == "fromkeys"):
            return False
        v = f.value
        builtin_dict = "dict" not in self.funcs and "dict" not in self.classes
        if isinstance(v, ast.Name):
            return (v.id == "dict" and self.var_of(v, scope) is None and builtin_dict)
        if isinstance(v, ast.Dict) and not v.keys:
            # `dict()` is rewritten to an empty dict literal.
            return builtin_dict
        if isinstance(v, ast.Call):
            # dict().fromkeys(...) also builds a fresh dict.
            return (isinstance(v.func, ast.Name) and v.func.id == "dict" and not v.args and not v.keywords
                    and self.var_of(v.func, scope) is None and builtin_dict)
        return False

    def dict_fromkeys(self, e: ast.Call, scope: Scope) -> Type:
        """dict.fromkeys(反復できる値, 値): キーごとに、同じ値のオブジェクトを持つ dict。"""
        if len(e.args) != 2 or e.keywords or any(isinstance(a, ast.Starred) for a in e.args):
            raise CompileError("dict.fromkeys は、反復できる値と値の 2 個（位置引数）の形のみ対応しています", e.lineno)
        t = self.tyv(e.args[0], scope)
        lv = None if t == BOTTOM else self.as_list_type(t)
        if t != BOTTOM and lv is None:
            raise CompileError(f"dict.fromkeys の第 1 引数が反復できません: {t}", e.lineno)
        vt = self.ty(e.args[1], scope)
        key = BOTTOM if lv is None else lv.elem
        self.check_hashable(key, e, "dict のキー")
        return TDict(key, vt)

    def call_method(self, e: ast.Call, scope: Scope) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        if self.is_dict_fromkeys(e, scope):
            return self.dict_fromkeys(e, scope)
        if (isinstance(f.value, ast.Name) and f.value.id == "int" and self.var_of(f.value, scope) is None
                and "int" not in self.funcs and "int" not in self.classes
                and f.attr in ("bit_length", "bit_count")):
            self.args_exact(e, 1, f.attr)
            self.expect_int(self.tyv(e.args[0], scope), e.args[0])
            return INT
        r = self.class_call(e, scope)
        if r is not None:
            return r
        cached, self.recv_ty = self.recv_ty, None
        rt = value_type(cached[1]) if cached is not None and cached[0] is f.value else self.tyv(f.value, scope)
        name = f.attr
        if rt == BOTTOM:
            for a in e.args:
                self.ty(a, scope)
            return BOTTOM
        if isinstance(rt, TIter) and name == "__next__":
            self.args_exact(e, 0, "__next__")
            return rt.elem
        node = self.special_method_call(e, rt, name, scope)
        if node is not None:
            self.dunder_calls[id(e)] = node
            return self.ty(node, scope)
        if isinstance(rt, TQueue):
            return self.queue_method(e, scope, rt, name)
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
        if LIBS.is_opaque(rt):  # ライブラリの型のメソッド（libs の登録表）
            mspec = LIBS.methods.get((rt, name))
            if mspec is None:
                raise CompileError(f"{rt} のメソッド {name} は未対応です", e.lineno)
            return LIBS.type_call(self, mspec, e, scope)
        if is_intlike(rt) and name in ("bit_length", "bit_count"):
            self.args_exact(e, 0, name)
            return INT
        if isinstance(rt, (TTuple, TVTuple)) and name in ("count", "index"):
            self.args_exact(e, 1, name)
            return INT
        raise CompileError(f"{rt} のメソッド {name} は未対応です", e.lineno)

    ARRAY_METHODS = {"append", "extend", "insert", "pop", "remove", "reverse", "count", "index", "tolist", "fromlist"}
    BYTEARRAY_METHODS = {"append", "extend", "insert", "pop", "remove", "reverse", "count", "index", "clear", "copy", "decode", "hex"}

    def warn_list_union(self, expr: ast.expr, elem: Type, node: ast.AST, scope: Scope) -> None:
        if not isinstance(expr, ast.Name):
            return
        v = self.var_of(expr, scope)
        cur = unopt(v.raw) if v is not None else None
        if isinstance(cur, TList) and {unopt(cur.elem), unopt(elem)} == {INT, FLOAT}:
            self.diag.warn(
                f"list {v.name}: int and float elements are stored as a union"
                " (the element type is checked on access)",
                getattr(node, "lineno", None))

    def list_method(self, e: ast.Call, scope: Scope, rt: TList, name: str) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        a = e.args
        if isinstance(rt, TArray):
            what = {"bytearray": "bytearray", "range": "range"}.get(rt.code, "array")
            methods = {"bytearray": self.BYTEARRAY_METHODS, "range": {"count", "index"}}.get(rt.code, self.ARRAY_METHODS)
            if name not in methods:
                raise CompileError(f"{what} のメソッド {name} は未対応です（list にあっても、{what} にないものと、未実装のものがあります）", e.lineno)
            if name in ("decode", "hex"):
                if e.keywords or len(a) > (2 if name == "decode" else 0):
                    raise CompileError(f"bytearray.{name} の引数は、{'エンコーディングとエラーの扱い（位置引数）' if name == 'decode' else 'ありません'}です", e.lineno)
                for x in a:
                    if self.tyv(x, scope) not in (BOTTOM, STR):
                        raise CompileError(f"bytearray.decode の引数は str です", e.lineno)
                return STR
            if name == "tolist":
                self.args_exact(e, 0, name)
                return TList(rt.elem)
            if name == "fromlist":
                self.args_exact(e, 1, name)
                t = self.tyv(a[0], scope)
                if t != BOTTOM and not (isinstance(t, TList) and not isinstance(t, TArray)):
                    raise CompileError(f"fromlist の引数は list です（{t}）", e.lineno)
                if isinstance(t, TList):
                    self.refine(f.value, TArray(t.elem, rt.code), scope)
                return NONE
        mk = (lambda t: TArray(t, rt.code)) if isinstance(rt, TArray) else TList
        if name == "__iter__":
            self.args_exact(e, 0, "__iter__")
            return TIter(rt.elem)
        if name == "append":
            self.args_exact(e, 1, "append")
            self.warn_list_union(f.value, self.ty(a[0], scope), e, scope)
            self.refine(f.value, mk(self.ty(a[0], scope)), scope)
            return NONE
        if name == "extend":
            self.args_exact(e, 1, "extend")
            t = self.tyv(a[0], scope)
            lv = None if t == BOTTOM else self.as_list_type(t)
            if t != BOTTOM and lv is None:
                raise CompileError(f"extend の引数が反復できません: {t}", e.lineno)
            if lv is not None:
                self.warn_list_union(f.value, lv.elem, e, scope)
                self.refine(f.value, mk(lv.elem), scope)  # 引数が range、array、tuple、str などでも、要素の型だけを使う
            return NONE
        if name == "insert":
            self.args_exact(e, 2, "insert")
            self.expect_int(self.ty(a[0], scope), a[0])
            self.warn_list_union(f.value, self.ty(a[1], scope), e, scope)
            self.refine(f.value, mk(self.ty(a[1], scope)), scope)
            return NONE
        if name == "pop":
            if len(a) > 1 or e.keywords:
                raise CompileError("pop の引数は 0〜1 個です", e.lineno)
            if a:
                self.expect_int(self.ty(a[0], scope), a[0])
            return rt.elem
        if name == "sort":
            if a:
                raise CompileError("sort の位置引数は未対応です", e.lineno)
            for k in e.keywords:
                if k.arg == "key":
                    if not (isinstance(k.value, ast.Constant) and k.value.value is None):
                        self.fn_ret(k.value, [rt.elem], scope, e)
                    continue
                if k.arg != "reverse":
                    raise CompileError(f"sort のキーワード {k.arg} は未対応です", e.lineno)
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
                raise CompileError("index の引数は、値と、start、stop（省略可）です", e.lineno)
            self.ty(a[0], scope)
            for x in a[1:]:
                self.expect_int(self.ty(x, scope), x)
            return INT
        if name == "remove":
            self.args_exact(e, 1, name)
            self.touch_cmp(self.ty(a[0], scope), "__eq__", e)
            return NONE
        raise CompileError(f"list のメソッド {name} は未対応です", e.lineno)

    QUEUE_ARITY = {"put": 1, "put_nowait": 1, "get": 0, "get_nowait": 0, "empty": 0, "qsize": 0, "full": 0, "task_done": 0, "join": 0}

    def queue_method(self, e: ast.Call, scope: Scope, rt: TQueue, name: str) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        if name not in self.QUEUE_ARITY:
            raise CompileError(f"{rt} のメソッド {name} は未対応です（put、get、empty、qsize、full、task_done、join、put_nowait、get_nowait のみ）", e.lineno)
        if e.keywords or len(e.args) != self.QUEUE_ARITY[name] or any(isinstance(a, ast.Starred) for a in e.args):
            raise CompileError(f"{rt}.{name} の引数は、{self.QUEUE_ARITY[name]} 個の位置引数です（block と timeout は未対応）", e.lineno)
        if name in ("put", "put_nowait"):
            self.refine(f.value, TQueue(self.ty(e.args[0], scope), rt.kind), scope)
            return NONE
        if name in ("get", "get_nowait"):
            return rt.elem
        if name in ("empty", "full"):
            return BOOL
        if name == "qsize":
            return INT
        return NONE  # task_done、join

    def deque_method(self, e: ast.Call, scope: Scope, rt: TDeque, name: str) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        a = e.args
        if e.keywords:
            raise CompileError(f"deque.{name} のキーワード引数は未対応です", e.lineno)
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
                raise CompileError(f"deque.{name}({t}) は未対応です（反復できる型のみ）", e.lineno)
            if lv is not None:
                self.refine(f.value, TDeque(lv.elem), scope)
            return NONE
        if name in ("clear", "reverse"):
            self.args_exact(e, 0, name)
            return NONE
        if name == "rotate":
            if len(a) > 1:
                raise CompileError("rotate の引数は 0 個または 1 個です", e.lineno)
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
        raise CompileError(f"deque のメソッド {name} は未対応です", e.lineno)

    def counter_method(self, e: ast.Call, scope: Scope, rt: TDict, name: str) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        a = e.args
        if e.keywords:
            raise CompileError(f"Counter.{name} のキーワード引数は未対応です", e.lineno)
        if name == "most_common":
            if len(a) > 1:
                raise CompileError("most_common の引数は 0 個または 1 個です", e.lineno)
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
                raise CompileError(f"Counter.{name}({t}) は未対応です（反復できる型か、dict / Counter のみ）", e.lineno)
            self.refine(f.value, TDict(lv.elem, INT, "counter"), scope)
        return NONE

    def dict_method(self, e: ast.Call, scope: Scope, rt: TDict, name: str) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        a = e.args
        if e.keywords:
            raise CompileError(f"dict.{name} のキーワード引数は未対応です", e.lineno)
        if rt.kind == "counter" and name in ("most_common", "elements", "update", "subtract", "total"):
            return self.counter_method(e, scope, rt, name)
        if name == "get":
            if len(a) == 1:
                self.ty(a[0], scope)
                return opt_of(rt.val)  # キーがなければ None
            if len(a) != 2:
                raise CompileError("dict.get の引数は、キーと、既定値（省略可）です", e.lineno)
            self.ty(a[0], scope)
            dt = self.ty(a[1], scope)
            try:
                return join(rt.val, dt, self.lossy_cb(e, "dict.get"))
            except JoinError:
                raise CompileError(f"dict.get の既定値の型が値の型と揃いません: {rt.val} と {dt}", e.lineno)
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
                raise CompileError("pop の引数は 1〜2 個です", e.lineno)
            ts = [self.ty(x, scope) for x in a]
            if len(a) == 2:  # キーがなければ、既定値を返す（既定値が None なら、結果は Optional）
                try:
                    return join(rt.val, ts[1], self.lossy_cb(e, "dict.pop"))
                except JoinError:
                    raise CompileError(f"dict.pop の既定値の型が値の型と揃いません: {rt.val} と {ts[1]}", e.lineno)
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
                raise CompileError(f"update の引数が dict ではありません: {t}", e.lineno)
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
        raise CompileError(f"dict のメソッド {name} は未対応です", e.lineno)

    def set_method(self, e: ast.Call, scope: Scope, rt: TSet, name: str) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        a = e.args
        if e.keywords:
            raise CompileError(f"set.{name} のキーワード引数は未対応です", e.lineno)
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
        if name in ("update", "difference_update", "intersection_update", "symmetric_difference_update"):
            if not a or (name == "symmetric_difference_update" and len(a) != 1):
                raise CompileError(f"{name} の引数の個数が違います", e.lineno)
            for x in a:
                t = self.ty(x, scope)
                lv = self.as_list_type(t) if t != BOTTOM else None
                if t != BOTTOM and lv is None:
                    raise CompileError(f"{name} の引数を反復できません: {t}", e.lineno)
                if lv is not None and name == "update":
                    self.refine(f.value, TSet(lv.elem), scope)
            return NONE
        if name in ("union", "intersection", "difference", "symmetric_difference"):
            if not a or (name == "symmetric_difference" and len(a) != 1):
                raise CompileError(f"{name} の引数の個数が違います", e.lineno)
            for x in a:
                t = self.ty(x, scope)
                lv = self.as_list_type(t) if t != BOTTOM else None
                if t != BOTTOM and lv is None:
                    raise CompileError(f"{name} の引数を反復できません: {t}", e.lineno)
                if lv is not None and rt.elem != BOTTOM and lv.elem not in (BOTTOM, rt.elem):
                    raise CompileError(f"{name} は、要素の型が異なる集合との演算に未対応です: {rt} と {t}", e.lineno)
            return rt
        if name in ("issubset", "issuperset", "isdisjoint"):
            self.args_exact(e, 1, name)
            t = self.ty(a[0], scope)
            if t != BOTTOM and self.as_list_type(t) is None:
                raise CompileError(f"{name} の引数を反復できません: {t}", e.lineno)
            return BOOL
        raise CompileError(f"set のメソッド {name} は未対応です", e.lineno)
