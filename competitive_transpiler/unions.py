"""ユニオン型（型の違う値のどれかを取り得る値）の値を使う操作の、arm ごとの振り分け（型推論の側）。

操作（メソッド呼び出し、添字、`len`、演算など）の被演算子が、ユニオン型のとき、arm（取り得る型）ごとに、その arm の型の一時変数に
置き換えた、操作の複製を作り、arm ごとに、通常の型推論を行う（`UnionDispatch`）。複製は、別のノードなので、型の記録は、arm ごとに別になる。
コード生成は、実行時に、値のタグ（取り出した arm）を調べて、その arm の複製のコードへ振り分ける。

arm の型で、Python が確実に TypeError、AttributeError にする操作（スカラーの `len`、添字、メソッド、シーケンスとの演算）は、
その arm では、実行時にその例外を送出する。それ以外の理由で、arm の型推論が失敗したら、変換エラーにする（変換器が未対応の操作を、
Python の例外として扱わないため）。
"""

from __future__ import annotations

import ast
import copy
import re
from dataclasses import dataclass, field

from .errors import CompileError
from .inference_model import Var
from .libs.sys_lib import STREAM_SLOTS
from .types import (
    BOOL, BOTTOM, BYTES, FLOAT, INT, NONE, STR, TClass, TDeque, TDict, TList, TSet, TTuple, TUnion, TVTuple, Type, union_merge, unopt,
)

NUMBERS = (INT, FLOAT, BOOL)
LEN_LIKE = {"len"}
CONVERTERS = {"int", "float", "abs", "ord", "chr", "round"}  # 引数 1 個の、型で決まる組み込み関数
OP_SYMBOLS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.FloorDiv: "//", ast.Mod: "%", ast.Pow: "** or pow()",
              ast.BitAnd: "&", ast.BitOr: "|", ast.BitXor: "^", ast.LShift: "<<", ast.RShift: ">>", ast.MatMult: "@"}
NUMERIC_PERCENT = re.compile(r"%(?!%)(?:[-+ #0]*)(?:\d+|\*)?(?:\.(?:\d+|\*))?[diouxXeEfFgG]")


def py_type_name(t: Type) -> str:
    t = unopt(t)
    if t == INT:
        return "int"
    if t == FLOAT:
        return "float"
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


def py_type(t: Type):
    """型 t の値の、Python の実際の型（属性の有無を、Python 自身に尋ねるため）。対応しない型は None。"""
    import collections

    t = unopt(t)
    if t in (INT, FLOAT, BOOL, STR, BYTES):
        return {INT: int, FLOAT: float, BOOL: bool, STR: str, BYTES: bytes}[t]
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
    """Python の型 t の値が、属性 attr を持たない（Python が、AttributeError、TypeError にする）ことが、確かか。"""
    pt = py_type(t)
    return pt is not None and not hasattr(pt, attr)


def is_sequence(t: Type) -> bool:
    return t in (STR, BYTES) or isinstance(t, (TList, TTuple, TVTuple, TDict, TSet, TDeque))


class NestedAllError(Exception):
    """内側の振り分けで、すべての arm が、実行時の例外になる（外側の arm の、実行時の例外にする）。"""

    def __init__(self, error: tuple[str, str]) -> None:
        super().__init__(error[1])
        self.error = error


@dataclass
class Arm:
    type: Type
    name: str
    var: object  # Var
    expr: ast.expr | None = None
    error: tuple[str, str] | None = None  # (例外の名前, メッセージ): この arm では、実行時に送出する
    rtype: Type = BOTTOM


class UnionDispatch(ast.expr):
    """ユニオン型の被演算子を持つ操作 orig の、arm ごとの振り分け（`orig` と、その被演算子 `child`）。"""

    _fields = ()

    def __init__(self, orig: ast.expr, child: ast.expr, arms: list[Arm], rtype: Type, key: tuple[Type, ...]) -> None:
        super().__init__()
        self.orig, self.child, self.arms, self.rtype, self.key = orig, child, arms, rtype, key
        ast.copy_location(self, orig)


