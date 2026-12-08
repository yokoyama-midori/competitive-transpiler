"""str のメソッド、str.format、`%` による書式の、型推論とコード生成。

メソッドは、引数の個数と種類、戻り値の型の表（STR_SPECS）で検査する。書式文字列は、文字列リテラルの
ときだけ対応し、変換時に分解して、f 文字列と同じ rt::Format の呼び出しに直す。
"""

from __future__ import annotations

import ast
import re
import string

from .errors import CompileError
from .libs import LIBS
from .types import BOOL, BOTTOM, BYTES, FLOAT, INT, NONE, STR, TIter, TList, TOpt, TTuple, TUnion, TVTuple, Type, is_intlike, scalar_arms, unopt

# 引数の種類: s = str、i = int、oi = int か None、ns = str か None、S = str か str の tuple、b = bool
STR_LIST = TList(STR)
PARTS = TTuple((STR, STR, STR))
# 名前 -> (最小の引数数, 最大の引数数, 引数の種類, 戻り値の型, 省略した引数の C++ での既定値)
STR_SPECS: dict[str, tuple] = {
    "count": (1, 3, ("s", "oi", "oi"), INT, ("", "std::nullopt", "std::nullopt")),
    "find": (1, 3, ("s", "oi", "oi"), INT, ("", "std::nullopt", "std::nullopt")),
    "rfind": (1, 3, ("s", "oi", "oi"), INT, ("", "std::nullopt", "std::nullopt")),
    "index": (1, 3, ("s", "oi", "oi"), INT, ("", "std::nullopt", "std::nullopt")),
    "rindex": (1, 3, ("s", "oi", "oi"), INT, ("", "std::nullopt", "std::nullopt")),
    "startswith": (1, 3, ("S", "oi", "oi"), BOOL, ("", "std::nullopt", "std::nullopt")),
    "endswith": (1, 3, ("S", "oi", "oi"), BOOL, ("", "std::nullopt", "std::nullopt")),
    "strip": (0, 1, ("ns",), STR, ("std::optional<rt::Str>()",)),
    "lstrip": (0, 1, ("ns",), STR, ("std::optional<rt::Str>()",)),
    "rstrip": (0, 1, ("ns",), STR, ("std::optional<rt::Str>()",)),
    "split": (0, 2, ("ns", "i"), STR_LIST, ("std::optional<rt::Str>()", "INT64_C(-1)")),
    "rsplit": (0, 2, ("ns", "i"), STR_LIST, ("std::optional<rt::Str>()", "INT64_C(-1)")),
    "splitlines": (0, 1, ("b",), STR_LIST, ("false",)),
    "partition": (1, 1, ("s",), PARTS, ("",)),
    "rpartition": (1, 1, ("s",), PARTS, ("",)),
    "replace": (2, 3, ("s", "s", "i"), STR, ("", "", "INT64_C(-1)")),
    "zfill": (1, 1, ("i",), STR, ("",)),
    "rjust": (1, 2, ("i", "s"), STR, ("", 'rt::Str(" ")')),
    "ljust": (1, 2, ("i", "s"), STR, ("", 'rt::Str(" ")')),
    "center": (1, 2, ("i", "s"), STR, ("", 'rt::Str(" ")')),
    "removeprefix": (1, 1, ("s",), STR, ("",)),
    "removesuffix": (1, 1, ("s",), STR, ("",)),
}
for _n in ("upper", "lower", "capitalize", "title", "swapcase", "casefold"):
    STR_SPECS[_n] = (0, 0, (), STR, ())
for _n in ("isalpha", "isalnum", "isascii", "isdecimal", "isdigit", "islower", "isnumeric", "isspace", "isupper"):
    STR_SPECS[_n] = (0, 0, (), BOOL, ())
# キーワード引数を受け付けるメソッド: 名前 -> 位置の順に並べたキーワード名
STR_KEYWORDS = {"split": ("sep", "maxsplit"), "rsplit": ("sep", "maxsplit"), "splitlines": ("keepends",)}

