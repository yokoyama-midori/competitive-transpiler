"""Optional（None も取り得る値）の扱い。

- 型推論は、None と値の型の合成を Optional にする（types.py の join）。Optional の値は、計算、比較、添字、
  メソッドの呼び出しなどで使うとき、その場で値を取り出し、None なら CPython と同じ TypeError / AttributeError で終了する。
- `x is not None` のあとで x を使う書き方は、構文木を書き換えて `__nn(x)`（None でないことが分かっている取り出し）に
  する。これで、`[v for v in xs if v is not None]` の要素の型が、Optional でなく中身の型になる。
"""

from __future__ import annotations

import ast

from .types import (
    BOOL, FLOAT, INT, NONE, STR, TClass, TDeque, TDict, TList, TOpt, TQueue, TSet, TTuple, TVTuple, Type, unopt,
)

NN = "__nn"  # None でないことが分かっている値を取り出す、内部用の関数


# ---------------------------------------------------------------------------
# 構文木の書き換え

def _is_none(e: ast.expr) -> bool:
    return isinstance(e, ast.Constant) and e.value is None


def _compare_names(test: ast.expr, want_none: bool) -> set[str]:
    """test が真のとき、None でない（want_none=False）/ None である（want_none=True）ことが分かる名前。"""
    names: set[str] = set()
    if isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.left, ast.Name) \
            and _is_none(test.comparators[0]):
        op = test.ops[0]
        is_none_test = isinstance(op, (ast.Is, ast.Eq))
        is_not_none_test = isinstance(op, (ast.IsNot, ast.NotEq))
        if (want_none and is_none_test) or (not want_none and is_not_none_test):
            names.add(test.left.id)
    elif isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And) and not want_none:
        for v in test.values:
            names |= _compare_names(v, False)
    elif isinstance(test, ast.BoolOp) and isinstance(test.op, ast.Or) and want_none:
        for v in test.values:
            names |= _compare_names(v, True)
    elif isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        names |= _compare_names(test.operand, not want_none)
    return names


def non_none_names(test: ast.expr) -> set[str]:
    """test が真のとき、None でないと分かる名前。"""
    return _compare_names(test, False)


def non_none_names_if_false(test: ast.expr) -> set[str]:
    """test が偽のとき、None でないと分かる名前（`x is None` が偽、など）。"""
    return _compare_names(test, True)


def _stored_names(nodes: list[ast.AST]) -> set[str]:
    out: set[str] = set()
    for n in nodes:
        for x in ast.walk(n):
            if isinstance(x, ast.Name) and isinstance(x.ctx, (ast.Store, ast.Del)):
                out.add(x.id)
            elif isinstance(x, (ast.Global, ast.Nonlocal)):
                out.update(x.names)
    return out


class _Wrap(ast.NodeTransformer):
    """names の読み出しを __nn(名前) に包む（関数や lambda の中は、あとで実行されるので包まない）。"""

    def __init__(self, names: set[str]) -> None:
        self.names = names

    def visit_Name(self, node: ast.Name) -> ast.AST:
        if node.id in self.names and isinstance(node.ctx, ast.Load):
            call = ast.Call(func=ast.Name(id=NN, ctx=ast.Load()), args=[node], keywords=[])
            return ast.copy_location(ast.fix_missing_locations(call), node)
        return node

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.AST:
        return node

    def visit_Lambda(self, node: ast.Lambda) -> ast.AST:
        return node


def _wrap_list(stmts: list, names: set[str]) -> list:
    names = names - _stored_names(stmts)  # 途中で代入し直す名前は、絞り込まない
    if not names:
        return stmts
    w = _Wrap(names)
    return [w.visit(s) for s in stmts]


