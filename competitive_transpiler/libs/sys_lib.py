"""sys: 標準入出力、再帰の上限など。sys.exit は、引数の型で分かれるので、infer.py と codegen.py に個別に書いてある。"""

from __future__ import annotations

from ..types import BYTES, INT, NONE, STR, TList
from .registry import BYTES_KIND, INT_KIND, LIBS, P, STR_KIND

LIBS.module("sys")

LIBS.func("sys.stdin.readline", [], STR, "rt::ReadLine()", callable_params=())
LIBS.func("sys.set_stdin", [P("s", STR_KIND)], NONE, "rt::SetStdin({s})")  # sys.stdin = io.StringIO(s)（__set_stdin(s) に書き換える）
LIBS.func("sys.stdin.read", [], STR, "rt::ReadAll()", callable_params=())
LIBS.func("sys.stdin.readlines", [], TList(STR), "rt::ReadLines()", callable_params=())
LIBS.func("sys.stdout.write", [P("s", STR_KIND)], INT, "rt::Write({s})", callable_params=(STR,))
LIBS.func("sys.stdin.buffer.readline", [], BYTES, "rt::Bytes(rt::ReadLine())", callable_params=())
LIBS.func("sys.stdin.buffer.read", [], BYTES, "rt::Bytes(rt::ReadAll())", callable_params=())
LIBS.func("sys.stdin.buffer.readlines", [], TList(BYTES), "rt::BytesList(rt::ReadLines())", callable_params=())
LIBS.func("sys.stdout.buffer.write", [P("b", BYTES_KIND)], INT, "rt::Write({b})", callable_params=(BYTES,))
LIBS.func("sys.stderr.write", [P("s", STR_KIND)], INT, "rt::WriteErr({s})", callable_params=(STR,))
LIBS.func("sys.stderr.flush", [], NONE, "rt::FlushErr()", callable_params=())
LIBS.func("sys.stdout.flush", [], NONE, "rt::Flush()", callable_params=())
LIBS.func("sys.setrecursionlimit", [P("limit", INT_KIND)], NONE, "rt::SetRecursionLimit({limit})")
LIBS.func("sys.set_int_max_str_digits", [P("maxdigits", INT_KIND)], NONE, "rt::Nop({maxdigits})")
LIBS.const("sys.maxsize", INT, "INT64_C(9223372036854775807)")
LIBS.const("sys.argv", TList(STR), "rt::Argv()")  # argv[0] は、スクリプトではなく、実行ファイルの名前