RUNTIME_FUNCS = {
    "count": "StrCount", "find": "StrFind", "rfind": "StrRFind", "index": "StrIndex", "rindex": "StrRIndex",
    "startswith": "StrStartsWith", "endswith": "StrEndsWith", "partition": "Partition", "rpartition": "RPartition",
    "replace": "ReplaceN", "zfill": "ZFill", "removeprefix": "RemovePrefix", "removesuffix": "RemoveSuffix",
    "capitalize": "Capitalize", "title": "Title", "swapcase": "SwapCase", "casefold": "Lower", "upper": "Upper",
    "lower": "Lower", "isalpha": "IsAlpha", "isalnum": "IsAlnum", "isascii": "IsAscii", "isdecimal": "IsDigit",
    "isdigit": "IsDigit", "islower": "IsLower", "isnumeric": "IsDigit", "isspace": "IsSpaceStr", "isupper": "IsUpper",
}


def is_none(e: ast.expr) -> bool:
    return isinstance(e, ast.Constant) and e.value is None


class FormatPlan:
    """書式文字列を分解した結果。items は、('lit', 文字列) か、('arg', 引数の番号, 変換, 書式指定)。"""

    def __init__(self, items: list, args: list[ast.expr], star_types: list[Type] | None = None,
                 star_list: bool = False, star_tuple: bool = False) -> None:
        self.items = items
        self.args = args  # 評価する順の引数（式、または（式, 型）の組）
        self.star_types = star_types  # `format(*t)` のとき: 位置引数の型
        self.star_list = star_list  # `format(*t)` の t を、先に AsList するか
        self.star_tuple = star_tuple  # `format(*t)` の t が、固定長の tuple か


