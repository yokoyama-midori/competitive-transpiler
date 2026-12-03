"""標準ライブラリの機能モジュール: 登録表と、共通の部品（型付けと C++ の生成）。

ライブラリ 1 つの機能は、`competitive_transpiler/libs/<名前>.py` の 1 つのファイルで、次のものを宣言する。
  - 型（`opaque_type`）: 名前と、C++ の型名を持つ型
  - 関数とコンストラクタ（`func`）: パス、引数（名前、種類、既定値）、戻り値の型、C++ の式の書式
  - メソッド（`method`）と属性（`attr`）: 型ごと
  - 演算子（`binop`、`unary`）: (左の型、演算、右の型) から、結果の型と C++ の式の書式
  - 書式指定を使える型（`formattable`）と、モジュールの名前
`Infer` と `CodeGen` は、この表を引くだけで、ライブラリごとの分岐を持たない。引数の束縛（位置、キーワード、既定値）、型の検査、
評価順を保った C++ の式の組み立ては、ここで 1 か所に行う。

C++ の式の書式は、`str.format` の形で、引数の名前（`{year}`）と、メソッドの受け手（`{self}`）、演算子の左右（`{l}`、`{r}`）、
単項演算の対象（`{x}`）を入れる。表で書けない検査は、`check` に関数を渡す。
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from ..errors import CompileError
from ..types import BOOL, BOTTOM, BYTES, INT, NONE, STR, TFunc, TOpaque, TOpt, Type, is_intlike, is_numeric, unopt

if TYPE_CHECKING:
    from ..codegen import CodeGen
    from ..infer import Infer
    from ..inference_model import Scope

REQUIRED = None  # 省略できない引数の、既定値


@dataclass(frozen=True)
class Kind:
    """引数の種類: 受け入れる型の判定と、C++ の式への変換。"""

    name: str
    accepts: Callable[[Type], bool]
    emit: Callable[[Any, ast.expr, str, Type], str]  # (CodeGen, 式, C++ の式, 式の型) -> C++ の式
    # 型を持たない標準ライブラリの名前（sys.stdout など）を、そのまま渡せる引数。型付けも出力もせず、名前の文字列を C++ の式の代わりにする
    natives: tuple[str, ...] = ()


def _plain(gen: Any, e: ast.expr, code: str, t: Type) -> str:
    return code


def _int_emit(gen: Any, e: ast.expr, code: str, t: Type) -> str:
    """ライブラリの関数は、64 ビットの整数で動く。promote のとき、Int は、int64_t に変換する（範囲を超える値は、OverflowError）"""
    if gen.int_overflow == "promote" and t != BOOL:
        return f"rt::IdxOf({code})"
    return gen.as_int(code, t)


INT_KIND = Kind("int", lambda t: is_intlike(t), _int_emit)
# 任意の大きさの整数を、そのまま受ける関数の引数（ランタイムが、Int の版を持つ）
INT_FULL_KIND = Kind("int", lambda t: is_intlike(t), lambda gen, e, code, t: gen.as_int(code, t))
STR_KIND = Kind("str", lambda t: t == STR, _plain)
BYTES_KIND = Kind("bytes", lambda t: t == BYTES, _plain)


def _opt_int_emit(gen: Any, e: ast.expr, code: str, t: Type) -> str:
    if t == NONE:
        return "std::optional<int64_t>()"
    if isinstance(t, TOpt):
        return gen.opt_bound(code)
    return gen.opt_bound(f"std::optional<rt::Int>({gen.as_int(code, t)})")


OPT_INT_KIND = Kind("int か None", lambda t: t == NONE or is_intlike(unopt(t)), _opt_int_emit)


@dataclass(frozen=True)
class P:
    """関数やメソッドの引数。default は C++ の式（省略できないなら REQUIRED）。"""

    name: str
    kind: Kind
    default: str | None = REQUIRED
    kwonly: bool = False  # キーワードでだけ渡せる（`*` の後ろの）引数
    none_error: str | None = None


@dataclass(frozen=True)
class FuncSpec:
    path: str  # 関数とコンストラクタは、標準ライブラリのパス。メソッドは、メソッド名
    params: tuple[P, ...]
    returns: Type | Callable[[dict[str, Type]], Type]
    cpp: str
    check: Callable[[Any, dict[str, ast.expr], dict[str, Type], ast.Call, Any], Type | None] | None = None  # Type を返すと、それが戻り値の型
    receiver: Type | None = None  # メソッドの、受け手の型
    lib: str = ""  # 宣言したライブラリの名前（使ったライブラリの記録に使う）
    rest: "P | None" = None  # 可変長の位置引数（`*args`）。cpp では、すべてをコンマで連結した {*} で使う
    build: Callable[[dict[str, str]], str] | None = None  # cpp の書式で書けないとき、引数の C++ の式（名前ごと）から式を組み立てる関数

    callable_type: TFunc | None = None


@dataclass(frozen=True)
class AttrSpec:
    returns: Type
    cpp: str


@dataclass(frozen=True)
class OpSpec:
    left: Any  # 型、または "int"（int と bool）
    right: Any
    returns: Type
    cpp: str


def _kinds(spec: FuncSpec, args: dict[str, Any]) -> dict[str, Kind]:
    """引数の名前 -> 種類（可変長の位置引数は、`*0`、`*1`、…）。"""
    kinds = {p.name: p.kind for p in spec.params}
    if spec.rest is not None:
        for name in args:
            if name.startswith("*"):
                kinds[name] = spec.rest.kind
    return kinds


class Registry:
    def __init__(self) -> None:
        self.types: set[Type] = set()
        self.modules: list[str] = []  # SUPPORTED_MODULES に足す、モジュールの名前
        self.module_paths: set[str] = set()  # 属性の連なりを、パスとして解決できる名前（"datetime.date" など）
        self.funcs: dict[str, FuncSpec] = {}
        self.methods: dict[tuple[Type, str], FuncSpec] = {}
        self.attrs: dict[tuple[Type, str], AttrSpec] = {}
        self.binops: list[tuple[str, OpSpec]] = []
        self.unaries: dict[tuple[str, Type], OpSpec] = {}
        self.formattable_types: set[Type] = set()
        self.iterables: dict[Type, Type] = {}  # 反復できる、ライブラリの型 -> 反復したときの要素の型（C++ では rt::AsList が list にする）
        self.runtime: dict[str, tuple[str, ...]] = {}  # ライブラリ -> そのライブラリを使うとき出力するランタイムのファイル
        self.current = ""  # 登録中のライブラリ
        self.consts: dict[str, tuple[Type, str]] = {}  # 定数: パス -> (型, C++ の式)
        self.unary_names: set[str] = set()  # unary に登録された演算と関数の名前
        self.union_types: set[Type] = set()
        self.numeric_types: set[Type] = set()  # sum や join で、数として扱う型（int、float と同じ並びに入る）
        self.value_func_lib: dict[str, str] = {}  # 関数として渡せる関数 -> 宣言したライブラリ
        self.value_funcs: dict[str, tuple[Type, str]] = {}  # 引数 1 個の関数として渡せる関数（map(Fraction, xs) など）: パス -> (戻り値の型, C++ の式)

    # ------------------------------------------------------------ 登録
    def module(self, name: str, *paths: str, runtime: tuple[str, ...] = ()) -> None:
        """ライブラリの宣言を始める。runtime は、使うとき出力するランタイムのファイル（runtime/ORDER の名前）。
        ここに書いたファイルは、生成した C++ の名前からは選ばれず、このライブラリの関数、メソッドを使ったときだけ選ばれる。"""
        self.current = name
        self.runtime[name] = tuple(runtime)
        if name not in self.modules:
            self.modules.append(name)
        self.module_paths.add(name)
        self.module_paths.update(paths)

    def opaque_type(self, name: str, cpp: str, *, unionable: bool = False) -> TOpaque:
        t = TOpaque(name, cpp)
        self.register_type(t, unionable=unionable)
        return t

    def slice_type(self) -> TOpaque | None:
        """組み込みの slice オブジェクトの型（libs/slice_lib.py）。"""
        return next((t for t in self.types if t.name == "slice"), None)

    def func(self, path: str, params: list[P], returns: Type | Callable[[dict[str, Type]], Type], cpp: str,
             check: Callable | None = None, build: Callable[[dict[str, str]], str] | None = None,
             rest: P | None = None, callable_params: tuple[Type, ...] | None = None) -> None:
        callable_type = None
        if callable_params is not None:
            assert isinstance(returns, Type)
            callable_type = TFunc(frozenset(), callable_params, returns)
        self.funcs[path] = FuncSpec(path, tuple(params), returns, cpp, check, None, self.current, rest, build, callable_type)

    def method(self, recv: Type, name: str, params: list[P], returns: Type | Callable[[dict[str, Type]], Type],
               cpp: str, check: Callable | None = None, build: Callable[[dict[str, str]], str] | None = None,
               rest: P | None = None) -> None:
        self.methods[(recv, name)] = FuncSpec(name, tuple(params), returns, cpp, check, recv, self.current, rest, build)

    def attr(self, recv: Type, name: str, returns: Type, cpp: str) -> None:
        self.attrs[(recv, name)] = AttrSpec(returns, cpp)

    def binop(self, left: Any, op: str, right: Any, returns: Type, cpp: str) -> None:
        self.binops.append((op, OpSpec(left, right, returns, cpp)))

    def unary(self, op: str, t: Type, returns: Type, cpp: str) -> None:
        self.unaries[(op, t)] = OpSpec(t, None, returns, cpp)
        self.unary_names.add(op)

    def register_type(self, t: Type, numeric: bool = False, *, unionable: bool = False) -> None:
        """types.py に定数がある型（join の規則などで使う）を、ライブラリの型として登録する。"""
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

    # ------------------------------------------------------------ 問い合わせ
    def runtime_files(self) -> frozenset[str]:
        """宣言で選ぶランタイムのファイル（名前からは選ばない）。"""
        return frozenset(f for files in self.runtime.values() for f in files)

    def runtime_for(self, libs: set[str]) -> list[str]:
        """使ったライブラリが出力させるランタイムのファイル。"""
        return sorted({f for lib in libs for f in self.runtime.get(lib, ())})

    def getitem_call(self, e: ast.Subscript) -> ast.Call:
        """`obj[key]` を、`obj.__getitem__(key)` の呼び出しとして扱うための構文木（型付けと出力が、メソッドと同じ経路を通る）。"""
        cached = getattr(e, "_getitem_call", None)
        if cached is None:
            attr = ast.Attribute(value=e.value, attr="__getitem__", ctx=ast.Load())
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
            if o == op and self._match(spec.left, lt) and self._match(spec.right, rt):
                return spec
        return None

    # ------------------------------------------------------------ 型付け（Infer から）
    def bind(self, spec: FuncSpec, e: ast.Call) -> dict[str, ast.expr]:
        """位置引数とキーワード引数を、名前ごとにまとめる（個数、重複、必須を検査する）。"""
        what = spec.path if spec.receiver is None else f"{spec.receiver}.{spec.path}"
        if any(isinstance(a, ast.Starred) for a in e.args) or any(k.arg is None for k in e.keywords):
            raise CompileError(f"{what} の星付きの引数は未対応です", e.lineno)
        names = [p.name for p in spec.params]
        positional = [p.name for p in spec.params if not p.kwonly]
        if len(e.args) > len(positional) and spec.rest is None:
            raise CompileError(f"{what} の位置引数は、{len(positional)} 個までです", e.lineno)
        args: dict[str, ast.expr] = dict(zip(positional, e.args))
        for i, a in enumerate(e.args[len(positional):]):
            args[f"*{i}"] = a  # 可変長の位置引数
        for k in e.keywords:
            if k.arg not in names or k.arg in args:
                raise CompileError(f"{what} のキーワード {k.arg} は、未対応か、重複しています", e.lineno)
            args[k.arg] = k.value  # type: ignore[index]
        for p in spec.params:
            if p.default is REQUIRED and p.name not in args:
                raise CompileError(f"{what} に、引数 {p.name} が必要です", e.lineno)
        return args

    def type_call(self, infer: "Infer", spec: FuncSpec, e: ast.Call, scope: "Scope") -> Type:
        what = spec.path if spec.receiver is None else f"{spec.receiver}.{spec.path}"
        args = self.bind(spec, e)
        infer.used_libs.add(spec.lib)
        types: dict[str, Type] = {}
        kinds = _kinds(spec, args)
        for name, a in args.items():
            if kinds[name].natives and infer.native_path(a, scope) in kinds[name].natives:
                continue  # sys.stdout など（型を持たない）
            t = infer.tyv(a, scope)
            types[name] = t
            if t != BOTTOM and not kinds[name].accepts(t):
                raise CompileError(f"{what} の引数 {name} は {kinds[name].name} です（{t} が渡されています）", e.lineno)
        if spec.check is not None:
            override = spec.check(infer, args, types, e, scope)
            if override is not None:  # check が戻り値の型を決める（パターンの文字列から決まる型など）
                return override
        return spec.returns(types) if callable(spec.returns) else spec.returns

    def binop_type(self, op: str, lt: Type, rt: Type) -> Type | None:
        spec = self.find_binop(op, lt, rt)
        return spec.returns if spec is not None else None

    # ------------------------------------------------------------ C++ の生成（CodeGen から）
    def emit_call(self, gen: "CodeGen", spec: FuncSpec, e: ast.Call, receiver: ast.expr | None = None,
                  expected: Type | None = None) -> str:
        args = self.bind(spec, e)  # 型推論と同じ束縛（書いた順: 位置引数、可変長の位置引数 `*0`…、キーワード引数）
        given = list(args)
        exprs = list(args.values())
        kinds = _kinds(spec, args)

        def arg_code(x: ast.expr, n: str) -> str:
            if kinds[n].natives:
                p = gen.inf.native_path(x, gen.scope)
                if p in kinds[n].natives:
                    return p  # type: ignore[return-value]
            if kinds[n] in (INT_KIND, INT_FULL_KIND):
                if gen.type_of(x) == NONE:
                    return f"(static_cast<void>({gen.cg(x)}), std::optional<rt::Int>())"
                if isinstance(gen.type_of(x), TOpt):
                    return gen.cg(x)
            return kinds[n].emit(gen, x, gen.cg(x), gen.type_of(x))

        codes = [arg_code(x, n) for x, n in zip(exprs, given)]
        defaults = {p.name: p.default for p in spec.params if p.default is not REQUIRED}

        def build(c: list[str]) -> str:
            values: dict[str, str] = dict(defaults)  # type: ignore[arg-type]
            cs = c[1:] if receiver is not None else c
            cs = list(cs)
            prechecks = []
            params = {p.name: p for p in spec.params}
            for i, (name, expr) in enumerate(zip(given, exprs)):
                p = params.get(name)
                if (p is not None and p.none_error is not None and kinds[name] in (INT_KIND, INT_FULL_KIND)
                        and (gen.type_of(expr) == NONE or isinstance(gen.type_of(expr), TOpt))):
                    tmp = gen.new_tmp("arg")
                    prechecks.append(f"auto {tmp} = {cs[i]}; (void){gen.unwrap(tmp, 'TypeError', p.none_error)};")
                    cs[i] = tmp
            for i, (name, expr) in enumerate(zip(given, exprs)):
                if kinds[name] in (INT_KIND, INT_FULL_KIND):
                    typ = gen.type_of(expr)
                    if typ == NONE or isinstance(typ, TOpt):
                        value = gen.unwrap(cs[i], "TypeError", "'NoneType' object cannot be interpreted as an integer")
                        cs[i] = kinds[name].emit(gen, expr, value, INT if typ == NONE else unopt(typ))
            values.update(zip(given, cs))
            values["*"] = ", ".join(v for n, v in zip(given, cs) if n.startswith("*"))
            if receiver is not None:
                values["self"] = c[0]
            if "{result_ctype}" in spec.cpp:  # 戻り値の C++ の型（findall の list[str] と list[tuple] の違いなど）
                # 要素の型が未決定の空のコンテナ（Queue() など）は、代入先の型（expected）で補う
                values["result_ctype"] = gen.ct(gen.resolve_type(gen.type_of(e), expected, e), e, ": 戻り値")
            result = spec.build(values) if spec.build is not None else spec.cpp.format(**values)
            if prechecks:
                return "([&]() { " + " ".join(prechecks) + f" return {result}; }})()"
            return result

        if receiver is not None:
            # Optional の受け手は、None でないことを検査して取り出す（None なら AttributeError）
            recv = gen.recv_code(e.func) if isinstance(e.func, ast.Attribute) else gen.cg(receiver)
            return gen.ordered([receiver] + exprs, [recv] + codes, build)
        return gen.ordered(exprs, codes, build)

    def emit_attr(self, gen: "CodeGen", spec: AttrSpec, obj: ast.expr, attr: str = "") -> str:
        code = gen.cg(obj)
        if isinstance(gen.type_of(obj), TOpt):  # Optional の受け手は、None なら AttributeError
            code = gen.unwrap(code, "AttributeError", f"'NoneType' object has no attribute '{attr}'")
        return spec.cpp.format(self=code)

    def emit_binop(self, gen: "CodeGen", op: str, l: str, lt: Type, r: str, rt: Type) -> str:
        spec = self.find_binop(op, lt, rt)
        assert spec is not None
        lc = gen.as_int(l, lt) if is_intlike(lt) else l
        rc = gen.as_int(r, rt) if is_intlike(rt) else r
        return spec.cpp.format(l=lc, r=rc)

    def emit_unary(self, op: str, x: str, t: Type) -> str:
        return self.unaries[(op, t)].cpp.format(x=x)


LIBS = Registry()

# 数値（int、float、bool と、float に直せるライブラリの型）。double に直す
NUM_KIND = Kind("数値", lambda t: is_numeric(t) or ("float", t) in LIBS.unaries, lambda gen, e, code, t: gen.as_double(code))