class Narrow(ast.NodeTransformer):
    """`x is not None` と分かっている範囲の x を __nn(x) にする。"""

    def visit_If(self, node: ast.If) -> ast.AST:
        self.generic_visit(node)
        body_names = non_none_names(node.test)
        else_names = non_none_names_if_false(node.test)
        if body_names:
            node.body = _wrap_list(node.body, body_names)
        if else_names and node.orelse:
            node.orelse = _wrap_list(node.orelse, else_names)
        return node

    def visit_IfExp(self, node: ast.IfExp) -> ast.AST:
        self.generic_visit(node)
        body_names = non_none_names(node.test)
        else_names = non_none_names_if_false(node.test)
        if body_names:
            node.body = _Wrap(body_names).visit(node.body)
        if else_names:
            node.orelse = _Wrap(else_names).visit(node.orelse)
        return node

    def visit_BoolOp(self, node: ast.BoolOp) -> ast.AST:
        self.generic_visit(node)
        known: set[str] = set()
        values = list(node.values)
        for i, v in enumerate(values):
            if known:
                values[i] = _Wrap(known).visit(v)
            if isinstance(node.op, ast.And):
                known |= non_none_names(v)
            else:
                known |= non_none_names_if_false(v)
        node.values = values
        return node

    def _comp(self, node):
        self.generic_visit(node)
        known: set[str] = set()
        for g in node.generators:
            if known:
                g.iter = _Wrap(known).visit(g.iter)
            new_ifs = []
            for c in g.ifs:
                new_ifs.append(_Wrap(known).visit(c) if known else c)
                known = known | non_none_names(c)
            g.ifs = new_ifs
        if known:
            w = _Wrap(known)
            if isinstance(node, ast.DictComp):
                node.key, node.value = w.visit(node.key), w.visit(node.value)
            else:
                node.elt = w.visit(node.elt)
        return node

    visit_ListComp = _comp
    visit_SetComp = _comp
    visit_GeneratorExp = _comp
    visit_DictComp = _comp


def narrow_none_checks(tree: ast.Module) -> ast.Module:
    return ast.fix_missing_locations(Narrow().visit(tree))


# ---------------------------------------------------------------------------
# コード生成の補助

def pyname(t: Type) -> str:
    """型の Python での名前（TypeError のメッセージに使う）。"""
    t = unopt(t)
    if t == INT:
        return "int"
    if t == FLOAT:
        return "float"
    if t == BOOL:
        return "bool"
    if t == STR:
        return "str"
    if t == NONE:
        return "NoneType"
    if isinstance(t, TList):
        return "list"
    if isinstance(t, TDict):
        return "dict"
    if isinstance(t, TSet):
        return "set"
    if isinstance(t, (TTuple, TVTuple)):
        return "tuple"
    if isinstance(t, TDeque):
        return "collections.deque"
    if isinstance(t, TQueue):
        return "queue.Queue"
    if isinstance(t, TClass):
        return t.name
    return "object"


# 組み込み関数に None を渡したときの TypeError のメッセージ
BUILTIN_NONE_MESSAGES = {
    "len": "object of type 'NoneType' has no len()",
    "int": "int() argument must be a string, a bytes-like object or a real number, not 'NoneType'",
    "float": "float() argument must be a string or a real number, not 'NoneType'",
    "abs": "bad operand type for abs(): 'NoneType'",
    "range": "'NoneType' object cannot be interpreted as an integer",
    "chr": "'NoneType' object cannot be interpreted as an integer",
    "round": "type NoneType doesn't define __round__ method",
    "ord": "ord() expected string of length 1, but NoneType found",
}
ITERABLE_BUILTINS = {"sum", "min", "max", "sorted", "list", "set", "tuple", "any", "all", "enumerate", "zip",
                     "map", "filter", "reversed", "iter"}