class StrInfer:
    """Infer に混ぜる、str のメソッドと書式の型推論。"""

    # ------------------------------------------------------------ メソッド
    def str_method(self, e: ast.Call, scope, name: str) -> Type:
        f = e.func
        a = e.args
        if name == "encode":  # 文字列を bytes にする（エンコーディングは、UTF-8 のみ。ASCII 以外は、バイト列のまま）
            if len(a) > 2 or e.keywords:
                raise CompileError("encode の引数は 0〜2 個の位置引数です", e.lineno)
            for x in a:
                self.ty(x, scope)
            return BYTES
        if name == "format":
            return self.str_format(e, scope)
        if name == "join":
            if e.keywords:
                raise CompileError("str.join のキーワード引数は未対応です", e.lineno)
            self.args_exact(e, 1, "join")
            t = self.ty(a[0], scope)
            if isinstance(t, TList) and isinstance(t.elem, TUnion) and STR in t.elem.arms:  # ユニオン型の要素の list: 要素を str として読む（実行時に検査して取り出す）
                t = self.narrow_union(a[0], t, t, TList(STR), "join")
            lv = None if t == BOTTOM else self.as_list_type(t)
            if t != BOTTOM and (lv is None or unopt(lv.elem) not in (STR, BOTTOM)):
                raise CompileError(f"join の引数は str を要素とする list / tuple などです（{t}）", e.lineno)
            return STR
        spec = STR_SPECS.get(name)
        if spec is None:
            raise CompileError(f"str のメソッド {name} は未対応です", e.lineno)
        lo, hi, kinds, ret, _ = spec
        names = STR_KEYWORDS.get(name, ())
        pos: list[ast.expr | None] = list(a) + [None] * (hi - len(a))
        if len(a) > hi:
            raise CompileError(f"str.{name} の引数は {lo}〜{hi} 個です", e.lineno)
        for k in e.keywords:
            if k.arg not in names:
                raise CompileError(f"str.{name} のキーワード引数 {k.arg} は未対応です", e.lineno)
            i = names.index(k.arg)
            if i < len(a) or pos[i] is not None:
                raise CompileError(f"str.{name} の引数 {k.arg} が二重に渡されています", e.lineno)
            pos[i] = k.value
        if sum(1 for x in pos if x is not None) < lo or any(x is None for x in pos[:lo]):
            raise CompileError(f"str.{name} の引数は {lo}〜{hi} 個です", e.lineno)
        for x, kind in zip(pos, kinds):
            if x is None:
                continue
            t = self.ty(x, scope)
            self.check_str_arg(kind, x, t, name)
        self.str_args[id(e)] = (pos, kinds)
        return ret

    def check_str_arg(self, kind: str, x: ast.expr, t: Type, name: str) -> None:
        t = unopt(t)
        if t == BOTTOM:
            return
        ok = {
            "s": t == STR,
            "i": is_intlike(t),
            "oi": is_intlike(t) or is_none(x),
            "ns": t == STR or is_none(x),
            "b": t in (BOOL, INT),
            "S": t == STR or (isinstance(t, TTuple) and all(y == STR for y in t.elems))
                 or (isinstance(t, TVTuple) and t.elem == STR),
        }[kind]
        if not ok:
            want = {"s": "str", "i": "int", "oi": "int または None", "ns": "str または None", "b": "bool",
                    "S": "str、または str の tuple"}[kind]
            raise CompileError(f"str.{name} の引数は {want} です（{t}）", getattr(x, "lineno", None))

    # ------------------------------------------------------------ str.format
    def str_format(self, e: ast.Call, scope) -> Type:
        f = e.func
        assert isinstance(f, ast.Attribute)
        if not (isinstance(f.value, ast.Constant) and isinstance(f.value.value, str)):
            raise CompileError("str.format は、書式文字列が文字列リテラルの形のみ対応しています", e.lineno)
        if any(k.arg is None for k in e.keywords):
            raise CompileError("** による展開は未対応です", e.lineno)
        try:
            parsed = list(string.Formatter().parse(f.value.value))
        except ValueError as ex:
            raise CompileError(f"書式文字列が不正です: {ex}", e.lineno)
        star: ast.expr | None = None
        star_types: list[Type] = []
        star_list = False
        star_tuple = False
        if any(isinstance(x, ast.Starred) for x in e.args):
            if e.keywords:
                raise CompileError("str.format の星付き引数とキーワード引数の併用は未対応です", e.lineno)
            if len(e.args) != 1 or not isinstance(e.args[0], ast.Starred):
                raise CompileError("str.format の星付き引数は、1 個だけ渡す形のみ対応しています", e.lineno)
            star = e.args[0].value
            need = self.format_positional_count(parsed, e)
            st = self.tyv(star, scope)
            if isinstance(st, TTuple):
                if need > len(st.elems):
                    raise CompileError(f"書式文字列の {{}} の数 {need} が、tuple の要素数 {len(st.elems)} を超えています",
                                       e.lineno)
                star_types = list(st.elems[:need])
                star_tuple = True
            elif st != BOTTOM:
                lv = self.as_list_type(st)
                if lv is None:
                    raise CompileError(f"str.format の *{st} は未対応です", e.lineno)
                star_types = [lv.elem] * need
                star_list = isinstance(st, TIter)
            else:
                star_types = [BOTTOM] * need
                star_list = True
            positional = []
            for i in range(need):
                sub = ast.Subscript(value=star, slice=ast.Constant(value=i), ctx=ast.Load())
                ast.copy_location(sub, e)
                positional.append(sub)
            order = positional
            types = {id(x): t for x, t in zip(positional, star_types)}
            named: dict[str, ast.expr] = {}
        else:
            positional = list(e.args)
            named = {k.arg: k.value for k in e.keywords}
            order = positional + [k.value for k in e.keywords]
            types = {id(x): self.ty(x, scope) for x in order}
        items: list = []
        auto = 0
        manual = False
        for literal, field, spec, conv in parsed:
            if literal:
                items.append(("lit", literal))
            if field is None:
                continue
            if conv not in (None, "r", "s"):
                raise CompileError(f"書式の変換 !{conv} は未対応です", e.lineno)
            if spec and ("{" in spec or "}" in spec):
                raise CompileError("書式指定の中の {} は未対応です", e.lineno)
            if field == "":
                if manual:
                    raise CompileError("書式文字列で、自動の番号付きと手動の番号付きの {} を混ぜられません", e.lineno)
                idx = auto
                auto += 1
                if idx >= len(positional):
                    raise CompileError(f"書式文字列の {{}} の数が、引数の数 {len(positional)} を超えています", e.lineno)
                arg = positional[idx]
            elif field.isdigit():
                if auto:
                    raise CompileError("書式文字列で、自動の番号付きと手動の番号付きの {} を混ぜられません", e.lineno)
                manual = True
                if int(field) >= len(positional):
                    raise CompileError(f"書式文字列の番号 {field} が、引数の数 {len(positional)} を超えています", e.lineno)
                arg = positional[int(field)]
            elif field.isidentifier():
                if field not in named:
                    raise CompileError(f"書式文字列の名前 {field} の引数がありません", e.lineno)
                arg = named[field]
            else:
                raise CompileError(f"書式文字列の {{{field}}} は未対応です（属性や添字の参照）", e.lineno)
            t = types[id(arg)]
            if spec and conv is None and t not in (BOTTOM, INT, BOOL, FLOAT, STR) and t not in LIBS.formattable_types \
                    and scalar_arms(t) is None:
                raise CompileError(f"{t} には書式指定を使えません", e.lineno)
            items.append(("arg", order.index(arg), conv, spec))
        if star is not None:
            items = [("sarg", it[1], it[2], it[3]) if it[0] == "arg" else it for it in items]
            self.format_plans[id(e)] = FormatPlan(items, [star], star_types=star_types, star_list=star_list,
                                                  star_tuple=star_tuple)
        else:
            self.format_plans[id(e)] = FormatPlan(items, order)
        return STR

    def format_positional_count(self, parsed: list, e: ast.Call) -> int:
        """書式文字列が参照する位置引数の個数（自動番号と手動番号）。"""
        auto = 0
        manual: int | None = None
        for literal, field, spec, conv in parsed:
            if field is None:
                continue
            if field == "":
                auto += 1
            elif field.isdigit():
                manual = max(manual or 0, int(field) + 1)
        if auto and manual is not None:
            raise CompileError("書式文字列で、自動の番号付きと手動の番号付きの {} を混ぜられません", e.lineno)
        return auto if auto else (manual or 0)

    # ------------------------------------------------------------ % による書式
    PERCENT_RE = re.compile(r"%(?:\((?P<key>[^)]*)\))?(?P<flags>[-+ #0]*)(?P<width>\*|\d+)?"
                            r"(?:\.(?P<prec>\*|\d+))?[hlL]?(?P<type>[diouxXeEfFgGcrsa%])")

    def percent_format(self, node: ast.BinOp, scope, rt: Type) -> Type:
        fmt = node.left.value  # type: ignore[attr-defined]
        right = node.right
        if rt == BOTTOM:  # 右辺の型が、まだ決まっていない（後の周回で決まる）
            return STR
        if isinstance(right, ast.Tuple):
            if any(isinstance(x, ast.Starred) for x in right.elts):
                raise CompileError("% 書式の右辺の星付きの要素は未対応です", node.lineno)
            args: list = [("expr", x) for x in right.elts]
            types = [self.ty(x, scope) for x in right.elts]
        elif isinstance(rt, TTuple):
            args = [("get", right, i) for i in range(len(rt.elems))]
            types = list(rt.elems)
        else:
            args = [("expr", right)]
            types = [rt]
        items: list = []
        pos = 0
        used = 0
        for m in self.PERCENT_RE.finditer(fmt):
            if m.start() > pos:
                items.append(("lit", fmt[pos:m.start()].replace("%%", "%")))
            pos = m.end()
            if m.group("key") is not None:
                raise CompileError("% 書式の %(名前)s の形は未対応です", node.lineno)
            ty = m.group("type")
            if ty == "%":
                items.append(("lit", "%"))
                continue
            if ty == "a":
                raise CompileError("% 書式の %a は未対応です", node.lineno)
            star: dict[str, tuple] = {}  # 幅と精度の * は、値より前の引数（幅、精度の順）から取る
            for part in ("width", "prec"):
                if (m.group(part) or "") == "*":
                    if used >= len(args):
                        raise CompileError("% 書式の変換の数に対して、引数が足りません（TypeError: not enough arguments）", node.lineno)
                    if types[used] not in (BOTTOM, INT, BOOL):
                        raise CompileError(f"% 書式の * に {types[used]} は使えません（TypeError: * wants int）", node.lineno)
                    star[part] = ("arg", used)
                    used += 1
            if used >= len(args):
                raise CompileError("% 書式の変換の数に対して、引数が足りません（TypeError: not enough arguments）", node.lineno)
            t = types[used]
            if ty in "diouxXeEfFgG" and t not in (BOTTOM, INT, BOOL, FLOAT):
                raise CompileError(f"% 書式の %{ty} に {t} は使えません（TypeError）", node.lineno)
            if ty == "c" and t not in (BOTTOM, INT, BOOL, STR):
                raise CompileError(f"% 書式の %c に {t} は使えません（TypeError）", node.lineno)
            items.append(("pf", used, m.group("flags"), star.get("width", m.group("width") or ""),
                          star.get("prec", m.group("prec")), ty))
            used += 1
        if pos < len(fmt):
            items.append(("lit", fmt[pos:].replace("%%", "%")))
        if used != len(args):
            raise CompileError(
                "% 書式の変換の数に対して、引数が多すぎます（TypeError: not all arguments converted）", node.lineno)
        self.percent_plans[id(node)] = (items, args)
        return STR