class UnionDispatchStmt(ast.stmt):
    """ユニオン型の値の添字への代入（`u[i] = v`、`u[i] += v`）の、arm ごとの振り分け。"""

    _fields = ()

    def __init__(self, orig: ast.stmt, child: ast.expr, arms: list[Arm], key: tuple[Type, ...]) -> None:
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
    """Infer に混ぜる、ユニオン型の振り分け（変数 union_seen、union_memo、union_keep、union_counter は、Infer.__init__ が作る）。"""

    # ------------------------------------------------------------ 被演算子の選び方
    def union_child(self, e: ast.expr, scope) -> ast.expr | None:
        """操作 e の被演算子のうち、ユニオン型のもの（最初の 1 つ）。なければ None。"""
        cands: list[ast.expr] = []
        if isinstance(e, ast.Call):
            f = e.func
            if isinstance(f, ast.Attribute) and self.native_path(f, scope) is None and not (  # type: ignore[attr-defined]
                    isinstance(f.value, ast.Name) and self.var_of(f.value, scope) is None):  # type: ignore[attr-defined]
                cands = [f.value]
            elif isinstance(f, ast.Name) and f.id in ("max", "min") and len(e.args) == 2 and not e.keywords \
                    and not any(isinstance(x, ast.Starred) for x in e.args) \
                    and self.var_of(f, scope) is None and f.id not in self.funcs:  # type: ignore[attr-defined]
                cands = list(e.args)
            elif isinstance(f, ast.Name) and f.id in (LEN_LIKE | CONVERTERS) and len(e.args) == 1 and not e.keywords \
                    and self.var_of(f, scope) is None and f.id not in self.funcs:  # type: ignore[attr-defined]
                cands = [e.args[0]]
        elif isinstance(e, ast.Subscript):
            cands = [e.value]
        elif isinstance(e, ast.Attribute) and isinstance(e.ctx, ast.Load) and self.native_path(e, scope) is None \
                and self.class_ref(e.value, scope) is None and not (  # type: ignore[attr-defined]
                    isinstance(e.value, ast.Name) and self.var_of(e.value, scope) is None):  # type: ignore[attr-defined]
            cands = [e.value]
        elif isinstance(e, ast.BinOp):
            cands = [e.left, e.right]
        elif isinstance(e, ast.UnaryOp) and not isinstance(e.op, ast.Not):
            cands = [e.operand]
        elif isinstance(e, ast.Compare) and len(e.ops) == 1 and isinstance(e.ops[0], (ast.Lt, ast.LtE, ast.Gt, ast.GtE)):
            cands = [e.left, e.comparators[0]]
        for c in cands:
            if isinstance(unopt(self.ty(c, scope)), TUnion):  # type: ignore[attr-defined]
                return c
        return None

    # ------------------------------------------------------------ arm ごとの型推論
    def union_dispatch(self, e: ast.expr, scope, as_stmt: bool) -> UnionDispatch | None:
        child = self.union_child(e, scope)
        if child is None:
            return None
        if scope.kind not in ("module", "func", "comp"):
            raise CompileError("ユニオン型の値の操作は、この範囲（lambda など）では未対応です", getattr(e, "lineno", None))
        ct = unopt(self.ty(child, scope))  # type: ignore[attr-defined]
        assert isinstance(ct, TUnion)
        old = self.union_memo.get(id(e))
        if old is not None and old[0] == ct.arms and old[1].child is child:
            ud = old[1]
        else:
            arms: list[Arm] = []
            for a in ct.arms:
                name = f"__u{self.union_counter}"
                self.union_counter += 1
                v = self.new_arm_var(scope, name, a)
                memo: dict = {}
                clone = copy.deepcopy(e, memo)
                clone = Replace(memo[id(child)], ast.copy_location(ast.Name(id=name, ctx=ast.Load()), child)).visit(clone)
                self.copy_webs(memo, clone)
                arms.append(Arm(a, name, v, clone))
            ud = UnionDispatch(e, child, arms, BOTTOM, ct.arms)
            self.union_memo[id(e)] = (ct.arms, ud)
            self.union_keep.append(ud)
        rtype: Type = BOTTOM
        self.union_depth = getattr(self, "union_depth", 0)
        for arm in ud.arms:
            arm.error = self.arm_error(e, child, arm.type, scope)  # Python が、確実に例外にする操作は、型推論の成否によらず、実行時の例外にする
            if arm.error is not None:
                arm.rtype = BOTTOM
                continue
            self.union_depth += 1
            try:
                arm.rtype = self.ty(arm.expr, scope, as_stmt)  # type: ignore[attr-defined,arg-type]
                if arm.rtype == BOTTOM and isinstance(arm.expr, ast.Subscript):
                    # An empty list's element type is assumed int; keep the
                    # arm in the result union instead of dropping it.
                    bt = unopt(self.tyv(arm.expr.value, scope))
                    if isinstance(bt, TList) and bt.elem == BOTTOM:
                        arm.rtype = INT
            except NestedAllError as ex:  # 内側の振り分けの、すべての arm が、実行時の例外: この arm も、その例外
                arm.error, arm.rtype = ex.error, BOTTOM
                continue
            finally:
                self.union_depth -= 1
            rtype = arm.rtype if rtype == BOTTOM else union_merge(rtype, arm.rtype)  # int と float は、float にそろえず、別の arm のまま
        if all(a.error is not None for a in ud.arms):
            if getattr(self, "union_depth", 0) > 0:
                raise NestedAllError(next(a.error for a in ud.arms if a.error))  # 外側の arm が、この例外になる
            raise CompileError(f"ユニオン型 {ct} の、どの arm でも、この操作は成り立ちません", getattr(e, "lineno", None))
        ud.rtype = rtype
        return ud

    def copy_webs(self, memo: dict, clone: ast.AST) -> None:
        """複製した名前に、元の名前と同じ変数（webs.py の分割後）を割り当てる。"""
        kept = {id(n) for n in ast.walk(clone)}  # 捨てた部分木の id は、あとで別の節に再利用されるので、残る節だけ
        for oid, cl in list(memo.items()):
            if isinstance(cl, ast.Name) and isinstance(oid, int) and id(cl) in kept:
                if oid in self.load_var:  # type: ignore[attr-defined]
                    self.load_var[id(cl)] = self.load_var[oid]  # type: ignore[attr-defined]
                if oid in self.store_var:  # type: ignore[attr-defined]
                    self.store_var[id(cl)] = self.store_var[oid]  # type: ignore[attr-defined]

    def new_arm_var(self, scope, name: str, t: Type):
        v = Var(name, "global" if scope.kind == "module" else "local")
        v.raw = t
        scope.vars[name] = v
        return v

    # ------------------------------------------------------------ Python が、確実にエラーにする操作
    def arm_error(self, e: ast.expr, child: ast.expr, a: Type, scope) -> tuple[str, str] | None:
        name = py_type_name(a)
        if isinstance(e, ast.Call):
            f = e.func
            if isinstance(f, ast.Attribute) and f.value is child and lacks(a, f.attr):
                return ("AttributeError", f"'{name}' object has no attribute '{f.attr}'")
            if isinstance(f, ast.Name) and f.id in ("max", "min") and len(e.args) == 2 and child in e.args:
                first, second = e.args
                other = second if first is child else first
                ot = unopt(self.ty(other, scope))  # type: ignore[attr-defined]
                if isinstance(ot, TUnion):
                    return None
                ft, st_ = (a, ot) if first is child else (ot, a)
                if (ft in NUMBERS and is_sequence(st_)) or (is_sequence(ft) and st_ in NUMBERS) or (
                        is_sequence(ft) and is_sequence(st_) and py_type_name(ft) != py_type_name(st_)):
                    sym = ">" if f.id == "max" else "<"  # max(a, b) は b > a、min(a, b) は b < a を調べる
                    return ("TypeError", f"'{sym}' not supported between instances of '{py_type_name(st_)}' and '{py_type_name(ft)}'")
            if isinstance(f, ast.Name) and f.id == "len" and lacks(a, "__len__"):
                return ("TypeError", f"object of type '{name}' has no len()")
            if isinstance(f, ast.Name) and f.id in CONVERTERS and e.args and e.args[0] is child:
                return self.converter_error(f.id, a, name)
        if isinstance(e, ast.Attribute) and e.value is child and self.lacks_attr(a, e.attr):
            return ("AttributeError", f"'{name}' object has no attribute '{e.attr}'")
        if isinstance(e, ast.Subscript) and e.value is child and lacks(a, "__getitem__"):
            return ("TypeError", f"'{name}' object is not subscriptable")
        if isinstance(e, ast.Compare):
            other = e.comparators[0] if e.left is child else e.left
            ot = unopt(self.ty(other, scope))  # type: ignore[attr-defined]
            if isinstance(ot, TUnion):
                return None
            lt, rt = (a, ot) if e.left is child else (ot, a)
            if (lt in NUMBERS and is_sequence(rt)) or (is_sequence(lt) and rt in NUMBERS) or (
                    is_sequence(lt) and is_sequence(rt) and py_type_name(lt) != py_type_name(rt)):
                sym = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}[type(e.ops[0])]
                return ("TypeError", f"'{sym}' not supported between instances of '{py_type_name(lt)}' and '{py_type_name(rt)}'")
        if isinstance(e, ast.UnaryOp) and is_sequence(a):
            sym = {ast.USub: "-", ast.UAdd: "+", ast.Invert: "~"}.get(type(e.op))
            if sym is not None:
                return ("TypeError", f"bad operand type for unary {sym}: '{name}'")
        if isinstance(e, ast.BinOp) and OP_SYMBOLS.get(type(e.op)):
            other = e.right if e.left is child else e.left
            ot = unopt(self.ty(other, scope))  # type: ignore[attr-defined]
            if isinstance(ot, TUnion):
                return None
            lt, rt = (a, ot) if e.left is child else (ot, a)
            if isinstance(e.op, ast.Mod) and isinstance(other, ast.Constant) and isinstance(other.value, str):
                # A literal format string: numeric conversions reject non-number arms at runtime.
                if (NUMERIC_PERCENT.search(other.value) and a not in NUMBERS
                        and not isinstance(unopt(a), (TTuple, TVTuple))):
                    return self.binop_error(e.op, lt, rt)
                return None
            return self.binop_error(e.op, lt, rt)
        return None

    def lacks_attr(self, a: Type, attr: str) -> bool:
        """arm の型 a の値が、属性 attr を持たないことが、確かか（基本の型は Python に尋ねる。クラスは、派生クラスを含めて調べる）。"""
        a = unopt(a)
        if isinstance(a, TClass):
            ci = self.classes[a.name]  # type: ignore[attr-defined]
            return not any(attr in c.fields or attr in c.props or attr in c.class_vars or attr in c.methods
                           or attr in c.statics or attr in c.classmethods
                           for c in [ci] + list(self.descendants(ci)))  # type: ignore[attr-defined]
        return lacks(a, attr)

    def converter_error(self, fn: str, a: Type, name: str) -> tuple[str, str] | None:
        """int、float、abs、ord、chr、round に、Python が確実に TypeError にする型の値を渡した場合。"""
        number = a in NUMBERS
        if fn == "ord" and a != STR:
            return ("TypeError", f"ord() expected string of length 1, but {name} found")
        if fn == "chr" and not (a in (INT, BOOL)):
            return ("TypeError", f"'{name}' object cannot be interpreted as an integer")
        if fn == "int" and not number and a not in (STR, BYTES):
            return ("TypeError", f"int() argument must be a string, a bytes-like object or a real number, not '{name}'")
        if fn == "float" and not number and a not in (STR, BYTES):
            return ("TypeError", f"float() argument must be a string or a real number, not '{name}'")
        if fn == "abs" and not number:
            return ("TypeError", f"bad operand type for abs(): '{name}'")
        if fn == "round" and not number:
            return ("TypeError", f"type {name} doesn't define __round__ method")
        return None

    def binop_error(self, op: ast.operator, lt: Type, rt: Type) -> tuple[str, str] | None:
        """基本の型（数、str、bytes、list、tuple、dict、set）の組で、Python が TypeError にするもの。"""
        if (lt in NUMBERS and rt in NUMBERS) or not (is_sequence(lt) or is_sequence(rt)):
            return None
        sym = OP_SYMBOLS[type(op)]
        ln, rn = py_type_name(lt), py_type_name(rt)
        seq_l, seq_r = is_sequence(lt), is_sequence(rt)

        def repeatable(x: Type) -> bool:
            return x in (STR, BYTES) or isinstance(x, (TList, TTuple, TVTuple))

        if isinstance(op, ast.Mult) and ((repeatable(lt) and rt in (INT, BOOL)) or (repeatable(rt) and lt in (INT, BOOL))):
            return None  # 繰り返し
        if isinstance(op, ast.Mod) and lt == STR:
            # % による書式: 書式が、実行時の値（リテラルでない）の str は、書式の指定を持たない場合の、TypeError として扱う
            return ("TypeError", "not all arguments converted during string formatting")
        if seq_l and seq_r and ln == rn:
            valid = {"str": (ast.Add, ast.Mod), "bytes": (ast.Add, ast.Mod), "list": (ast.Add,), "tuple": (ast.Add,),
                     "set": (ast.BitAnd, ast.BitOr, ast.BitXor, ast.Sub), "dict": (ast.BitOr,)}.get(ln, ())
            if isinstance(op, valid):
                return None  # 同じ種類の値の、Python が認める演算: 変換器が扱うか、未対応として、変換エラーにする
        if isinstance(op, ast.Add) and seq_l and rt in NUMBERS and repeatable(lt):
            return ("TypeError", f'can only concatenate {ln} (not "{rn}") to {ln}')
        if isinstance(op, ast.Mult) and seq_l and seq_r:
            return ("TypeError", f"can't multiply sequence by non-int of type '{rn}'")
        return ("TypeError", f"unsupported operand type(s) for {sym}: '{ln}' and '{rn}'")

    # ------------------------------------------------------------ 反復
    def union_list_type(self, t: TUnion) -> TList | None:
        """ユニオン型を反復したときの、要素の型（arm の要素の型の和）の list。反復できない arm は、数（実行時の TypeError）だけを許す。"""
        elem: Type = BOTTOM
        for a in t.arms:
            lv = self.as_list_type(a)  # type: ignore[attr-defined]
            if lv is None:
                if lacks(a, "__iter__"):
                    continue  # 反復できない型（数など）: 実行時の TypeError
                return None
            elem = lv.elem if elem == BOTTOM else union_merge(elem, lv.elem)
        return None if elem == BOTTOM and all(lacks(a, "__iter__") for a in t.arms) else TList(elem)

    # ------------------------------------------------------------ 添字への代入
    def union_store_child(self, s: ast.stmt, scope) -> ast.expr | None:
        if isinstance(s, ast.Assign) and any(isinstance(t, (ast.Tuple, ast.List)) for t in s.targets) \
                and isinstance(unopt(self.ty(s.value, scope)), TUnion):  # type: ignore[attr-defined]
            return s.value  # `a, b = x`: 右辺が、ユニオン型の値
        stack = list(s.targets if isinstance(s, ast.Assign) else [s.target] if isinstance(s, ast.AugAssign) else [])
        while stack:
            tg = stack.pop(0)
            if isinstance(tg, (ast.Tuple, ast.List)):
                stack = list(tg.elts) + stack
            elif isinstance(tg, ast.Starred):
                stack.insert(0, tg.value)
            elif isinstance(tg, ast.Attribute) and self.native_path(tg, scope) in STREAM_SLOTS:
                continue
            elif isinstance(tg, (ast.Subscript, ast.Attribute)) and isinstance(unopt(self.ty(tg.value, scope)), TUnion) \
                    and not (isinstance(tg, ast.Attribute) and self.class_ref(tg.value, scope) is not None):  # type: ignore[attr-defined]
                return tg.value
        return None

    def unpack_error(self, s: ast.stmt, child: ast.expr, a: Type) -> tuple[str, str] | None:
        """`a, b = x` の x の arm が a のとき、Python が確実に例外にする場合。"""
        if not (isinstance(s, ast.Assign) and s.value is child):
            return None
        tg = next(t for t in s.targets if isinstance(t, (ast.Tuple, ast.List)))
        n = len(tg.elts)
        star = any(isinstance(e, ast.Starred) for e in tg.elts)
        a = unopt(a)
        if lacks(a, "__iter__"):
            return ("TypeError", f"cannot unpack non-iterable {py_type_name(a)} object")
        if isinstance(a, TTuple):
            m = len(a.elems)
            if star and m < n - 1:
                return ("ValueError", f"not enough values to unpack (expected at least {n - 1}, got {m})")
            if not star and m > n:
                return ("ValueError", f"too many values to unpack (expected {n})")
            if not star and m < n:
                return ("ValueError", f"not enough values to unpack (expected {n}, got {m})")
        return None

    def store_attr(self, s: ast.stmt, child: ast.expr) -> str | None:
        """文 s の代入先のうち、child への属性の代入なら、その属性名。"""
        stack = list(s.targets if isinstance(s, ast.Assign) else [s.target] if isinstance(s, ast.AugAssign) else [])
        while stack:
            tg = stack.pop(0)
            if isinstance(tg, (ast.Tuple, ast.List)):
                stack = list(tg.elts) + stack
            elif isinstance(tg, ast.Starred):
                stack.insert(0, tg.value)
            elif isinstance(tg, ast.Attribute) and tg.value is child:
                return tg.attr
        return None

    def union_store_dispatch(self, s: ast.stmt, scope) -> UnionDispatchStmt | None:
        child = self.union_store_child(s, scope)
        if child is None:
            return None
        if scope.kind not in ("module", "func", "comp"):
            raise CompileError("ユニオン型の値の操作は、この範囲（lambda など）では未対応です", getattr(s, "lineno", None))
        ct = unopt(self.ty(child, scope))  # type: ignore[attr-defined]
        assert isinstance(ct, TUnion)
        old = self.union_memo.get(id(s))
        if old is not None and old[0] == ct.arms and old[1].child is child:
            ud = old[1]
        else:
            arms: list[Arm] = []
            for a in ct.arms:
                name = f"__u{self.union_counter}"
                self.union_counter += 1
                v = self.new_arm_var(scope, name, a)
                memo: dict = {}
                clone = copy.deepcopy(s, memo)
                clone = Replace(memo[id(child)], ast.copy_location(ast.Name(id=name, ctx=ast.Load()), child)).visit(clone)
                self.copy_webs(memo, clone)
                arms.append(Arm(a, name, v, clone))  # type: ignore[arg-type]
            ud = UnionDispatchStmt(s, child, arms, ct.arms)
            self.union_memo[id(s)] = (ct.arms, ud)
            self.union_keep.append(ud)
        for arm in ud.arms:
            arm.error = self.unpack_error(s, ud.child, arm.type)
            if arm.error is not None:
                continue
            try:
                self.stmt(arm.expr, scope)  # type: ignore[attr-defined,arg-type]
            except CompileError:
                attr = self.store_attr(s, ud.child)
                if attr is not None and self.lacks_attr(arm.type, attr) and not isinstance(unopt(arm.type), TClass):
                    arm.error = ("AttributeError", f"'{py_type_name(arm.type)}' object has no attribute '{attr}'")
                elif attr is None and lacks(arm.type, "__setitem__"):
                    arm.error = ("TypeError", f"'{py_type_name(arm.type)}' object does not support item assignment")
                else:
                    raise
        if all(a.error is not None for a in ud.arms):
            raise CompileError(f"ユニオン型 {ct} の、どの arm でも、添字への代入は成り立ちません", getattr(s, "lineno", None))
        return ud
