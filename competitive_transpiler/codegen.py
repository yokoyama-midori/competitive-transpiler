"""C++ の生成。型推論の結果（Infer.expr_types と各 Var の型）を使う。"""

from __future__ import annotations

import ast

from .ast_utils import is_main_guard
from .calls import BUILTIN, CLASS, EXCEPTION, METHOD, NATIVE, OPEN_STDIN, SUPER, USER, VALUE, CallTarget
from .errors import CompileError, Diagnostics
from .flow import compatible, emitted, mismatch
from .stdlib import OS_GETENV, COPYFUNCS, CTORS, GENERIC, ITERTOOLS, SORTED_SLICE_FUNCS, qualified_builtin
from .classes import SYMBOLS, ClassCodegen
from .scopes import bound_names
from .libs import LIBS
from .libs.memoryview_lib import MEMORYVIEW
from .libs.sys_lib import STREAM_SLOTS, STDIO_METHOD_RECEIVERS
from .optional import OptGen
from .runtime_lib import RUNTIME_MARK, include_name, runtime_text, select
from .strings import StrGen, is_none
from .infer import Infer, expand_const_star_args
from .stream_types import supports_text_stream_identity
from .inference_model import FuncInfo, Scope, Var
from .types import (
    TArray, TQueue, BOOL, BOTTOM, BYTES, CLASS_REF, EXC, FLOAT, FRACTION, INT, NONE, STR, TClass, TDeque, TDict, TFunc, TFrozenSet, TIter, TList, TOpt, TOpaque, TSet, TTuple, TUnion, TVTuple, Type, JoinError, join, unopt, union_of,
    ctype, eq_family, fill_default, fill_holes, is_complete, is_intlike, is_subclass,
)


CPP_RESERVED = {
    "alignas", "alignof", "and", "and_eq", "asm", "auto", "bitand", "bitor", "bool", "break", "case",
    "catch", "char", "class", "compl", "const", "constexpr", "continue", "decltype", "default",
    "delete", "do", "double", "else", "enum", "explicit", "export", "extern", "false", "float", "for",
    "friend", "goto", "if", "inline", "int", "long", "mutable", "namespace", "new", "noexcept", "not",
    "not_eq", "nullptr", "operator", "or", "or_eq", "private", "protected", "public", "register",
    "return", "short", "signed", "sizeof", "static", "struct", "switch", "template", "this", "throw",
    "true", "try", "typedef", "typeid", "typename", "union", "unsigned", "using", "virtual", "void",
    "volatile", "while", "xor", "xor_eq", "main", "rt", "pyrt", "user", "int64_t", "int32_t",
    "uint64_t", "size_t", "std", "stdin", "stdout", "stderr", "EOF", "NULL", "errno", "assert",
}

# str のメソッド名 → ランタイムの関数名

def mangle(name: str) -> str:
    if name in CPP_RESERVED or name.startswith("py_") or name.startswith("__") or name.startswith("_py"):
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


# 副作用を持たない組み込み関数（引数にも副作用がなければ、評価順序を気にしなくてよい）
PURE_BUILTINS = {
    "len", "abs", "round", "pow", "repr", "ascii", "slice", "callable", "ord", "chr", "format", "filter", "hash", "iter", "divmod", "__nn", "bin", "oct", "hex", "min", "max", "sum", "int", "float", "str", "bool", "sorted",
    "reversed", "list", "range", "any", "all", "map", "enumerate", "zip", "set", "dict",
}


# 引数の値を、そのまま保存する（Optional のまま渡す）メソッド
STORING_METHODS = {"append", "appendleft", "add", "remove", "discard", "index", "count", "insert", "setdefault",
                   "get", "pop", "push"}


def is_impure(e: ast.expr, types: dict | None = None) -> bool:
    """式の評価で、副作用（入力、変更、ユーザー関数の実行）が起こり得るか。

    types は式の型の表。defaultdict の d[k] は、キーがなければ挿入するので副作用がある。
    """
    for n in ast.walk(e):
        if isinstance(n, ast.NamedExpr):
            return True  # 変数への代入
        if types is not None and isinstance(n, ast.Subscript):
            bt = types.get(id(n.value))
            if isinstance(bt, TDict) and bt.kind == "default":
                return True
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name) and f.id in PURE_BUILTINS:
                # イテレータを渡す呼び出し（list(it)、sum(it) など）は、位置を進めるので、副作用がある
                if types is not None and any(isinstance(types.get(id(a)), TIter) for a in n.args):
                    return True
                continue
            return True
    return False


def need_order(exprs: list[ast.expr], types: dict | None = None) -> bool:
    """C++ は評価順序が未定義なので、順序が結果に影響し得る場合に True。"""
    sensitive = [e for e in exprs if not isinstance(e, ast.Constant)]
    return len(sensitive) >= 2 and any(is_impure(e, types) for e in exprs)


class Emitter:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.level = 0

    def emit(self, s: str) -> None:
        self.lines.append("    " * self.level + s)


RUNTIME_PLACEHOLDER = "//@@runtime@@"


