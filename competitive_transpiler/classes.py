"""class（ユーザー定義のクラス）の型推論とコード生成。

方式:
- インスタンスは std::shared_ptr<構造体> で持つ（Python と同じ参照の共有）。型は TClass。
- 属性（フィールド）の型は、メソッドの中の `self.x = ...` の代入すべての型の合成で決める（変数と同じ）。
- None と クラスの型を合成すると、クラスの型（null 可能）になる。`x is None` は、ポインタが空かどうかの検査になる。
- メソッドは、先頭の引数が self の自由関数として出力する（`Node_m_push(self, x)`）。引数と戻り値の型は、
  通常の関数と同じく、呼び出しごとの型の合成で決める。
- 特殊メソッド（__str__、__len__、__getitem__、__add__、__lt__ など）は、演算子や組み込み関数の
  使われた場所で、同じ仕組みで解析する。
"""

from __future__ import annotations

import ast

from .errors import CompileError
from .inference_model import FuncInfo, Scope, Var
from .types import (
    BOOL, BOTTOM, CLASS_BASE, EXC_ARG, FLOAT, INT, NONE, STR, TVTuple, scalar_arms, JoinError, TClass, TClassObj, TFunc, TList, TTuple, TUnion, Type, class_chain, is_complete, join,
)

BINOP_DUNDERS = {
    ast.Add: "__add__", ast.Sub: "__sub__", ast.Mult: "__mul__", ast.Div: "__truediv__",
    ast.FloorDiv: "__floordiv__", ast.Mod: "__mod__", ast.Pow: "__pow__", ast.BitAnd: "__and__",
    ast.BitOr: "__or__", ast.BitXor: "__xor__", ast.LShift: "__lshift__", ast.RShift: "__rshift__",
    ast.MatMult: "__matmul__",
}
UNARY_DUNDERS = {ast.USub: "__neg__", ast.UAdd: "__pos__", ast.Invert: "__invert__"}
COMPARE_DUNDERS = {
    ast.Eq: "__eq__", ast.NotEq: "__ne__", ast.Lt: "__lt__", ast.LtE: "__le__", ast.Gt: "__gt__", ast.GtE: "__ge__",
}
# 引数を持たないので、クラスのインスタンスを作った時点で解析しておく特殊メソッド
ZERO_ARG_DUNDERS = ("__str__", "__repr__", "__len__", "__bool__", "__hash__", "__iter__", "__neg__", "__pos__",
                    "__invert__")
SYMBOLS = {
    ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.FloorDiv: "//", ast.Mod: "%", ast.Pow: "**",
    ast.BitAnd: "&", ast.BitOr: "|", ast.BitXor: "^", ast.LShift: "<<", ast.RShift: ">>", ast.MatMult: "@",
    ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=",
}


def inert_class_value(expr: ast.expr) -> bool:
    if isinstance(expr, ast.Constant):
        return True
    if isinstance(expr, (ast.List, ast.Tuple)):
        return all(inert_class_value(item) for item in expr.elts)
    if isinstance(expr, ast.Set):
        return not expr.elts
    if isinstance(expr, ast.Dict):
        return not expr.keys
    return False


class ClassInfo:
    def __init__(self, name: str, node: ast.ClassDef) -> None:
        self.name = name
        self.node = node
        self.methods: dict[str, object] = {}  # インスタンスメソッド（特殊メソッドを含む）
        self.statics: dict[str, object] = {}
        self.classmethods: dict[str, object] = {}
        self.props: dict[str, list] = {}  # プロパティ名 -> [getter, setter]
        self.fields: dict[str, object] = {}  # インスタンスの属性 -> Var
        self.class_vars: dict[str, object] = {}  # クラス変数 -> Var
        self.field_defaults: dict[str, object] = {}  # クラス変数の値を、初期値にするインスタンスの属性
        self.body_scope = None
        self.body_stmts: list[ast.stmt] = []  # クラス本体の代入（実行順）
        self.base: "ClassInfo | None" = None  # 基底クラス（ユーザー定義のもの。単一継承のみ）
        self.children: list["ClassInfo"] = []  # 派生クラス
        self.own_fields: set[str] = set()  # この（基底ではなく）クラスが、新しく定義した属性
        self.own_methods: set[str] = set()  # この（基底ではなく）クラスが、定義したインスタンスメソッド
        self.own_class_vars: set[str] = set()  # この（基底ではなく）クラスが、定義したクラス変数
        self.live = False  # 生成されるか、生成されるクラスの基底クラスになっている（__init__ が解析されている）
        self.nt_fields: list[str] | None = None  # NamedTuple / namedtuple から作ったクラスの、フィールド名の並び
        self.exc_base: str | None = None  # 基底クラスが、組み込みの例外の型（Exception、ValueError など）のとき、その型名

    @property
    def is_exc(self) -> bool:
        """例外のクラスか（組み込みの例外を、直接または間接の基底クラスに持つ）。"""
        return self.exc_base is not None or (self.base is not None and self.base.is_exc)


# 組み込みの例外の型（rt::ExcParents の表と同じ）。別名は、本来の型にする
EXC_NAMES = {
    "BaseException", "Exception", "SystemExit", "KeyboardInterrupt", "GeneratorExit", "ArithmeticError",
    "ZeroDivisionError", "OverflowError", "FloatingPointError", "AssertionError", "AttributeError", "BufferError",
    "EOFError", "ImportError", "ModuleNotFoundError", "LookupError", "IndexError", "KeyError", "MemoryError",
    "NameError", "UnboundLocalError", "OSError", "IOError", "EnvironmentError", "FileNotFoundError",
    "PermissionError", "IsADirectoryError", "NotADirectoryError", "FileExistsError", "InterruptedError", "ConnectionError",
    "BrokenPipeError", "ReferenceError", "RuntimeError", "NotImplementedError", "RecursionError", "StopIteration",
    "SyntaxError", "SystemError", "TypeError", "ValueError", "UnicodeError", "UnicodeDecodeError",
    "UnicodeEncodeError",
}
EXC_ALIASES = {"IOError": "OSError", "EnvironmentError": "OSError"}

# 基底クラスとして書いても、無視するもの（型の注釈や、抽象クラスの目印にすぎない）
IGNORED_BASES = {"object", "ABC", "Generic", "Protocol"}


def base_class_name(b: ast.expr) -> str | None:
    """基底クラスの式が指す名前（Base[int] の Base、abc.ABC の ABC）。"""
    if isinstance(b, ast.Subscript):
        b = b.value
    if isinstance(b, ast.Name):
        return b.id
    if isinstance(b, ast.Attribute):
        return b.attr
    return None


def is_stub(node: ast.FunctionDef) -> bool:
    """本体が、pass、docstring、`...`、raise だけの関数（抽象メソッドなど）。"""
    return all(isinstance(s, (ast.Pass, ast.Raise)) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))
               for s in node.body)


def method_cname(cls: str, kind: str, name: str) -> str:
    safe = name.replace("__", "D")
    prefix = {"method": "m", "static": "s", "classmethod": "c", "getter": "get", "setter": "set"}[kind]
    return f"{cls}_{prefix}_{safe}"