class OptGen:
    """CodeGen に混ぜる、Optional のコード生成。"""

    def unwrap(self, code: str, exc: str, msg: str) -> str:
        from .codegen import cpp_str
        return f"rt::Unwrap({code}, {cpp_str(exc)}, {cpp_str(msg)})"

    def type_v(self, e: ast.expr) -> Type:
        """式の型。Optional は、None でない値として使うので、中身の型にする。"""
        return unopt(self.type_of(e))

    def cgv(self, e: ast.expr, expected=None, name: str | None = None) -> str:
        """式のコード。Optional なら、値を取り出す（None なら実行時エラー）。name は、組み込み関数の名前。"""
        code = self.cg(e, expected)
        if isinstance(self.type_of(e), TOpt):
            if name in BUILTIN_NONE_MESSAGES:
                return self.unwrap(code, "TypeError", BUILTIN_NONE_MESSAGES[name])
            if name in ITERABLE_BUILTINS:
                return self.unwrap(code, "TypeError", "'NoneType' object is not iterable")
            return self.unwrap(code, "TypeError", f"'NoneType' object cannot be used as a value in {name}()")
        return code

    def sub_base(self, e: ast.expr) -> str:
        """添字の対象のコード。None なら、TypeError にする。"""
        code = self.cg(e)
        if isinstance(self.type_of(e), TOpt):
            return self.unwrap(code, "TypeError", "'NoneType' object is not subscriptable")
        return code

    def recv_code(self, f: ast.Attribute, mutable: bool = False) -> str:
        """メソッドの呼び出しの受け手のコード。None なら、AttributeError にする。"""
        code = self.cg(f.value)
        if isinstance(self.type_of(f.value), TOpt):
            if mutable:
                from .codegen import cpp_str
                msg = f"'NoneType' object has no attribute '{f.attr}'"
                return f"rt::UnwrapRef({code}, {cpp_str('AttributeError')}, {cpp_str(msg)})"
            return self.unwrap(code, "AttributeError", f"'NoneType' object has no attribute '{f.attr}'")
        return code

    def opt_binop(self, sym: str, lc: str, lt0: Type, rc: str, rt0: Type, build) -> str:
        """二項演算。どちらかが Optional なら、None でないことを検査してから、build(左のコード, 右のコード) を作る。"""
        if not (isinstance(lt0, TOpt) or isinstance(rt0, TOpt)):
            return build(lc, rc)
        from .codegen import cpp_str
        a, b = self.new_tmp("o"), self.new_tmp("o")
        inner = build(f"rt::Val({a})", f"rt::Val({b})")
        return (f"([&]() {{ auto {a} = {lc}; auto {b} = {rc}; "
                f"rt::CheckBin({a}, {b}, {cpp_str(sym)}, {cpp_str(pyname(lt0))}, {cpp_str(pyname(rt0))}); "
                f"return {inner}; }})()")

    def opt_compare_code(self, op, a: str, at: Type, b: str, bt: Type) -> str | None:
        """Optional を含む比較。通常の経路（C++ の演算子）でよいときは None。"""
        from .codegen import cpp_str
        from .classes import SYMBOLS
        a_opt, b_opt = isinstance(at, TOpt), isinstance(bt, TOpt)
        if isinstance(op, (ast.Is, ast.IsNot, ast.Eq, ast.NotEq)):
            res = None
            if a_opt and bt == NONE:
                res = f"(!({a}).has_value())"
            elif b_opt and at == NONE:
                res = f"(!({b}).has_value())"
            if res is None:
                return None
            return res if isinstance(op, (ast.Is, ast.Eq)) else f"(!{res})"
        if isinstance(op, (ast.In, ast.NotIn)):
            if b_opt:
                b = self.unwrap(b, "TypeError", "argument of type 'NoneType' is not iterable")
                code = f"rt::In({a}, {b})"
                return code if isinstance(op, ast.In) else f"(!{code})"
            return None
        if isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE)):
            o1, o2 = self.new_tmp("o"), self.new_tmp("o")
            sym = SYMBOLS[type(op)]
            return (f"([&]() {{ auto {o1} = {a}; auto {o2} = {b}; "
                    f"rt::CheckCmp({o1}, {o2}, {cpp_str(sym)}, {cpp_str(pyname(at))}, {cpp_str(pyname(bt))}); "
                    f"return (rt::Val({o1}) {sym} rt::Val({o2})); }})()")
        return None