class CodeGen(ClassCodegen, StrGen, OptGen):
    def __init__(self, inf: Infer, diag: Diagnostics, embed_runtime: bool = True,
                 int_overflow: str = "check", bounds_check: str = "check"):
        self.embed_runtime = embed_runtime
        self.int_overflow = int_overflow
        self.bounds_check = bounds_check
        self.inf = inf
        self.diag = diag
        self.em = Emitter()
        self.scope: Scope = inf.module_scope
        self.cur_func: FuncInfo | None = None
        self.nested_names: dict[int, str] = {}  # 入れ子の関数（id）-> C++ での名前
        self.const_globals: dict[int, tuple[int | float, ast.expr]] = {}  # 定数にするグローバル変数（Var の id）-> （値、代入の右辺）
        self.const_assigns: set[int] = set()  # 定数にするグローバル変数の代入文（id）。モジュールの本体では出力しない
        self.const_ref_vars: dict[int, int] = {}  # 一時値から 1 回だけ代入されるローカル変数（Var の id）-> 代入文（id）
        self.in_handler = 0  # except の本体の入れ子の深さ（引数のない raise の検査）
        self.break_flags: list[str | None] = []  # 外側のループごとの、break を記録する変数（else がなければ None）
        self.tmp = 0
        self.expr_overrides: dict[int, str] = {}

    # ------------------------------------------------------------ 補助
    def new_tmp(self, prefix: str = "t") -> str:
        self.tmp += 1
        return f"_py_{prefix}{self.tmp}"

    def type_of(self, e: ast.expr) -> Type:
        t = self.inf.expr_types.get(id(e))
        if t is None:
            if isinstance(e, ast.Name):
                v = self.inf.var_of(e, self.scope)
                if v is not None:
                    return v.ty
            raise CompileError("内部エラー: 式の型が記録されていません", getattr(e, "lineno", None))
        return t

    def fill(self, t: Type, node: ast.AST | None = None, what: str = "") -> Type:
        """未決定の型を補う。要素が観測されない空のコンテナは int と仮定して警告する。"""
        t = self.inf.resolve_funcs(t)
        if is_complete(t):
            return t
        d = fill_default(t)
        if d is None:
            raise CompileError(
                f"型を決定できません{what}（値が代入されない変数、または型の決まらない式です。"
                f"型注釈を付けてください。例: x: list[int] = []）", getattr(node, "lineno", None))
        self.diag.warn(
            f"空のコンテナの要素の型が決まらないため int と仮定します{what}"
            "（要素が追加されない限り、動作は変わりません）", getattr(node, "lineno", None))
        return d

    def ct(self, t: Type, node: ast.AST | None = None, what: str = "") -> str:
        return ctype(self.fill(t, node, what))

    # ------------------------------------------------------------ グローバルの定数
    CONST_BINOPS = (ast.Add, ast.Sub, ast.Mult, ast.FloorDiv, ast.Mod, ast.Pow, ast.LShift, ast.RShift)

    def const_value(self, e: ast.expr) -> int | float | None:
        """リテラルだけでできた式の値。整数は、途中の値も含めて 64 ビットに収まるもの（`10 ** 9 + 7`、`1 << 60`）。float は、リテラルと、その符号だけ。"""
        if isinstance(e, ast.Constant) and type(e.value) in (int, float):
            v = e.value
        elif isinstance(e, ast.UnaryOp) and isinstance(e.op, (ast.USub, ast.UAdd)):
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
            v = (a + b if isinstance(op, ast.Add) else a - b if isinstance(op, ast.Sub) else a * b if isinstance(op, ast.Mult)
                 else a // b if isinstance(op, ast.FloorDiv) else a % b if isinstance(op, ast.Mod)
                 else a ** b if isinstance(op, ast.Pow) else a << b if isinstance(op, ast.LShift) else a >> b)
        else:
            return None
        if type(v) is int and not -(1 << 63) < v < (1 << 63):
            return None  # 範囲を超える値と、最小値（INT64_C では書けない）は、実行時に計算する
        return v

    def const_int_of(self, e: ast.expr) -> int | None:
        """整数の定数（リテラルだけの式、または、定数にしたグローバル変数）なら、その値。int64_t の範囲で、最小値を除く"""
        v = self.const_value(e)
        if type(v) is not int and isinstance(e, ast.Name) and self.inf.var_of(e, self.scope) is not None:
            c = self.const_globals.get(id(self.lookup(e)))
            if c is not None:
                v = c[0]
        if type(v) is int and -(1 << 63) < v < (1 << 63):
            return v
        return None

    def find_const_globals(self) -> None:
        """モジュール直下で、`名前 = 定数式` と 1 回だけ代入され、ほかに、その名前を束縛する場所がないグローバル変数を探す。"""
        inf = self.inf
        counts: dict[str, int] = {}
        blocked: set[str] = set()  # 代入以外で、その名前を束縛する場所がある（引数、関数、クラス、import、global など）
        for n in ast.walk(inf.tree):
            if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
                counts[n.id] = counts.get(n.id, 0) + 1
            elif isinstance(n, ast.arg):
                blocked.add(n.arg)
            elif isinstance(n, (ast.Global, ast.Nonlocal)):
                blocked.update(n.names)
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                blocked.add(n.name)
            elif isinstance(n, (ast.Import, ast.ImportFrom)):
                blocked.update((a.asname or a.name).split(".")[0] for a in n.names)
            elif isinstance(n, ast.ExceptHandler) and n.name:
                blocked.add(n.name)
            elif isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name:
                blocked.add(n.name)
            elif isinstance(n, ast.MatchMapping) and n.rest:
                blocked.add(n.rest)
        self.scope = inf.module_scope
        for s in inf.module_stmts:
            if not (isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)):
                continue
            name = s.targets[0].id
            if counts.get(name) != 1 or name in blocked:
                continue
            value = self.const_value(s.value)
            if value is None:
                continue
            v = inf.var_of(s.targets[0], inf.module_scope, True)
            if v is None or v.kind != "global" or v.ty not in (INT, FLOAT) or (type(value) is int) != (v.ty == INT):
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
        mutating_natives = {"random.shuffle"}  # runtime functions that take a container by non-const reference

        def shallow(node: ast.AST):
            """Walk without entering nested functions, lambdas, or classes."""
            yield node
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
                return
            for child in ast.iter_child_nodes(node):
                yield from shallow(child)

        def loads(node: ast.AST, name: str) -> bool:
            return any(isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Load)
                       for n in ast.walk(node))

        def nested_uses(stmt: ast.stmt, name: str) -> bool:
            nodes = [stmt] if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) else []
            nodes += [n for n in ast.walk(stmt)
                      if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef))]
            return any(any(isinstance(x, ast.Name) and x.id == name for x in ast.walk(n))
                       or any(isinstance(x, (ast.Global, ast.Nonlocal)) and name in x.names for x in ast.walk(n))
                       for n in nodes)

        def passed_to_mutating_call(stmt: ast.stmt, name: str, scope: Scope) -> bool:
            for n in ast.walk(stmt):
                if not isinstance(n, ast.Call):
                    continue
                if not (any(loads(a, name) for a in n.args) or any(loads(k.value, name) for k in n.keywords)):
                    continue
                try:
                    path = self.inf.native_path(n.func, scope)
                except Exception:
                    path = None
                if path in mutating_natives:
                    return True
            return False

        safe_paths = {"len", "print", "repr", "str", "sorted", "sum", "min", "max", "any", "all",
                      "enumerate", "zip", "list", "tuple", "set", "dict", "reversed", "abs",
                      "int", "float", "bool", "format", "ord", "chr", "hex", "bin", "oct"}

        def child_bodies(node: ast.AST):
            for field in ("body", "orelse", "finalbody"):
                items = getattr(node, field, None)
                if isinstance(items, list):
                    yield items
            for handler in getattr(node, "handlers", []) or []:
                yield handler.body
            for case in getattr(node, "cases", []) or []:
                yield case.body

        def after_statements(stmts: list[ast.stmt], target_id: int) -> tuple[bool, list[ast.stmt]]:
            """Statements that can execute after the target (a binding inside a loop runs again)."""
            for i, s in enumerate(stmts):
                if id(s) == target_id:
                    return True, list(stmts[i + 1:])
                if not isinstance(s, (ast.For, ast.AsyncFor, ast.While, ast.If, ast.Try, ast.With,
                                      ast.AsyncWith, ast.Match)):
                    continue
                for b in child_bodies(s):
                    found, inner = after_statements(b, target_id)
                    if not found:
                        continue
                    later = list(stmts[i + 1:])
                    if isinstance(s, (ast.For, ast.AsyncFor, ast.While, ast.Try)):
                        later += [x for bb in child_bodies(s) for x in bb]
                    elif inner:
                        later += inner
                    return True, later
            return False, []

        def mutates_base(stmt: ast.stmt, name: str, scope: Scope, skip: int | None = None) -> bool:
            for n in ast.walk(stmt):
                if skip is not None and id(n) == skip:
                    continue  # the binding itself re-reads the base each iteration
                if isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, (ast.Store, ast.Del)):
                    return True
                if isinstance(n, ast.Call):
                    if any(loads(a, name) for a in n.args) or any(loads(k.value, name) for k in n.keywords):
                        try:
                            path = self.inf.native_path(n.func, scope)
                        except Exception:
                            path = None
                        if (path or "").rsplit(".", 1)[-1] not in safe_paths:
                            return True
                    if isinstance(n.func, ast.Attribute) and loads(n.func.value, name):
                        return True
                if isinstance(n, ast.Subscript) and isinstance(n.ctx, (ast.Store, ast.Del)) and loads(n.value, name):
                    return True
                if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None and loads(n.value, name):
                    return True
                if isinstance(n, ast.Return) and n.value is not None and loads(n.value, name):
                    return True
                if isinstance(n, (ast.Yield, ast.YieldFrom)) and n.value is not None and loads(n.value, name):
                    return True
            return False

        def is_rvalue(e: ast.expr) -> bool:
            if isinstance(e, ast.IfExp):
                return is_rvalue(e.body) and is_rvalue(e.orelse)
            if isinstance(e, ast.BoolOp):
                return all(is_rvalue(v) for v in e.values)
            if isinstance(e, ast.Constant):
                return isinstance(e.value, (str, bytes))
            return isinstance(e, (ast.List, ast.Dict, ast.Set, ast.Tuple, ast.ListComp, ast.DictComp,
                                  ast.SetComp, ast.Call, ast.BinOp, ast.UnaryOp, ast.Compare, ast.JoinedStr))

        def ref_worthy(t: Type) -> bool:
            t = unopt(t)
            if t in (STR, BYTES):
                return True
            return isinstance(t, (TList, TDict, TSet, TDeque, TTuple, TVTuple, TClass, TIter))

        def analyze(scope: Scope, body: list[ast.stmt], module: bool) -> None:
            blocked = {name for s in body for n in ast.walk(s) if isinstance(n, (ast.Global, ast.Nonlocal))
                       for name in n.names}

            def consider(stmt: ast.Assign, block: list[ast.stmt], index: int) -> None:
                if not (len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name)):
                    return
                target = stmt.targets[0]
                v = self.inf.var_of(target, scope, True)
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
                    if not isinstance(sub, ast.Subscript) or not isinstance(sub.value, ast.Name):
                        return False
                    bv = self.inf.var_of(sub.value, scope)
                    if bv is None or not isinstance(unopt(bv.ty), TList):
                        return False
                    if module:
                        if bv.name in shared_names:
                            return False
                    elif bv.kind != "local":
                        return False
                    if any(nested_uses(s, bv.name) for s in body):
                        return False
                    if len([n for s in body for n in shallow(s)
                            if isinstance(n, ast.Name) and n.id == bv.name
                            and isinstance(n.ctx, (ast.Store, ast.Del))]) != 1:
                        return False  # the handle must not be rebound
                    found, after = after_statements(body, id(stmt))
                    if not found:
                        return False
                    return not any(mutates_base(s, bv.name, scope, id(stmt)) for s in after)

                if not (is_rvalue(stmt.value) or subscript_ok()):
                    return
                if any(loads(s, v.name) for s in block[:index]) or loads(stmt.value, v.name):
                    return
                stores = [n for s in body for n in shallow(s)
                          if isinstance(n, ast.Name) and n.id == v.name and isinstance(n.ctx, (ast.Store, ast.Del))]
                defs = [n for s in body for n in shallow(s)
                        if isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name == v.name]
                imports = [a for s in body for n in shallow(s) if isinstance(n, (ast.Import, ast.ImportFrom))
                           for a in n.names if (a.asname or a.name).split(".")[0] == v.name]
                if any(id(n) != id(target) for n in stores) or defs or imports:
                    return
                if any(nested_uses(s, v.name) for s in body):
                    return
                if any(passed_to_mutating_call(s, v.name, scope) for s in body):
                    return
                later_ids = {id(n) for s in block[index + 1:] for n in ast.walk(s)}
                if any(isinstance(n, ast.Name) and n.id == v.name and isinstance(n.ctx, ast.Load)
                       and id(n) not in later_ids for s in body for n in ast.walk(s)):
                    return  # used outside the block where it is declared
                out[id(v)] = id(stmt)

            def walk(stmts: list[ast.stmt]) -> None:
                for i, stmt in enumerate(stmts):
                    if isinstance(stmt, ast.Assign):
                        consider(stmt, stmts, i)
                    for child in child_bodies(stmt):
                        walk(child)

            walk(body)

        analyze(self.inf.module_scope, list(self.inf.module_stmts), True)
        for fi in self.inf.funcs.values():
            if fi.scope is not None:
                analyze(fi.scope, fi.node.body, False)
        return out

    def cname(self, v: Var) -> str:
        if v.cname in self.inf.classes:  # クラスと同じ名前の変数: 型の名前（std::shared_ptr<クラス>）を隠さないように、別の名前にする
            return v.cname + "_"
        return mangle(v.cname)

    def lookup(self, node: ast.Name, store: bool = False) -> Var:
        """Name ノードが指す変数（変数の分割により、同じ名前でも位置ごとに異なり得る）。"""
        v = self.inf.var_of(node, self.scope, store)
        if v is None:
            raise CompileError(f"名前 {node.id} を解決できません", getattr(node, "lineno", None))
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
        if not need_order(exprs, self.inf.expr_types):
            return build(codes)
        decls: list[str] = []
        names: list[str] = []
        for index, (e, c) in enumerate(zip(exprs, codes)):
            if isinstance(e, ast.Constant):
                names.append(c)
            else:
                t = self.new_tmp("o")
                borrow = (isinstance(self.type_of(e), (TList, TDict, TSet))
                          and self.keeps_binding(e, exprs[index + 1:]))
                bind = "const auto&" if borrow else "auto"
                decls.append(f"{bind} {t} = {c};")
                names.append(t)
        return "([&]() { " + " ".join(decls) + f" return {build(names)}; }})()"

    @staticmethod
    def as_int(code: str, t: Type) -> str:
        return f"(rt::Int)({code})" if t == BOOL else code

    def mixed_num(self, code: str, t: Type, other: Type) -> str:
        """int と float の演算で、int の側を double にする。promote のとき、Int は、double と直接は演算できない"""
        if self.int_overflow == "promote" and other == FLOAT and is_intlike(t):
            return f"(double)({self.as_int(code, t)})"
        return self.as_int(code, t)

    @staticmethod
    def as_double(code: str) -> str:
        return f"(double)({code})"

    # ------------------------------------------------------------ 全体
    def generate(self) -> str:
        inf = self.inf
        out = [
            # 整数演算の桁あふれの扱い（ランタイムが、このマクロで切り替える）
            *(["#define COMPETITIVE_TRANSPILER_INT_WRAP 1"] if self.int_overflow == "wrap" else []),
            *(["#define COMPETITIVE_TRANSPILER_INT_PROMOTE 1"] if self.int_overflow == "promote" else []),  # Int が、多倍長整数のクラスになる（00b_bigint）
            # 添字の範囲の検査（ランタイムの NormalizeIndex が、このマクロで切り替える）
            *(["#define COMPETITIVE_TRANSPILER_NO_BOUNDS 1"] if self.bounds_check == "off" else []),
            RUNTIME_PLACEHOLDER,  # ユーザーのコードを出力したあと、使う機能だけのランタイムに置き換える
            "namespace rt = pyrt;",
        ]
        # グローバル変数
        gl: list[str] = []
        module_locals: list[str] = []
        shared_names = {
            child.id
            for node in ast.walk(inf.tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda))
            for child in ast.walk(node)
            if isinstance(child, ast.Name)
        }
        shared_names.update(
            name
            for node in ast.walk(inf.tree)
            if isinstance(node, (ast.Global, ast.Nonlocal))
            for name in node.names
        )
        live = self.live_names(list(inf.tree.body))  # 関数とクラスの中を含む、全体
        self.find_const_globals()
        self.const_ref_vars = self.find_const_ref_vars(shared_names)
        for v in inf.module_scope.all_vars():
            if self.dead_only(v, live):
                continue
            if id(v) in self.const_ref_vars:
                continue
            ct = self.ct(v.ty, None, f": グローバル変数 {v.name}")
            const = self.const_globals.get(id(v))
            if const is not None:  # 実行時に代入せず、定数にする（% MOD が、定数での除算になる）
                value, node = const
                kw = "const" if self.int_overflow == "promote" and ct == "rt::Int" else "constexpr"  # Int は、constexpr にできない
                gl.append(f"{kw} {ct} {self.cname(v)} = {f'INT64_C({value})' if type(value) is int else self.cg(node)};")
                continue
            declaration = f"{ct} {self.cname(v)}{{}};"
            if v.name not in shared_names and v.ty in (INT, FLOAT, BOOL):
                module_locals.append(declaration)
            else:
                gl.append(declaration)
        # ユーザーのコードは namespace に入れる（C の関数 log や time などとの名前の衝突を避ける）
        out.append("namespace user {")
        out += self.gen_class_decls()
        out.append("// ---- グローバル変数")
        out += gl
        # 関数
        called = [fi for fi in inf.func_order if fi.called and fi.parent is None]
        for fi in inf.func_order:
            if not fi.called and fi.parent is None and fi.cls is None:
                self.diag.warn(f"関数 {fi.name} は呼ばれないため出力しません", fi.node.lineno)
        out.append("// ---- 関数の宣言")
        for fi in called:
            out.append(self.func_signature(fi) + ";")
        out += self.gen_class_helpers()
        out.append("// ---- 関数の定義")
        for fi in called:
            out.append(self.gen_function(fi))
        # モジュール直下の文
        out.append("void py_module_main() {")
        out.extend("    " + declaration for declaration in module_locals)
        self.em = Emitter()
        self.em.level = 1
        self.scope = inf.module_scope
        self.cur_func = None
        self.stmts(inf.module_stmts)
        out += self.em.lines
        out.append("}")
        out.append("}  // namespace user")
        out += self.gen_hasher_defs()
        out.append("int main(int argc, char** argv) {")
        out.append("    rt::SetArgv(argc, argv);")
        out.append("    std::ios::sync_with_stdio(false);")
        out.append("    std::cin.tie(nullptr);")
        # 深い再帰と、クラスのオブジェクトの長い連鎖（連結リストなど）の解放は、スタックを多く使う
        uses_limit = bool(self.inf.classes) or any(
            isinstance(n, ast.Call) and self.inf.native_path(n.func, None) == "sys.setrecursionlimit"
            for n in ast.walk(self.inf.tree))
        for ci in self.live_classes():  # 例外のクラスの継承関係を、実行時の表に登録する（except の照合に使う）
            if ci.is_exc:
                parent = ci.base.name if ci.base is not None else ci.exc_base
                out.append(f'    rt::ExcRegister("{ci.name}", "{parent}");')
        out.append("    try {")
        out.append("        rt::RunWithLargeStack(user::py_module_main);" if uses_limit
                   else "        user::py_module_main();")
        out.append("    } catch (const rt::PyException& e) {")
        out.append("        rt::ReportUncaught(e);  // 捕まえられなかった例外")
        out.append("    }")
        # 出力を書き出して、デストラクタを走らせずに終了する（終了時に長い連鎖を解放して、スタックがあふれるのを避ける）
        out.append("    rt::ExitProcess(0);")
        out.append("}")
        code = "\n".join(out) + "\n"
        files = list(LIBS.runtime_for(self.inf.used_libs))  # libs のライブラリが宣言したランタイムのファイル
        if self.int_overflow == "promote":
            files += ["00b_bigint", "00c_int_promote"]  # 多倍長整数と、その演算
        names = select(code, required=files)
        if files:
            # Preserve dependency metadata for consumers of generated C++ (such as PCH builds).
            code += f"{RUNTIME_MARK} {' '.join(files)}\n"
        # embed_runtime=False は、テストのビルドを速くするためのもの（プリコンパイル済みヘッダーを使う）
        rt = runtime_text(names) if self.embed_runtime else f'#include "{include_name(names)}"'
        return code.replace(RUNTIME_PLACEHOLDER, rt, 1)

    def fcname(self, fi: FuncInfo) -> str:
        """関数の C++ での名前。入れ子の関数は、外側の関数の中の変数（std::function）なので、一意な名前にする。"""
        if fi.cname is not None:
            return fi.cname  # メソッド
        if fi.parent is None:
            return mangle(fi.name)
        if id(fi) not in self.nested_names:
            self.nested_names[id(fi)] = f"{mangle(fi.name)}_fn{len(self.nested_names) + 1}"
        return self.nested_names[id(fi)]

    def ret_ctype(self, fi: FuncInfo) -> str:
        return "void" if fi.ret == NONE else self.ct(fi.ret, fi.node, f": 関数 {fi.name} の戻り値")

    def param_ctype(self, fi: FuncInfo, p: Var) -> str:
        ct = self.ct(p.ty, fi.node, f": parameter {p.name} of {fi.name}")
        if self.borrows_parameter(fi, p):
            return f"const {ct}&"
        return ct

    def params_decl(self, fi: FuncInfo) -> str:
        params = fi.params[1:] if fi.kind == "classmethod" else fi.params  # cls は、C++ の引数にしない
        return ", ".join(f"{self.param_ctype(fi, p)} {self.cname(p)}" for p in params)

    def func_signature(self, fi: FuncInfo) -> str:
        return f"{self.ret_ctype(fi)} {self.fcname(fi)}({self.params_decl(fi)})"

    def emit_function_body(self, fi: FuncInfo) -> None:
        """ローカル変数の宣言、入れ子の関数の宣言、本体、戻り値のない終わり方の検査。"""
        if fi.is_gen:
            # ジェネレータは、本体をコルーチンとして実行するイテレータを返す（引数は値で捕捉する）
            self.em.emit(f"return rt::Generate<{self.ct(fi.ret.elem, fi.node, f': 関数 {fi.name} の yield')}>"
                         "([=](auto& yield_) mutable {")
            self.em.level += 1
        live = self.live_names(fi.node.body)
        guards: list[ast.stmt] = []
        if not fi.is_gen and not fi.children:
            for stmt in fi.node.body:
                if (not isinstance(stmt, ast.If) or stmt.orelse or len(stmt.body) != 1
                        or not isinstance(stmt.body[0], (ast.Return, ast.Raise))
                        or self.static_cond(stmt) is not None):
                    break
                guards.append(stmt)
        guard_names = {n.id for stmt in guards for n in ast.walk(stmt) if isinstance(n, ast.Name)}
        deferred: list[str] = []
        for v in fi.scope.all_vars():
            if v.kind == "local" and not self.dead_only(v, live) and id(v) not in self.const_ref_vars:
                declaration = f"{self.ct(v.ty, fi.node, f': 関数 {fi.name} の変数 {v.name}')} {self.cname(v)}{{}};"
                if guards and v.name not in guard_names and isinstance(v.ty, (TList, TDict, TSet)) and not isinstance(v.ty, TArray):
                    deferred.append(declaration)
                else:
                    self.em.emit(declaration)
        for ch in fi.children:  # 相互再帰や、定義より前の参照のため、先に宣言しておく
            if ch.called:
                self.em.emit(f"std::function<{self.ret_ctype(ch)}({self.param_types(ch)})> {self.fcname(ch)};")
        self.stmts(guards)
        for declaration in deferred:
            self.em.emit(declaration)
        self.stmts(fi.node.body[len(guards):])
        if fi.is_gen:
            self.em.level -= 1
            self.em.emit("});")
        elif fi.ret != NONE:
            if self.inf.can_fall_through(fi.node.body, fi.scope):
                self.em.emit("return {};")  # 最後まで到達すると、None を返す
            else:
                self.em.emit('rt::Fatal("TypeError", "function ended without returning a value");')

    def param_types(self, fi: FuncInfo) -> str:
        return ", ".join(self.param_ctype(fi, p) for p in fi.params)

    def st_FunctionDef(self, s: ast.FunctionDef) -> None:
        """入れ子の関数の定義。外側の関数の変数を参照で捕捉する C++ のラムダを、宣言済みの std::function に代入する。"""
        fi = self.inf.func_by_node[id(s)]
        if not fi.called:
            self.diag.warn(f"関数 {fi.name} は呼ばれないため出力しません", s.lineno)
            return
        saved_scope, saved_func = self.scope, self.cur_func
        self.em.emit(f"{self.fcname(fi)} = [&]({self.params_decl(fi)}) -> {self.ret_ctype(fi)} {{")
        self.em.level += 1
        self.scope, self.cur_func = fi.scope, fi
        self.emit_function_body(fi)
        self.scope, self.cur_func = saved_scope, saved_func
        self.em.level -= 1
        self.em.emit("};")

    def st_Nonlocal(self, s) -> None:
        pass

    def gen_function(self, fi: FuncInfo) -> str:
        self.em = Emitter()
        self.scope = fi.scope
        self.cur_func = fi
        self.em.emit(self.func_signature(fi) + " {")
        self.em.level = 1
        self.emit_function_body(fi)
        self.em.level = 0
        self.em.emit("}")
        text = "\n".join(self.em.lines)
        self.cur_func = None
        self.scope = self.inf.module_scope
        return text

    # ------------------------------------------------------------ 文
    def stmts(self, body: list[ast.stmt]) -> None:
        for s in body:
            self.stmt(s)
            if self.ends_block(s):
                break  # 以降は実行されない（変数が常に None の検査で、通る枝が return などで終わる）

    def stmt(self, s: ast.stmt) -> None:
        if id(s) in self.const_assigns:
            return
        ud = self.inf.union_memo.get(id(s)) if self.inf.union_seen else None
        if ud is not None:  # ユニオン型の値の添字への代入: 値のタグ（arm）で、arm ごとの代入へ振り分ける
            self.cg_dispatch_stmt(ud[1])  # type: ignore[arg-type]
            return
        m = getattr(self, "st_" + type(s).__name__)
        m(s)

    def cg_dispatch_stmt(self, ud) -> None:
        u = self.new_tmp("u")
        code = self.cg(ud.child)
        if isinstance(self.type_of(ud.child), TOpt):
            code = self.unwrap(code, "TypeError", "'NoneType' object does not support item assignment")
        self.em.emit("{")
        self.em.level += 1
        self.em.emit(f"auto&& {u} = {code};")
        self.em.emit(f"switch ({u}.index()) {{")
        for i, arm in enumerate(ud.arms):
            self.em.emit(f"case {i}: {{")
            self.em.level += 1
            if arm.error is not None:
                self.em.emit(f'rt::Fatal("{arm.error[0]}", {cpp_str(arm.error[1])});')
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
            self.em.emit(f"{self.break_flags[-1]} = true;")  # for-else / while-else: else を実行しない印
        self.em.emit("break;")

    def st_Continue(self, s) -> None:
        self.em.emit("continue;")

    def st_Expr(self, s: ast.Expr) -> None:
        if isinstance(s.value, ast.Constant):
            return
        if isinstance(s.value, ast.Yield):
            elem = self.cur_func.ret.elem  # type: ignore[union-attr]
            arg = "" if s.value.value is None else self.cg(s.value.value, elem)
            self.em.emit(f"yield_({arg});")
            return
        if isinstance(s.value, ast.YieldFrom):
            src = s.value.value
            if isinstance(unopt(self.type_of(src)), TIter):
                self.em.emit(f"rt::YieldFromIter(yield_, {self.cg(src)});")
            else:
                self.em.emit(f"rt::YieldFromList(yield_, {self.as_list_code(self.cg(src), self.type_of(src))});")
            return
        if isinstance(s.value, ast.Call):
            self.em.emit(f"{self.cg_call(s.value, as_stmt=True)};")
        elif isinstance(s.value, ast.Name):
            pass  # a bare name (including a function object) is a no-op
        else:
            self.em.emit(f"(void)({self.cg(s.value)});")

    def target_type(self, t: ast.expr) -> Type | None:
        """代入先の型（空リテラルなどの期待型として使う）。"""
        if isinstance(t, ast.Name):
            return self.lookup(t, store=True).ty
        if isinstance(t, ast.Subscript) and isinstance(t.slice, ast.Slice):
            bt = self.type_of(t.value)
            return bt if isinstance(bt, TList) else None  # スライスへ代入する値は、list の形
        if isinstance(t, ast.Subscript):
            bt = self.type_of(t.value)
            if isinstance(bt, TList):
                return bt.elem
            if isinstance(bt, TDict):
                return bt.val
        if isinstance(t, ast.Attribute):
            if self.inf.native_path(t, self.scope) in STREAM_SLOTS:
                return None
            return self.class_attr_type(t)
        if isinstance(t, ast.Tuple) and not any(isinstance(x, ast.Starred) for x in t.elts):
            parts = [self.target_type(x) for x in t.elts]
            if all(p is not None for p in parts):
                return TTuple(tuple(parts))  # type: ignore[arg-type]
        return None

    def st_Assign(self, s: ast.Assign) -> None:
        if len(s.targets) == 1 and isinstance(s.targets[0], ast.Name):
            v = self.lookup(s.targets[0], store=True)
            if self.const_ref_vars.get(id(v)) == id(s):
                ct = self.ct(v.ty, s, f": 変数 {v.name}")
                self.em.emit(f"{ct} const& {self.cname(v)} = {self.cg(s.value, v.ty)};")
                return
        if len(s.targets) == 1:
            t = s.targets[0]
            exp = self.target_type(t)
            vt = self.type_of(s.value)
            self.assign_value(t, self.cg(s.value, exp), vt if exp is None or not is_complete(vt) else vt, s)
            return
        tmp = self.new_tmp("v")
        vt = self.type_of(s.value)
        self.em.emit(f"auto {tmp} = {self.cg(s.value, self.target_type(s.targets[0]))};")
        for t in s.targets:
            self.assign_value(t, tmp, vt, s, raw=True)  # 値は、最初の代入先の型で作ったので、ほかの代入先（ユニオン型など）の型へ、変換する

    def st_AnnAssign(self, s: ast.AnnAssign) -> None:
        if s.value is None:
            return
        exp = self.target_type(s.target)
        self.assign_value(s.target, self.cg(s.value, exp), self.type_of(s.value), s)

    def index_code(self, sl: ast.expr, base_type: Type) -> str:
        """添字（dict ではキー）の C++ 式。"""
        if (isinstance(base_type, TDict) and isinstance(base_type.key, TVTuple)
                and isinstance(sl, ast.Tuple)):
            et = self.ct(base_type.key.elem, sl, ": dict のキー")
            parts = [self.cg(x, base_type.key.elem) for x in sl.elts]
            pushes = " ".join(f"r_.vec().push_back(({et})({c}));" for c in parts)
            return f"([&]() {{ rt::List<{et}> r_; {pushes} return rt::VTupleOf<{et}>(r_); }})()"
        code = self.cg(sl, base_type.key if isinstance(base_type, TDict) else None)
        if isinstance(self.type_of(sl), TOpt) and not isinstance(base_type, TDict):
            code = self.unwrap(code, "TypeError", "list indices must be integers or slices, not NoneType")
        if isinstance(base_type, TDict):
            if (isinstance(sl, ast.Tuple) and isinstance(base_type.key, TTuple)
                    and len(sl.elts) == len(base_type.key.elems)):
                kt = self.type_of(sl)
                if isinstance(kt, TTuple) and len(kt.elems) == len(sl.elts):
                    parts = []
                    for x, want, have in zip(sl.elts, base_type.key.elems, kt.elems):
                        c = self.cg(x, want)
                        if isinstance(have, TOpt):
                            c = self.unwrap(c, "KeyError", "None")
                        parts.append(c)
                    return f"{self.ct(base_type.key, sl)}({', '.join(parts)})"
            if isinstance(self.type_of(sl), TOpt) and not isinstance(base_type.key, TOpt):
                code = self.unwrap(code, "KeyError", "None")  # キーが None なら、キーがない（KeyError: None）。None でなければ、その値で引く
            return code
        return self.as_int(code, self.type_v(sl))

    def store(self, base_type: Type, base: str, index: str, value: str) -> None:
        """base[index] = value を出力する。"""
        if base_type == MEMORYVIEW:
            self.em.emit(f"(void)({value});")
            self.em.emit(f"rt::MemoryViewRejectWrite({base});")
        elif isinstance(base_type, TDict):
            self.em.emit(f"rt::SetItem({base}, {index}, {value});")
        else:
            self.em.emit(f"rt::AtStore({base}, {index}) = {value};")

    # ------------------------------------------------------------ Binding container handles without copying
    def name_rebindable_by_calls(self, name: str) -> bool:
        return any(name in fi.scope.global_names or name in fi.scope.nonlocal_names
                   for fi in self.inf.func_order)

    def keeps_binding(self, base: ast.expr, region: list[ast.AST]) -> bool:
        """Whether evaluating the region can replace a named handle."""
        return (isinstance(base, ast.Name) and not self.name_rebindable_by_calls(base.id)
                and all(base.id not in bound_names(root, imports=True) for root in region))

    def borrows_parameter(self, fi: FuncInfo, parameter: Var) -> bool:
        # Generators retain their arguments after the call. Method signatures
        # may also be used indirectly by class dispatch.
        return (fi.kind == "func" and fi.cls is None and not fi.is_gen
                and isinstance(parameter.ty, (TList, TDict, TSet))
                and all(parameter.name not in bound_names(stmt, imports=True) for stmt in fi.node.body))

    def repeated_int_list_reads(self, target: ast.Subscript, value: ast.expr) -> list[ast.Subscript]:
        if (not isinstance(target.value, ast.Name) or not isinstance(target.slice, (ast.Name, ast.Constant))
                or not isinstance(self.type_v(target.value), TList)):
            return []
        reads = []
        for node in ast.walk(value):
            if isinstance(node, ast.expr) and not isinstance(node, (ast.Name, ast.Constant, ast.Subscript, ast.BinOp, ast.UnaryOp)):
                return []
            if isinstance(node, ast.Subscript):
                if (not isinstance(node.value, ast.Name) or node.value.id != target.value.id
                        or ast.dump(node.slice, include_attributes=False) != ast.dump(target.slice, include_attributes=False)
                        or self.type_of(node) != INT):
                    return []
                reads.append(node)
            if isinstance(node, (ast.BinOp, ast.UnaryOp)) and self.type_of(node) not in (INT, BOOL):
                return []
            if isinstance(node, ast.Name) and node.id != target.value.id and self.type_of(node) not in (INT, BOOL):
                return []
            if isinstance(node, ast.Constant) and not isinstance(node.value, (int, bool)):
                return []
        return reads

    def st_AugAssign(self, s: ast.AugAssign) -> None:
        if id(s) in self.inf.aug_extend:  # list += 反復できる値
            self.stmt(self.inf.aug_extend[id(s)])
            return
        lt0 = self.type_of(s.target)
        rt0 = self.type_of(s.value)
        lt, rt = unopt(lt0), unopt(rt0)
        exp = lt if isinstance(lt, (TList, TSet, TDict)) else None
        res = self.binop_result_type(s, lt, rt)
        aug = SYMBOLS.get(type(s.op), "?") + "="
        t = s.target
        if isinstance(t, ast.Subscript) and not isinstance(t.slice, ast.Slice):
            # 配列と添字は 1 回だけ評価し、読み出しと書き込みで共有する
            bt = self.type_v(t.value)
            b, i = self.new_tmp("b"), self.new_tmp("i")
            self.em.emit("{")
            self.em.level += 1
            # Do not copy the handle when the target is a variable that the right-hand side cannot rebind
            bind = "const auto&" if self.keeps_binding(t.value, [t.slice, s.value]) else "auto"
            self.em.emit(f"{bind} {b} = {self.sub_base(t.value)};")
            self.em.emit(f"auto {i} = {self.index_code(t.slice, bt)};")
            load = f"rt::MemoryViewAt({b}, {i})" if bt == MEMORYVIEW else f"rt::At({b}, {i})"
            reads = self.repeated_int_list_reads(t, s.value) if lt0 == INT and rt0 in (INT, BOOL) else []
            if reads:
                old = self.new_tmp("old")
                self.em.emit(f"rt::Int {old} = {load};")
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
                self.store(bt, b, i, self.opt_binop(
                    aug, load, lt0, right, rt0, lambda l, r: self.binop(s.op, l, lt, r, rt)))
            self.em.level -= 1
            self.em.emit("}")
            return
        left = self.cg(t)
        right = self.cg(s.value, exp)
        if isinstance(rt0, TOpt) and isinstance(lt, (TList, TSet)):
            right = self.unwrap(right, "TypeError", "'NoneType' object is not iterable")
        if (isinstance(lt0, TOpt) and isinstance(lt, (TList, TSet))
                and isinstance(s.op, (ast.Add, ast.BitOr, ast.Mult))):
            left = (f"rt::UnwrapRef({left}, {cpp_str('TypeError')}, "
                    f"{cpp_str(f'unsupported operand type(s) for {aug}: NoneType')})")
        if isinstance(lt, TClass):
            fi = self.class_inplace_code(s.op, lt)
            if fi is not None:  # __iadd__ など。戻り値を代入する
                self.assign_value(t, self.mcall(fi, [left, right]), lt, s)
                return
        if isinstance(lt, TList) and isinstance(s.op, ast.Add):
            self.em.emit(f"rt::Extend({left}, {right});")
            return
        if isinstance(lt, TSet) and isinstance(s.op, ast.BitOr):
            self.em.emit(f"rt::SetUpdate({left}, rt::AsList({right}));")
            return
        if isinstance(lt, TList) and isinstance(s.op, ast.Mult):
            self.em.emit(f"rt::RepeatInPlace({left}, {self.as_int(right, rt)});")
            return
        if (self.int_overflow == "promote" and isinstance(t, ast.Name)
                and lt0 == INT and rt0 in (INT, BOOL)
                and isinstance(s.op, (ast.Add, ast.Sub, ast.Mult,
                                      ast.BitAnd, ast.BitOr, ast.BitXor,
                                      ast.LShift, ast.RShift, ast.FloorDiv, ast.Mod))):
            old, rhs = self.new_tmp("old"), self.new_tmp("rhs")
            self.em.emit("{")
            self.em.level += 1
            self.em.emit(f"rt::Int {old} = {left};")
            self.em.emit(f"rt::Int {rhs} = {right};")
            if isinstance(s.op, (ast.LShift, ast.RShift)):
                fn = "IShl" if isinstance(s.op, ast.LShift) else "IShr"
                too_large = f" || {rhs}.to_i64() > (int64_t(1) << 40)" if isinstance(s.op, ast.LShift) else ""
                self.em.emit(f"if ({rhs}.sign() < 0 || !{rhs}.is_small(){too_large}) {{")
                self.em.level += 1
                self.assign_value(t, f"rt::{fn}({old}, {rhs})", INT, s)
                self.em.level -= 1
                self.em.emit("} else {")
                self.em.level += 1
            if isinstance(s.op, (ast.FloorDiv, ast.Mod)):
                fn = "FloorDiv" if isinstance(s.op, ast.FloorDiv) else "Mod"
                self.em.emit(f"if ({rhs}.is_zero()) (void)rt::{fn}({old}, {rhs});")
            self.em.emit(f"{left} = rt::Int();")
            if isinstance(s.op, (ast.LShift, ast.RShift)):
                self.em.emit(f"{old}.AssignShift({rhs}, {'true' if isinstance(s.op, ast.LShift) else 'false'});")
            elif isinstance(s.op, (ast.FloorDiv, ast.Mod)):
                self.em.emit(f"{old}.AssignDivMod({rhs}, {'true' if isinstance(s.op, ast.Mod) else 'false'});")
            else:
                method = "AssignBitOp" if isinstance(s.op, (ast.BitAnd, ast.BitOr, ast.BitXor)) else "AssignArithmetic"
                self.em.emit(f"{old}.{method}({rhs}, '{SYMBOLS[type(s.op)]}');")
            self.assign_value(t, f"std::move({old})", INT, s)
            if isinstance(s.op, (ast.LShift, ast.RShift)):
                self.em.level -= 1
                self.em.emit("}")
            self.em.level -= 1
            self.em.emit("}")
            return
        set_ops = {ast.BitAnd: "Intersection", ast.Sub: "Difference", ast.BitXor: "SymmetricDifference"}
        if isinstance(lt, TSet) and type(s.op) in set_ops:
            self.em.emit(f"rt::AssignFrom({left}, rt::{set_ops[type(s.op)]}({left}, {right}));")
            return
        self.assign_value(t, self.opt_binop(
            aug, left, lt0, right, rt0, lambda l, r: self.binop(s.op, l, lt, r, rt)), res, s)

    def binop_result_type(self, s: ast.AugAssign, lt: Type, rt: Type) -> Type:
        return self.inf.binop_ty(s.op, lt, rt, s)

    def assign_value(self, target: ast.expr, value: str, vt: Type, node: ast.AST, raw: bool = False) -> None:
        """raw: value は、まだ、代入先の型に変換されていない（for の変数、タプルの展開の要素）。"""
        if isinstance(target, ast.Name):
            v = self.lookup(target, store=True)
            if raw and isinstance(v.ty, TOpt) and isinstance(v.ty.inner, TUnion) and vt != v.ty:
                value = f"rt::UnionOptionalAdopt<{self.ct(v.ty.inner, node)}>({value})"
            if raw and isinstance(v.ty, TUnion) and vt != v.ty and not isinstance(vt, TOpt):
                if vt in v.ty.arms or any(fill_holes(vt, a) == a for a in v.ty.arms):  # 型が未確定の空リテラル（set() など）も、arm に当たる
                    value = f"rt::UnionAdopt<{self.ct(v.ty, node)}>({value})"  # 展開の要素が、変換済みのこともあるので、arm の値でも、変換済みのユニオン型の値でも受ける
                else:
                    value = self.union_code(value, vt, v.ty, node)  # type: ignore[arg-type]
            target_list = (v.ty if isinstance(v.ty, TList)
                           else v.ty.inner if isinstance(v.ty, TOpt) and isinstance(v.ty.inner, TList) else None)
            if isinstance(target_list, TList) and isinstance(vt, TList) and vt != target_list:
                # 変数が float の list にそろえられたのに、右辺が int の list のとき（int と float の混在）。
                # 入れ子の list や None -> Optional も、要素ごとに変換する。
                src = vt if is_complete(vt) else self.fill(vt, node)
                if is_complete(src):
                    value = f"rt::ConvertListDeep<{self.ct(target_list.elem, node, ': リストの要素型')}>({value})"
            self.em.emit(f"{self.cname(v)} = {value};")
        elif isinstance(target, ast.Attribute):
            slot = STREAM_SLOTS.get(self.inf.native_path(target, self.scope) or "")
            if slot is not None:
                self.em.emit(f"rt::{slot}() = rt::TextStreamOf({value});")
                return
            if not self.assign_class_attr(target, value):
                raise CompileError("未対応の代入先です", getattr(node, "lineno", None))
        elif isinstance(target, ast.Subscript) and self.type_of(target.value) == MEMORYVIEW:
            tmp, base = self.new_tmp("v"), self.new_tmp("view")
            self.em.emit(f"auto {tmp} = {value};")
            self.em.emit(f"auto {base} = {self.cg(target.value)};")
            parts = ((target.slice.lower, target.slice.upper, target.slice.step)
                     if isinstance(target.slice, ast.Slice) else (target.slice,))
            for part in parts:
                if part is not None:
                    self.em.emit(f"(void)({self.cg(part)});")
            self.em.emit(f"rt::MemoryViewRejectWrite({base});")
        elif isinstance(target, ast.Subscript) and isinstance(target.slice, ast.Slice):
            sl = target.slice
            tmp = self.new_tmp("v")
            self.em.emit(f"auto {tmp} = {self.as_list_code(value, vt)};")  # 右辺を先に評価する
            self.em.emit(f"rt::SliceAssign({self.cg(target.value)}, {self.opt(sl.lower)}, {self.opt(sl.upper)}, "
                         f"{self.opt(sl.step)}, {tmp});")
        elif isinstance(target, ast.Subscript):
            bt = self.type_of(target.value)
            if isinstance(bt, TClass):
                fi = self.inf.dunder(bt, "__setitem__")
                tmp = self.new_tmp("v")
                self.em.emit(f"auto {tmp} = {value};")
                self.em.emit(self.mcall(fi, [self.obj_code(target.value, '__setitem__'),
                                             self.cg(target.slice, fi.params[1].ty), tmp]) + ";")
            elif isinstance(bt, TDict):
                # 右辺を先に評価する（Python と同じ順序）
                tmp = self.new_tmp("v")
                self.em.emit(f"auto {tmp} = {value};")
                self.em.emit(f"rt::SetItem({self.cg(target.value)}, {self.index_code(target.slice, bt)}, {tmp});")
            elif isinstance(bt, (TList, TDeque)) and not isinstance(target.slice, ast.Slice):
                et = unopt(bt.elem)
                if raw and isinstance(et, TUnion) and vt != bt.elem and vt != et and not isinstance(vt, (TOpt, TUnion)):
                    value = f"rt::UnionAdopt<{self.ct(et, node)}>({value})"  # 展開の要素を、リストの要素のユニオン型にする（変換済みの値も受ける）
                elif isinstance(et, TList) and isinstance(vt, TList) and is_complete(vt) and vt != et and isinstance(et.elem, TOpt) \
                        and et.elem.inner == vt.elem:
                    value = f"rt::ConvertList<{self.ct(et.elem, node, ': リストの要素型')}>({value})"  # list[str] を、list[Optional[str]] の要素にする（新しく作った list を、要素ごとに変換する）
                self.em.emit(f"rt::AtStore({self.cg(target.value)}, {self.index_code(target.slice, bt)}) = {value};")
            else:
                self.em.emit(f"{self.cg(target)} = {value};")
        elif isinstance(target, (ast.Tuple, ast.List)):
            if isinstance(vt, TOpt):
                value = self.unwrap(value, "TypeError", "cannot unpack non-iterable NoneType object")
                vt = unopt(vt)
            if isinstance(vt, TOpaque) and vt.name == "file":  # ファイルは、行の list として展開する
                value = f"rt::AsList({value})"
                vt = TList(STR)
            if (not raw and isinstance(vt, TIter) and isinstance(node, ast.Assign)
                    and len(node.targets) == 1 and node.targets[0] is target
                    and not any(isinstance(el, ast.Starred) for el in target.elts)
                    and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name)
                    and node.value.func.id == "map" and self.inf.var_of(node.value.func, self.scope) is None
                    and len(node.value.args) == 2 and not node.value.keywords
                    and isinstance(self.type_of(node.value.args[1]), TList)):
                fn = self.new_tmp("fn")
                src = self.new_tmp("src")
                tmp = self.new_tmp("u")
                func_code = self.callable_code(node.value.args[0], 1)
                src_code = self.cg(node.value.args[1])
                self.em.emit(f"auto {tmp} = ([&]() {{ auto {fn} = {func_code}; auto {src} = {src_code}; "
                             f"return rt::UnpackMap<{len(target.elts)}>({src}, {fn}); }})();")
                for k, el in enumerate(target.elts):
                    self.assign_value(el, f"std::get<{k}>({tmp})", vt.elem, node, raw=True)
                return
            if isinstance(vt, TIter) and not any(isinstance(el, ast.Starred) for el in target.elts):
                tmp = self.new_tmp("u")
                self.em.emit(f"auto {tmp} = rt::UnpackIter<{len(target.elts)}>({value});")
                for k, el in enumerate(target.elts):
                    self.assign_value(el, f"std::get<{k}>({tmp})", vt.elem, node, raw=True)
                return
            if isinstance(vt, TIter):
                # Unpacking consumes the whole iterator; materialize it as a
                # list and use the usual list unpacking.
                value = f"rt::AsList({value})"
                vt = TList(vt.elem)
            if isinstance(vt, TClass) and self.inf.classes[vt.name].nt_fields is not None:  # 名前つきタプルの展開
                ci = self.inf.classes[vt.name]
                tmp = self.new_tmp("u")
                self.em.emit(f"auto {tmp} = {value};")
                for el, fname in zip(target.elts, ci.nt_fields):  # type: ignore[arg-type]
                    self.assign_value(el, f"{tmp}->{self.field_name(fname)}", ci.fields[fname].ty, node, raw=True)
                return
            if any(isinstance(el, ast.Starred) for el in target.elts):
                # Unpacking a star target needs indexing and slicing: materialize
                # tuples and sets as lists first.
                if isinstance(vt, TTuple) and vt.elems and all(e == vt.elems[0] for e in vt.elems):
                    value = f"rt::AsList({value})"
                    vt = TList(vt.elems[0])
                elif isinstance(vt, (TVTuple, TSet)) and not isinstance(vt, TTuple):
                    value = f"rt::AsList({value})"
                    vt = TList(vt.elem)
            tmp = self.new_tmp("u")
            self.em.emit(f"auto {tmp} = {value};")
            n = len(target.elts)
            stars = [i for i, el in enumerate(target.elts) if isinstance(el, ast.Starred)]
            if stars:
                k = stars[0]
                after = n - k - 1
                self.em.emit(f"rt::CheckUnpackStar({tmp}, {n - 1});")
                et = vt.elem if isinstance(vt, TList) else BOTTOM
                for i, el in enumerate(target.elts):
                    if i < k:
                        self.assign_value(el, f"rt::At({tmp}, {i})", et, node, raw=True)
                    elif i == k:
                        self.assign_value(el.value, f"rt::StarRest({tmp}, {k}, {after})", vt, node, raw=True)  # type: ignore[attr-defined]
                    else:
                        self.assign_value(el, f"rt::At({tmp}, {-(n - i)})", et, node, raw=True)
                return
            if isinstance(vt, (TList, TVTuple)):
                self.em.emit(f"rt::CheckUnpack({tmp}, {n});")
            for k, el in enumerate(target.elts):
                if isinstance(vt, TTuple):
                    self.assign_value(el, f"std::get<{k}>({tmp})", vt.elems[k], node, raw=True)
                else:
                    et = vt.elem if isinstance(vt, (TList, TVTuple)) else BOTTOM
                    self.assign_value(el, f"rt::At({tmp}, {k})", et, node, raw=True)
        else:
            raise CompileError("未対応の代入先です", getattr(node, "lineno", None))

    def cond(self, e: ast.expr) -> str:
        if isinstance(self.inf.expr_types.get(id(e)), TClass):
            return self.class_truth(self.cg(e), self.type_of(e))
        if isinstance(e, ast.BoolOp):  # 条件の and / or は、真偽だけを使う（被演算子の型は揃っていなくてよい）
            return "(" + (" && " if isinstance(e.op, ast.And) else " || ").join(self.cond(v) for v in e.values) + ")"
        t = self.type_of(e)
        code = self.cg(e)
        if t == MEMORYVIEW:
            return f"(rt::MemoryViewLen({code}) != 0)"
        return code if t == BOOL else f"rt::Truth({code})"

    def st_If(self, s: ast.If) -> None:
        if is_main_guard(s):
            self.stmts(s.body)
            return
        live = self.static_cond(s)
        if live is not None:  # 型から真偽が決まる条件: 通らない枝は、型が決まらず C++ にできないことがあるので、出力しない
            self.stmts(s.body if live else s.orelse)
            return
        self.em.emit(f"if ({self.cond(s.test)}) {{")
        self.em.level += 1
        self.stmts(s.body)
        self.em.level -= 1
        orelse = s.orelse
        while orelse:
            if len(orelse) == 1 and isinstance(orelse[0], ast.If) and not is_main_guard(orelse[0]):
                e = orelse[0]
                sv = self.static_cond(e)
                if sv is False:  # この elif は通らない: 次の枝へ
                    orelse = e.orelse
                    continue
                if sv is True:  # この elif は、必ず通る: else として出力して、終わる
                    self.em.emit("} else {")
                    self.em.level += 1
                    self.stmts(e.body)
                    self.em.level -= 1
                    orelse = []
                    continue
                self.em.emit(f"}} else if ({self.cond(e.test)}) {{")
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
        """常に None の変数の検査の、必ず通る枝が return / raise などで終わるなら、同じ並びの以降の文は到達しない。"""
        if not isinstance(s, ast.If):
            return False
        live = self.static_cond(s)
        if live is None:
            return False
        return not self.inf.can_fall_through(s.body if live else s.orelse, self.scope)

    def live_names(self, body: list) -> set[str]:
        """body のうち、通る側だけ（型から真偽が決まる if の、通らない側を除く）に現れる名前。"""
        names: set[str] = set()

        def walk(n: ast.AST) -> None:
            if isinstance(n, ast.Name):
                names.add(n.id)
            if isinstance(n, ast.If):
                live = self.static_cond(n)
                walk(n.test)
                for s in (n.body if live is not False else []) + (n.orelse if live is not True else []):
                    walk(s)
                return
            if isinstance(n, ast.IfExp):
                live = self.static_cond(n)
                walk(n.test)
                for s in ([n.body] if live is not False else []) + ([n.orelse] if live is not True else []):
                    walk(s)
                return
            for c in ast.iter_child_nodes(n):
                walk(c)

        for s in body:
            walk(s)
        return names

    @staticmethod
    def dead_only(v, live: set[str]) -> bool:
        """型が決まらず（BOTTOM を含む）、通る側のコードに現れない変数は、宣言しない（通らない分岐にだけ現れる変数）。"""
        return not is_complete(v.ty) and fill_default(v.ty) is None and v.name not in live

    def static_cond(self, node: ast.AST) -> bool | None:
        """if、条件式の条件が、型から決まるなら、その結果（型推論が、最後の周回で記録したもの）。決まらなければ None。"""
        return self.inf.static_conds.get(id(node))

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
            self.em.emit(f"while ({self.cond(s.test)}) {{")
            self.em.level += 1
            self.stmts(s.body)
            self.em.level -= 1
            self.em.emit("}")

        self.loop_with_else(s, gen)

    def st_For(self, s: ast.For) -> None:
        self.loop_with_else(s, lambda: self.gen_for(s.target, s.iter, self.scope, lambda: self.stmts(s.body),
                                                    region=[s.target, *s.body]))

    def st_Return(self, s: ast.Return) -> None:
        fi = self.cur_func
        assert fi is not None
        if fi.is_gen:
            self.em.emit("return;")  # ジェネレータの終わり
            return
        if s.value is None and fi.ret != NONE:
            self.em.emit("return {};")  # 値を返す関数の、値のない return は、None を返す
            return
        if s.value is None or fi.ret == NONE:
            if isinstance(s.value, ast.Call):  # `return print(x)`、`return g(x)`（g は None を返す）: 呼び出しを文として出力して、戻る
                self.em.emit(f"{self.cg_call(s.value, as_stmt=True)};")
            elif s.value is not None:
                self.em.emit(f"(void)({self.cg(s.value)});")
            self.em.emit("return;")
            return
        self.em.emit(f"return {self.cg(s.value, fi.ret)};")

    def st_Assert(self, s: ast.Assert) -> None:
        msg = self.cg(s.msg) if s.msg is not None else 'rt::Str("")'
        if s.msg is not None and self.type_of(s.msg) != STR:
            msg = f"rt::ToStr({msg})"
        self.em.emit(f"rt::Assert({self.cond(s.test)}, {msg}, {'true' if s.msg is not None else 'false'});")

    def st_Delete(self, s: ast.Delete) -> None:
        for t in s.targets:
            if isinstance(t, ast.Name):
                continue  # 変数への del は、生成するコードがない（変数の型は、そのまま残る）
            assert isinstance(t, ast.Subscript)
            if isinstance(t.slice, ast.Slice):
                sl = t.slice
                self.em.emit(f"rt::DelSlice({self.cg(t.value)}, {self.opt(sl.lower)}, {self.opt(sl.upper)}, "
                             f"{self.opt(sl.step)});")
                continue
            bt = self.type_of(t.value)
            self.em.emit(f"rt::DelItem({self.cg(t.value)}, {self.index_code(t.slice, bt)});")

    # ------------------------------------------------------------ for ループ
    def check_target(self, target: ast.expr, vt: Type, node: ast.AST) -> None:
        """代入先の変数（タプルの分解を含む）の型へ、値の型 vt を渡せるか検査する。"""
        if isinstance(target, ast.Name):
            self.check_types(vt, self.lookup(target, store=True).ty, node)
        elif isinstance(target, ast.Tuple) and isinstance(vt, TTuple) and len(target.elts) == len(vt.elems):
            for el, et in zip(target.elts, vt.elems):
                self.check_target(el, et, node)

    def assign_loop_var(self, target: ast.expr, value: str, vt: Type, node: ast.AST) -> None:
        """for 文の変数への代入。要素の型と、変数の型が食い違わないか検査する。"""
        self.check_target(target, vt, node)
        self.assign_value(target, value, vt, node, raw=True)

    def gen_for(self, target: ast.expr, it: ast.expr, iter_scope: Scope, body_cb, region: list[ast.AST] | None = None) -> None:
        """region is the loop target and body. If the iterable is a variable that the region cannot rebind, the handle is
        not copied."""
        em = self.em
        body_scope = self.scope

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
        elif (isinstance(it, ast.Call) and isinstance(it.func, ast.Name)
              and it.func.id == "reversed" and len(it.args) == 1):
            range_call = it.args[0]
            range_slice = ast.Slice(lower=None, upper=None, step=None)
            reverse_range = True
        if (isinstance(range_call, ast.Call)
                and isinstance(range_call.func, ast.Name) and range_call.func.id == "range"):
            call, sl = range_call, range_slice
            assert sl is not None
            arg_t = [self.type_of(a) for a in call.args]
            arg_code = [with_scope(iter_scope, lambda a=a: self.cg(a)) for a in call.args]
            arg_names = [self.new_tmp("arg") for _ in call.args]
            args = [self.unwrap(c, "TypeError", "'NoneType' object cannot be interpreted as an integer")
                    if isinstance(t, TOpt) else c for c, t in zip(arg_names, arg_t)]
            args = [self.as_int(c, unopt(t)) for c, t in zip(args, arg_t)]
            if len(args) == 1:
                start, stop, step = "0", args[0], "1"
            elif len(args) == 2:
                start, stop, step = args[0], args[1], "1"
            else:
                start, stop, step = args
            a, b, st, lo, hi, stride, sliced, index, value = (self.new_tmp(x) for x in
                                                               ("a", "b", "s", "lo", "hi", "step", "range", "index", "value"))
            em.emit("{")
            em.level += 1
            for name, code in zip(arg_names, arg_code):
                em.emit(f"auto {name} = {code};")
            em.emit(f"rt::Int {a} = {start};")
            em.emit(f"rt::Int {b} = {stop};")
            em.emit(f"rt::Int {st} = {step};")
            em.emit(f"rt::CheckRangeStep({st});")
            for name, part in ((lo, sl.lower), (hi, sl.upper), (stride, sl.step)):
                code = ("std::optional<rt::Int>(-1)" if reverse_range and name == stride
                        else with_scope(iter_scope, lambda part=part: self.opt(part)))
                em.emit(f"auto {name} = {code};")
            em.emit(f"auto {sliced} = rt::SliceRange({a}, {b}, {st}, {lo}, {hi}, {stride});")
            wide_type = "rt::Int" if self.int_overflow == "promote" else "__int128"
            em.emit(f"{wide_type} {value} = {sliced}.first;")
            em.emit(f"for ({wide_type} {index} = 0; {index} < {sliced}.length; ++{index}, {value} += {sliced}.step) {{")
            em.level += 1
            self.assign_loop_var(target, f"static_cast<rt::Int>({value})", INT, it)
            body_cb()
            em.level -= 1
            em.emit("}")
            em.level -= 1
            em.emit("}")
            return

        if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "range":
            args = [with_scope(iter_scope, lambda a=a: self.cg(a)) for a in it.args]
            arg_t = [self.type_of(a) for a in it.args]
            args = [self.unwrap(c, "TypeError", "'NoneType' object cannot be interpreted as an integer")
                    if isinstance(t, TOpt) else c for c, t in zip(args, arg_t)]
            args = [self.as_int(c, unopt(t)) for c, t in zip(args, arg_t)]
            if len(args) == 1:
                start, stop, step = "0", args[0], "1"
            elif len(args) == 2:
                start, stop, step = args[0], args[1], "1"
            else:
                start, stop, step = args
            i, a, b, st = (self.new_tmp(x) for x in "iabs")
            em.emit("{")
            em.level += 1
            em.emit(f"rt::Int {a} = {start}; rt::Int {b} = {stop}; rt::Int {st} = {step};")
            if len(args) == 3:
                em.emit(f"rt::CheckRangeStep({st});")
            advance = f"{i} = rt::RangeNext({i}, {b}, {st})" if len(args) == 3 else f"{i} += {st}"  # 刻み幅が 1 のときは、あふれない
            em.emit(f"for (rt::Int {i} = {a}; rt::RangeContinues({i}, {b}, {st}); {advance}) {{")
            em.level += 1
            self.assign_loop_var(target, i, INT, it)
            body_cb()
            em.level -= 1
            em.emit("}")
            em.level -= 1
            em.emit("}")
            return

        if isinstance(self.type_of(it), TIter):
            n = self.new_tmp("it")
            em.emit("{")
            em.level += 1
            em.emit(f"auto {n} = {with_scope(iter_scope, lambda: self.cg(it))};")
            em.emit(f"while (rt::HasNext({n})) {{")
            em.level += 1
            self.assign_loop_var(target, f"rt::Next({n})", self.type_of(it).elem, it)  # type: ignore[attr-defined]
            body_cb()
            em.level -= 1
            em.emit("}")
            em.level -= 1
            em.emit("}")
            return

        if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "zip":
            names = []
            em.emit("{")
            em.level += 1
            for index, a in enumerate(it.args):
                n = self.new_tmp("z")
                names.append(n)
                later = [*it.args[index + 1:], *region] if region is not None else None
                bind = "const auto&" if later is not None and self.keeps_binding(a, later) else "auto"
                em.emit(f"{bind} {n} = {self.iter_source(a, iter_scope)};")
            k = self.new_tmp("k")
            lens = ", ".join(f"rt::Len({n})" for n in names)
            em.emit(f"int64_t {k}_n = rt::Min({lens});")
            em.emit(f"for (int64_t {k} = 0; {k} < {k}_n; ++{k}) {{")
            em.level += 1
            elems = ", ".join(f"rt::At({n}, {k})" for n in names)
            vt = self.zip_elem_type(it)
            self.assign_loop_var(target, f"std::make_tuple({elems})", vt, it)
            body_cb()
            em.level -= 1
            em.emit("}")
            em.level -= 1
            em.emit("}")
            return

        if isinstance(self.type_of(it), TIter):
            n = self.new_tmp("it")
            em.emit("{")
            em.level += 1
            em.emit(f"auto {n} = {with_scope(iter_scope, lambda: self.cg(it))};")
            em.emit(f"while (rt::HasNext({n})) {{")
            em.level += 1
            self.assign_loop_var(target, f"rt::Next({n})", self.type_of(it).elem, it)  # type: ignore[attr-defined]
            body_cb()
            em.level -= 1
            em.emit("}")
            em.level -= 1
            em.emit("}")
            return

        enum_start = None
        src = it
        is_enum = isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id == "enumerate"
        if is_enum:
            src = it.args[0]
            if len(it.args) == 2:
                enum_start = it.args[1]
        em.emit("{")
        em.level += 1
        n = self.new_tmp("it")
        later = [enum_start, *region] if enum_start is not None and region is not None else region
        bind = "const auto&" if later is not None and self.keeps_binding(src, later) else "auto"
        em.emit(f"{bind} {n} = {self.iter_source(src, iter_scope)};")
        start_name = None
        if enum_start is not None:
            start_name = self.new_tmp("start")
            start = with_scope(iter_scope, lambda: self.as_int(self.cg(enum_start), self.type_of(enum_start)))
            em.emit(f"rt::Int {start_name} = {start};")
        k = self.new_tmp("k")
        em.emit(f"for (int64_t {k} = 0; {k} < rt::Len({n}); ++{k}) {{")
        em.level += 1
        if is_enum:
            first = f"rt::IAdd(rt::Int({k}), {start_name})" if start_name else k
            vt = TTuple((INT, self.elem_of_source(src)))
            self.assign_loop_var(target, f"std::make_tuple((rt::Int)({first}), rt::At({n}, {k}))", vt, it)
        else:
            self.assign_loop_var(target, f"rt::At({n}, {k})", self.elem_of_source(src), it)
        body_cb()
        em.level -= 1
        em.emit("}")
        em.level -= 1
        em.emit("}")

    def iter_source(self, a: ast.expr, scope: Scope) -> str:
        saved = self.scope
        self.scope = scope
        try:
            code = self.cg(a)
            ta = self.type_of(a)
            if isinstance(ta, TOpt):
                code = self.unwrap(code, "TypeError", "'NoneType' object is not iterable")
                ta = unopt(ta)
            # set と dict は、反復の間に変更されても安全なよう、list にして（スナップショット）反復する
            if isinstance(ta, TClass):
                return self.class_iter_code(code, ta)
            if ta == BYTES:
                return f"rt::BytesToList({code})"  # bytes を反復すると、int
            if isinstance(ta, TUnion):
                return f"rt::UnionToList<{self.ct(self.inf.as_list_type(ta).elem, a)}>({code})"  # type: ignore[union-attr]
            if isinstance(ta, (TSet, TDict, TTuple, TDeque, TVTuple, TIter)) or ta in LIBS.iterables:
                return f"rt::AsList({code})"  # ファイルオブジェクトなど、反復できるライブラリの型は、残りの行の list にする
            return code
        finally:
            self.scope = saved

    def elem_of_source(self, a: ast.expr) -> Type:
        if isinstance(a, ast.Call) and isinstance(a.func, ast.Name) and a.func.id == "range":
            return INT
        t = self.type_v(a)
        lv = self.inf.as_list_type(t)
        if lv is None:
            raise CompileError(f"{t} は反復できません", getattr(a, "lineno", None))
        return lv.elem

    def zip_elem_type(self, it: ast.Call) -> Type:
        return TTuple(tuple(self.elem_of_source(a) for a in it.args))

    # ------------------------------------------------------------ 式
    FRESH_CALLS = {"list", "set", "dict", "deque", "defaultdict", "Counter"}

    def is_fresh(self, e: ast.expr) -> bool:
        """新しく作る空のコンテナの式（`[]`、`{}`、`set()` など）か。型は、渡す先の型に合わせて決まる。"""
        if isinstance(e, (ast.List, ast.Set, ast.Dict, ast.Tuple, ast.ListComp, ast.SetComp, ast.DictComp, ast.Constant)):
            return True  # 要素の式は、それぞれ cg で検査する
        if isinstance(e, ast.Call):
            f = e.func
            name = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else "")
            path = self.inf.native_path(f, self.scope)  # `DD = defaultdict` のような別名も、元の名前で判断する
            if path is not None:
                name = path.rsplit(".", 1)[-1]
            return name == "defaultdict" or (name in self.FRESH_CALLS and not e.args)
        if isinstance(e, ast.IfExp):
            return self.is_fresh(e.body) and self.is_fresh(e.orelse)
        return False

    def check_flow(self, e: ast.expr, expected: Type) -> None:
        """式 e の値を、型 expected の入れ物へ渡すとき、コンテナの型が食い違わないか検査する。"""
        src = self.inf.expr_types.get(id(e))
        if src is None and isinstance(e, ast.Name):
            v = self.inf.var_of(e, self.scope)
            src = v.ty if v is not None else None
        if src is None or not is_complete(expected) or (not is_complete(src) and self.is_fresh(e)):
            return
        if self.builds_as(e, src, expected) or self.converts_to_union_list(e, src, expected):
            return
        self.check_types(src, expected, e)

    FRESH_LIST_METHODS = {"split", "rsplit", "splitlines", "copy"}
    FRESH_LIST_FUNCS = {"list", "sorted", "map"}

    def converts_to_union_list(self, e: ast.expr, src: Type, expected: Type) -> bool:
        """式 e が、新しく作る list[T] を返す呼び出し（`s.split()`、`sorted(...)` など）で、渡す先が、T を arm に持つ要素のユニオン型の list か。

        新しく作る list は、ほかに参照がないので、要素をユニオン型にした list へ、コピーして渡せる（`rt::ToUnionList`）。
        """
        src, expected = unopt(src), unopt(expected)
        if not (isinstance(src, TList) and isinstance(expected, TList) and isinstance(expected.elem, TUnion)
                and src.elem in expected.elem.arms and isinstance(e, ast.Call)):
            return False
        f = e.func
        if isinstance(f, ast.Attribute):
            return f.attr in self.FRESH_LIST_METHODS
        return isinstance(f, ast.Name) and f.id in self.FRESH_LIST_FUNCS and self.inf.var_of(f, self.scope) is None

    def is_deque_of_literal(self, e: ast.expr) -> bool:
        """`deque([...])`（リテラルか内包表記から作る deque）か。"""
        if not (isinstance(e, ast.Call) and e.args and isinstance(e.args[0], (ast.List, ast.ListComp))):
            return False
        path = self.inf.native_path(e.func, self.scope)
        return path is not None and path.rsplit(".", 1)[-1] == "deque"

    def is_fresh_repeat(self, e: ast.expr) -> bool:
        """`[x] * n`、`[x] * a * b` のように、リテラルか内包表記を、繰り返して作る式か。"""
        if isinstance(e, (ast.List, ast.ListComp)):
            return True
        return isinstance(e, ast.BinOp) and isinstance(e.op, ast.Mult) and (
            self.is_fresh_repeat(e.left) or self.is_fresh_repeat(e.right))

    def builds_as(self, e: ast.expr, src: Type, expected: Type) -> bool:
        """式 e が、新しく作るコンテナの式で、期待される型 expected（要素がユニオン型に広がったもの）で、そのまま組み立てられるか。

        要素の型が食い違った変数は、list[ユニオン型] になる。その変数へ渡す式が、リテラル、内包表記、`[x] * n` のように、
        その場で作るコンテナなら、期待される型で作れば、参照を共有する別のコンテナはない（広げた型で、最初から作る）。
        """
        if self.is_deque_of_literal(e):
            return isinstance(expected, TDeque) and isinstance(src, TDeque) and join(src, expected, elem_union=True) == expected
        if not isinstance(e, (ast.List, ast.ListComp, ast.BinOp, ast.Tuple)):
            return False
        if isinstance(e, ast.BinOp) and not self.is_fresh_repeat(e):
            return False
        try:
            return join(unopt(src), unopt(expected), elem_union=True) == unopt(expected)  # src を、expected の型に広げられる（ユニオン型の要素、tuple[T, ...]）
        except JoinError:
            return False

    def check_types(self, src: Type, expected: Type, node: ast.AST) -> None:
        if mismatch(src, expected):
            raise CompileError(
                f"型が食い違っています: {emitted(src)} の値を、{expected} として使っています"
                "（同じコンテナの要素の型が、別の経路から別々に決まりました。"
                "型注釈を付けるか、空のコンテナを使う前に要素を入れてください）", getattr(node, "lineno", None))

    def cg(self, e: ast.expr, expected: Type | None = None) -> str:
        m = getattr(self, "cg_" + type(e).__name__, None)
        if m is None:
            raise CompileError(f"未対応の式: {type(e).__name__}", getattr(e, "lineno", None))
        if expected is not None:
            self.check_flow(e, expected)
        ud = self.inf.union_memo.get(id(e)) if self.inf.union_seen else None
        if id(e) in self.expr_overrides:
            code = self.expr_overrides[id(e)]
        elif self.inf.union_seen and id(e) in self.inf.chain_lowered:  # ユニオン型を含む、連鎖した比較
            code = self.cg(self.inf.chain_lowered[id(e)], expected)
        elif ud is not None:  # ユニオン型の被演算子を持つ操作は、arm ごとのコードへ、実行時に振り分ける
            code = self.cg_dispatch(ud[1], expected, False)  # type: ignore[arg-type]
        else:
            code = m(e, as_stmt=False, expected=expected) if m == self.cg_Call else m(e, expected)
        if expected is not None and isinstance(e, ast.Call) and self.inf.expr_types.get(id(e)) is not None \
                and self.converts_to_union_list(e, self.inf.expr_types[id(e)], expected):
            code = f"rt::ToUnionList<{self.ct(expected.elem, e)}>({code})"
        if expected is not None and isinstance(unopt(expected), TUnion):
            src = self.inf.expr_types.get(id(e))
            if isinstance(expected, TOpt) and isinstance(src, TOpt) and src != expected:
                code = f"rt::UnionOptionalAdopt<{self.ct(expected.inner, e)}>({code})"
            else:
                code = self.union_code(code, src, unopt(expected), e)
        if expected is not None and isinstance(unopt(expected), TVTuple) and isinstance(self.inf.expr_types.get(id(e)), TTuple):
            code = f"rt::ToVTuple<{self.ct(unopt(expected).elem, e)}>({code})"  # tuple は不変なので、tuple[T, ...] へ、値として作り直せる
        elif (isinstance(expected, TOpt) and isinstance(expected.inner, TVTuple) and isinstance(self.inf.expr_types.get(id(e)), TOpt)
              and isinstance(self.inf.expr_types[id(e)].inner, TTuple)):  # type: ignore[union-attr]
            code = f"rt::ToOptVTuple<{self.ct(expected.inner.elem, e)}>({code})"
        if id(e) in self.inf.union_applied:  # ユニオン型の値を、使われる型として、実行時に検査して取り出す
            code = self.poly_narrow_code(code, self.inf.union_narrow[id(e)])
        if self.int_overflow == "promote" and expected == FLOAT and self.inf.expr_types.get(id(e)) == INT:
            code = f"(double)({code})"  # Int は、double に、暗黙には変換されない
        return code

    def union_code(self, code: str, src: Type | None, dst: TUnion, e: ast.expr) -> str:
        """型 src の値を、ユニオン型 dst の値にする（src が arm なら、その arm の値。src がユニオン型なら、arm の対応で作り直す）。"""
        if src is None or src == dst or isinstance(src, TOpt):
            return code
        du = self.ct(dst, e)
        if isinstance(src, TUnion):
            if not all(a in dst.arms for a in src.arms):
                raise CompileError(f"内部エラー: ユニオン型の変換 {src} -> {dst}", getattr(e, "lineno", None))
            return f"rt::UnionConvert<{du}>({code}, std::array<size_t, {len(src.arms)}>{{{', '.join(str(dst.arms.index(a)) for a in src.arms)}}})"
        if src in dst.arms:
            return f"{du}::Of<{dst.arms.index(src)}>({code})"
        if src == NONE:
            nullable = [i for i, arm in enumerate(dst.arms) if isinstance(arm, TClass) and arm.nullable]
            if len(nullable) == 1:
                index = nullable[0]
                return f"{du}::Of<{index}>({self.ct(dst.arms[index], e)}())"
        if isinstance(src, TClass):
            compatible = [i for i, arm in enumerate(dst.arms)
                          if isinstance(arm, TClass) and is_subclass(src.name, arm.name)
                          and (arm.nullable or not src.nullable)]
            if len(compatible) == 1:
                return f"{du}::Of<{compatible[0]}>({code})"
        fits = [a for a in dst.arms if fill_holes(src, a) == a]  # 未確定の空リテラル（resolve_type が、arm の型で出力する）
        if len(fits) == 1:
            arm = fits[0]
            if isinstance(src, TList) and isinstance(arm, TList) and src != arm:
                et = self.ct(arm.elem, e, ": union の list の要素")
                code = f"rt::ConvertList<{et}>({code})"
            return f"{du}::Of<{dst.arms.index(arm)}>({code})"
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
                empty = f"if (!value_) return {result}{{}}; " if isinstance(raw, TOpt) else ""
                return f"([&](const auto& value_) -> {result} {{ {empty}switch ({value}.v.index()) {{ {' '.join(cases)} }} __builtin_unreachable(); }})({code})"
        if what.startswith("pick"):
            return f"std::get<{what[4:]}>(({code}).v)"
        if want == INT:
            return f"rt::UnionAsInt({code}, {1 if what == 'index' else 0})"
        if want == TList(STR):
            return f"rt::UnionListAsStr({code})"
        raise CompileError("内部エラー: ユニオン型の取り出し先の型", 0)

    def cg_NamedExpr(self, e: ast.NamedExpr, expected) -> str:
        """`(x := 値)` は、C++ の代入式 `(x = 値)` にする（値が、式の値になる）。"""
        v = self.lookup(e.target, store=True)  # type: ignore[arg-type]
        return f"({self.cname(v)} = {self.cg(e.value, v.ty)})"

    def cg_Constant(self, e: ast.Constant, expected) -> str:
        v = e.value
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, int):
            if self.int_overflow == "promote":  # Int を引数に取る関数が、選ばれるように、Int の値にする
                if not -(1 << 63) < v < (1 << 63):  # INT64_C では書けない値
                    return f'rt::Int::from_string("{v}")'
                return f"rt::Int(INT64_C({v}))"
            return f"INT64_C({v})"
        if isinstance(v, float):
            if v != v or v in (float("inf"), float("-inf")):  # 1e309 などの定数は、inf になる
                return "std::numeric_limits<double>::infinity()" if v > 0 else "(-std::numeric_limits<double>::infinity())"
            return repr(v)
        if isinstance(v, str):
            return cpp_str(v)
        if isinstance(v, bytes):
            return f"rt::Bytes({cpp_str(v.decode('ascii'))})"
        if v is None:
            if isinstance(expected, (TClass, TOpt)):
                return f"{self.ct(expected, e)}()"  # 空の参照、空の Optional
            return "rt::NoneType{}"
        raise CompileError("未対応の定数です", e.lineno)

    def cg_Name(self, e: ast.Name, expected) -> str:
        builtin_class = self.inf.builtin_class_refs.get(id(e))
        if builtin_class is not None:
            return f'rt::ClassRef{{"{builtin_class}"}}'
        if self.inf.var_of(e, self.scope) is None:
            path = self.inf.native_path(e, self.scope)
            if path in LIBS.consts:
                return LIBS.consts[path][1]
            value = self.native_func_value(path)
            if value is not None:
                return value
            if e.id in self.inf.classes:
                return f'rt::ClassRef{{"{e.id}", true}}'
            return self.func_value_code(e, expected)  # 関数を値として使う
        return self.cname(self.lookup(e))

    BUILTIN_TYPE_NAMES = {INT: "int", FLOAT: "float", STR: "str", BOOL: "bool", BYTES: "bytes", NONE: "NoneType"}

    @staticmethod
    def native_func_value(path: str | None) -> str | None:
        spec = LIBS.funcs.get(path or "")
        if spec is None or spec.callable_type is None:
            return None
        ft = spec.callable_type
        names = {param.name: f"arg{i}" if i < len(ft.params or ()) else param.default
                 for i, param in enumerate(spec.params)}
        args = ", ".join(f"{ctype(ty)} arg{i}" for i, ty in enumerate(ft.params or ()))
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
            cls = self.inf.classes[ty.name]
            name = "value->PyClassName()" if cls.base or cls.children else f'"{ty.name}"'
            return f'([&](const auto& value) {{ return value ? rt::ClassRef{{{name}, true}} : rt::ClassRef{{"NoneType"}}; }})({code})'
        if isinstance(ty, TUnion):
            value = self.new_tmp("object")
            cases = " ".join(
                f"case {i}: return {self.class_ref_value(f'std::get<{i}>({value}.v)', arm, node)};"
                for i, arm in enumerate(ty.arms))
            return f"([&](const auto& {value}) {{ switch ({value}.v.index()) {{ {cases} }} __builtin_unreachable(); }})({code})"
        if ty == EXC:
            return f"rt::ClassRef{{({code}).type}}"
        names = {TList: "list", TDict: "dict", TSet: "set", TTuple: "tuple", TVTuple: "tuple", TDeque: "deque"}
        if isinstance(ty, TArray):
            name = ty.code if ty.code in ("range", "bytearray") else "array"
        elif isinstance(ty, TDict) and ty.kind:
            name = ty.kind
        elif ty == CLASS_REF:
            name = "type"
        else:
            name = self.BUILTIN_TYPE_NAMES.get(ty) or names.get(type(ty))
        if name is None:
            raise CompileError(f"Class references for {ty} are not supported", getattr(node, "lineno", None))
        return f'((void)({code}), rt::ClassRef{{"{name}"}})'

    def cg_Attribute(self, e: ast.Attribute, expected) -> str:
        builtin_class = self.inf.builtin_class_refs.get(id(e))
        if builtin_class is not None:
            return f'rt::ClassRef{{"{builtin_class}"}}'
        if e.attr == "__name__":
            cls = self.inf.class_ref(e.value, self.scope)
            if cls is not None and e.attr not in cls.class_vars:
                return f'rt::Str("{cls.name}")'
            if self.type_v(e.value) == CLASS_REF:
                return f"({self.recv_code(e)}).name"
        path = self.inf.native_path(e, self.scope)
        if path in LIBS.consts:
            return LIBS.consts[path][1]
        if qualified_builtin(path) in self.inf.FUNC_BUILTINS:
            return self.func_value_code(e, expected)
        value = self.native_func_value(path)
        if value is not None:
            return value
        if e.attr == "__class__" and self.type_of(e) == CLASS_REF:
            cls = self.class_of(e.value)
            if cls is None or not any(e.attr in fields for fields in (cls.fields, cls.props, cls.class_vars, cls.methods)):
                return self.class_ref_value(self.cg(e.value), self.type_of(e.value), e)
        if e.attr == "__next__" and isinstance(self.type_v(e.value), TIter):
            iterator = self.recv_code(e)
            return f"{ctype(self.type_of(e))}([iterator = {iterator}]() {{ return rt::Next(iterator); }})"
        code = self.cg_class_attr(e)
        if code is not None:
            return code
        if self.type_v(e.value) == EXC and e.attr == "args":
            return f"rt::ExcArgs({self.cg(e.value)})"
        aspec = LIBS.attrs.get((self.type_v(e.value), e.attr))  # ライブラリの型の属性
        if aspec is not None:
            return LIBS.emit_attr(self, aspec, e.value, e.attr)
        at = self.type_v(e.value)
        if isinstance(at, TQueue) and e.attr == "maxsize":
            return f"({self.cg(e.value)}).Maxsize()"
        if isinstance(at, TArray) and at.code != "bytearray" and e.attr in ("typecode", "itemsize"):
            from .libs.array_lib import ITEMSIZE
            return self.ordered([e.value], [self.cg(e.value)], lambda c: cpp_str(at.code) if e.attr == "typecode" else f"INT64_C({ITEMSIZE[at.code]})")
        if at == STR and e.attr in ("index", "find", "rindex", "rfind", "count"):
            return self.func_value_code(e, expected)
        raise CompileError("属性アクセスは未対応です", e.lineno)

    def cg_JoinedStr(self, e: ast.JoinedStr, expected) -> str:
        vals = [v for v in e.values if isinstance(v, ast.FormattedValue)]
        codes = [self.cg(v.value) for v in vals]

        def build(cs: list[str]) -> str:
            parts = ["rt::Str()"]
            it = iter(zip(vals, cs))
            for v in e.values:
                if isinstance(v, ast.Constant):
                    parts.append(cpp_str(v.value))
                else:
                    fv, c = next(it)
                    dynamic = self.inf.has_nested_spec(fv.format_spec)
                    spec = "" if dynamic else self.inf.format_spec_text(fv.format_spec)
                    if fv.conversion == 114:  # !r
                        c = f"rt::Str(rt::Repr({c}))"
                    elif fv.conversion == 115:  # !s
                        c = f"rt::Str(rt::ToStr({c}))"
                    elif fv.conversion == 97:  # !a
                        raise CompileError("!a は未対応です", e.lineno)
                    if (spec or dynamic) and isinstance(self.type_of(fv.value), TOpt):
                        c = self.unwrap(c, "TypeError", "unsupported format string passed to NoneType.__format__")
                    if dynamic:  # 入れ子の {} を含む書式指定は、実行時に文字列を組み立てる
                        parts.append(f"rt::Format({c}, {self.cg(fv.format_spec)})")
                    elif spec:
                        parts.append(f"rt::Format({c}, {cpp_str(spec)})")
                    else:
                        parts.append(f"rt::ToStr({c})")
            return "(" + " + ".join(parts) + ")"

        return self.ordered([v.value for v in vals], codes, build)

    def cg_UnaryOp(self, e: ast.UnaryOp, expected) -> str:
        t = self.type_v(e.operand)
        x = self.cg(e.operand)
        if isinstance(self.type_of(e.operand), TOpt) and not isinstance(e.op, ast.Not):
            sym = {ast.USub: "-", ast.UAdd: "+", ast.Invert: "~"}[type(e.op)]
            x = self.unwrap(x, "TypeError", f"bad operand type for unary {sym}: 'NoneType'")
        if isinstance(e.op, ast.Not):
            return f"(!{self.cond(e.operand)})"
        if LIBS.is_opaque(t) and (("-" if isinstance(e.op, ast.USub) else "+"), t) in LIBS.unaries:
            return LIBS.emit_unary("-" if isinstance(e.op, ast.USub) else "+", x, t)
        if isinstance(t, TClass):
            return self.class_unary_code(e.op, x, t)
        if isinstance(e.op, ast.USub):
            if is_intlike(t):
                return f"rt::INeg({self.as_int(x, t)})"
            return f"(-{self.as_int(x, t)})"
        if isinstance(e.op, ast.UAdd):
            return f"(+{self.as_int(x, t)})"
        if isinstance(e.op, ast.Invert):
            return f"(~{self.as_int(x, t)})"
        raise CompileError("未対応の単項演算です", e.lineno)

    def int_bounds(self, e: ast.expr) -> tuple[int, int] | None:
        constant = self.const_int_of(e)
        if constant is not None:
            return constant, constant
        if (isinstance(e, ast.BinOp) and isinstance(e.op, ast.Mod)
                and self.type_of(e.left) == INT and self.type_of(e.right) == INT):
            divisor = self.const_int_of(e.right)
            if divisor:
                return (0, divisor - 1) if divisor > 0 else (divisor + 1, 0)
        return None

    def cg_BinOp(self, e: ast.BinOp, expected) -> str:
        if id(e) in self.inf.percent_plans:
            return self.percent_code(e)
        if id(e) in self.inf.none_binops:  # None を被演算子に持つ演算: 両辺を評価してから、TypeError
            return f"rt::OperandError({self.cg(e.left)}, {self.cg(e.right)}, {cpp_str(self.inf.none_binops[id(e)])})"
        if self.int_overflow == "promote" and isinstance(e.op, ast.Mod):
            product = e.left
            if isinstance(product, ast.BinOp) and isinstance(product.op, ast.Mult):
                operands = [product.left, product.right, e.right]
                if all(self.type_of(operand) == INT for operand in operands):
                    left = self.int_bounds(product.left)
                    right = self.int_bounds(product.right)
                    fn = "rt::MulMod"
                    if left is not None and right is not None:
                        endpoints = [a * b for a in left for b in right]
                        if -(1 << 63) <= min(endpoints) and max(endpoints) < (1 << 63):
                            fn += "<true>"
                    return self.ordered(operands, [self.cg(operand) for operand in operands],
                                        lambda c: f"{fn}({', '.join(c)})")
        if self.int_overflow == "promote" and isinstance(e.op, (ast.FloorDiv, ast.Mod)):
            k = self.const_int_of(e.right)
            if k is not None and k != 0 and self.type_of(e.left) == INT and self.type_of(e.right) == INT:
                # 定数での // と % は、定数の除数の版（コンパイラが、除算を乗算に置き換えられる）
                fn = "rt::FloorDivK" if isinstance(e.op, ast.FloorDiv) else "rt::ModK"
                return self.ordered([e.left], [self.cg(e.left)], lambda c: f"{fn}({c[0]}, INT64_C({k}))")
        if self.int_overflow == "promote" and isinstance(e.op, ast.BitAnd):
            # (x >> k) & 1 は、シフトの結果（巨大な整数）を作らずに、ビットを調べる
            for sh, one in ((e.left, e.right), (e.right, e.left)):
                if (isinstance(one, ast.Constant) and type(one.value) is int and one.value == 1
                        and isinstance(sh, ast.BinOp) and isinstance(sh.op, ast.RShift)
                        and self.type_of(sh.left) == INT and self.type_of(sh.right) == INT):
                    return self.ordered([sh.left, sh.right], [self.cg(sh.left), self.cg(sh.right)],
                                        lambda c: f"rt::BitAt({c[0]}, {c[1]})")
        lt0 = self.type_of(e.left)
        rt0 = self.type_of(e.right)
        if (isinstance(e.op, (ast.FloorDiv, ast.Mod)) and self.int_overflow != "promote"
                and lt0 == INT and rt0 == INT):
            k = self.const_int_of(e.right)
            if k is not None:
                # A constant divisor lets the compiler replace the division by
                # a multiplication; the template also folds the sign checks.
                fn = "rt::FloorDivK" if isinstance(e.op, ast.FloorDiv) else "rt::ModK"
                return self.ordered([e.left], [self.cg(e.left)], lambda c: f"{fn}<{k}>((rt::Int)({c[0]}))")
        lt, rt = unopt(lt0), unopt(rt0)
        res = self.inf.expr_types.get(id(e))
        if isinstance(expected, (TList, TSet)) and is_complete(expected):
            exp_side = expected  # [None] * n のように、期待される型へ広げられるときは、期待に合わせる
        else:
            exp_side = res if isinstance(res, (TList, TSet)) else None
        def convert(code: str, t: Type) -> tuple[str, Type]:
            # list[int] + list[float] のように要素の型が違うときは、結果の型に合わせて要素を変換する
            if isinstance(e.op, ast.Add) and isinstance(res, TList) and isinstance(t, TList) and t != res:
                return f"rt::ConvertList<{self.ct(res.elem, e, ': リストの要素型')}>({code})", res
            return code, t

        def build(c: list[str]) -> str:
            def inner(lcode: str, rcode: str) -> str:
                (lc, lt2), (rc, rt2) = convert(lcode, lt), convert(rcode, rt)
                if (isinstance(e.op, ast.Pow) and res == FLOAT
                        and is_intlike(lt2) and is_intlike(rt2)):
                    return f"rt::FloatPow({self.as_double(lc)}, {self.as_double(rc)})"
                return self.binop(e.op, lc, lt2, rc, rt2)

            return self.opt_binop(SYMBOLS.get(type(e.op), "?"), c[0], lt0, c[1], rt0, inner)

        return self.ordered(
            [e.left, e.right], [self.cg(e.left, exp_side), self.cg(e.right, exp_side)], build)

    def binop(self, op: ast.operator, l: str, lt: Type, r: str, rt: Type) -> str:
        if LIBS.involves(lt, rt):  # ライブラリの型の演算（libs の登録表）
            return LIBS.emit_binop(self, SYMBOLS[type(op)], l, lt, r, rt)
        if isinstance(lt, TClass) or isinstance(rt, TClass):
            return self.class_binop_code(op, l, lt, r, rt)
        both_int = is_intlike(lt) and is_intlike(rt)
        if isinstance(lt, TSet):
            fn = {ast.BitOr: "Union", ast.BitAnd: "Intersection", ast.Sub: "Difference",
                  ast.BitXor: "SymmetricDifference"}[type(op)]
            return f"rt::{fn}({l}, {r})"
        if isinstance(op, ast.Add):
            if lt == BYTES:
                return f"rt::Bytes({l} + {r})"
            if isinstance(lt, (TList, TTuple, TVTuple)):
                return f"rt::Add({l}, {r})"
            if lt == STR:
                return f"({l} + {r})"
            if both_int:
                return f"rt::IAdd({self.as_int(l, lt)}, {self.as_int(r, rt)})"
            return f"({self.mixed_num(l, lt, rt)} + {self.mixed_num(r, rt, lt)})"
        if isinstance(op, ast.Sub):
            if both_int:
                return f"rt::ISub({self.as_int(l, lt)}, {self.as_int(r, rt)})"
            return f"({self.mixed_num(l, lt, rt)} - {self.mixed_num(r, rt, lt)})"
        if isinstance(op, ast.Mult):
            if isinstance(lt, TTuple) or isinstance(rt, TTuple):
                t = lt if isinstance(lt, TTuple) else rt
                elem = union_of(*t.elems) if t.elems else INT
                fn = "ToVTupleUnion" if isinstance(elem, TUnion) else "ToVTuple"
                if isinstance(lt, TTuple):
                    l, lt = f"rt::{fn}<{self.ct(elem)}>({l})", TVTuple(elem)
                else:
                    r, rt = f"rt::{fn}<{self.ct(elem)}>({r})", TVTuple(elem)
            if BYTES in (lt, rt):
                return f"rt::Bytes(rt::Mul({self.as_int(l, lt)}, {self.as_int(r, rt)}))"
            if lt == STR or rt == STR or isinstance(lt, (TList, TVTuple)) or isinstance(rt, (TList, TVTuple)):
                return f"rt::Mul({self.as_int(l, lt)}, {self.as_int(r, rt)})"
            if both_int:
                return f"rt::IMul({self.as_int(l, lt)}, {self.as_int(r, rt)})"
            return f"({self.mixed_num(l, lt, rt)} * {self.mixed_num(r, rt, lt)})"
        if isinstance(op, ast.Div):
            if both_int and self.int_overflow == "promote":  # 整数どうしは、正しく丸めた結果にする
                return f"rt::TrueDiv({self.as_int(l, lt)}, {self.as_int(r, rt)})"
            fn = "rt::Div" if both_int else "rt::FloatDiv"  # ZeroDivisionError のメッセージが異なる
            return f"{fn}({self.as_double(l)}, {self.as_double(r)})"
        if isinstance(op, (ast.FloorDiv, ast.Mod)):
            fn = "rt::FloorDiv" if isinstance(op, ast.FloorDiv) else "rt::Mod"
            if both_int:
                return f"{fn}((rt::Int)({l}), (rt::Int)({r}))"
            return f"{fn}({self.as_double(l)}, {self.as_double(r)})"
        if isinstance(op, ast.Pow):
            if both_int:
                return f"rt::IntPow((rt::Int)({l}), (rt::Int)({r}))"
            return f"rt::FloatPow({self.as_double(l)}, {self.as_double(r)})"
        if isinstance(op, (ast.BitAnd, ast.BitOr, ast.BitXor)):
            sym = {ast.BitAnd: "&", ast.BitOr: "|", ast.BitXor: "^"}[type(op)]
            if lt == BOOL and rt == BOOL:
                return f"((bool)(({l}) {sym} ({r})))"
            return f"((rt::Int)({l}) {sym} (rt::Int)({r}))"
        if isinstance(op, (ast.LShift, ast.RShift)):
            fn = "rt::IShl" if isinstance(op, ast.LShift) else "rt::IShr"
            return f"{fn}((rt::Int)({l}), (rt::Int)({r}))"
        raise CompileError("未対応の二項演算です")

    def raw_type_of(self, e: ast.expr) -> Type:
        """式自身が作る値の型。使う側が型を決めた式（ユニオン型の値を int として使う添字など）は、取り出す前の（ユニオン型の）型。"""
        n = self.inf.union_narrow.get(id(e)) if id(e) in self.inf.union_applied else None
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
        sym = {ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}
        operands = [e.left] + list(e.comparators)

        def one(op, a: str, at: Type, b: str, bt: Type) -> str:
            if isinstance(op, (ast.Is, ast.IsNot)) and supports_text_stream_identity(at, bt):
                symbol = "==" if isinstance(op, ast.Is) else "!="
                return f"(rt::TextStreamIdentity({a}) {symbol} rt::TextStreamIdentity({b}))"
            if isinstance(op, (ast.Is, ast.IsNot)) and unopt(at) == unopt(bt) == CLASS_REF:
                symbol = "==" if isinstance(op, ast.Is) else "!="
                return f"({a} {symbol} {b})"
            if isinstance(op, (ast.Is, ast.IsNot)) and {at, bt} == {CLASS_REF, NONE}:
                result = "false" if isinstance(op, ast.Is) else "true"
                return f"(static_cast<void>({a}), static_cast<void>({b}), {result})"
            if (isinstance(unopt(at), TUnion) or isinstance(unopt(bt), TUnion)) and isinstance(op, (ast.Eq, ast.NotEq)) \
                    and at != NONE and bt != NONE:
                eq = f"rt::UnionEq({a}, {b})" if isinstance(unopt(at), TUnion) else f"rt::UnionEq({b}, {a})"
                return eq if isinstance(op, ast.Eq) else f"(!{eq})"
            if isinstance(at, TOpt) or isinstance(bt, TOpt):
                code = self.opt_compare_code(op, a, at, b, bt)
                if code is not None:
                    return code
                if isinstance(at, TOpt) and isinstance(op, (ast.In, ast.NotIn)):
                    return one(op, self.unwrap(a, "TypeError", "argument of type 'NoneType' is not iterable"),
                               unopt(at), b, bt)
                if isinstance(bt, TOpt) and isinstance(op, (ast.In, ast.NotIn)):
                    return one(op, a, at, self.unwrap(b, "TypeError", "argument of type 'NoneType' is not iterable"),
                               unopt(bt))
                at, bt = unopt(at), unopt(bt)  # Eq など: C++ の std::optional の比較に任せる
            if isinstance(at, TClass) or isinstance(bt, TClass) or isinstance(op, (ast.In, ast.NotIn)):
                code = self.class_compare_code(op, a, at, b, bt)
                if code is not None:
                    return code
            if isinstance(op, (ast.Is, ast.IsNot)) and isinstance(at, (TList, TDict, TSet)) and type(at) is type(bt):
                same = f"rt::Same({a}, {b})"
                return same if isinstance(op, ast.Is) else f"(!{same})"
            if isinstance(op, (ast.Is, ast.IsNot)) and at == STR and bt == STR:
                # CPython interns short strings; code compares characters by
                # identity expecting the interned value.
                symbol = "==" if isinstance(op, ast.Is) else "!="
                return f"({a} {symbol} {b})"
            if isinstance(op, (ast.Is, ast.IsNot)) and unopt(at) == unopt(bt) == BOOL:
                symbol = "==" if isinstance(op, ast.Is) else "!="
                return f"({a} {symbol} {b})"
            if isinstance(op, (ast.Is, ast.IsNot)) and unopt(at) == unopt(bt) == INT:
                # CPython shares some equal ints; compare values as for str.
                symbol = "==" if isinstance(op, ast.Is) else "!="
                return f"({a} {symbol} {b})"
            if isinstance(op, (ast.Is, ast.IsNot)):
                res = (at == NONE)
                if isinstance(op, ast.IsNot):
                    res = not res
                return f"(static_cast<void>({a}), static_cast<void>({b}), {'true' if res else 'false'})"  # オペランドの評価は残す
            if isinstance(op, (ast.In, ast.NotIn)) and bt == BYTES and at in (INT, BOOL):
                has = f"rt::BytesHasByte({b}, {a})"
                return has if isinstance(op, ast.In) else f"(!{has})"
            if isinstance(op, (ast.In, ast.NotIn)) and isinstance(at, TUnion) and isinstance(bt, (TList, TTuple, TVTuple, TSet, TDict)):
                has = f"rt::UnionIn({a}, {b})"
                return has if isinstance(op, ast.In) else f"(!{has})"
            if isinstance(op, ast.In):
                return f"rt::In({a}, {b})"
            if isinstance(op, ast.NotIn):
                return f"(!rt::In({a}, {b}))"
            if isinstance(op, (ast.Eq, ast.NotEq)):
                fa, fb = eq_family(at), eq_family(bt)
                if fa is not None and fb is not None and fa != fb:
                    # 別の家族の値は、常に等しくない（オペランドの評価は残す）
                    return f"(static_cast<void>({a}), static_cast<void>({b}), {'false' if isinstance(op, ast.Eq) else 'true'})"
            if isinstance(at, TTuple) and isinstance(bt, TTuple) and len(at.elems) != len(bt.elems):
                # 長さの違う tuple は std::tuple では比較できないので、辞書式の比較関数を使う
                return f"(rt::TupleCmp({a}, {b}) {sym[type(op)]} 0)"
            return f"({a} {sym[type(op)]} {b})"

        def exp_of(other: ast.expr, op: ast.cmpop, x_is_left: bool) -> Type | None:
            # 相手が list / set / dict / deque なら、空のリテラルの型をそれに合わせる
            t = unopt(self.type_of(other))
            if not (isinstance(t, (TList, TSet, TDict, TDeque)) and is_complete(t)):
                return None
            if isinstance(op, (ast.In, ast.NotIn)):  # `x in c`: x の型の目安は c の要素の型（c の型の目安はない）
                return (t.key if isinstance(t, TDict) else t.elem) if x_is_left else None
            return t

        if len(e.ops) == 1:
            a, b = e.left, e.comparators[0]
            return self.ordered(
                [a, b], [self.cg(a, exp_of(b, e.ops[0], True)), self.cg(b, exp_of(a, e.ops[0], False))],
                lambda c: one(e.ops[0], c[0], self.type_of(a), c[1], self.type_of(b)))
        tmps = [self.new_tmp("c") for _ in operands]
        lines = []
        for i, (x, tn) in enumerate(zip(operands, tmps)):
            is_left = i + 1 < len(operands)
            nb = operands[i + 1] if is_left else operands[i - 1]
            lines.append(f"auto {tn} = {self.cg(x, exp_of(nb, e.ops[i if is_left else i - 1], is_left))};")
            if i > 0:
                cmp = one(e.ops[i - 1], tmps[i - 1], self.type_of(operands[i - 1]), tn, self.type_of(x))
                lines.append(f"if (!{cmp}) return false;")
        lines.append("return true;")
        return "([&]() -> bool { " + " ".join(lines) + " })()"

    def cg_IfExp(self, e: ast.IfExp, expected) -> str:
        live = self.static_cond(e)
        if live is not None:  # 条件が、型から決まる: 通らない側は、出力しない
            return self.cg(e.body if live else e.orelse, expected)
        t = self.raw_type_of(e)
        ct = self.ct(t, e)
        return f"({self.cond(e.test)} ? ({ct})({self.cg(e.body, t)}) : ({ct})({self.cg(e.orelse, t)}))"

    def resolve_type(self, own: Type, expected: Type | None, node: ast.AST | None = None) -> Type:
        """式自身の型が未確定（空リテラル）のとき、期待される型で補う。それもなければ int と仮定する。"""
        if isinstance(expected, TOpt):
            expected = expected.inner  # Optional の中身の型に合わせる（None は、cg_Constant が扱う）
        if is_complete(own):
            # [None] * n のように、自身の型が、期待される型へ広げられる（None -> クラス、int -> float）ときは、期待に合わせる
            if expected is not None and own != expected and is_complete(expected) and not isinstance(expected, TUnion):
                try:
                    if join(own, expected, elem_union=True) == expected:
                        return expected
                except JoinError:
                    pass
            return own
        if isinstance(expected, TUnion):  # ユニオン型の変数への代入: 未確定の空リテラルは、その型を補える arm の型にする
            fits = [a for a in expected.arms if is_complete(fill_holes(own, a)) and fill_holes(own, a) == a]
            if len(fits) == 1:
                return fits[0]
        if expected is not None and is_complete(expected):
            return expected
        if isinstance(expected, (TList, TSet, TDeque, TDict)) and type(expected) is type(own):  # 期待される型も未確定: 補ってから合わせる
            fe = fill_default(expected)
            if fe is not None and fill_holes(own, fe) == fe:
                return fe
        return self.fill(own, node)

    def cg_List(self, e: ast.List, expected) -> str:
        t = self.resolve_type(self.type_of(e), expected, e)
        if not isinstance(t, TList):
            raise CompileError("内部エラー: リスト式の型", e.lineno)
        et = self.ct(t.elem, e, ": リストの要素型")
        if any(isinstance(x, ast.Starred) for x in e.elts):
            # 左から右に評価するため、文の並びで組み立てる
            parts = []
            for x in e.elts:
                if isinstance(x, ast.Starred):
                    src = self.as_list_code(self.cg(x.value), self.type_of(x.value))
                    push = f"rt::UnionAdopt<{et}>(v_)" if isinstance(t.elem, TUnion) else "v_"  # 要素の型が、ユニオン型へ広がるとき: 要素ごとに、ユニオン型へ入れる
                    parts.append(f"{{ auto s_ = {src}; for (const auto& v_ : s_.vec()) r_.vec().push_back({push}); }}")
                else:
                    parts.append(f"r_.vec().push_back(({et})({self.cg(x, t.elem)}));")
            return f"([&]() {{ rt::List<{et}> r_; {' '.join(parts)} return r_; }})()"
        items = ", ".join(f"({et})({self.cg(x, t.elem)})" for x in e.elts)
        return f"rt::MakeList<{et}>({{{items}}})"

    def cg_Tuple(self, e: ast.Tuple, expected) -> str:
        t = self.resolve_type(self.type_of(e), expected, e)
        if isinstance(t, TVTuple):  # 渡す先が tuple[T, ...] のとき: 自身の型で作る（cg が、tuple[T, ...] へ作り直す）
            t = self.type_of(e)
        if isinstance(t, TVTuple):
            # A starred element makes the length dynamic: build a list first.
            et = self.ct(t.elem, e, ": タプルの要素型")
            parts = []
            for x in e.elts:
                if isinstance(x, ast.Starred):
                    src = self.as_list_code(self.cg(x.value), self.type_of(x.value))
                    parts.append(f"{{ auto s_ = {src}; for (const auto& v_ : s_.vec()) r_.vec().push_back(({et})(v_)); }}")
                else:
                    parts.append(f"r_.vec().push_back(({et})({self.cg(x, t.elem)}));")
            return "([&]() { rt::List<" + et + "> r_; " + " ".join(parts) + f" return rt::VTupleOf<{et}>(r_); }})()"
        if not isinstance(t, TTuple):
            raise CompileError("内部エラー: タプル式の型", e.lineno)
        ctn = self.ct(t, e)
        items = ", ".join(self.cg(x, et) for x, et in zip(e.elts, t.elems))
        return f"{ctn}{{{items}}}"  # 波括弧の初期化は、左から右への評価順が保証される

    def cg_Set(self, e: ast.Set, expected) -> str:
        t = self.resolve_type(self.type_of(e), expected, e)
        if not isinstance(t, TSet):
            raise CompileError("内部エラー: set 式の型", e.lineno)
        et = self.ct(t.elem, e, ": set の要素型")
        if any(isinstance(x, ast.Starred) for x in e.elts):
            parts = []
            for x in e.elts:
                if isinstance(x, ast.Starred):
                    src = self.as_list_code(self.cg(x.value), self.type_of(x.value))
                    parts.append(f"{{ auto s_ = {src}; for (const auto& v_ : s_.vec()) r_.vec().push_back(({et})(v_)); }}")
                else:
                    parts.append(f"r_.vec().push_back(({et})({self.cg(x, t.elem)}));")
            return "([&]() { rt::List<" + et + "> r_; " + " ".join(parts) + " return rt::SetOf(r_); })()"
        items = ", ".join(f"({et})({self.cg(x, t.elem)})" for x in e.elts)
        return f"rt::MakeSet<{et}>({{{items}}})"

    def cg_Dict(self, e: ast.Dict, expected) -> str:
        t = self.resolve_type(self.type_of(e), expected, e)
        if not isinstance(t, TDict):
            raise CompileError("内部エラー: dict 式の型", e.lineno)
        kt = self.ct(t.key, e, ": dict のキーの型")
        vt = self.ct(t.val, e, ": dict の値の型")
        items = ", ".join(
            f"{{({kt})({self.cg(k, t.key)}), ({vt})({self.cg(v, t.val)})}}" for k, v in zip(e.keys, e.values))
        return f"rt::MakeDict<{kt}, {vt}>({{{items}}})"

    def cg_ListComp(self, e: ast.ListComp, expected) -> str:
        return self.cg_comp(e, expected, TList)

    def cg_SetComp(self, e: ast.SetComp, expected) -> str:
        return self.cg_comp(e, expected, TSet)

    def cg_DictComp(self, e: ast.DictComp, expected) -> str:
        return self.cg_comp(e, expected, TDict)

    def cg_comp(self, e, expected, kind) -> str:
        """list / set / dict の内包表記。結果を作る即時実行のラムダとして出力する。"""
        t = self.resolve_type(self.raw_type_of(e), expected, e)  # 使う側が型を決めた式（ユニオン型の要素の list を、list[str] として読む join など）は、取り出す前の型で作る
        if not isinstance(t, kind):
            raise CompileError("内部エラー: 内包表記の型", e.lineno)
        lt = self.ct(t, e, ": 内包表記")
        cs = self.inf.comp_scopes[id(e)]
        r = self.new_tmp("r")
        outer = self.scope

        def leaf() -> None:
            def add() -> str:
                if kind is TList:
                    et = self.ct(t.elem, e)
                    return f"{r}.vec().push_back(({et})({self.cg(e.elt, t.elem)}));"
                if kind is TSet:
                    et = self.ct(t.elem, e)
                    return f"rt::SetAdd({r}, ({et})({self.cg(e.elt, t.elem)}));"
                kt, vt = self.ct(t.key, e), self.ct(t.val, e)
                # キー、値の順に評価する（Python と同じ）
                return self.ordered(
                    [e.key, e.value],
                    [f"({kt})({self.cg(e.key, t.key)})", f"({vt})({self.cg(e.value, t.val)})"],
                    lambda c: f"rt::SetItem({r}, {c[0]}, {c[1]})") + ";"

            self.em.emit(self.with_scope(cs, add))

        def build() -> None:
            self.em.emit(f"{lt} {r};")
            for v in cs.vars.values():
                self.em.emit(f"{self.ct(v.ty, e, f': 内包表記の変数 {v.name}')} {self.cname(v)}{{}};")
            self.gen_generators(e, 0, cs, outer, leaf)
            self.em.emit(f"return {r};")

        body = self.capture(build)
        return f"([&]() -> {lt} {{\n{body}\n}})()"

    def first_of_generator(self, e: ast.Call) -> str:
        """next(ジェネレータ式[, 既定値]): 最初の要素で止まる（それ以降の要素の式は評価しない）。要素がなければ、既定値か StopIteration。"""
        g = e.args[0]
        lc = g._lc  # type: ignore[attr-defined]
        cs = self.inf.comp_scopes[id(lc)]
        outer = self.scope
        t = self.type_of(e)
        ct = self.ct(t, e, ": next の値")

        def leaf() -> None:
            self.em.emit(f"return ({ct})({self.with_scope(cs, lambda: self.cg(g.elt, t))});")

        def build() -> None:
            if len(e.args) == 2:  # 既定値は、ジェネレータの本体が動く前に評価される
                self.em.emit(f"auto dflt_ = ({ct})({self.cg(e.args[1], t)});")
            for v in cs.vars.values():
                self.em.emit(f"{self.ct(v.ty, g, f': 内包表記の変数 {v.name}')} {self.cname(v)}{{}};")
            self.gen_generators(lc, 0, cs, outer, leaf)
            self.em.emit("return dflt_;" if len(e.args) == 2 else 'rt::Fatal("StopIteration", "");')

        return f"([&]() -> {ct} {{\n{self.capture(build)}\n}})()"

    def short_circuit(self, g: ast.GeneratorExp, is_any: bool) -> str:
        """any(式 for ...) と all(式 for ...) を、要素を作りながら判定するラムダにする。

        結果が決まった時点で止める（Python のジェネレータと同じく、それ以降の要素の式は評価しない）。"""
        lc = g._lc  # type: ignore[attr-defined]
        cs = self.inf.comp_scopes[id(lc)]
        outer = self.scope

        def leaf() -> None:
            c = self.with_scope(cs, lambda: self.cond(g.elt))
            self.em.emit(f"if ({c}) return true;" if is_any else f"if (!({c})) return false;")

        def build() -> None:
            for v in cs.vars.values():
                self.em.emit(f"{self.ct(v.ty, g, f': 内包表記の変数 {v.name}')} {self.cname(v)}{{}};")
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

    def gen_generators(self, e: ast.ListComp, i: int, cs: Scope, outer: Scope, leaf) -> None:
        if i == len(e.generators):
            leaf()
            return
        g = e.generators[i]
        iter_scope = outer if i == 0 else cs

        def inner() -> None:
            conds = g.ifs
            if conds:
                cond = " && ".join(self.with_scope(cs, lambda c=c: self.cond(c)) for c in conds)
                self.em.emit(f"if ({cond}) {{")
                self.em.level += 1
                self.gen_generators(e, i + 1, cs, outer, leaf)
                self.em.level -= 1
                self.em.emit("}")
            else:
                self.gen_generators(e, i + 1, cs, outer, leaf)

        result_exprs = [e.key, e.value] if isinstance(e, ast.DictComp) else [e.elt]
        region = [g.target, *g.ifs, *e.generators[i + 1:], *result_exprs]
        self.with_scope(cs, lambda: self.gen_for(g.target, g.iter, iter_scope, inner, region=region))

    def cg_GeneratorExp(self, e: ast.GeneratorExp, expected) -> str:
        return self.cg_ListComp(e._lc, expected)  # type: ignore[attr-defined]

    def opt_bound(self, code: str) -> str:
        """std::optional<Int> を、ランタイムの std::optional<int64_t> の引数にする（範囲を超える値は、端に丸める）"""
        return f"rt::BoundOf({code})" if self.int_overflow == "promote" else code

    def opt(self, x: ast.expr | None) -> str:
        if x is None:
            return "std::optional<rt::Int>()"
        return f"std::optional<rt::Int>({self.as_int(self.cg(x), self.type_of(x))})"

    def cg_Subscript(self, e: ast.Subscript, expected) -> str:
        bt = self.type_v(e.value)
        if bt == MEMORYVIEW:
            sl = e.slice
            base = self.cg(e.value)
            if isinstance(sl, ast.Slice):
                parts = (sl.lower, sl.upper, sl.step)
                exprs = [e.value, *(part for part in parts if part is not None)]
                codes = [base, *(self.opt_bound(self.opt(part)) for part in parts if part is not None)]
                def build_slice(values):
                    it = iter(values[1:])
                    bounds = [next(it) if part is not None else "std::nullopt" for part in parts]
                    return f"rt::MemoryViewSlice({values[0]}, {', '.join(bounds)})"
                return self.ordered(exprs, codes, build_slice)
            if self.type_v(sl) == LIBS.slice_type():
                return self.ordered([e.value, sl], [base, self.cg(sl)],
                                    lambda c: f"rt::MemoryViewSlice({c[0]}, {c[1]}.start, {c[1]}.stop, {c[1]}.step)")
            return self.ordered([e.value, sl], [base, self.index_code(sl, bt)], lambda c: f"rt::MemoryViewAt({c[0]}, {c[1]})")
        if LIBS.is_opaque(bt) and not isinstance(e.slice, ast.Slice):  # ライブラリの型の添字
            return LIBS.emit_call(self, LIBS.methods[(bt, "__getitem__")], LIBS.getitem_call(e), receiver=e.value)
        base = self.sub_base(e.value)
        sl = e.slice
        if isinstance(bt, TClass) and (isinstance(sl, ast.Slice) or self.type_v(sl) == LIBS.slice_type()):
            fi = self.inf.dunder(bt, "__getitem__")
            obj = self.obj_code(e.value, "__getitem__")
            if not isinstance(sl, ast.Slice):
                return self.ordered([e.value, sl], [obj, self.cg(sl, fi.params[1].ty)],
                                    lambda c: self.mcall(fi, [c[0], c[1]]))
            parts = (sl.lower, sl.upper, sl.step)
            exprs = [e.value, *(part for part in parts if part is not None)]
            codes = [obj, *(self.opt_bound(self.opt(part)) for part in parts if part is not None)]
            def build_class_slice(values):
                it = iter(values[1:])
                bounds = [next(it) if part is not None else "std::nullopt" for part in parts]
                key = f"rt::MakeSlice({', '.join(bounds)})"
                if isinstance(fi.params[1].ty, TUnion):
                    key = self.union_code(key, LIBS.slice_type(), fi.params[1].ty, e)
                return self.mcall(fi, [values[0], key])
            return self.ordered(exprs, codes, build_class_slice)
        if isinstance(bt, TTuple) and (isinstance(sl, ast.Slice) or self.type_v(sl) == LIBS.slice_type()):
            result = self.type_of(e)
            indices = self.inf.const_tuple_slice(sl, len(bt.elems)) if isinstance(result, TTuple) else None
            if indices is not None:
                tmp = self.new_tmp("tuple")
                items = ", ".join(f"std::get<{i}>({tmp})" for i in indices)
                return f"([&]() {{ auto&& {tmp} = {base}; return std::make_tuple({items}); }})()"
            if isinstance(result, TVTuple):
                base = f"rt::ToVTuple<{self.ct(result.elem, e)}>({base})"
                if isinstance(sl, ast.Slice):
                    parts = (sl.lower, sl.upper, sl.step)
                    exprs = [e.value, *(part for part in parts if part is not None)]
                    codes = [base, *(self.opt(part) for part in parts if part is not None)]
                    def build_tuple_slice(values):
                        args = iter(values[1:])
                        bounds = [next(args) if part is not None else "std::optional<rt::Int>()" for part in parts]
                        return f"rt::Slice({values[0]}, {', '.join(bounds)})"
                    return self.ordered(exprs, codes, build_tuple_slice)
                def build_tuple_slice_obj(values):
                    obj = self.new_tmp("sl")
                    return f"([&]() {{ const auto {obj} = {values[1]}; return rt::Slice({values[0]}, {obj}.start, {obj}.stop, {obj}.step); }})()"
                return self.ordered([e.value, sl], [base, self.cg(sl)], build_tuple_slice_obj)
        if not isinstance(sl, ast.Slice) and self.type_v(sl) == LIBS.slice_type():  # a[slice(1, 3)]
            s = self.new_tmp("sl")
            code = (f"([&]() {{ const auto {s} = {self.cg(sl)}; return rt::Slice({base}, {s}.start, {s}.stop, {s}.step); }})()")
            return f"rt::Bytes({code})" if bt == BYTES else code
        if isinstance(sl, ast.Slice):
            code = f"rt::Slice({base}, {self.opt(sl.lower)}, {self.opt(sl.upper)}, {self.opt(sl.step)})"
            return f"rt::Bytes({code})" if bt == BYTES else code
        if bt == BYTES:
            return self.ordered([e.value, sl], [base, self.index_code(sl, bt)], lambda c: f"rt::ByteAt({c[0]}, {c[1]})")
        if isinstance(bt, TClass) and self.inf.classes[bt.name].nt_fields is not None:
            k = self.inf.const_index(sl)
            fields = self.inf.classes[bt.name].nt_fields
            if k is not None and -len(fields) <= k < len(fields):  # type: ignore[arg-type]
                return f"{self.obj_code(e.value, '__getitem__')}->{self.field_name(fields[k])}"  # type: ignore[index]
        if isinstance(bt, TClass):
            fi = self.inf.dunder(bt, "__getitem__")
            return self.ordered(
                [e.value, sl], [self.obj_code(e.value, "__getitem__"), self.cg(sl, fi.params[1].ty)],
                lambda c: self.mcall(fi, [c[0], c[1]]))
        if isinstance(bt, TTuple) and self.inf.const_index(sl) is None:
            rt_ = self.ct(self.type_of(e), e, ": タプルの要素")
            fn = "TupleAtUnion" if isinstance(self.type_of(e), TUnion) else "TupleAt"  # 要素の型がそろわない tuple は、ユニオン型の要素
            return self.ordered([e.value, sl], [base, self.index_code(sl, bt)],
                                lambda c: f"rt::{fn}<{rt_}>({c[0]}, {c[1]})")
        if isinstance(bt, TTuple):
            k = self.inf.const_index(sl)
            assert k is not None
            if k < 0:
                k += len(bt.elems)
            return f"std::get<{k}>({base})"
        return self.ordered(
            [e.value, sl], [base, self.index_code(sl, bt)],
            lambda c: f"rt::At({c[0]}, {c[1]})")

    # ------------------------------------------------------------ 呼び出し
    def cg_Call(self, e: ast.Call, as_stmt: bool = False, expected: Type | None = None) -> str:
        return self.cg_call(e, as_stmt, expected)

    def cg_dispatch(self, ud, expected: Type | None, as_stmt: bool) -> str:
        """ユニオン型の被演算子を持つ操作: 値のタグ（arm）を調べて、arm ごとのコード（UnionDispatch の複製）へ振り分ける。"""
        r = ud.rtype
        if not as_stmt and not is_complete(r) and isinstance(ud.orig, ast.Subscript):
            # The element type of a nested empty list can stay undetermined;
            # the container arm still tells us the result type.
            elems = []
            for arm in ud.arms:
                if arm.error is not None:
                    continue
                t = getattr(arm.var, "ty", None)
                e = t.elem if isinstance(t, TList) else t.val if isinstance(t, TDict) else None
                if e is not None:
                    elems.append(e if is_complete(e) else INT)
            if elems and all(e == elems[0] for e in elems):
                r = elems[0]
        if not as_stmt and expected is not None and is_complete(expected) and not is_complete(r):
            # The arm results were not refined (for example a nested empty
            # list); the surrounding expression tells us the result type.
            r = expected
        void = r in (NONE, BOTTOM)
        ret = "void" if void else self.ct(r, ud.orig, ": ユニオン型の操作の値")
        u = self.new_tmp("u")
        code = self.cg(ud.child)
        if isinstance(self.type_of(ud.child), TOpt):
            code = self.unwrap(code, "TypeError", "'NoneType' object is not subscriptable")

        def build() -> None:
            self.em.emit(f"auto&& {u} = {code};")
            self.em.emit(f"switch ({u}.index()) {{")
            for i, arm in enumerate(ud.arms):
                self.em.emit(f"case {i}: {{")
                self.em.level += 1
                if arm.error is not None:
                    self.em.emit(f'rt::Fatal("{arm.error[0]}", {cpp_str(arm.error[1])});')
                else:
                    self.em.emit(f"{self.cname(arm.var)} = std::get<{i}>({u}.v);")
                    if void:
                        self.em.emit(f"{self.cg_call(arm.expr, True) if isinstance(arm.expr, ast.Call) else self.cg(arm.expr)};")
                        self.em.emit("return;")
                    else:
                        self.em.emit(f"return {self.cg(arm.expr, r)};")
                self.em.level -= 1
                self.em.emit("}")
            self.em.emit("}")
            self.em.emit("__builtin_unreachable();")

        return f"([&]() -> {ret} {{\n{self.capture(build)}\n}})()"

    def cg_call(self, e: ast.Call, as_stmt: bool, expected: Type | None = None) -> str:
        expand_const_star_args(e)
        ud = self.inf.union_memo.get(id(e)) if self.inf.union_seen else None
        if ud is not None:
            return self.cg_dispatch(ud[1], expected, as_stmt)  # type: ignore[arg-type]
        target = self.inf.resolve_call(e, self.scope)
        if id(e) in self.inf.bound and e.args and isinstance(e.args[-1], ast.Starred):
            return self.cg_star_call(e, target, as_stmt, expected)
        return self.cg_resolved_call(e, target, as_stmt, expected)

    def cg_star_call(self, e: ast.Call, target: CallTarget, as_stmt: bool, expected: Type | None) -> str:
        star = e.args[-1]
        assert isinstance(star, ast.Starred)
        operands = list(e.args[:-1]) + [star.value] + [kw.value for kw in e.keywords]
        if target.kind == METHOD and isinstance(e.func, ast.Attribute) and self.inf.class_ref(e.func.value, self.scope) is None:
            operands.insert(0, e.func.value)

        declarations = []
        overrides = {}
        for operand in operands:
            name = self.new_tmp("arg")
            declarations.append(f"auto {name} = {self.cg(operand)};")
            if operand is star.value and len(e.args) > 1 and e.keywords and isinstance(unopt(self.type_of(operand)), TList):
                # CPython extends a fresh positional-argument list before evaluating keywords.
                sequence = name
                if isinstance(self.type_of(operand), TOpt):
                    sequence = self.unwrap(name, "TypeError", "argument after * must be iterable, not NoneType")
                declarations.append(f"{name} = rt::ListCall({sequence});")
            overrides[id(operand)] = name

        seq_node = self.inf.star_seq_nodes.get(id(e))
        if seq_node is not None:
            # The starred argument is an iterator: materialize the synthesized
            # list(...) expression once.
            seq_name = self.new_tmp("arg")
            declarations.append(f"auto {seq_name} = rt::AsList({overrides[id(star.value)]});")
            overrides[id(seq_node)] = seq_name

        count = self.inf.star_arg_counts.get(id(e))
        if count is not None and isinstance(unopt(self.type_of(star.value)), TTuple):
            count = None  # a fixed-length tuple was expanded statically (the type was unresolved earlier)
        if count is not None:
            minimum, exact = count
            sequence = overrides[id(seq_node)] if seq_node is not None else overrides[id(star.value)]
            if isinstance(self.type_of(star.value), TOpt):
                sequence = self.unwrap(sequence, "TypeError", "argument after * must be iterable, not NoneType")
            declarations.append(f"rt::CheckStarArgumentCount(({sequence}).size(), {minimum}, {str(exact).lower()});")

        saved = self.expr_overrides
        self.expr_overrides = saved | overrides
        try:
            call = self.cg_resolved_call(e, target, as_stmt, expected)
        finally:
            self.expr_overrides = saved
        return "([&]() { " + " ".join(declarations) + f" return {call}; }})()"

    def cg_resolved_call(self, e: ast.Call, target: CallTarget, as_stmt: bool, expected: Type | None) -> str:
        if target.kind == CLASS:
            return self.cg_class_new(target.ref, e)
        if target.kind == NATIVE:
            code = self.cg_native(target.ref, e, expected)
            if not as_stmt and self.inf.expr_types.get(id(e)) == NONE:
                return f"({code}, rt::NoneType())"  # None を返す呼び出し（s.add(x)、l.append(x) など）の値を使う
            return code
        if target.kind == OPEN_STDIN:
            if isinstance(e.args[0], ast.NamedExpr):  # open(x := 0): x に 0 を代入してから、標準入力を読む
                return f"(static_cast<void>({self.cg(e.args[0])}), rt::OpenFile(int64_t(0), rt::Str(\"r\")))"
            return 'rt::OpenFile(int64_t(0), rt::Str("r"))'
        if target.kind == USER:
            return self.cg_user_call(target.ref, e, as_stmt)
        if target.kind == BUILTIN:
            return self.cg_builtin(e, target.ref, as_stmt, expected)
        if target.kind == VALUE:
            return self.cg_value_call(e, as_stmt)
        if target.kind == EXCEPTION:
            return self.exception_code(target.ref, e.args)
        if target.kind == SUPER:
            return self.cg_super_call(e, target.ref, as_stmt)
        code = self.cg_method(e, as_stmt)
        if (not as_stmt and self.inf.expr_types.get(id(e)) == NONE and isinstance(e.func, ast.Attribute)
                and isinstance(self.type_v(e.func.value), (TList, TSet, TDict, TDeque))):
            return f"({code}, rt::NoneType())"  # None を返す組み込みのメソッド（s.add(x)、l.append(x)）の値を使う
        return code

    def cg_super_call(self, e: ast.Call, name: str, as_stmt: bool) -> str:
        """super().method(...): 基底クラスの定義を、直接呼ぶ（self をそのまま渡す）。"""
        ci = self.cur_func.cls  # type: ignore[union-attr]
        fi = ci.base.methods.get(name) if ci.base is not None else None
        if fi is None:
            if ci.is_exc and name == "__init__":  # 組み込みの例外の __init__: 引数が args になる
                me = self.cname(self.cur_func.params[0])  # type: ignore[union-attr]
                items = ", ".join(f"rt::MakeExcArg({self.cg(a)})" for a in self.inf.bound[id(e)])
                return f"({me}->args = rt::VTuple<rt::ExcArg>(std::vector<rt::ExcArg>{{{items}}}), (void)0)"
            return "((void)0)"  # 基底クラスに __init__ がない
        if fi.ret == NONE and not as_stmt:
            raise CompileError(f"None を返すメソッド {name} の値は使えません", e.lineno)
        bound = self.inf.bound[id(e)]
        codes = [self.cg(a, p.ty) for a, p in zip(bound, fi.params[1:])]
        me = self.cname(self.cur_func.params[0])  # type: ignore[union-attr]
        return self.ordered(list(bound), codes, lambda c: f"{fi.cname}({', '.join([me] + c)})")

    def exception_code(self, name: str, args: list[ast.expr]) -> str:
        """組み込みの例外の値（rt::PyException）を作る式。"""
        codes = [f"rt::ArgV({self.cg(a)})" for a in args]
        return f'rt::PyException("{name}", std::vector<rt::PolyValue>{{{", ".join(codes)}}})'

    def st_Try(self, s: ast.Try) -> None:
        em = self.em
        if self.exits_block(s.finalbody):
            raise CompileError("finally の中の return、break、continue、yield は未対応です", s.lineno)
        em.emit("{")
        em.level += 1
        if s.finalbody:  # finally は、ブロックを出るとき（return、break、continue、例外も含む）に実行する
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
                    types = h.type.elts if isinstance(h.type, ast.Tuple) else [h.type]
                    names = [self.inf.exc_name(t, self.scope) or self.inf.exc_class(t, self.scope).name for t in types]
                    cond = " || ".join(f'rt::ExcMatches({ex}, "{n}")' for n in names)
                em.emit(f"{'if' if i == 0 else '} else if'} ({cond}) {{")
                em.level += 1
                if h.name:
                    v = self.scope.lookup(h.name)
                    if isinstance(v.ty, TClass):  # ユーザー定義の例外: 投げられたオブジェクトを取り出す
                        em.emit(f"{self.cname(v)} = std::static_pointer_cast<{v.ty.name}>({ex}.object);")
                    else:
                        em.emit(f"{self.cname(v)} = {ex};")
                self.in_handler += 1
                self.stmts(h.body)
                self.in_handler -= 1
                em.level -= 1
            em.emit("} else {")
            em.emit("    throw;  // どの except にも合わない例外は、外側へ")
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
        """文の並びが、外側へ抜ける文（return、yield、ループの外へ出る break / continue）を含むか。"""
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
        if s.exc is None:
            if self.in_handler == 0:
                raise CompileError("引数のない raise は、except の中でのみ使えます", s.lineno)
            self.em.emit("throw;")
            return
        name = self.inf.exc_name(s.exc, self.scope)
        if name is not None:  # raise ValueError
            self.em.emit(f"throw {self.exception_code(name, [])};")
        elif isinstance(s.exc, ast.Call) and self.inf.exc_name(s.exc.func, self.scope) is not None:
            self.em.emit(f"throw {self.cg(s.exc)};")
        else:
            t = self.type_of(s.exc)
            if isinstance(t, TClass):  # ユーザー定義の例外のオブジェクト
                ci = self.inf.classes[t.name]
                tmp = self.new_tmp("obj")
                self.em.emit(f"auto {tmp} = {self.cg(s.exc)};")
                name = f"{tmp}->PyClassName()" if (ci.base or ci.children) else f'"{t.name}"'
                self.em.emit(f"throw rt::ExcFromObject({name}, {tmp});")
            else:
                self.em.emit(f"throw {self.cg(s.exc)};")  # 例外のインスタンスの変数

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
                sep = "std::optional<rt::Str>()" if is_none(a[0]) else f"std::optional<rt::Str>({c[1]})"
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
                fn = {"startswith": "StrStartsWith", "endswith": "StrEndsWith", "find": "StrFind",
                      "rfind": "StrRFind", "count": "StrCount"}[n]
                start = f"std::optional<int64_t>({c[2]})" if len(c) > 2 else "std::nullopt"
                end = f"std::optional<int64_t>({c[3]})" if len(c) > 3 else "std::nullopt"
                return f"rt::{fn}({r}, {c[1]}, {start}, {end})"
            if n == "replace":
                return f"rt::Bytes(rt::ReplaceN({r}, {c[1]}, {c[2]}, {c[3] if len(a) > 2 else 'INT64_C(-1)'}))"
            if n in ("upper", "lower"):
                return f"rt::Bytes(rt::{n.capitalize()}({r}))"
            if n in ("isdigit", "isalpha", "isalnum", "isspace"):
                return f"rt::{ {'isdigit': 'IsDigit', 'isalpha': 'IsAlpha', 'isalnum': 'IsAlnum', 'isspace': 'IsSpaceStr'}[n] }({r})"
            if n == "join":
                return f"rt::BytesJoin({r}, {c[1]})"
            raise CompileError(f"bytes のメソッド {n} は未対応です", e.lineno)

        codes = [self.as_list_code(self.cg(a[0]), self.type_of(a[0]))] if n == "join" else [self.cg(x) for x in a]
        return self.ordered([f.value] + a, [self.cg(f.value)] + codes, build)

    def cg_value_call(self, e: ast.Call, as_stmt: bool) -> str:
        """変数、引数、属性に入っている関数（std::function）の呼び出し。"""
        ft = unopt(self.type_of(e.func))
        if not isinstance(ft, TFunc):
            raise CompileError("内部エラー: 関数の値の型", e.lineno)
        ft = self.fill(ft, e, ": 関数の値")
        if ft.ret == NONE and not as_stmt:  # type: ignore[union-attr]
            raise CompileError("None を返す関数の値は使えません", e.lineno)
        codes = [self.cg(a, p) for a, p in zip(e.args, ft.params)]  # type: ignore[union-attr]
        return self.ordered([e.func] + list(e.args), [self.cg(e.func)] + codes,
                            lambda c: f"{c[0]}({', '.join(c[1:])})")

    def func_value_code(self, e: ast.expr, expected: Type | None) -> str:
        """関数（def で定義したもの、lambda、組み込み関数）を、値（std::function）として使う式。"""
        want = unopt(expected) if expected is not None else None
        ft = want if isinstance(want, TFunc) and want.params is not None else self.type_of(e)
        ft = self.fill(ft, e, ": 関数の値")
        ret = None if ft.ret == NONE else ft.ret  # type: ignore[union-attr]
        unary = {"abs", "len", "ord", "chr", "repr", "bin", "oct", "hex"}
        if (isinstance(e, ast.Name) and e.id in unary and len(ft.params) != 1
                and self.inf.var_of(e, self.scope) is None and self.inf.func_of(e.id, self.scope) is None):
            result = "void" if ft.ret == NONE else self.ct(ft.ret, e)
            return (f"{ctype(ft)}([](const auto&...) -> {result} {{ "
                    f"rt::Fatal(\"TypeError\", \"{e.id}() called with wrong number of arguments\"); }})")
        return f"{ctype(ft)}({self.callable_code(e, len(ft.params), ret_type=ret)})"  # type: ignore[union-attr]

    def cg_Lambda(self, e: ast.Lambda, expected) -> str:
        return self.func_value_code(e, expected)

    def cg_user_call(self, fi: FuncInfo, e: ast.Call, as_stmt: bool) -> str:
        bound = self.inf.bound[id(e)]
        if e.keywords:  # 評価は書いた順（位置引数、キーワード引数の順）。仮引数の順と違うと入れ替わる
            names = [p.name for p in fi.params]
            order = [names.index(k.arg) for k in e.keywords if k.arg in names]  # type: ignore[arg-type]
            if order != sorted(order) and need_order([k.value for k in e.keywords], self.inf.expr_types):
                raise CompileError(
                    "キーワード引数を仮引数と違う順で渡す呼び出しは、評価順序が変わるため未対応です", e.lineno)
        codes = []
        for index, (arg, param) in enumerate(zip(bound, fi.params)):
            code = self.cg(arg, param.ty)
            if self.borrows_parameter(fi, param) and not self.keeps_binding(arg, list(bound[index + 1:])):
                # Pin a handle before invoking a function that could replace
                # the variable or invalidate a reference to a container slot.
                code = f"{self.ct(param.ty, arg)}({code})"
            codes.append(code)
        call = self.ordered(list(bound), codes,
                            lambda c: f"{self.fcname(fi)}({', '.join(c)})")
        # None を返す関数（C++ では void）の値は、呼び出したあとの None
        return f"({call}, rt::NoneType())" if fi.ret == NONE and not as_stmt else call

    def cg_itertools(self, path: str, e: ast.Call) -> str:
        name = path.split(".", 1)[1]
        a = list(e.args)
        kw = {k.arg: k.value for k in e.keywords}

        def src(x: ast.expr) -> str:
            return self.as_list_code(self.cg(x), self.type_of(x))

        if name == "chain" and len(a) == 1 and isinstance(a[0], ast.Starred):
            t = self.type_of(e).elem
            return f"rt::ChainFrom<{self.ct(t, e, ': chain(*x)')}>({self.cg(a[0].value)})"
        if name == "compress":
            return f"rt::Compress({src(a[0])}, {src(a[1])})"
        if name == "zip_longest":
            fill = kw.get("fillvalue")
            srcs = [src(x) for x in a]
            if fill is None:
                return self.ordered(list(a), srcs,
                                    lambda c: f"rt::ZipLongest(rt::NoneType{{}}, {', '.join(c)})")
            return self.ordered(list(a) + [fill], srcs + [self.cg(fill)],
                                lambda c: f"rt::ZipLongest({c[-1]}, {', '.join(c[:-1])})")
        if name in ("permutations", "combinations", "combinations_with_replacement"):
            r = kw.get("r") if len(a) < 2 else a[1]
            rcode = "-1"
            if r is not None and not (isinstance(r, ast.Constant) and r.value is None):
                rcode = self.as_int(self.cg(r), self.type_of(r))
            fn = {"permutations": "Permutations", "combinations": "Combinations",
                  "combinations_with_replacement": "CombinationsWithReplacement"}[name]
            return f"rt::{fn}({src(a[0])}, {rcode})"
        if name == "product" and len(a) == 1 and isinstance(a[0], ast.Starred):
            return f"rt::ProductOfLists({self.cg(a[0].value)})"
        if name == "product":
            repeat = kw.get("repeat")
            srcs = [src(x) for x in a]
            if repeat is not None and not (isinstance(repeat, ast.Constant) and type(repeat.value) is int):
                return f"rt::ProductRepeat({srcs[0]}, {self.as_int(self.cg(repeat), self.type_of(repeat))})"
            k = repeat.value if repeat is not None else 1  # type: ignore[attr-defined]
            names = [f"s{i}_" for i in range(len(srcs))]
            decl = ", ".join(f"const auto& {n}" for n in names)
            return f"[&]({decl}) {{ return rt::Product({', '.join(names * k)}); }}({', '.join(srcs)})"
        if name == "accumulate":
            func = kw.get("func") if len(a) < 2 else a[1]
            init = kw.get("initial")
            if init is not None and isinstance(init, ast.Constant) and init.value is None:
                init = None
            acc = self.ct(self.type_of(e).elem, e, ": accumulate")  # type: ignore[attr-defined]
            tail = f", {self.cg(init)}" if init is not None else ""
            if func is None:
                return f"rt::AccumulateAdd<{acc}>({src(a[0])}{tail})"
            return f"rt::Accumulate<{acc}>({src(a[0])}, {self.callable_code(func, 2)}{tail})"
        if name == "groupby":
            key = kw.get("key") if len(a) < 2 else a[1]
            if key is None or (isinstance(key, ast.Constant) and key.value is None):
                return f"rt::GroupBy({src(a[0])})"
            return f"rt::GroupByKey({src(a[0])}, {self.callable_code(key, 1)})"
        if name in ("chain", "merge"):
            t = self.type_of(e).elem  # type: ignore[attr-defined]
            fn = "Chain" if name == "chain" else "Merge"
            return self.ordered(list(a), [src(x) for x in a],
                                lambda c: f"rt::{fn}<{self.ct(t, e, ': ' + name)}>({', '.join(c)})")
        if name == "chain.from_iterable":
            t = self.type_of(e).elem  # type: ignore[attr-defined]
            return f"rt::ChainFrom<{self.ct(t, e, ': chain.from_iterable')}>({self.cg(a[0])})"
        if name == "pairwise":
            return f"rt::Pairwise({src(a[0])})"
        raise CompileError(f"{path} は未対応です", e.lineno)

    def cg_exit_callback(self, e: ast.Call) -> str:
        callback = e.args[0]
        call = self.inf.exit_callback_calls.get(id(e))
        native_value = self.native_func_value(self.inf.native_path(callback, self.scope))
        if native_value is not None:
            value = native_value
        elif isinstance(callback, ast.Lambda):
            value = self.callable_code(callback, 0, capture="")
        elif (call is None or (isinstance(callback, ast.Name) and self.inf.var_of(callback, self.scope) is not None)):
            value = self.cg(callback)
        else:
            capture = ""
            receiver = None
            if isinstance(callback, ast.Attribute) and self.inf.native_path(callback, self.scope) is None:
                if self.inf.class_ref(callback.value, self.scope) is None:
                    receiver = callback.value
                    name = self.new_tmp("receiver")
                    capture = f"{name} = {self.obj_code(receiver, callback.attr)}" if self.class_of(receiver) \
                        else f"{name} = {self.cg(receiver)}"
                    self.expr_overrides[id(receiver)] = name
            try:
                body = self.cg_call(call, as_stmt=True)
            finally:
                if receiver is not None:
                    del self.expr_overrides[id(receiver)]
            if self.inf.expr_types[id(call)] == NONE:
                value = f"[{capture}]() {{ {body}; }}"
            else:
                value = f"[{capture}]() {{ return {body}; }}"
        return f"rt::RegisterExitHandler({ctype(self.type_of(e))}({value}))"

    def cg_native(self, path: str, e: ast.Call, expected: Type | None = None) -> str:
        if path == "atexit.register":
            return self.cg_exit_callback(e)
        if path in SORTED_SLICE_FUNCS:  # heapq.nsmallest、nlargest: sorted(...)[:n] として出力する
            return self.cg(self.inf.dunder_calls[id(e)])
        if path == "sys.exit":
            if not e.args:
                return "rt::Exit(0)"
            t = self.type_of(e.args[0])
            arg = e.args[0]
            code = self.cg_call(arg, as_stmt=True) if isinstance(arg, ast.Call) and t == NONE else self.cg(arg)
            if t == STR:
                return f"rt::ExitMessage({code})"
            if t == NONE:
                return f"({code}, rt::Exit(0))"  # main() のように、値を返さない呼び出しを評価してから、0 で終了する
            return f"rt::Exit({self.as_int(code, t)})"
        if path == OS_GETENV:
            if len(e.args) == 1:
                return f"rt::GetEnv({self.cg(e.args[0])})"
            rt_ = self.ct(self.type_of(e), e, ": os.getenv の値")
            return self.ordered(list(e.args), [self.cg(e.args[0]), self.cg(e.args[1], self.type_of(e))],
                                lambda c: f"rt::GetEnvOr<{rt_}>({c[0]}, {c[1]})")
        if path in LIBS.unary_names and e.args and (path, self.type_v(e.args[0])) in LIBS.unaries:  # math.floor(Fraction) など（ライブラリの型）
            return LIBS.emit_unary(path, self.cg(e.args[0]), self.type_v(e.args[0]))
        if path in COPYFUNCS:
            fn = "ShallowCopy" if path == "copy.copy" else "DeepCopy"
            return f"rt::{fn}({self.cg(e.args[0])})"
        if path in self.OP_FUNCS:  # operator.add(a, b) などの、直接の呼び出し
            lt, rt_ = self.type_of(e.args[0]), self.type_of(e.args[1])
            op = {"operator.add": ast.Add, "operator.sub": ast.Sub, "operator.mul": ast.Mult,
                  "operator.truediv": ast.Div, "operator.floordiv": ast.FloorDiv, "operator.mod": ast.Mod,
                  "operator.and_": ast.BitAnd, "operator.or_": ast.BitOr, "operator.xor": ast.BitXor,
                  "operator.lshift": ast.LShift, "operator.rshift": ast.RShift}[path]()
            return self.ordered(list(e.args), [self.cg(x) for x in e.args],
                                lambda c: self.binop(op, c[0], lt, c[1], rt_))
        if path in self.OP_COMPARE:
            sym = self.OP_COMPARE[path]
            return self.ordered(list(e.args), [self.cg(x) for x in e.args], lambda c: f"({c[0]} {sym} {c[1]})")
        if path in ITERTOOLS:
            return self.cg_itertools(path, e)
        if path in CTORS:
            return self.cg_collection(path, e, expected)
        if path == "functools.reduce":
            src = self.as_list_code(self.cg(e.args[1]), self.type_of(e.args[1]))
            acc = self.ct(self.type_of(e), e, ": reduce の累積値")
            fn = self.callable_code(e.args[0], 2)
            init = [self.cg(e.args[2])] if len(e.args) == 3 else []
            return self.ordered(list(e.args[1:]), [src] + init,
                                lambda c: f"rt::Reduce<{acc}>({c[0]}, {fn}" + "".join(", " + x for x in c[1:]) + ")")
        if path in LIBS.funcs:  # ライブラリの関数とコンストラクタ（libs の登録表）
            return LIBS.emit_call(self, LIBS.funcs[path], e, expected=expected)
        if path == "builtins.zip_star":
            elem = self.type_of(e).elem.elem  # type: ignore[attr-defined]
            return f"rt::ZipStar<{self.ct(elem, e, ': zip(*x)')}>({self.cg(e.args[0])})"
        if path in GENERIC:
            codes = [self.cg(e.args[0])] + [self.cg(a) for a in e.args[1:]]
            return self.ordered(
                list(e.args), codes, lambda c: f"rt::{GENERIC[path]}({', '.join(c)})")
        raise CompileError(f"{path} は未対応です（関数ではない、または未実装です）", e.lineno)

    BUILTIN_FN_CODE = {
        "int": "rt::ToInt(v_)", "float": "rt::ToFloat(v_)", "str": "rt::Str(rt::ToStr(v_))", "bool": "rt::Truth(v_)",
        "len": "rt::Len(v_)", "ord": "rt::Ord(v_)", "chr": "rt::Chr(v_)", "abs": "rt::Abs(v_)",
        "round": "rt::Round((double)(v_))", "repr": "rt::Str(rt::Repr(v_))",
        "bin": 'rt::ToBase((int64_t)(v_), 2, "")', "oct": 'rt::ToBase((int64_t)(v_), 8, "")',
        "hex": 'rt::ToBase((int64_t)(v_), 16, "")',
        "list": "rt::ListCall(v_)", "sum": "rt::SumOf(rt::IterList(v_))", "max": "rt::Max(rt::IterList(v_))",
        "min": "rt::Min(rt::IterList(v_))", "any": "rt::Any(rt::IterList(v_))", "all": "rt::All(rt::IterList(v_))",
    }

    def callable_code(self, f: ast.expr, nargs: int, capture: str = "&", ret_type: Type | None = None) -> str:
        """関数 f（lambda、組み込み関数、def で定義した関数）を呼び出せる C++ の式。"""
        f = self.inf.eta_nodes.get(id(f), f)  # 名前で渡された関数を、lambda に直したもの
        if isinstance(f, ast.Attribute) and self.inf.native_path(f.value, self.scope) is None:
            ci = self.class_of(f.value) or self.inf.class_ref(f.value, self.scope)
            if ci is not None and f.attr in ci.class_vars and isinstance(unopt(self.type_of(f)), TFunc):
                return self.cg(f)  # クラス属性の関数（インスタンスに束縛する場合は、その式）
        if isinstance(f, ast.Lambda):
            cs = self.inf.comp_scopes[id(f)]
            params = [cs.vars[a.arg] for a in f.args.args]
            decl = ", ".join(f"const {self.ct(p.ty, f, ': lambda の引数 ' + p.name)}& {self.cname(p)}" for p in params)
            # 戻り値の型は、受け取る側（defaultdict の値の型など）が決まっていればそれに合わせる
            rtype = ret_type if ret_type is not None else self.type_of(f.body)
            ret = self.ct(rtype, f, ": lambda の戻り値")
            # 本体の中で使う変数（ユニオン型の arm の変数など。引数以外）は、本体の中で宣言する
            param_ids = {id(p) for p in params}
            locals_decl = "".join(f"{self.ct(v.ty, f, f': lambda の変数 {v.name}')} {self.cname(v)}{{}}; "
                                  for v in cs.vars.values() if id(v) not in param_ids)
            if rtype == NONE and isinstance(f.body, ast.Call):  # lambda: print(x) など、None を返す呼び出し
                call = self.with_scope(cs, lambda: self.cg_call(f.body, as_stmt=True))
                return f"[{capture}]({decl}) -> {ret} {{ {locals_decl}{call}; return {{}}; }}" if ret != "void" else f"[{capture}]({decl}) -> void {{ {locals_decl}{call}; }}"
            body = self.with_scope(cs, lambda: self.cg(f.body, ret_type))
            return f"[{capture}]({decl}) -> {ret} {{ {locals_decl}return {body}; }}"
        if isinstance(f, (ast.Attribute, ast.Call)) or (
                isinstance(f, ast.Name) and (self.inf.native_path(f, self.scope) or "").startswith("operator.")):
            return self.method_callable_code(f, nargs)  # operator.add、from operator import add の add
        assert isinstance(f, ast.Name)
        if self.inf.var_of(f, self.scope) is not None:
            return self.cg(f)
        if self.inf.native_path(f, self.scope) in LIBS.value_funcs:
            return LIBS.value_funcs[self.inf.native_path(f, self.scope)][1]
        if f.id in ("max", "min") and nargs >= 2:
            names = [f"v{i}_" for i in range(nargs)]
            decl = ", ".join(f"const auto& {name}" for name in names)
            return f"[]({decl}) {{ return rt::{f.id.capitalize()}({', '.join(names)}); }}"
        if f.id == "input" and self.inf.func_of(f.id, self.scope) is None:
            return "[]() { return rt::Input(); }"
        if f.id == "print" and self.inf.func_of(f.id, self.scope) is None:
            names = [f"v{i}_" for i in range(nargs)]
            decl = ", ".join(f"const auto& {n}" for n in names)
            extra = "".join(f", {n}" for n in names)
            return (f"[]({decl}) {{ rt::Print(rt::Stdout(), rt::Str(\" \"), rt::Str(\"\\n\"){extra}); "
                    f"return rt::NoneType{{}}; }}")
        if f.id == "exit" and self.inf.func_of(f.id, self.scope) is None:
            names = [f"v{i}_" for i in range(nargs)]
            decl = ", ".join(f"const auto& {n}" for n in names)
            arg = f"rt::ToInt({names[0]})" if names else ""
            return f"[]({decl}) {{ rt::Exit({arg}); }}"
        if f.id == "tuple" and self.inf.func_of(f.id, self.scope) is None:
            rt = unopt(ret_type) if ret_type is not None else None
            if isinstance(rt, TTuple):
                return "[](const auto& v_) { return v_; }"
            if isinstance(rt, TVTuple):
                et = self.ct(rt.elem, f, ": tuple の要素型")
                return f"[](const auto& v_) {{ return rt::VTupleOf<{et}>(rt::IterList(v_)); }}"
            raise CompileError("tuple を関数値として使うときの戻り値の型が決まりません", f.lineno)
        fi = self.inf.func_of(f.id, self.scope)
        if fi is not None:
            names = [f"a{i}_" for i in range(nargs)]
            decl = ", ".join(f"const auto& {n}" for n in names)
            args = [f"std::decay_t<decltype({name})>({name})" if self.borrows_parameter(fi, param) else name
                    for name, param in zip(names, fi.params)]
            args.extend(names[len(args):])
            return f"[&]({decl}) {{ return {self.fcname(fi)}({', '.join(args)}); }}"
        return f"[](const auto& v_) {{ return {self.BUILTIN_FN_CODE[f.id]}; }}"

    OP_FUNCS = {
        "operator.add": "OpAdd", "operator.sub": "OpSub", "operator.mul": "OpMul", "operator.truediv": "OpTrueDiv",
        "operator.floordiv": "OpFloorDiv", "operator.mod": "OpMod",
        "operator.and_": "OpAnd", "operator.or_": "OpOr", "operator.xor": "OpXor",
        "operator.lshift": "OpLShift", "operator.rshift": "OpRShift",
    }
    OP_COMPARE = {"operator.lt": "<", "operator.le": "<=", "operator.gt": ">", "operator.ge": ">=",
                  "operator.eq": "==", "operator.ne": "!="}

    def method_callable_code(self, f: ast.expr, nargs: int) -> str:
        """d.get、operator.add、operator.itemgetter(1) を、呼び出せる C++ の式にする。"""
        if isinstance(f, ast.Call):  # operator.itemgetter(i)
            t = self.inf.fn_arg_types.get(id(f))
            idx = self.cg(f.args[0])
            if isinstance(t, TTuple):
                k = self.inf.const_index(f.args[0])
                assert k is not None
                return f"[](const auto& x_) {{ return std::get<{k % len(t.elems)}>(x_); }}"
            if isinstance(t, TDict):
                return f"[=](const auto& x_) {{ return rt::At(x_, {idx}); }}"
            return f"[=](const auto& x_) {{ return rt::At(x_, {self.as_int(idx, self.type_of(f.args[0]))}); }}"
        path = self.inf.native_path(f, self.scope)
        if path in self.OP_FUNCS:
            return f"[](const auto& a_, const auto& b_) {{ return rt::{self.OP_FUNCS[path]}(a_, b_); }}"
        if path in self.OP_COMPARE:
            return f"[](const auto& a_, const auto& b_) {{ return (a_ {self.OP_COMPARE[path]} b_); }}"
        if path == "operator.neg":
            return "[](const auto& a_) { return -a_; }"
        if isinstance(f, ast.Attribute) and f.attr in ("index", "find", "rindex", "rfind", "count"):
            try:
                vt = unopt(self.type_of(f.value))
            except CompileError:
                vt = None
            if vt == STR:
                recv = self.cg(f.value)
                names = [f"a{i}_" for i in range(nargs)]
                decl = ", ".join(f"const rt::Str& {n}" for n in names)
                fn = {"index": "StrIndex", "find": "StrFind", "rindex": "StrRIndex",
                      "rfind": "StrRFind", "count": "StrCount"}[f.attr]
                if nargs == 1:
                    call = f"rt::{fn}({recv}, {names[0]}, std::nullopt, std::nullopt)"
                elif nargs == 2:
                    call = f"rt::{fn}({recv}, {names[0]}, {names[1]}, std::nullopt)"
                elif nargs == 3:
                    call = f"rt::{fn}({recv}, {names[0]}, {names[1]}, {names[2]})"
                else:
                    raise CompileError(f"str.{f.attr} を関数値として使うときの引数は 1〜3 個です", f.lineno)
                return f"[&]({decl}) {{ return {call}; }}"
        assert isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)
        base = self.cg(f.value)
        bt = self.type_of(f.value)
        if f.attr == "get" and isinstance(bt, TDict):
            return f"[&](const auto& k_) {{ return rt::Get({base}, k_, {self.ct(bt.val, f, ': dict の値')}()); }}"
        return f"[&](const auto& k_) {{ return rt::At({base}, k_); }}"

    def cg_collection(self, path: str, e: ast.Call, expected: Type | None) -> str:
        t = self.resolve_type(self.type_of(e), expected, e)
        name = path.split(".")[1]
        if name == "deque":
            et = self.ct(t.elem, e, ": deque の要素型") if isinstance(t, TDeque) else ""
            maxlen = next((k.value for k in e.keywords if k.arg == "maxlen"), e.args[1] if len(e.args) == 2 else None)
            ml = "-1"
            if maxlen is not None and not (isinstance(maxlen, ast.Constant) and maxlen.value is None):
                ml = self.as_int(self.cg(maxlen), self.type_of(maxlen))
            if e.args:
                src = e.args[0]
                if isinstance(t, TDeque) and isinstance(src, (ast.List, ast.ListComp)) and t.elem != BOTTOM:
                    return f"rt::DequeFrom<{et}>({self.cg(src, TList(t.elem))}, {ml})"  # リテラルは、deque の要素の型（広がった型、空のリテラルの型）で、最初から作る
                return f"rt::DequeFrom<{et}>({self.as_list_code(self.cg(src), self.type_of(src))}, {ml})"
            return f"rt::Deque<{et}>({ml})"
        if name == "defaultdict":
            if not e.args:
                return f"{self.ct(t, e, ': defaultdict')}()"  # no factory: a plain dict
            if isinstance(e.args[0], ast.Lambda):
                # 値の初期値を作る関数は、コピーで捕捉する（辞書が、作った関数の外へ渡されても安全にするため）
                return f"rt::WithFactory({self.ct(t, e, ': defaultdict')}(1), {self.callable_code(e.args[0], 0, '=', t.val)})"
            return f"{self.ct(t, e, ': defaultdict')}(1)"
        if name == "Counter":
            if e.args:
                src = e.args[0]
                if isinstance(self.type_of(src), TDict):
                    return f"rt::CounterFromDict({self.cg(src)})"
                return f"rt::CounterOf({self.as_list_code(self.cg(src), self.type_of(src))})"
            return f"{self.ct(t, e, ': Counter')}(2)"
        raise CompileError(f"collections.{name} は未対応です", e.lineno)

    def kw(self, e: ast.Call, name: str, default: str) -> str:
        for k in e.keywords:
            if k.arg == name:
                return self.cg(k.value)
        return default

    def as_list_code(self, code: str, t: Type) -> str:
        """反復できる値を list の式にする（list ならそのまま、set / dict / str は変換）。"""
        t = unopt(t)
        if isinstance(t, TClass):
            return self.class_iter_code(code, t)
        if t == BYTES:
            return f"rt::BytesToList({code})"
        if isinstance(t, TUnion):
            return f"rt::UnionToList<{self.ct(self.inf.as_list_type(t).elem, None)}>({code})"  # type: ignore[union-attr]
        return code if isinstance(t, TList) else f"rt::AsList({code})"

    def type_is_code(self, e: ast.Call) -> str:
        """type(x) is T: 静的に決まる型は、変換時に答えを決める。同じクラス名で、派生クラスがあるときと、ユニオン型は、実行時に調べる。"""
        raw = self.type_of(e.args[0])
        st = unopt(raw)
        kind, ref = self.inf.isinstance_specs(e.args[1], self.scope, e)[0]
        if isinstance(st, TUnion):
            body = self.union_arm_test(st, [(kind, ref)], True, isinstance(raw, TOpt))
        elif kind == "class":
            c = ref  # type: ignore[assignment]
            if not isinstance(st, TClass):
                body = "false"
            elif st.name == c.name and not c.children:
                body = "(x_ != nullptr)"
            elif st.name == c.name or is_subclass(c.name, st.name):
                body = f'(x_ != nullptr && x_->PyClassName() == rt::Str("{c.name}"))'
            else:
                body = "false"
        else:
            ok = {
                "int": st == INT, "bool": st == BOOL, "float": st == FLOAT, "str": st == STR, "bytes": st == BYTES,
                "list": isinstance(st, TList) and not isinstance(st, TArray), "dict": isinstance(st, TDict) and not st.kind,
                "set": isinstance(st, TSet), "tuple": isinstance(st, (TTuple, TVTuple)), "slice": st == LIBS.slice_type(),
            }[ref]  # type: ignore[index]
            body = "true" if ok else "false"
        if isinstance(raw, TOpt):
            body = f"(x_.has_value() && ({body}))" if body != "false" else "false"
        return f"([&](const auto& x_) {{ (void)x_; return {body}; }})({self.cg(e.args[0])})"

    def union_arm_test(self, st: TUnion, specs, exact: bool, opt: bool = False) -> str:
        """ユニオン型の値 x_ が、型の指定 specs に当たる arm にあるかの、C++ の式（arm の添字で調べる）。"""
        tests = self.inf.union_type_tests(st, specs, exact)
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
                        if exact and (arm.name == ref.name or is_subclass(ref.name, arm.name)):
                            if arm.name == ref.name and not ref.children:
                                matches.append(f"({obj} != nullptr)")
                            else:
                                matches.append(f'({obj} != nullptr && {obj}->PyClassName() == rt::Str("{ref.name}"))')
                        elif not exact and is_subclass(arm.name, ref.name):
                            matches.append(f"({obj} != nullptr)")
                        elif not exact and is_subclass(ref.name, arm.name):
                            matches.append(f"(std::dynamic_pointer_cast<{ref.name}>({obj}) != nullptr)")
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
        """isinstance(x, 型): 静的に決まる型は、変換時に答えを決める。クラスの継承と、ユニオン型は、実行時に調べる。"""
        raw = self.type_of(e.args[0])
        st = unopt(raw)
        checks: list[str] = []
        specs = self.inf.isinstance_specs(e.args[1], self.scope, e)
        if isinstance(st, TUnion):
            u = self.union_arm_test(st, specs, False, isinstance(raw, TOpt))
            if u != "false":
                checks.append(u)
            specs = []
        for kind, ref in specs:
            if kind == "class":
                c = ref  # type: ignore[assignment]
                if not isinstance(st, TClass):
                    continue
                if is_subclass(st.name, c.name):  # 基底クラスへの isinstance は、値があれば（null でなければ）真
                    checks.append("(x_ != nullptr)")
                elif is_subclass(c.name, st.name):  # 派生クラスかどうかは、実行時の型で決まる
                    checks.append(f"(std::dynamic_pointer_cast<{c.name}>(x_) != nullptr)")
                continue
            name = ref
            if isinstance(st, TUnion):
                u = self.union_arm_test(st, [(kind, ref)], False, isinstance(raw, TOpt))
                if u != "false":
                    checks.append(u)
                continue
            match = {
                "int": st in (INT, BOOL), "float": st == FLOAT, "str": st == STR, "bool": st == BOOL, "bytes": st == BYTES,
                "list": isinstance(st, TList), "dict": isinstance(st, TDict), "set": isinstance(st, TSet),
                "tuple": isinstance(st, (TTuple, TVTuple)), "slice": st == LIBS.slice_type(),
            }[name]
            if match:
                checks.append("true")
        body = " || ".join(checks) if checks else "false"
        if isinstance(raw, TOpt):  # Optional は、値があるときだけ
            body = f"(x_.has_value() && ({body}))" if checks else "false"
        code = self.cg(e.args[0])
        return f"([&](const auto& x_) {{ (void)x_; return {body}; }})({code})"

    def cg_builtin(self, e: ast.Call, name: str, as_stmt: bool, expected: Type | None = None) -> str:
        a = e.args
        cgv = lambda x, exp=None: self.cgv(x, exp, name)  # noqa: E731
        conv = self.inf.dunder_calls.get(id(e))
        if conv is not None and name in ("max", "min"):  # ユニオン型の値を含む 3 個以上の引数: 2 引数の入れ子として出力する
            return self.cg(conv)
        if conv is not None and name in ("int", "float"):  # クラスの __int__、__float__
            call = self.cg(conv)
            return f"static_cast<double>({call})" if name == "float" else call
        if name == "callable":
            r = "true" if self.inf.callable_results.get(id(e)) else "false"
            if self.inf.is_pure_ref(a[0]) or isinstance(a[0], ast.Name):
                return r
            return f"(static_cast<void>({self.cg(a[0])}), {r})"
        if name == "type":
            return self.class_ref_value(self.cg(a[0]), self.type_of(a[0]), e)
        if name == "next" and isinstance(a[0], ast.GeneratorExp):
            return self.first_of_generator(e)
        if name == "dict" and a and isinstance(self.type_v(a[0]), TList) and not isinstance(self.type_v(a[0]), TDict):
            d = self.ct(self.type_of(e), e, ": dict(ペアの並び)")
            return f"rt::DictFromPairs<{d}>({cgv(a[0])})"
        if name == "isinstance":
            return self.isinstance_code(e)
        if name == "__type_is":
            return self.type_is_code(e)
        if name == "__nn":
            return self.unwrap(self.cg(a[0]), "TypeError", "'NoneType' object cannot be used here")
        if name == "set":
            if not a:
                t = self.resolve_type(self.type_of(e), expected, e)
                return f"{self.ct(t, e, ': 空の set()')}()"
            return f"rt::SetOf({self.as_list_code(cgv(a[0]), self.type_v(a[0]))})"
        if name == "frozenset":
            if not a:
                t = self.resolve_type(self.type_of(e), expected, e)
                return f"{self.ct(t, e, ': 空の frozenset()')}()"
            return f"rt::FrozenSetOf({self.as_list_code(cgv(a[0]), self.type_v(a[0]))})"
        if name == "dict":
            if a:
                return f"rt::PlainCopy({cgv(a[0])})"
            t = self.resolve_type(self.type_of(e), expected, e)
            return f"{self.ct(t, e, ': 空の dict()')}()"
        if name == "print":
            sep = self.kw(e, "sep", 'rt::Str(" ")')
            end = self.kw(e, "end", 'rt::Str("\\n")')
            stderr = any(k.arg == "file" and self.inf.native_path(k.value, self.scope) == "sys.stderr"
                         for k in e.keywords)
            # file=ファイルオブジェクトは、キーワード引数の順に評価する（sys.stdout、sys.stderr は、型も値も持たない）
            kws = [k for k in e.keywords if k.arg != "file" or self.inf.native_path(k.value, self.scope) is None]
            exprs = [x.value if isinstance(x, ast.Starred) else x for x in a] + [k.value for k in kws]
            starred = [isinstance(x, ast.Starred) for x in a]
            codes = []
            for x, st in zip(a, starred):
                if st:
                    inner = x.value  # type: ignore[attr-defined]
                    spread = self.cg(inner)
                    if isinstance(self.type_of(inner), TOpt):
                        spread = self.unwrap(spread, "TypeError", "print() argument after * must be an iterable, not NoneType")
                    codes.append(f"rt::Spread({self.as_list_code(spread, self.type_of(inner))})")
                else:
                    codes.append(self.cg(x))
            # sep / end は引数のあとに評価される（Python と同じ）
            kwcodes = [self.cg(k.value) for k in kws]

            def build(cs: list[str]) -> str:
                n = len(a)
                kwmap = {k.arg: c for k, c in zip(kws, cs[n:])}
                s = kwmap.get("sep", 'rt::Str(" ")')
                en = kwmap.get("end", 'rt::Str("\\n")')
                fn = "rt::PrintSpread" if any(starred) else "rt::Print"
                target = ("rt::OriginalStderr()" if stderr else "rt::Stdout()")
                if "file" in kwmap:
                    target = f"rt::PrintStream(rt::TextStreamOf({kwmap['file']}))"
                args = f"{s}, {en}" + "".join(", " + c for c in cs[:n])
                if "flush" in kwmap:
                    flush = kwmap["flush"]
                    inner = f"([&](const auto& output) {{ {fn}(output, {args}); " \
                            f"rt::StreamFlushIf(output, rt::Truth({flush})); }})({target})"
                else:
                    inner = f"{fn}({target}, {args})"
                return inner if as_stmt else f"({inner}, rt::NoneType())"

            return self.ordered(exprs, codes + kwcodes, build)
        if name == "input":
            if a:  # プロンプトを、標準出力へ書いてから、1 行読む
                return f"rt::Input(rt::ToStr({self.cg(a[0])}))"
            return "rt::Input()"
        if name == "pow":
            if len(a) == 3:
                return self.ordered(
                    list(a), [self.as_int(cgv(x), self.type_v(x)) for x in a],
                    lambda c: f"rt::PowMod({', '.join(c)})")
            lt, rt = self.type_v(a[0]), self.type_v(a[1])
            both_int = is_intlike(lt) and is_intlike(rt)

            def build_pow(c: list[str]) -> str:
                if both_int and self.type_of(e) != FLOAT:
                    return f"rt::IntPow((rt::Int)({c[0]}), (rt::Int)({c[1]}))"
                return f"rt::FloatPow({self.as_double(c[0])}, {self.as_double(c[1])})"

            return self.ordered(list(a), [cgv(x) for x in a], build_pow)
        if name in ("int", "float") and len(a) == 1 and (name, self.type_v(a[0])) in LIBS.unaries:  # int(Decimal) など
            return LIBS.emit_unary(name, cgv(a[0]), self.type_v(a[0]))
        if name == "int":
            base = self.inf.int_base_arg(e)
            if base is not None:
                return self.ordered([a[0], base], [cgv(a[0]), self.as_int(cgv(base), self.type_v(base))],
                                    lambda c: f"rt::ToIntBase({c[0]}, {c[1]})")
            return f"rt::ToInt({cgv(a[0])})"
        if name == "float":
            return f"rt::ToFloat({cgv(a[0])})"
        if name == "str":
            arg = a[0] if a else next(k.value for k in e.keywords if k.arg == "object")
            return f"rt::Str(rt::ToStr({self.cg(arg)}))"
        if name == "format":
            if len(a) == 1:
                return f"rt::Str(rt::ToStr({self.cg(a[0])}))"
            return self.ordered(list(a), [self.cg(x) for x in a], lambda c: f"rt::Format({c[0]}, {c[1]})")
        if name in ("bin", "oct", "hex"):
            base = {"bin": 2, "oct": 8, "hex": 16}[name]
            return f'rt::ToBase({self.as_int(cgv(a[0]), self.type_v(a[0]))}, {base}, "")'
        if name == "ord":
            return f"rt::Ord({cgv(a[0])})"
        if name == "chr":
            return f"rt::Chr({self.as_int(cgv(a[0]), self.type_v(a[0]))})"
        if name == "repr":
            return f"rt::Str(rt::Repr({self.cg(a[0])}))"
        if name == "slice":
            return LIBS.emit_call(self, LIBS.funcs["slice"], e, expected=None)
        if name == "open":
            return LIBS.emit_call(self, LIBS.funcs["open"], e, expected=None)
        if name == "ascii":
            return f"rt::Str(rt::Ascii(rt::Str(rt::Repr({self.cg(a[0])}))))"
        if name == "bool":
            if self.type_v(a[0]) == MEMORYVIEW:
                return f"(rt::MemoryViewLen({cgv(a[0])}) != 0)"
            if isinstance(self.type_of(a[0]), TClass):
                return self.class_truth(self.cg(a[0]), self.type_of(a[0]))
            return f"rt::Truth({self.cg(a[0])})"
        if name == "len":
            if self.type_v(a[0]) == MEMORYVIEW:
                return f"rt::MemoryViewLen({cgv(a[0])})"
            r = a[0]
            if isinstance(r, ast.Call) and isinstance(r.func, ast.Name) and r.func.id == "range" and 1 <= len(r.args) <= 3 \
                    and not r.keywords and not any(isinstance(x, ast.Starred) for x in r.args):
                # len(range(...)): 要素を並べずに、個数を計算する
                def full(c):
                    c = ["0", c[0], "1"] if len(c) == 1 else (c + ["1"] if len(c) == 2 else c)
                    return f"rt::RangeLen({', '.join(c)})"
                return self.ordered(list(r.args), [self.as_int(cgv(x), self.type_v(x)) for x in r.args], full)
            if isinstance(self.type_v(a[0]), TClass):
                return self.mcall(self.inf.dunder(self.type_v(a[0]), '__len__'), [self.obj_code(a[0], '__len__')])
            return f"rt::Len({cgv(a[0])})"
        if name == "abs":
            if ("abs", self.type_v(a[0])) in LIBS.unaries:
                return LIBS.emit_unary("abs", cgv(a[0]), self.type_v(a[0]))
            return f"rt::Abs({self.as_int(cgv(a[0]), self.type_v(a[0]))})"  # Fraction は、そのままのオーバーロード
        if name == "round":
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
            conv = (lambda x: self.as_int(cgv(x), self.type_v(x))) if ints else (lambda x: self.as_double(cgv(x)))
            return self.ordered(list(a), [conv(x) for x in a], lambda c: f"rt::DivMod({c[0]}, {c[1]})")
        if name in ("min", "max"):
            if e.keywords and e.keywords[0].arg == "default":
                src = self.as_list_code(cgv(a[0]), self.type_v(a[0]))
                et = self.ct(self.type_of(e), e, f": {name} の値")
                return f"rt::{name.capitalize()}Default<{et}>({src}, ({et})({cgv(e.keywords[0].value)}))"
            if e.keywords:
                src = self.as_list_code(cgv(a[0]), self.type_v(a[0]))
                return f"rt::{name.capitalize()}By({src}, {self.callable_code(e.keywords[0].value, 1)})"
            if len(a) == 2:
                at, bt = unopt(self.type_v(a[0])), unopt(self.type_v(a[1]))
                if {at, bt} == {INT, FLOAT}:
                    u = self.ct(self.type_of(e), e, f": {name} の値")
                    op = "<=" if name == "min" else ">="
                    return self.ordered(
                        list(a), [self.cg(x) for x in a],
                        lambda c: f"([&](const auto& x_, const auto& y_) {{ "
                                  f"return x_ {op} y_ ? {u}(x_) : {u}(y_); }})({c[0]}, {c[1]})")
            if len(a) == 1:
                return f"rt::{name.capitalize()}({self.as_list_code(cgv(a[0]), self.type_v(a[0]))})"
            return self.ordered(list(a), [cgv(x) for x in a], lambda c: f"rt::{name.capitalize()}({', '.join(c)})")
        if name == "sum":
            start = a[1] if len(a) == 2 else next((k.value for k in e.keywords if k.arg == "start"), None)
            lv = self.inf.as_list_type(self.type_v(a[0]))
            if lv is not None and isinstance(lv.elem, TUnion):  # list[ユニオン型] の合計
                R = self.ct(self.type_of(e), e, ": sum の値")
                s0 = cgv(start, self.type_of(start)) if start is not None else "rt::Int(INT64_C(0))"
                return f"rt::SumUnion<{R}>({self.as_list_code(cgv(a[0]), self.type_v(a[0]))}, {s0})"
            if start is not None:
                acc = self.ct(self.type_of(e), e, ": sum の値")
                return (f"rt::SumStart<{acc}>({self.as_list_code(cgv(a[0]), self.type_v(a[0]))}, "
                        f"({acc})({cgv(start, self.type_of(e))}))")
            return f"rt::Sum<{ctype(self.type_of(e))}>({self.as_list_code(cgv(a[0]), self.type_v(a[0]))})"
        if name == "sorted":
            src = a[0]
            code = self.as_list_code(cgv(src), self.type_v(src))
            key = next((k.value for k in e.keywords if k.arg == "key"), None)
            if key is not None and self.inf.is_cmp_key(key, self.scope):
                return f"rt::SortedCmp({code}, {self.callable_code(key.args[0], 2)}, {self.kw(e, 'reverse', 'false')})"  # type: ignore[attr-defined]
            if key is not None and not (isinstance(key, ast.Constant) and key.value is None):
                return f"rt::SortedBy({code}, {self.callable_code(key, 1)}, {self.kw(e, 'reverse', 'false')})"
            return f"rt::Sorted({code}, {self.kw(e, 'reverse', 'false')})"
        if name == "reversed":
            if self.type_v(a[0]) == STR:
                return f"rt::Reversed(rt::AsList({cgv(a[0])}))"
            if isinstance(self.type_v(a[0]), (TTuple, TVTuple)):
                return f"rt::Reversed(rt::AsList({cgv(a[0])}))"
            return f"rt::Reversed({cgv(a[0])})"
        if name == "hash":
            return f"rt::HashOf({self.cg(a[0])})"
        if name == "iter":
            if len(a) == 2:
                et = self.type_of(e).elem
                return (f"rt::IterUntil<{self.ct(et, e, ': iter')}>("
                        f"{self.callable_code(a[0], 0)}, {self.cg(a[1], et)})")
            if isinstance(self.type_v(a[0]), TIter):
                return cgv(a[0])
            return f"rt::IterOf({self.as_list_code(cgv(a[0]), self.type_v(a[0]))})"
        if name == "next":
            if len(a) == 1:
                return f"rt::Next({self.cg(a[0])})"
            et = self.ct(self.type_of(e), e, ": next の値")
            return self.ordered(list(a), [self.cg(a[0]), self.cg(a[1], self.type_of(e))],
                                lambda c: f"rt::NextOrAs<{et}>({c[0]}, {c[1]})")
        if name == "tuple":
            t = self.resolve_type(self.type_of(e), expected, e)
            if not a:
                return f"{self.ct(t, e, ': 空の tuple()')}()"
            if isinstance(self.type_v(a[0]), TVTuple):
                return cgv(a[0])
            src = self.as_list_code(cgv(a[0]), self.type_v(a[0]))
            lv = self.inf.as_list_type(unopt(self.type_v(a[0])))
            if isinstance(t.elem, TUnion) and lv is not None and not isinstance(lv.elem, TUnion) and lv.elem != t.elem:  # type: ignore[attr-defined]
                src = f"rt::ToUnionList<{self.ct(t.elem, e, ': tuple の要素型')}>({src})"  # 要素が、ユニオン型の arm の list: 要素ごとに、ユニオン型にする  # type: ignore[attr-defined]
            return f"rt::VTupleOf<{self.ct(t.elem, e, ': tuple の要素型')}>({src})"  # type: ignore[attr-defined]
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

            return self.ordered(list(a), [b_arg(x) for x in a], lambda c: f"rt::BytesOf({', '.join(c)})")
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

            return self.ordered(list(a), [ba_arg(x) for x in a], lambda c: f"rt::ByteArrayOf({', '.join(c)})")
        if name == "list":
            if isinstance(self.type_v(a[0]), TList):
                # 新しく作る式（ジェネレータ式、内包表記）には、代入先の型を渡す（要素の list の要素の型が、代入先で広がるとき、最初から、その型で作る）
                exp = expected if isinstance(expected, TList) and isinstance(a[0], (ast.GeneratorExp, ast.ListComp)) else None
                fresh_range = (isinstance(a[0], ast.Call) and isinstance(a[0].func, ast.Name)
                               and a[0].func.id == "range" and 1 <= len(a[0].args) <= 3
                               and not a[0].keywords and not any(isinstance(x, ast.Starred) for x in a[0].args))
                source = cgv(a[0], exp)
                code = source if fresh_range else f"rt::ListOf({source})"
                src_elem = self.inf.as_list_type(unopt(self.type_v(a[0]))).elem  # type: ignore[union-attr]
                if exp is None and isinstance(expected, TList) and is_complete(expected) and expected.elem != src_elem and (
                        isinstance(expected.elem, TOpt) and expected.elem.inner == src_elem or (expected.elem, src_elem) == (FLOAT, INT)):
                    code = f"rt::ConvertList<{self.ct(expected.elem, e, ': list の要素型')}>({code})"  # list(...) は、新しい list（コピー）なので、期待される要素の型へ、変換して返せる
                return code
            if isinstance(self.type_v(a[0]), TUnion):
                return self.as_list_code(cgv(a[0]), self.type_v(a[0]))
            if isinstance(self.type_v(a[0]), TIter):
                code = f"rt::AsList({cgv(a[0])})"
                src_elem = self.inf.as_list_type(unopt(self.type_v(a[0]))).elem  # type: ignore[union-attr]
                if isinstance(expected, TList) and is_complete(expected) and expected.elem != src_elem and (
                        isinstance(expected.elem, TOpt) and expected.elem.inner == src_elem or (expected.elem, src_elem) == (FLOAT, INT)):
                    code = f"rt::ConvertList<{self.ct(expected.elem, e, ': list の要素型')}>({code})"  # list(...) builds a new list, so its elements can be converted to the expected element type
                return code
            return f"rt::AsList({cgv(a[0])})"
        if name == "range":
            args = [self.as_int(cgv(x), self.type_v(x)) for x in a]
            if len(args) == 1:
                args = ["0", args[0], "1"]
            elif len(args) == 2:
                args.append("1")
            return f"rt::RangeList({', '.join(args)})"
        if name in ("zip", "enumerate") and isinstance(self.type_of(e), TIter):
            # イテレータを含むときは、逐次に取り出すイテレータにする（無限のジェネレータでも終わる）
            def as_iter(x: ast.expr) -> str:
                t = self.type_v(x)
                return cgv(x) if isinstance(t, TIter) else f"rt::IterOf({self.as_list_code(cgv(x), t)})"
            if name == "zip":
                return self.ordered(list(a), [as_iter(x) for x in a], lambda c: f"rt::ZipIter({', '.join(c)})")
            start = self.as_int(cgv(a[1]), self.type_v(a[1])) if len(a) == 2 else "0"
            return f"rt::EnumerateIter({as_iter(a[0])}, {start})"
        if name == "zip":
            return self.ordered(list(a), [self.as_list_code(cgv(x), self.type_v(x)) for x in a],
                                lambda c: f"rt::ZipList({', '.join(c)})")
        if name == "enumerate":
            start = self.as_int(cgv(a[1]), self.type_v(a[1])) if len(a) == 2 else "0"
            return f"rt::EnumerateList({self.as_list_code(cgv(a[0]), self.type_v(a[0]))}, {start})"
        if name in ("any", "all") and isinstance(a[0], ast.GeneratorExp):
            return self.short_circuit(a[0], name == "any")
        if name == "any":
            return f"rt::Any({self.as_list_code(cgv(a[0]), self.type_v(a[0]))})"
        if name == "all":
            return f"rt::All({self.as_list_code(cgv(a[0]), self.type_v(a[0]))})"
        if name == "map":
            has_iter = any(isinstance(unopt(self.type_v(x)), TIter) for x in a[1:])
            srcs = [cgv(x) if isinstance(unopt(self.type_v(x)), TIter)
                    else self.as_list_code(cgv(x), self.type_v(x)) for x in a[1:]]
            rt = self.inf.as_list_type(unopt(self.type_v(e)))
            fn = self.callable_code(a[0], len(srcs), ret_type=rt.elem if rt is not None else None)
            def build_map(c: list[str]) -> str:
                if len(srcs) == 1:
                    return f"rt::MapIter({c[1]}, {c[0]})"
                args = [f"rt::MapInput({x})" for x in c[1:]] if has_iter else c[1:]
                return f"rt::MapIterN({c[0]}, {', '.join(args)})"
            if need_order(list(a), self.inf.expr_types):
                names = [self.new_tmp("map") for _ in a]
                decls = " ".join(f"auto {n} = {c};" for n, c in zip(names, [fn, *srcs]))
                return f"([&]() {{ {decls} return {build_map(names)}; }})()"
            return build_map([fn, *srcs])
        if name == "filter":
            src = self.as_list_code(cgv(a[1]), self.type_v(a[1]))
            if isinstance(a[0], ast.Constant):
                return f"rt::FilterTruthyIter({src})"
            return f"rt::FilterIter({src}, {self.callable_code(a[0], 1)})"
        raise CompileError(f"組み込み関数 {name} は未対応です", e.lineno)

    @staticmethod
    def method_arg_expected(rt: Type, n: str, i: int) -> Type | None:
        """メソッドの i 番目の引数に期待される型（空リテラルの型の補完に使う）。"""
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
        if isinstance(rt, TSet) and n in ("add", "remove", "discard") and i == 0:
            return rt.elem
        if isinstance(rt, TQueue):
            if n in ("put", "put_nowait") and i == 0:
                return rt.elem
        if isinstance(rt, TDeque):
            if n in ("append", "appendleft", "index", "count", "remove") and i == 0:
                return rt.elem
            if n == "insert" and i == 1:
                return rt.elem
        if rt == STR and n == "join" and i == 0:
            return TList(STR)
        return None

    def cg_method(self, e: ast.Call, as_stmt: bool) -> str:
        f = e.func
        assert isinstance(f, ast.Attribute)
        if self.inf.is_dict_fromkeys(e, self.scope):  # dict.fromkeys(keys, value)
            d = self.ct(self.type_of(e), e, ": dict.fromkeys の結果")
            return self.ordered(list(e.args), [self.as_list_code(self.cg(e.args[0]), self.type_of(e.args[0])),
                                               self.cg(e.args[1], self.type_of(e).val)],  # type: ignore[attr-defined]
                                lambda c: f"rt::DictFromKeys<{d}>({c[0]}, {c[1]})")
        if (isinstance(f.value, ast.Name) and f.value.id == "int" and self.inf.var_of(f.value, self.scope) is None
                and f.attr in ("bit_length", "bit_count") and len(e.args) == 1):
            arg = e.args[0]
            fn = "BitLength" if f.attr == "bit_length" else "BitCount"
            return f"rt::{fn}({self.as_int(self.cg(arg), self.type_of(arg))})"
        code = self.cg_class_call(e, as_stmt)
        if code is not None:
            return code
        dunder = self.inf.dunder_calls.get(id(e))
        if dunder is not None:  # x.__repr__()、x.__add__(y) など: repr(x)、x + y などとして出力する
            return self.cg_call(dunder, as_stmt) if isinstance(dunder, ast.Call) else self.cg(dunder)
        rt = self.type_v(f.value)
        if isinstance(rt, TIter) and f.attr == "__next__":
            return f"rt::Next({self.recv_code(f)})"
        if rt == STR:
            return self.cg_str_method(e)
        if rt == BYTES:
            return self.cg_bytes_method(e)
        mspec = LIBS.methods.get((rt, f.attr))  # ライブラリの型のメソッド
        if mspec is not None:
            return LIBS.emit_call(self, mspec, e, receiver=f.value)
        n = f.attr
        a = e.args
        recv = self.recv_code(f, mutable=f.attr in STORING_METHODS)
        if not is_complete(rt):
            # 受け手の要素の型が未決定のまま（式の型は、変数と違い、あとから決まらない）なので、int と仮定される。
            # 値を保存するメソッドが、別の型の値を渡すと、C++ の型が食い違う
            for i, x in enumerate(a):
                want = self.method_arg_expected(rt, n, i)
                have = self.inf.expr_types.get(id(x))
                if want is not None and have is not None and is_complete(have) and not compatible(have, emitted(want)):
                    raise CompileError(
                        f"型が食い違っています: {n} の受け手の要素の型が決まらず（{emitted(want)} と仮定）、"
                        f"{have} の値を渡しています（受け手の変数に、先に要素を入れるか、型注釈を付けてください）", e.lineno)
        codes = [self.cg(x, self.method_arg_expected(rt, n, i)) for i, x in enumerate(a)]
        if n not in STORING_METHODS:
            codes = [self.unwrap(c, "TypeError", "'NoneType' object is not iterable")
                     if isinstance(self.type_of(x), TOpt) else c for c, x in zip(codes, a)]
        kwvals = [k.value for k in e.keywords if k.arg != "key"]
        kwcodes = [self.cg(v) for v in kwvals]
        na = len(a)
        return self.ordered(
            [f.value] + list(a) + kwvals, [recv] + codes + kwcodes,
            lambda c: self.method_code(e, rt, c[0], c[1:1 + na], c[1 + na:]))

    def method_code(self, e: ast.Call, rt: Type, recv: str, args: list[str], kwargs: list[str]) -> str:
        f = e.func
        assert isinstance(f, ast.Attribute)
        n = f.attr
        a = e.args
        kwmap = {k.arg: c for k, c in zip([k for k in e.keywords if k.arg != "key"], kwargs)}

        def int_arg(i: int) -> str:
            return self.as_int(args[i], self.type_of(a[i]))

        if is_intlike(rt) and n in ("bit_length", "bit_count"):
            return f"rt::{'BitLength' if n == 'bit_length' else 'BitCount'}({self.as_int(recv, rt)})"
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
                return f"rt::Pop({recv}, {int_arg(0)})" if a else f"rt::Pop({recv})"
            if n == "sort":
                key = next((k.value for k in e.keywords if k.arg == "key"), None)
                if key is not None and self.inf.is_cmp_key(key, self.scope):
                    return f"rt::SortCmp({recv}, {self.callable_code(key.args[0], 2)}, {kwmap.get('reverse', 'false')})"  # type: ignore[attr-defined]
                if key is not None and not (isinstance(key, ast.Constant) and key.value is None):
                    return f"rt::SortBy({recv}, {self.callable_code(key, 1)}, {kwmap.get('reverse', 'false')})"
                return f"rt::Sort({recv}, {kwmap.get('reverse', 'false')})"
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
                if len(a) == 1:
                    return f"rt::IndexOf({recv}, {args[0]})"
                rng = [self.opt_bound(f"std::optional<rt::Int>({int_arg(i)})") for i in (1, 2) if i < len(a)]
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
            member = {"put": "Put", "put_nowait": "Put", "get": "Get", "get_nowait": "Get", "empty": "Empty", "qsize": "Qsize",
                      "full": "Full", "task_done": "TaskDone", "join": "Join"}[n]
            return f"{recv}.{member}({', '.join(args)})"
        if isinstance(rt, TDeque):
            names = {"append": "DequeAppend", "appendleft": "AppendLeft", "pop": "DequePop", "popleft": "PopLeft",
                     "clear": "DequeClear", "reverse": "DequeReverse", "copy": "DequeCopy", "count": "DequeCount",
                     "index": "Index", "remove": "DequeRemove"}
            if n in names:
                return f"rt::{names[n]}({', '.join([recv] + args)})"
            if n in ("extend", "extendleft"):
                src = self.as_list_code(args[0], self.type_of(a[0]))
                return f"rt::{'DequeExtend' if n == 'extend' else 'ExtendLeft'}({recv}, {src})"
            if n == "rotate":
                return f"rt::Rotate({recv}, {int_arg(0) if a else '1'})"
            if n == "insert":
                return f"rt::DequeInsert({recv}, {int_arg(0)}, {args[1]})"
        if isinstance(rt, TDict) and rt.kind == "counter" and n in (
                "most_common", "elements", "update", "subtract", "total"):
            if n == "most_common":
                return f"rt::MostCommon({recv}, {int_arg(0) if a else '-1'})"
            if n == "elements":
                return f"rt::Elements({recv})"
            if n == "total":
                return f"rt::Total({recv})"
            arg_t = self.type_of(a[0])
            src = args[0] if isinstance(arg_t, TDict) else self.as_list_code(args[0], arg_t)
            return f"rt::{'CounterUpdate' if n == 'update' else 'CounterSubtract'}({recv}, {src})"
        if isinstance(rt, TDict):
            default_none = len(a) == 2 and isinstance(a[1], ast.Constant) and a[1].value is None and isinstance(self.type_of(e), TOpt)
            if n == "get":
                if len(a) == 1 or default_none:  # 既定値が None（結果が Optional）: キーがなければ、None
                    return f"rt::GetOpt<{self.ct(self.type_of(e), e, ': dict.get の値')}>({recv}, {args[0]})"
                return f"rt::Get({recv}, {args[0]}, {args[1]})"
            if n == "pop":
                if default_none:
                    return f"rt::PopOpt<{self.ct(self.type_of(e), e, ': dict.pop の値')}>({recv}, {args[0]})"
                return (f"rt::DictPop({recv}, {args[0]}, {args[1]})" if len(a) == 2
                        else f"rt::DictPop({recv}, {args[0]})")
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
                fn = {"add": "SetAdd", "remove": "SetRemove", "discard": "Discard"}[n]
                return f"rt::{fn}({recv}, {args[0]})"
            if n in ("pop", "clear", "copy"):
                fn = {"pop": "SetPop", "clear": "SetClear", "copy": "SetCopy"}[n]
                return f"rt::{fn}({recv})"
            def as_set(i: int) -> str:  # set 以外の反復できる値は、set にして渡す
                t = self.type_of(a[i])
                return args[i] if isinstance(t, TSet) else f"rt::SetOf({self.as_list_code(args[i], t)})"

            if n == "update":
                calls = [f"rt::SetUpdate({recv}, rt::AsList({args[i]}))" for i in range(len(a))]
                return calls[0] if len(calls) == 1 else "(" + ", ".join(calls) + ")"
            if n in ("difference_update", "intersection_update", "symmetric_difference_update"):
                fn = {"difference_update": "DifferenceUpdate", "intersection_update": "IntersectionUpdate",
                      "symmetric_difference_update": "SymmetricDifferenceUpdate"}[n]
                calls = [f"rt::{fn}({recv}, {as_set(i)})" for i in range(len(a))]
                return calls[0] if len(calls) == 1 else "(" + ", ".join(calls) + ")"
            if n in ("union", "intersection", "difference", "symmetric_difference"):
                fn = n.capitalize() if n != "symmetric_difference" else "SymmetricDifference"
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
        raise CompileError(f"{rt} のメソッド {n} は未対応です", e.lineno)