class ClassInfer:
    """Infer に混ぜる、クラスの型推論。"""

    # ------------------------------------------------------------ 収集
    def collect_class(self, s: ast.ClassDef) -> None:
        if s.name in self.classes or s.name in self.funcs:
            raise CompileError(f"クラス {s.name} が二重に定義されています", s.lineno)
        if s.keywords:
            raise CompileError("クラスのキーワード引数（metaclass など）は未対応です", s.lineno)
        if s.decorator_list:
            raise CompileError("クラスのデコレータは未対応です", s.lineno)
        user_bases = []
        exc_bases: list[str] = []
        for b in s.bases:
            name = base_class_name(b)
            if name in IGNORED_BASES and name not in self.classes:
                continue
            if name in self.classes:
                user_bases.append(self.classes[name])
            elif name in EXC_NAMES:
                exc_bases.append(EXC_ALIASES.get(name, name))
            else:
                raise CompileError(f"基底クラス {ast.unparse(b)} は未対応です（ユーザー定義のクラスと、組み込みの例外のみ）", s.lineno)
        if len(user_bases) + len(exc_bases) > 1:
            raise CompileError("多重継承は未対応です", s.lineno)
        ci = ClassInfo(s.name, s)
        ci.nt_fields = self.facts.nt_fields.get(s.name)  # type: ignore[attr-defined]
        ci.body_scope = Scope("func", self.module_scope)
        self.classes[s.name] = ci
        CLASS_BASE[s.name] = user_bases[0].name if user_bases else None
        if user_bases:
            self.inherit(ci, user_bases[0])
        if exc_bases:  # 例外の根のクラス: args（コンストラクタの引数の tuple）の属性を持つ
            ci.exc_base = exc_bases[0]
            args_var = Var("args", "field")
            args_var.raw = TVTuple(EXC_ARG)
            ci.fields["args"] = args_var
            ci.own_fields.add("args")
        for item in s.body:
            if isinstance(item, ast.FunctionDef) and item.name == "__del__":
                raise CompileError("__del__ は未対応です（CPython が呼ぶ時点（値への参照がなくなったとき）を再現できません）", item.lineno)
            if isinstance(item, ast.FunctionDef):
                self.collect_method(ci, item, FuncInfo)
            elif isinstance(item, (ast.Assign, ast.AnnAssign)):
                targets = item.targets if isinstance(item, ast.Assign) else [item.target]
                if isinstance(item, ast.AnnAssign) and item.value is None:
                    continue  # `x: int`: 実行時には何もしない（属性は、メソッドの中の代入で作られる）
                for t in targets:
                    if not isinstance(t, ast.Name):
                        raise CompileError("クラス変数への代入は、名前への代入のみ対応しています", item.lineno)
                    if t.id not in ci.own_class_vars:  # 基底クラスのクラス変数と同じ名前なら、派生クラスの新しい変数（上書き）
                        ci.own_class_vars.add(t.id)
                        v = Var(t.id, "global")
                        v.cname = f"{ci.name}::cv_{t.id}"
                        ci.class_vars[t.id] = v
                        ci.body_scope.vars[t.id] = v
                ci.body_stmts.append(item)
            elif isinstance(item, ast.Pass) or (isinstance(item, ast.Expr) and isinstance(item.value, ast.Constant)):
                continue  # pass と docstring
            else:
                raise CompileError(
                    "class の本体は、メソッド、クラス変数の代入、docstring のみ対応しています", item.lineno)
        self.collect_fields(ci, Var)
        for name in ci.own_methods:  # 基底クラスのメソッドを上書きするものは、上書きの系列にまとめる（__init__ は、系列にしない）
            if name == "__init__":
                continue
            parent = ci.base.methods.get(name) if ci.base is not None else None
            if parent is not None:
                fi = ci.methods[name]
                parent_root = parent.virtual_root or parent
                fi.virtual_root = parent_root
                parent_root.overrides.append(fi)

    def inherit(self, ci: ClassInfo, base: ClassInfo) -> None:
        """基底クラスのメンバーを、派生クラスの表に取り込む（同じ FuncInfo / Var を共有する）。"""
        ci.base = base
        base.children.append(ci)
        ci.methods.update(base.methods)
        ci.statics.update(base.statics)
        ci.classmethods.update(base.classmethods)
        ci.props.update({k: list(v) for k, v in base.props.items()})
        ci.fields.update(base.fields)
        ci.class_vars.update(base.class_vars)
        ci.field_defaults.update(base.field_defaults)

    def collect_method(self, ci: ClassInfo, node: ast.FunctionDef, FuncInfo) -> None:
        kind = "method"
        names = [ast.unparse(d) for d in node.decorator_list if ast.unparse(d) not in ("abstractmethod", "abc.abstractmethod")]
        if len(names) != len(node.decorator_list):
            node.decorator_list = [d for d in node.decorator_list
                                   if ast.unparse(d) not in ("abstractmethod", "abc.abstractmethod")]
        if names:
            if names == ["staticmethod"]:
                kind = "static"
            elif names == ["classmethod"]:
                kind = "classmethod"
            elif names == ["property"]:
                kind = "getter"
            elif len(names) == 1 and names[0] == f"{node.name}.setter":
                kind = "setter"
            else:
                raise CompileError(f"メソッドのデコレータ @{names[0]} は未対応です", node.lineno)
            node.decorator_list = []  # 種類は kind に記録した（setup_func はデコレータを受け付けない）
        fi = FuncInfo(node)
        fi.cls = ci
        fi.kind = kind
        fi.cname = method_cname(ci.name, kind, node.name)
        table = {"method": ci.methods, "static": ci.statics, "classmethod": ci.classmethods}
        fi.stub = is_stub(node)
        if kind in table:
            own = ci.own_methods if kind == "method" else {k for k, v in table[kind].items() if v.cls is ci}
            if node.name in own:
                raise CompileError(f"メソッド {node.name} が二重に定義されています", node.lineno)
            table[kind][node.name] = fi
            if kind == "method":
                ci.own_methods.add(node.name)
        else:
            slot = ci.props.setdefault(node.name, [None, None])
            slot[0 if kind == "getter" else 1] = fi
        self.func_order.append(fi)
        self.func_by_node[id(node)] = fi

    def collect_fields(self, ci: ClassInfo, Var) -> None:
        """メソッドの中の `self.x = ...` から、インスタンスの属性の一覧を作る。"""
        for fi in list(ci.methods.values()) + [x for pair in ci.props.values() for x in pair if x is not None]:
            args = fi.node.args.args
            if not args:
                raise CompileError(f"メソッド {fi.node.name} に self（第 1 引数）がありません", fi.node.lineno)
            me = args[0].arg
            for n in ast.walk(fi.node):
                targets: list[ast.expr] = []
                if isinstance(n, ast.Assign):
                    targets = list(n.targets)
                elif isinstance(n, (ast.AugAssign, ast.AnnAssign)):
                    targets = [n.target]
                stack = list(targets)
                while stack:
                    t = stack.pop()
                    if isinstance(t, (ast.Tuple, ast.List)):
                        stack.extend(t.elts)
                    elif isinstance(t, ast.Starred):
                        stack.append(t.value)
                    elif (isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == me
                          and t.attr not in ci.props and t.attr not in ci.fields):
                        ci.fields[t.attr] = Var(t.attr, "field")
                        ci.own_fields.add(t.attr)
        for name in ci.fields:
            if name in ci.class_vars:  # クラス変数の値が、インスタンスの属性の初期値になる
                ci.field_defaults[name] = ci.class_vars[name]

    # ------------------------------------------------------------ 参照
    def class_ref(self, e: ast.expr, scope) -> ClassInfo | None:
        """式が、クラスそのもの（クラス名、または classmethod の cls）を指すなら、そのクラス。"""
        if isinstance(e, ast.Name):
            v = self.var_of(e, scope)
            if v is None:
                return self.classes.get(e.id)
            if isinstance(v.ty, TClassObj):
                return self.classes[v.ty.name]
        return None

    def dunder(self, t: Type, name: str):
        if isinstance(t, TClass):
            return self.classes[t.name].methods.get(name)
        return None

    def field_var(self, target: ast.Attribute, scope):
        """`obj.attr` が指す、インスタンスの属性の変数（なければ None）。"""
        if self.class_ref(target.value, scope) is not None:
            return None
        bt = self.ty(target.value, scope)
        if isinstance(bt, TClass):
            return self.classes[bt.name].fields.get(target.attr)
        return None

    def use_method(self, fi, arg_types: list[Type], node, skip: int = 1) -> Type:
        """メソッド fi を、arg_types の引数（self を除く）で呼ぶ。引数の型を合成し、解析の対象にして、戻り値の型を返す。"""
        family = self.family_of(fi)
        if len(family) > 1:  # 上書きされるメソッドは、どの定義が呼ばれるか決まらないので、すべてをこの引数で呼ぶものとして扱う
            ret: Type = BOTTOM
            for member in family:
                r = self.use_method_one(member, arg_types, node, skip)
                if member.stub and any(not m.stub for m in family):
                    continue  # 抽象メソッドの戻り値の型は、系列の型に含めない
                try:
                    ret = join(ret, r)
                except JoinError:
                    raise CompileError(f"メソッド {fi.node.name} の、上書きされた定義の戻り値の型が合いません: {ret} と {r}",
                                       getattr(node, "lineno", None))
            return ret
        return self.use_method_one(fi, arg_types, node, skip)

    def descendants(self, ci: ClassInfo) -> list[ClassInfo]:
        out: list[ClassInfo] = []
        for c in ci.children:
            out.append(c)
            out += self.descendants(c)
        return out

    def cv_overriders(self, ci: ClassInfo, attr: str) -> list[ClassInfo]:
        """クラス ci の派生クラスのうち、クラス変数 attr を、新しく定義し直しているもの。"""
        return [d for d in self.descendants(ci) if attr in d.own_class_vars]

    def family_of(self, fi) -> list:
        """メソッドが上書きされる系列（根と、すべての上書き）。上書きがなければ、そのメソッドだけ。"""
        root = fi.virtual_root or fi
        return [root] + list(root.overrides)

    def use_method_one(self, fi, arg_types: list[Type], node, skip: int = 1) -> Type:
        params = fi.params[skip:]
        defaults = fi.defaults[skip:]
        if len(arg_types) > len(params) or any(d is None for d in defaults[len(arg_types):]):
            raise CompileError(
                f"メソッド {fi.node.name} の引数は {len(params)} 個ですが、{len(arg_types)} 個の値が渡されます",
                getattr(node, "lineno", None))
        if not self.final:
            for p, at in zip(params, arg_types):
                new = self.widen(p.raw, at, node, f"メソッド {fi.node.name} の引数 {p.name}",
                                 f"メソッド {fi.node.name} の引数 {p.name} の型が呼び出しごとに異なります")
                if new != p.raw:
                    p.raw = new
                    self.mark_changed()
            if not fi.called:
                fi.called = True
                self.mark_changed()
        return fi.ret

    def touch(self, ci: ClassInfo, name: str) -> None:
        fi = ci.methods.get(name)
        if fi is not None and not self.final:
            for member in self.family_of(fi):
                if not member.called:
                    member.called = True
                    self.mark_changed()

    def touch_cmp(self, t: Type, name: str, node, required: bool = False) -> None:
        """要素の型 t の値を比べる（並べ替え、集合のキーなど）ために使う特殊メソッドを、解析の対象にする。"""
        if not isinstance(t, TClass):
            return
        fi = self.classes[t.name].methods.get(name)
        if fi is not None:
            self.use_method(fi, [t], node)
        elif required:
            raise CompileError(f"{t} を比べる（並べ替える）には、{name} が必要です", getattr(node, "lineno", None))

    # ------------------------------------------------------------ 属性
    def attr_type(self, ci: ClassInfo, attr: str, node, via_class: bool = False) -> Type:
        if not via_class and attr in ci.fields:
            return ci.fields[attr].ty
        if attr in ci.props:
            getter = ci.props[attr][0]
            if getter is None:
                raise CompileError(f"プロパティ {attr} に getter がありません", getattr(node, "lineno", None))
            return self.use_method(getter, [], node)
        if attr in ci.class_vars:
            if via_class:
                return ci.class_vars[attr].ty
            t: Type = ci.class_vars[attr].ty  # インスタンスから読むとき、派生クラスが上書きしたクラス変数の型も含める
            for d in self.cv_overriders(ci, attr):
                try:
                    t = join(t, d.class_vars[attr].ty)
                except JoinError:
                    raise CompileError(f"クラス変数 {attr} の型が、派生クラスの上書きで合いません", getattr(node, "lineno", None))
            return t
        if attr in ci.methods or attr in ci.statics or attr in ci.classmethods:
            raise CompileError(f"メソッド {attr} を値として使うことは未対応です（呼び出す形のみ対応）",
                               getattr(node, "lineno", None))
        raise CompileError(
            f"クラス {ci.name} に属性 {attr} がありません（メソッドの中で self への代入として定義してください）",
            getattr(node, "lineno", None))

    def assign_attr(self, target: ast.Attribute, t: Type, scope, node) -> None:
        ci = self.class_ref(target.value, scope)
        if ci is not None:  # クラス.変数 = 値
            v = ci.class_vars.get(target.attr)
            if v is None:
                raise CompileError(f"クラス変数 {target.attr} は、クラス本体で定義してください", target.lineno)
            self.join_var(v, t, node)
            return
        bt = self.ty(target.value, scope)
        if bt == BOTTOM or bt == NONE:
            return
        if not isinstance(bt, TClass):
            raise CompileError(f"{bt} の属性への代入は未対応です", target.lineno)
        ci = self.classes[bt.name]
        if target.attr in ci.props:
            setter = ci.props[target.attr][1]
            if setter is None:
                raise CompileError(f"プロパティ {target.attr} に setter がありません（Python では AttributeError）",
                                   target.lineno)
            self.use_method(setter, [t], node)
            return
        f = ci.fields.get(target.attr)
        if f is None:
            raise CompileError(
                f"クラス {ci.name} の属性 {target.attr} は、メソッドの中で self への代入として定義してください",
                target.lineno)
        self.join_var(f, t, node)

    # ------------------------------------------------------------ 呼び出し
    def construct(self, ci: ClassInfo, e: ast.Call, scope) -> Type:
        c: ClassInfo | None = ci
        while c is not None:  # このクラスと、基底クラスは、使われる
            c.live = True
            c = c.base
        init = ci.methods.get("__init__")
        if init is None and ci.is_exc:  # 例外のクラスは、__init__ がなくても、引数を受け取る（args になる）
            if e.keywords or any(isinstance(a, ast.Starred) for a in e.args):
                raise CompileError("例外の引数は、位置引数のみ対応しています", e.lineno)
            for a in e.args:
                t = self.tyv(a, scope)
                if t not in (BOTTOM, INT, BOOL, FLOAT, STR, NONE) and scalar_arms(t) is None:
                    raise CompileError(f"例外の引数は、数値、文字列、None のみ対応しています（{t}）", e.lineno)
            self.bound[id(e)] = list(e.args)
        elif init is None:
            if e.args or e.keywords:
                raise CompileError(f"クラス {ci.name} の引数は 0 個です（__init__ がありません）", e.lineno)
            self.bound[id(e)] = []
        else:
            self.call_user(init, e, scope, skip=1)
        for name in ZERO_ARG_DUNDERS:
            if name == "__iter__" and ci.nt_fields is not None:
                continue  # 名前つきタプルの __iter__ は、フィールドの型がそろわないと解析できないので、使われたときだけ解析する
            self.touch(ci, name)
        return TClass(ci.name)

    def class_call(self, e: ast.Call, scope) -> Type | None:
        """`obj.method(...)` と `クラス.static(...)`。クラスに関係する呼び出しでなければ None。"""
        f = e.func
        assert isinstance(f, ast.Attribute)
        self.recv_ty = None
        ci = self.class_ref(f.value, scope)
        via_class = ci is not None
        if ci is None:
            bt = self.ty(f.value, scope)
            if bt == NONE:  # 型の合成の途中では、あとでクラスの型に広がり得る。最後まで None なら、実行時の AttributeError
                for a in e.args:
                    self.ty(a, scope)
                return BOTTOM
            if not isinstance(bt, TClass):
                self.recv_ty = (f.value, bt)  # 求めた受け手の型を、呼び出し元（call_method）が、もう一度求めずに使う（メソッドが連なる式で、指数的に遅くなるため）
                return None
            ci = self.classes[bt.name]
        name = f.attr
        fi = (ci.statics.get(name) or ci.classmethods.get(name)) if via_class else (
            ci.methods.get(name) or ci.statics.get(name) or ci.classmethods.get(name))
        if fi is None:
            if name in ci.methods and via_class:
                raise CompileError(f"インスタンスメソッド {name} を、クラスから呼ぶ形は未対応です", e.lineno)
            if name in ci.fields or name in ci.class_vars:  # Callable attributes.
                return self.call_value(e, scope)
            raise CompileError(f"クラス {ci.name} にメソッド {name} がありません", e.lineno)
        if fi.kind == "method" and not via_class and len(self.family_of(fi)) > 1:
            # 上書きされるメソッド: 系列のすべての定義を、この引数で呼ぶものとして型付けする（呼ぶ定義は、実行時に決まる）
            ret: Type = BOTTOM
            for member in [m for m in self.family_of(fi) if m is not fi] + [fi]:  # bound は、最後（受け手の型から見た定義）が残る
                r = self.call_user(member, e, scope, skip=1)
                if member.stub and any(not m.stub for m in self.family_of(fi)):
                    continue
                try:
                    ret = join(ret, r)
                except JoinError:
                    raise CompileError(f"メソッド {name} の、上書きされた定義の戻り値の型が合いません: {ret} と {r}", e.lineno)
            return ret
        return self.call_user(fi, e, scope, skip=0 if fi.kind == "static" else 1)

    def call_super(self, e: ast.Call, scope, name: str) -> Type:
        """super().method(...): 基底クラスの定義を、直接（上書きされた定義ではなく）呼ぶ。"""
        cur = self.cur_func
        ci = cur.cls if cur is not None else None
        if ci is None:
            raise CompileError("super() は、クラスのメソッドの中でのみ使えます", e.lineno)
        fi = ci.base.methods.get(name) if ci.base is not None else None
        if fi is None:
            if name == "__init__" and not e.keywords and not any(isinstance(a, ast.Starred) for a in e.args):
                for a in e.args:
                    t = self.tyv(a, scope)
                    if ci.is_exc and t not in (BOTTOM, INT, BOOL, FLOAT, STR, NONE) and scalar_arms(t) is None:
                        raise CompileError(f"例外の引数は、数値、文字列、None のみ対応しています（{t}）", e.lineno)
                self.bound[id(e)] = list(e.args)
                return NONE  # 基底クラスに __init__ がない（object、または、組み込みの例外）
            raise CompileError(f"基底クラスにメソッド {name} がありません", e.lineno)
        return self.call_user(fi, e, scope, skip=1)

    # ------------------------------------------------------------ 演算子
    def binop_method(self, op, lt: Type, rt: Type):
        """二項演算 `lt 演算 rt` で呼ばれるメソッドと、その引数（self を除く）の型。(メソッド, 引数の型)。なければ (None, None)。

        左辺がクラスで、順方向のメソッド（__add__ など）があれば、それ。なければ、右辺がクラスのとき、右辺のクラスの反射メソッド
        （__radd__ など）を、右辺を self、左辺を other として呼ぶ。反射メソッドは、左辺が int、float、bool、または、クラスのときだけ使う
        （それ以外の左辺の型は、Python が、自分の演算を試す前に、別の処理をするものがあるので、扱わない）。
        """
        name = BINOP_DUNDERS.get(type(op))
        if name is None:
            return None, None
        if isinstance(lt, TClass):
            fi = self.classes[lt.name].methods.get(name)
            if fi is not None:
                return fi, rt
        if isinstance(rt, TClass) and (isinstance(lt, TClass) or lt in (INT, FLOAT, BOOL)):
            fi = self.classes[rt.name].methods.get("__r" + name[2:])
            if fi is not None:
                return fi, lt
        return None, None

    def class_binop(self, op, lt: Type, rt: Type, node) -> Type:
        fi, arg = self.binop_method(op, lt, rt)
        if fi is None:
            sym = SYMBOLS.get(type(op), type(op).__name__)
            name = BINOP_DUNDERS.get(type(op))
            raise CompileError(f"{lt} と {rt} の演算 {sym} は未対応です（{name} も、右辺のクラスの反射メソッドもありません）",
                               getattr(node, "lineno", None))
        return self.use_method(fi, [arg], node)

    def class_inplace(self, op, lt: TClass, rt: Type, node) -> Type | None:
        """`x += y` の __iadd__ など。あれば、その戻り値の型。"""
        name = BINOP_DUNDERS.get(type(op))
        fi = self.classes[lt.name].methods.get("__i" + name[2:]) if name else None
        return self.use_method(fi, [rt], node) if fi is not None else None

    def class_unary(self, op, t: TClass, node) -> Type:
        name = UNARY_DUNDERS[type(op)]
        fi = self.classes[t.name].methods.get(name)
        if fi is None:
            raise CompileError(f"{t} に対する単項演算は未対応です（{name} がありません）", getattr(node, "lineno", None))
        return self.use_method(fi, [], node)

    def class_compare(self, op, lt: Type, rt: Type, node) -> None:
        if isinstance(op, (ast.Is, ast.IsNot)):
            return
        if isinstance(op, (ast.In, ast.NotIn)):
            if isinstance(rt, TClass):
                fi = self.dunder(rt, "__contains__")
                if fi is None:
                    raise CompileError(f"{rt} に in は使えません（__contains__ がありません）", getattr(node, "lineno", None))
                self.use_method(fi, [lt], node)
            else:
                lv = self.as_list_type(rt) if rt != BOTTOM else None
                if lv is not None:
                    self.touch_cmp(lv.elem, "__eq__", node)
            return
        name = COMPARE_DUNDERS[type(op)]
        if isinstance(lt, TClass):
            fi = self.dunder(lt, name)
            if fi is not None:
                self.use_method(fi, [rt], node)
                return
            if name == "__ne__":
                self.touch_cmp(lt, "__eq__", node)
                return
            if name == "__eq__":
                return  # __eq__ がなければ、同一のオブジェクトかどうか
            # 大小の比較は、相手の反対向きの特殊メソッドでもよい（a > b は、b.__lt__(a)）
            opposite = {"__gt__": "__lt__", "__lt__": "__gt__", "__ge__": "__le__", "__le__": "__ge__"}[name]
            if isinstance(rt, TClass) and self.dunder(rt, opposite) is not None:
                self.use_method(self.dunder(rt, opposite), [lt], node)
                return
            raise CompileError(
                f"{lt} は {SYMBOLS[type(op)]} で比べられません（{name} がありません）", getattr(node, "lineno", None))
        if isinstance(rt, TClass):
            if isinstance(op, (ast.Eq, ast.NotEq)):
                return
            opposite = {"__gt__": "__lt__", "__lt__": "__gt__", "__ge__": "__le__", "__le__": "__ge__"}[name]
            fi = self.dunder(rt, opposite)
            if fi is None:
                raise CompileError(f"{rt} は {SYMBOLS[type(op)]} で比べられません", getattr(node, "lineno", None))
            self.use_method(fi, [lt], node)

    # ------------------------------------------------------------ 添字、len、反復
    def class_getitem(self, t: TClass, it: Type, node) -> Type:
        fi = self.dunder(t, "__getitem__")
        if fi is None:
            raise CompileError(f"{t} に添字は使えません（__getitem__ がありません）", getattr(node, "lineno", None))
        return self.use_method(fi, [it], node)

    def class_setitem(self, t: TClass, it: Type, value: Type, node) -> None:
        fi = self.dunder(t, "__setitem__")
        if fi is None:
            raise CompileError(f"{t} の添字に代入できません（__setitem__ がありません）", getattr(node, "lineno", None))
        self.use_method(fi, [it, value], node)

    def class_len(self, t: TClass, node) -> Type:
        fi = self.dunder(t, "__len__")
        if fi is None:
            raise CompileError(f"len({t}) は使えません（__len__ がありません）", getattr(node, "lineno", None))
        r = self.use_method(fi, [], node)
        if r not in (BOTTOM, INT, BOOL):
            # Python では、len() の呼び出しが、実行時に TypeError になる
            raise CompileError(f"__len__ の戻り値が int ではありません（{r}）。len({t}) は、実行時に TypeError になります",
                               getattr(node, "lineno", None))
        return INT

    def class_iter(self, t: TClass):
        """__iter__ が返す値の、反復の型。__iter__ がなければ None。"""
        fi = self.dunder(t, "__iter__")
        if fi is None:
            return None
        self.use_method(fi, [], None)
        if fi.ret == BOTTOM:
            return TList(BOTTOM)
        return self.as_list_type(fi.ret)

    # ------------------------------------------------------------ クラス本体
    def st_ClassDef(self, s: ast.ClassDef, scope) -> None:
        ci = self.classes.get(s.name)
        if ci is None or ci.node is not s:
            raise CompileError("条件分岐などの中の class は未対応です", s.lineno)
        for st in ci.body_stmts:
            self.stmt(st, ci.body_scope)
        for name, cv in ci.field_defaults.items():
            # クラス変数の値が、インスタンスの属性の初期値になる。C++ では同じ型の値として代入するので、型を合成する
            self.join_var(ci.fields[name], cv.ty, s)
            self.join_var(cv, ci.fields[name].ty, s)