class StrGen:
    """CodeGen に混ぜる、str のメソッドと書式のコード生成。"""

    def str_arg_code(self, x: ast.expr, kind: str) -> str:
        if isinstance(self.type_of(x), TOpt):  # Optional は値を取り出す（None なら TypeError）
            code = self.str_arg_code_raw(x, kind, self.unwrap(self.cg(x), "TypeError", "argument must be str, not NoneType"))
            return code
        return self.str_arg_code_raw(x, kind, None)

    def str_arg_code_raw(self, x: ast.expr, kind: str, code: str | None) -> str:
        if code is not None:
            t = unopt(self.type_of(x))
            if kind == "oi":
                return self.opt_bound(f"std::optional<rt::Int>({self.as_int(code, t)})")
            if kind == "ns":
                return f"std::optional<rt::Str>({code})"
            if kind == "i":
                return self.as_int(code, t)
            if kind == "b":
                return f"rt::Truth({code})"
            if kind == "S" and t != STR:
                return f"rt::AsStrList({code})"
            return code
        if kind == "oi":
            return "std::nullopt" if is_none(x) else self.opt_bound(f"std::optional<rt::Int>({self.as_int(self.cg(x), self.type_of(x))})")
        if kind == "ns":
            return "std::optional<rt::Str>()" if is_none(x) else f"std::optional<rt::Str>({self.cg(x)})"
        if kind == "i":
            return self.as_int(self.cg(x), self.type_of(x))
        if kind == "b":
            return f"rt::Truth({self.cg(x)})"
        if kind == "S" and self.type_of(x) != STR:
            return f"rt::AsStrList({self.cg(x)})"
        return self.cg(x)

    def cg_str_method(self, e: ast.Call) -> str:
        f = e.func
        n = f.attr
        if n == "format":
            return self.str_format_code(e)
        if n == "encode":
            return f"rt::Bytes({self.cg(f.value)})"
        recv = self.recv_code(f)
        if n == "join":
            src = e.args[0]
            raw = self.type_of(src)
            code = self.cg(src, None if id(src) in self.inf.union_applied else TList(STR))  # ユニオン型の要素の list は、そのまま作り、あとで str として読み取る
            if isinstance(raw, TOpt):
                code = self.unwrap(code, "TypeError", "can only join an iterable")
            lv = self.inf.as_list_type(unopt(raw))
            if isinstance(unopt(raw), TIter) and lv is not None and lv.elem == STR:
                return self.ordered([f.value, src], [recv, code], lambda c: f"rt::JoinIter({c[0]}, {c[1]})")
            code = self.as_list_code(code, raw)
            if lv is not None and isinstance(lv.elem, TOpt):
                code = f"rt::UnwrapList({code})"  # 要素が Optional の list は、値の list にする（None なら TypeError）
            return self.ordered([f.value, src], [recv, code], lambda c: f"rt::Join({c[0]}, {c[1]})")
        pos, kinds = self.inf.str_args[id(e)]
        _, _, _, _, defaults = STR_SPECS[n]
        present = [x for x in pos if x is not None]
        codes = [self.str_arg_code(x, k) for x, k in zip(pos, kinds) if x is not None]

        def build(c: list[str]) -> str:
            it = iter(c[1:])
            full = [next(it) if x is not None else defaults[i] for i, x in enumerate(pos)]
            r = c[0]
            if n in ("strip", "lstrip", "rstrip"):
                mode = {"strip": 0, "lstrip": 1, "rstrip": 2}[n]
                if pos[0] is None:
                    return f"rt::{ {'strip': 'Strip', 'lstrip': 'LStrip', 'rstrip': 'RStrip'}[n] }({r})"
                return f"rt::StripChars({r}, {full[0]}, {mode})"
            if n == "split":
                if all(x is None for x in pos):
                    return f"rt::Split({r})"
                return f"rt::SplitN({r}, {full[0]}, {full[1]})"
            if n == "rsplit":
                return f"rt::RSplitN({r}, {full[0]}, {full[1]})"
            if n == "splitlines":
                return f"rt::SplitLines({r}, {full[0]})"
            if n in ("rjust", "ljust", "center"):
                mode = {"rjust": 0, "ljust": 1, "center": 2}[n]
                return f"rt::Justify({r}, {full[0]}, {full[1]}, {mode})"
            if n in ("startswith", "endswith") and self.type_of(pos[0]) != STR:
                return f"rt::{RUNTIME_FUNCS[n]}Any({r}, {', '.join(full)})"
            return f"rt::{RUNTIME_FUNCS[n]}({', '.join([r] + full)})"

        return self.ordered([f.value] + present, [recv] + codes, build)

    # ------------------------------------------------------------ 書式
    def format_piece(self, code: str, t: Type, conv: str | None, spec: str) -> str:
        if spec and conv is None and isinstance(t, TOpt):
            code = self.unwrap(code, "TypeError", "unsupported format string passed to NoneType.__format__")
        if conv == "r":
            code = f"rt::Str(rt::Repr({code}))"
        elif conv == "s":
            code = f"rt::Str(rt::ToStr({code}))"
        return f"rt::Format({code}, {self.cpp_str_lit(spec)})" if spec else f"rt::ToStr({code})"

    def cpp_str_lit(self, s: str) -> str:
        from .codegen import cpp_str
        return cpp_str(s)

    def str_format_code(self, e: ast.Call) -> str:
        from .codegen import cpp_str
        plan = self.inf.format_plans[id(e)]
        if plan.star_types is not None:
            seq = self.cg(plan.args[0])
            if plan.star_list:
                seq = f"rt::AsList({seq})"
            seq_name = self.new_tmp("f")
            decls = [f"auto {seq_name} = {seq};"]
            parts = ["rt::Str()"]
            for item in plan.items:
                if item[0] == "lit":
                    parts.append(cpp_str(item[1]))
                else:
                    _, i, conv, spec = item
                    code = f"std::get<{i}>({seq_name})" if plan.star_tuple else f"rt::At({seq_name}, {i})"
                    parts.append(self.format_piece(code, plan.star_types[i], conv, spec))
            return "([&]() { " + " ".join(decls) + " return (" + " + ".join(parts) + "); })()"
        names = [self.new_tmp("f") for _ in plan.args]
        decls = [f"auto {n} = {self.cg(x)};" for n, x in zip(names, plan.args)]
        parts = ["rt::Str()"]
        for item in plan.items:
            if item[0] == "lit":
                parts.append(cpp_str(item[1]))
            else:
                _, i, conv, spec = item
                parts.append(self.format_piece(names[i], self.type_of(plan.args[i]), conv, spec))
        return "([&]() { " + " ".join(decls) + " return (" + " + ".join(parts) + "); })()"

    def percent_spec(self, flags: str, width: str, prec: str | None, ty: str, t: Type) -> str:
        left = "-" in flags
        spec = ""
        numeric = ty in "diouxXeEfFgG"
        if left:
            spec += "<"
        elif ty in "src" or (ty == "c"):
            spec += ">"
        if "+" in flags and numeric:
            spec += "+"
        elif " " in flags and numeric:
            spec += " "
        if "#" in flags:
            spec += "#"
        if "0" in flags and not left and numeric:
            spec += "0"
        spec += width
        if prec is not None:
            spec += "." + prec
        spec += {"d": "d", "i": "d", "u": "d", "s": "", "r": "", "c": ""}.get(ty, ty)
        return spec

    def percent_code(self, e: ast.BinOp) -> str:
        from .codegen import cpp_str
        items, args = self.inf.percent_plans[id(e)]
        names, decls, types = [], [], []
        for a in args:
            n = self.new_tmp("p")
            names.append(n)
            if a[0] == "expr":
                decls.append(f"auto {n} = {self.cg(a[1])};")
                types.append(self.type_of(a[1]))
            else:
                tup = self.cg(a[1])
                decls.append(f"auto {n} = std::get<{a[2]}>({tup});")
                types.append(self.type_of(a[1]).elems[a[2]])
        parts = ["rt::Str()"]
        for item in items:
            if item[0] == "lit":
                parts.append(cpp_str(item[1]))
                continue
            _, i, flags, width, prec, ty = item
            v, t = names[i], types[i]
            if ty == "s":
                v = f"rt::Str(rt::ToStr({v}))"
            elif ty == "r":
                v = f"rt::Str(rt::Repr({v}))"
            elif ty == "c":
                v = f"rt::Str(rt::Chr({v}))" if t != STR else v
            elif ty in "diu":
                if self.int_overflow == "promote":  # float は、0 に向けて、整数にする。整数は、Int のまま（巨大な値を保つ）
                    v = f"rt::ToInt({v})" if t == FLOAT else f"((rt::Int)({v}))"
                else:
                    v = f"((int64_t)({v}))"
            if isinstance(width, tuple) or isinstance(prec, tuple):  # 幅か精度が、実行時に決まる
                wcode = f"static_cast<int64_t>({names[width[1]]})" if isinstance(width, tuple) else (width or "0")
                pcode = f"static_cast<int64_t>({names[prec[1]]})" if isinstance(prec, tuple) else (prec or "0")
                wgiven = "true" if (isinstance(width, tuple) or width) else "false"
                pgiven = "true" if (isinstance(prec, tuple) or prec is not None) else "false"
                parts.append(f"rt::Format({v}, rt::PercentSpec({cpp_str(flags)}, '{ty}', {wgiven}, {wcode}, {pgiven}, {pcode}))")
                continue
            spec = self.percent_spec(flags, width, prec, ty, t)
            parts.append(f"rt::Format({v}, {cpp_str(spec)})" if spec else f"rt::ToStr({v})")
        return "([&]() { " + " ".join(decls) + " return (" + " + ".join(parts) + "); })()"
