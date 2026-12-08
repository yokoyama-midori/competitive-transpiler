"""open(path, mode) が返すファイルオブジェクト（テキストファイル）。C++ の実装は runtime/47_file.h（rt::FileObj）。

対応するモード: `r`、`w`、`a`、`x`（と、`t` の付いたもの）。バイナリ（`b`）と、読み書き両用（`+`）は未対応。
エンコーディングは UTF-8 のみ（`encoding="utf-8"` は書ける。ほかの指定、`errors`、`newline` は未対応）。文字列は、変換器のほかの部分と同じく、バイト列として扱う。
メソッド: read、readline、readlines、write、writelines、close、flush。属性: closed、name、mode。
`for line in f`、`list(f)` などの反復（残りの行）と、`print(..., file=f)`、`sys.stdin = f`、`with open(...) as f`（パスが `try`/`finally` に書き換える）に使える。
"""

from __future__ import annotations

import ast

from ..errors import CompileError
from ..types import BOOL, BOTTOM, INT, NONE, STR, TDeque, TIter, TList, TSet, TVTuple, is_intlike
from .registry import INT_KIND, LIBS, OPT_INT_KIND, P, Kind, STR_KIND, _plain

LIBS.module("builtins.open", runtime=("47_file",))

FILE = LIBS.opaque_type("file", "rt::File", unionable=True)
FILE_ARG = Kind("str か int（ファイル記述子）", lambda t: t == STR or is_intlike(t),
                lambda gen, e, code, t: code if t == STR else INT_KIND.emit(gen, e, code, t))
LINES_KIND = Kind(
    "str の反復できる値",
    lambda t: t == BOTTOM or (isinstance(t, (TList, TSet, TDeque, TVTuple, TIter)) and t.elem in (STR, BOTTOM)),
    lambda gen, e, code, t: gen.as_list_code(code, t))
ENCODINGS = {"utf-8", "utf8", "utf_8", "u8", "utf"}


def check_open(infer, args: dict[str, ast.expr], types, e: ast.Call, scope):
    mode = args.get("mode")
    if mode is not None:
        if not (isinstance(mode, ast.Constant) and isinstance(mode.value, str)):
            raise CompileError("open のモードは、文字列の定数のみ対応しています", e.lineno)
        m = mode.value
        if not m or m[0] not in "rwax" or any(c not in "rwaxt" for c in m) or len(set(m)) != len(m) or sum(c in "rwax" for c in m) != 1:
            raise CompileError(f"open のモード {m!r} は未対応です（'r'、'w'、'a'、'x' と、't' のみ。バイナリと '+' は未対応）", e.lineno)
    for name in ("errors", "newline", "closefd", "opener"):
        if name in args:
            raise CompileError(f"open の引数 {name} は未対応です", e.lineno)
    enc = args.get("encoding")
    if enc is not None and not (isinstance(enc, ast.Constant) and (enc.value is None or (
            isinstance(enc.value, str) and enc.value.lower() in ENCODINGS))):
        raise CompileError("open の encoding は、UTF-8 のみ対応しています", e.lineno)
    return None


LIBS.func("open", [P("file", FILE_ARG), P("mode", STR_KIND, 'rt::Str("r")'), P("buffering", INT_KIND, ""),
                   P("encoding", Kind("str か None", lambda t: t in (STR, NONE), _plain), ""),
                   P("errors", STR_KIND, ""), P("newline", STR_KIND, ""), P("closefd", Kind("bool", lambda t: t == BOOL, _plain), ""),
                   P("opener", STR_KIND, "")],
          FILE, "rt::OpenFile({file}, {mode})", check=check_open)

LIBS.method(FILE, "read", [P("size", OPT_INT_KIND, "std::optional<int64_t>()")], STR, "rt::FileRead({self}, {size})")
LIBS.method(FILE, "readline", [P("size", OPT_INT_KIND, "std::optional<int64_t>()")], STR, "rt::FileReadline({self}, {size})")
LIBS.method(FILE, "readlines", [], TList(STR), "rt::FileReadlines({self})")
LIBS.method(FILE, "write", [P("s", STR_KIND)], INT, "rt::FileWrite({self}, {s})")
LIBS.method(FILE, "writelines", [P("lines", LINES_KIND)], NONE, "rt::FileWritelines({self}, {lines})")
LIBS.method(FILE, "close", [], NONE, "rt::FileClose({self})")
LIBS.method(FILE, "flush", [], NONE, "rt::FileFlush({self})")
LIBS.method(FILE, "fileno", [], INT, "rt::FileFileno({self})")
LIBS.attr(FILE, "closed", BOOL, "({self})->closed")
LIBS.attr(FILE, "name", STR, "({self})->name")
LIBS.attr(FILE, "mode", STR, "({self})->mode")
LIBS.iterable(FILE, STR)  # for line in f、list(f) など