class ClassCodegen:
    """CodeGen に混ぜる、クラスのコード生成。"""

    # ------------------------------------------------------------ 定義の出力
    def live_classes(self) -> list[ClassInfo]:
        """出力するクラス。一度も生成されず（__init__ が解析されず）、属性の型が決まらないクラスは、出力しない。"""
        return [ci for ci in self.inf.classes.values()
                if ci.live or all(is_complete(self.inf.resolve_funcs(v.ty)) for v in ci.fields.values())]

    def gen_class_decls(self) -> list[str]:
        """構造体（属性とクラス変数）の定義。"""
        out: list[str] = []
        classes = self.live_classes()
        if not classes:
            return out
        out.append("// ---- クラス")
        for ci in classes:
            out.append(f"struct {ci.name};")
        for ci in sorted(classes, key=lambda c: len(class_chain(c.name))):  # 基底クラスを先に
            heading = f"struct {ci.name}"
            if ci.base is not None:
                heading += f" : {ci.base.name}"
            elif ci.children:  # 継承の根: 仮想関数（上書きされるメソッド）から、自分自身を shared_ptr で取り出せるようにする
                heading += f" : std::enable_shared_from_this<{ci.name}>"
            out.append(heading + " {")
            if ci.base is None and ci.children:
                out.append(f"    virtual ~{ci.name}() = default;")
            if ci.base is None and ci.children:
                out.append(f'    virtual const char* PyClassName() const {{ return "{ci.name}"; }}')
            elif ci.base is not None:
                out.append(f'    const char* PyClassName() const override {{ return "{ci.name}"; }}')
            for name, v in ci.fields.items():
                if name in ci.own_fields:  # 基底クラスの属性は、基底クラスの構造体にある
                    out.append(
                        f"    {self.ct(v.ty, ci.node, f': クラス {ci.name} の属性 {name}')} {self.field_name(name)}{{}};")
                    if isinstance(v.ty, TFunc) and name in ci.class_vars:
                        out.append(f"    bool cvset_{name} = false;")
            own_cvs = {n: v for n, v in ci.class_vars.items() if v.cname == f"{ci.name}::cv_{n}"}
            for name, v in own_cvs.items():
                out.append(f"    static {self.ct(v.ty, ci.node, f': クラス変数 {ci.name}.{name}')} cv_{name};")
            for name in sorted(ci.own_class_vars):  # 派生クラスで上書きされる（または、上書きする）クラス変数の、読み取り関数
                if self.cv_in_family(ci, name):
                    kw = "virtual " if ci.base is None or name not in ci.base.class_vars else ""
                    ov = " override" if kw == "" else ""
                    out.append(f"    {kw}{self.cv_ctype(ci, name)} {self.cvname(name)}() const{ov};")
            for name in sorted(ci.own_methods):  # 上書きされるメソッドの、仮想関数
                fi = ci.methods[name]
                if self.is_virtual(fi):
                    params, ret = self.virtual_sig(fi)
                    kw = "virtual " if fi.virtual_root is None else ""
                    ov = " override" if fi.virtual_root is not None else ""
                    out.append(f"    {kw}{ret} {self.vname(fi)}({params}){ov};")
            out.append("};")
            for name, v in own_cvs.items():
                out.append(f"{self.ct(v.ty, ci.node, f': クラス変数 {ci.name}.{name}')} {ci.name}::cv_{name}{{}};")
            for name in sorted(ci.own_class_vars):
                if self.cv_in_family(ci, name):
                    out.append(f"{self.cv_ctype(ci, name)} {ci.name}::{self.cvname(name)}() const {{ return cv_{name}; }}")
        hashed = [ci for ci in classes if self.called(ci.methods.get("__hash__"))]
        if hashed:  # Hasher の特殊化は、ランタイムの名前空間で宣言する（使われる前に必要）
            out.append("}  // namespace user")
            out.append("namespace pyrt {")
            for ci in hashed:
                p = f"std::shared_ptr<user::{ci.name}>"
                out.append(f"template <> struct Hasher<{p}> {{ size_t operator()(const {p}& p) const; }};")
            out.append("}  // namespace pyrt")
            out.append("namespace user {")
        return out

    def gen_class_helpers(self) -> list[str]:
        """コンストラクタ、文字列化、比較の演算子。メソッドの宣言のあと、定義の前に出力する。"""
        out: list[str] = []
        for ci in self.live_classes():
            n = ci.name
            init = ci.methods.get("__init__")
            params = init.params[1:] if init is not None else []
            decl = ", ".join(f"{self.ct(p.ty, ci.node, f': {n} の引数 {p.name}')} {self.cname(p)}" for p in params)
            if init is None and ci.is_exc:
                decl = "std::vector<rt::ExcArg> args_"  # 例外のクラスで __init__ がないとき、コンストラクタの引数が args になる
            out.append(f"std::shared_ptr<{n}> {n}_new({decl}) {{")
            out.append(f"    auto self = std::make_shared<{n}>();")
            if ci.is_exc:
                scalar = (INT, BOOL, FLOAT, STR, NONE)
                if init is None:
                    out.append("    self->args = rt::VTuple<rt::ExcArg>(args_);")
                elif all(p.ty in scalar for p in params):
                    items = ", ".join(f"rt::MakeExcArg({self.cname(p)})" for p in params)
                    out.append(f"    self->args = rt::VTuple<rt::ExcArg>(std::vector<rt::ExcArg>{{{items}}});")
            for name in ci.field_defaults:
                out.append(f"    self->{self.field_name(name)} = {n}::cv_{name};")
            if self.called(init):
                args = ", ".join(["self"] + [self.cname(p) for p in params])
                out.append(f"    {init.cname}({args});")
            out.append("    return self;")
            out.append("}")
            for name in sorted(ci.own_methods):  # 仮想関数の定義: 実行時の型の定義へ渡す
                fi = ci.methods[name]
                if self.is_virtual(fi) and self.called(fi):
                    out += self.virtual_thunk(ci, fi)
            sp = f"const std::shared_ptr<{n}>&"
            default = f'"<__main__.{n} object at 0x" + rt::HexAddr(o.get()) + ">"'
            rep, st = ci.methods.get("__repr__"), ci.methods.get("__str__")
            if ci.is_exc:  # 例外のインスタンスの既定の文字列は、args から決まる
                default = f'rt::ExcArgsRepr("{n}", o->args)'
            rep_expr = self.mcall(rep, ["o"]) if self.called(rep) else default
            str_expr = self.mcall(st, ["o"]) if self.called(st) else (
                "rt::ExcArgsStr(o->args)" if ci.is_exc else rep_expr)
            out.append(f"inline std::string ObjRepr({sp} o) {{ return {rep_expr}; }}")
            out.append(f"inline std::string ObjToStr({sp} o) {{ return {str_expr}; }}")
            it = ci.methods.get("__iter__")
            if self.called(it):
                out.append(f"inline auto ObjIter({sp} o) {{ return rt::IterList({self.mcall(it, ['o'])}); }}")
            self_t = f"std::shared_ptr<{n}>"

            def ok(fi) -> bool:  # 引数が同じクラスの値（基底クラスの定義なら、基底クラスの値）で、演算子にできる
                return (self.called(fi) and len(fi.params) == 2
                        and (fi.params[1].ty == self.class_type(n) or fi.params[1].ty == self.class_type(fi.cls.name)))

            eq, ne, lt, gt = (ci.methods.get(k) for k in ("__eq__", "__ne__", "__lt__", "__gt__"))
            if ok(eq):
                out.append(f"inline bool operator==({sp} a, {sp} b) {{ if (!a || !b) return a.get() == b.get(); "
                           f"return {self.mcall(eq, ['a', 'b'])}; }}")
                if not ok(ne):
                    out.append(f"inline bool operator!=({sp} a, {sp} b) {{ return !(a == b); }}")
            if ok(ne):
                out.append(f"inline bool operator!=({sp} a, {sp} b) {{ if (!a || !b) return a.get() != b.get(); "
                           f"return {self.mcall(ne, ['a', 'b'])}; }}")
                if not ok(eq):
                    out.append(f"inline bool operator==({sp} a, {sp} b) {{ return !(a != b); }}")
            if ok(lt):
                out.append(f"inline bool operator<({sp} a, {sp} b) {{ return {self.mcall(lt, ['a', 'b'])}; }}")
            elif ok(gt):
                out.append(f"inline bool operator<({sp} a, {sp} b) {{ return {self.mcall(gt, ['b', 'a'])}; }}")
            del self_t
        return out

    def gen_hasher_defs(self) -> list[str]:
        out: list[str] = []
        for ci in self.live_classes():
            h = ci.methods.get("__hash__")
            if self.called(h):
                p = f"std::shared_ptr<user::{ci.name}>"
                call = self.mcall(h, ["p"]) if self.is_virtual(h) else f"user::{h.cname}(p)"
                out.append(f"inline size_t pyrt::Hasher<{p}>::operator()(const {p}& p) const "
                           f"{{ return static_cast<size_t>({call}); }}")
        return out

    # ------------------------------------------------------------ 継承（上書きされるメソッド）
    def is_virtual(self, fi) -> bool:
        """上書きされる（または、上書きする）メソッドで、呼ばれるものか。呼び出しは、仮想関数を通す。"""
        if fi is None or fi.kind != "method":
            return False
        family = self.inf.family_of(fi)
        return len(family) > 1 and any(m.called for m in family)

    @staticmethod
    def vname(fi) -> str:
        return "v_" + fi.node.name.replace("__", "D")

    def virtual_sig(self, fi) -> tuple[str, str]:
        """仮想関数の引数と戻り値の C++ の型。系列の根の引数の型と、系列の定義すべてを合わせた戻り値の型。"""
        root = fi.virtual_root or fi
        params = ", ".join(f"{self.ct(p.ty, root.node, f': メソッド {root.name} の引数 {p.name}')} a{i}_"
                           for i, p in enumerate(root.params[1:]))
        ret = BOTTOM
        members = self.inf.family_of(root)
        real = [m for m in members if not m.stub] or members
        for m in real:
            try:
                ret = join(ret, m.ret)
            except JoinError:
                raise CompileError(f"メソッド {root.name} の、上書きされた定義の戻り値の型が合いません", root.node.lineno)
        return params, "void" if ret in (NONE, BOTTOM) else self.ct(ret, root.node, f": メソッド {root.name} の戻り値")

    def virtual_thunk(self, ci, fi) -> list[str]:
        params, ret = self.virtual_sig(fi)
        root = fi.virtual_root or fi
        args = ", ".join([f"std::static_pointer_cast<{ci.name}>(shared_from_this())"]
                         + [f"a{i}_" for i in range(len(root.params) - 1)])
        impl = f"{fi.cname}({args})"
        if fi.ret == NONE and ret != "void":  # 抽象メソッド（本体が pass、raise だけ）の定義: 値を返さない
            body = f'{impl}; rt::Fatal("NotImplementedError", "");'
        else:
            body = f"return {impl};" if ret != "void" else f"{impl};"
        return [f"{ret} {ci.name}::{self.vname(fi)}({params}) {{ {body} }}"]

    def mcall(self, fi, args: list[str]) -> str:
        """メソッド fi を、args（先頭は受け手）で呼ぶ式。上書きされるメソッドは、仮想関数を通す。"""
        if self.is_virtual(fi):
            return f"{args[0]}->{self.vname(fi)}({', '.join(args[1:])})"
        return f"{fi.cname}({', '.join(args)})"

    # ------------------------------------------------------------ 補助
    def called(self, fi) -> bool:
        return fi is not None and fi.called

    def field_name(self, name: str) -> str:
        from .codegen import mangle
        return mangle(name)

    def class_type(self, name: str):
        return TClass(name)

    def is_self(self, e: ast.expr) -> bool:
        """e が、いま出力しているメソッドの self（null にならない）か。"""
        fi = self.cur_func
        return (isinstance(e, ast.Name) and fi is not None and fi.cls is not None
                and fi.kind in ("method", "getter", "setter") and bool(fi.params) and e.id == fi.params[0].name)

    def obj_code(self, base: ast.expr, what: str) -> str:
        """メソッドの呼び出しの受け手。None の場合は AttributeError にする（self は検査しない）。"""
        code = self.cg(base)
        return code if self.is_self(base) else f'rt::NotNone({code}, "{what}")'

    def class_of(self, e: ast.expr):
        t = self.type_of(e)
        return self.inf.classes[t.name] if isinstance(t, TClass) else None

    # ------------------------------------------------------------ 属性
    def cg_class_attr(self, e: ast.Attribute) -> str | None:
        ci = self.inf.class_ref(e.value, self.scope)
        if ci is not None:
            if (isinstance(e.value, ast.Name) and self.inf.var_of(e.value, self.scope) is not None
                    and self.cv_virtual(ci, e.attr)):  # cls.x（classmethod の cls は、呼ばれたクラスではなく、定義したクラスになる）
                raise CompileError(
                    f"クラス変数 {e.attr} は派生クラスで上書きされているので、classmethod の cls からは読めません", e.lineno)
            return f"{ci.name}::cv_{e.attr}"
        if self.type_of(e.value) == NONE:
            return f'rt::NoneAttr("{e.attr}")'
        ci = self.class_of(e.value)
        if ci is None:
            return None
        attr = e.attr
        if attr in ci.fields:
            base = self.cg(e.value)
            if attr in ci.class_vars and isinstance(ci.fields[attr].ty, TFunc):
                obj = self.new_tmp("obj")
                getter = f"{obj}->{self.cvname(attr)}()" if self.cv_virtual(ci, attr) else f"{ci.name}::cv_{attr}"
                return (f'([&]() {{ auto {obj} = rt::NotNone({base}, "{attr}"); '
                        f"return {obj}->cvset_{attr} ? {obj}->{self.field_name(attr)} : {getter}; }})()")
            if self.is_self(e.value):
                return f"{base}->{self.field_name(attr)}"
            return f'rt::Ref({base}, "{attr}").{self.field_name(attr)}'
        if attr in ci.props:
            return f"{ci.props[attr][0].cname}({self.obj_code(e.value, attr)})"
        if attr in ci.class_vars:
            obj, fn = self.new_tmp("obj"), self.new_tmp("fn")
            getter = (f'rt::NotNone({obj}, "{attr}")->{self.cvname(attr)}()'
                      if self.cv_virtual(ci, attr) else f"{ci.name}::cv_{attr}")
            checked = "" if self.cv_virtual(ci, attr) else f'(void)rt::NotNone({obj}, "{attr}"); '
            t = self.type_of(e)
            if isinstance(t, TFunc) and id(e) in self.inf.bound_class_attributes:
                ft = self.fill(t, e, ": bound class attribute")
                return (f"([&]() {{ auto {obj} = {self.cg(e.value)}; {checked}auto {fn} = {getter}; "
                        f"return {self.ct(ft, e)}([{obj}, {fn}](auto&&... args_) -> decltype(auto) "
                        f"{{ return {fn}({obj}, std::forward<decltype(args_)>(args_)...); }}); }})()")
            return f"([&]() {{ auto {obj} = {self.cg(e.value)}; {checked}return {getter}; }})()"
        return None

    def cv_in_family(self, ci: ClassInfo, attr: str) -> bool:
        """クラス変数 attr の定義が、上書きの関係（基底クラスの変数を上書きする、または、派生クラスに上書きされる）にあるか。"""
        return bool(self.inf.cv_overriders(ci, attr)) or (ci.base is not None and attr in ci.base.class_vars)

    def cv_ctype(self, ci: ClassInfo, attr: str) -> str:
        """読み取り関数の戻り値の型: 系列（根と、すべての上書き）の変数の型を合わせたもの。"""
        top = ci
        while top.base is not None and attr in top.base.class_vars:
            top = top.base
        t = top.class_vars[attr].ty
        for d in self.inf.cv_overriders(top, attr):
            t = join(t, d.class_vars[attr].ty)
        return self.ct(t, top.node, f": クラス変数 {top.name}.{attr}")

    def cv_virtual(self, ci: ClassInfo, attr: str) -> bool:
        """インスタンスから読むクラス変数が、派生クラスで上書きされているか。"""
        return bool(self.inf.cv_overriders(ci, attr))

    @staticmethod
    def cvname(attr: str) -> str:
        return f"cvget_{attr}"

    def assign_class_attr(self, target: ast.Attribute, value: str) -> bool:
        ci = self.inf.class_ref(target.value, self.scope)
        if ci is not None:
            self.em.emit(f"{ci.name}::cv_{target.attr} = {value};")
            return True
        if self.type_of(target.value) == NONE:
            self.em.emit(f'rt::NoneAttr("{target.attr}");')
            return True
        ci = self.class_of(target.value)
        if ci is None:
            return False
        if target.attr in ci.props:
            self.em.emit(f"{ci.props[target.attr][1].cname}({self.obj_code(target.value, target.attr)}, {value});")
            return True
        if target.attr in ci.fields and target.attr in ci.class_vars \
                and isinstance(ci.fields[target.attr].ty, TFunc):
            obj, val = self.new_tmp("obj"), self.new_tmp("value")
            self.em.emit("{")
            self.em.level += 1
            self.em.emit(f"auto {val} = {value};")
            self.em.emit(f"auto {obj} = {self.obj_code(target.value, target.attr)};")
            self.em.emit(f"{obj}->{self.field_name(target.attr)} = {val};")
            self.em.emit(f"{obj}->cvset_{target.attr} = true;")
            self.em.level -= 1
            self.em.emit("}")
            return True
        self.em.emit(f"{self.cg_class_attr(target)} = {value};")
        return True

    def class_attr_type(self, t: ast.Attribute):
        ci = self.inf.class_ref(t.value, self.scope)
        if ci is not None:
            v = ci.class_vars.get(t.attr)
            return v.ty if v is not None else None
        ci = self.class_of(t.value)
        if ci is not None and t.attr in ci.fields:
            return ci.fields[t.attr].ty
        return None

    # ------------------------------------------------------------ 呼び出し
    def cg_class_new(self, ci: ClassInfo, e: ast.Call) -> str:
        bound = self.inf.bound[id(e)]
        init = ci.methods.get("__init__")
        if init is None and ci.is_exc:
            codes = [f"rt::MakeExcArg({self.cg(a)})" for a in bound]
            return self.ordered(list(bound), codes, lambda c: f"{ci.name}_new(std::vector<rt::ExcArg>{{{', '.join(c)}}})")
        params = init.params[1:] if init is not None else []
        codes = [self.cg(a, p.ty) for a, p in zip(bound, params)]
        return self.ordered(list(bound), codes, lambda c: f"{ci.name}_new({', '.join(c)})")

    def cg_class_call(self, e: ast.Call, as_stmt: bool) -> str | None:
        f = e.func
        assert isinstance(f, ast.Attribute)
        ci = self.inf.class_ref(f.value, self.scope)
        via_class = ci is not None
        if ci is None:
            if self.type_of(f.value) == NONE:
                return f'rt::NoneAttr("{f.attr}")'
            ci = self.class_of(f.value)
            if ci is None:
                return None
        name = f.attr
        fi = (ci.statics.get(name) or ci.classmethods.get(name)) if via_class else (
            ci.methods.get(name) or ci.statics.get(name) or ci.classmethods.get(name))
        if fi is None and (name in ci.fields or name in ci.class_vars):
            return self.cg_value_call(e, as_stmt)
        bound = self.inf.bound[id(e)]
        skip = 0 if fi.kind == "static" else 1
        codes = [self.cg(a, p.ty) for a, p in zip(bound, fi.params[skip:])]
        returns_none = fi.ret == NONE
        if self.is_virtual(fi):  # 上書きされるメソッドは、系列の定義すべての戻り値の型で決まる（抽象メソッドの定義は除く）
            returns_none = self.virtual_sig(fi)[1] == "void"
        if returns_none and not as_stmt:
            from .errors import CompileError as CE
            raise CE(f"None を返すメソッド {fi.node.name} の値は使えません", e.lineno)
        if fi.kind == "method" and not via_class:
            exprs = [f.value] + list(bound)
            allc = [self.obj_code(f.value, name)] + codes
        else:
            exprs, allc = list(bound), codes
        if fi.kind == "method" and not via_class:
            return self.ordered(exprs, allc, lambda c: self.mcall(fi, c))
        return self.ordered(exprs, allc, lambda c: f"{fi.cname}({', '.join(c)})")

    # ------------------------------------------------------------ 演算子
    def class_binop_code(self, op, l: str, lt, r: str, rt) -> str:
        fi, _ = self.inf.binop_method(op, lt, rt)
        name = BINOP_DUNDERS[type(op)]
        if isinstance(lt, TClass) and fi is self.inf.classes[lt.name].methods.get(name):
            if isinstance(fi.params[1].ty, TUnion):
                r = self.union_code(r, rt, fi.params[1].ty, fi.node)
            return self.mcall(fi, [l, r])
        if isinstance(fi.params[1].ty, TUnion):
            l = self.union_code(l, lt, fi.params[1].ty, fi.node)
        return self.mcall(fi, [r, l])  # 反射メソッド: 右辺が self、左辺が other

    def class_inplace_code(self, op, lt):
        name = BINOP_DUNDERS.get(type(op))
        return self.inf.classes[lt.name].methods.get("__i" + name[2:]) if name else None

    def class_unary_code(self, op, x: str, t) -> str:
        return self.mcall(self.inf.classes[t.name].methods[UNARY_DUNDERS[type(op)]], [x])

    def class_compare_code(self, op, a: str, at, b: str, bt) -> str | None:
        """クラスの値を含む比較。通常の経路（C++ の演算子）でよいときは None。"""
        if isinstance(op, (ast.Is, ast.IsNot)):
            if isinstance(at, TClass) and bt == NONE:
                res = f"({a} == nullptr)"
            elif at == NONE and isinstance(bt, TClass):
                res = f"({b} == nullptr)"
            elif isinstance(at, TClass) and isinstance(bt, TClass):
                res = f"({a}.get() == {b}.get())"
            else:
                return None
            return res if isinstance(op, ast.Is) else f"(!{res})"
        if isinstance(op, (ast.In, ast.NotIn)):
            if isinstance(bt, TClass):
                res = self.mcall(self.inf.dunder(bt, '__contains__'), [b, a])
                return res if isinstance(op, ast.In) else f"(!{res})"
            return None
        name = COMPARE_DUNDERS[type(op)]
        if isinstance(op, (ast.Eq, ast.NotEq)):
            if isinstance(at, TClass) and bt == NONE or at == NONE and isinstance(bt, TClass):
                x = a if isinstance(at, TClass) else b
                return f"({x} {'==' if isinstance(op, ast.Eq) else '!='} nullptr)"
            return None  # 生成した operator== / operator!= を使う（__eq__ がなければ、ポインタの比較）
        if isinstance(at, TClass):
            fi = self.inf.dunder(at, name)
            if fi is not None:
                return self.mcall(fi, [a, b])
        opposite = {"__gt__": "__lt__", "__lt__": "__gt__", "__ge__": "__le__", "__le__": "__ge__"}[name]
        fi = self.inf.dunder(bt, opposite) if isinstance(bt, TClass) else None
        if fi is not None:
            return self.mcall(fi, [b, a])
        return None

    def class_truth(self, code: str, t) -> str:
        ci = self.inf.classes[t.name]
        b, n = ci.methods.get("__bool__"), ci.methods.get("__len__")
        if self.called(b):
            return self.mcall(b, [code])
        if self.called(n):
            return f"({self.mcall(n, [code])} != 0)"
        return f"({code} != nullptr)"

    def class_iter_code(self, code: str, t) -> str:
        fi = self.inf.classes[t.name].methods["__iter__"]
        return f"rt::IterList({self.mcall(fi, [code])})"

    # ------------------------------------------------------------ クラス本体
    def st_ClassDef(self, s: ast.ClassDef) -> None:
        ci = self.inf.classes[s.name]
        if ci not in self.live_classes():  # 出力しないクラスの、クラス変数の代入も出力しない
            if any(not inert_class_value(st.value) for st in ci.body_stmts):
                raise CompileError("使われない class の本体の式は未対応です", s.lineno)
            return
        saved = self.scope
        self.scope = ci.body_scope
        try:
            self.stmts(ci.body_stmts)
        finally:
            self.scope = saved
