"""sys: standard streams, recursion limit, etc. sys.exit depends on the argument type and is handled separately in infer.py and codegen.py."""

from __future__ import annotations

from ..types import BOOL, BOTTOM, BYTES, INT, NONE, STR, TDeque, TIter, TList, TSet, TTuple, TVTuple
from .registry import BYTES_KIND, INT_KIND, Kind, LIBS, OPT_INT_KIND, P, STR_KIND

LIBS.module("sys")
# The supported Python version is CPython 3.12.2 (as on Codeforces).
_VERSION = (3, 12, 2, "final", 0)
_LEVEL_CODES = {"alpha": 0xA, "beta": 0xB, "candidate": 0xC, "final": 0xF}
_HEXVERSION = ((_VERSION[0] << 24) | (_VERSION[1] << 16) | (_VERSION[2] << 8)
               | (_LEVEL_CODES[_VERSION[3]] << 4) | _VERSION[4])
LIBS.const("sys.version_info", TTuple((INT, INT, INT, STR, INT)),
           f'std::make_tuple(rt::Int({_VERSION[0]}), rt::Int({_VERSION[1]}), '
           f'rt::Int({_VERSION[2]}), rt::Str("{_VERSION[3]}"), rt::Int({_VERSION[4]}))')
LIBS.const("sys.hexversion", INT, f"INT64_C({_HEXVERSION})")
LIBS.const("sys.version", STR,
           f'rt::Str("{_VERSION[0]}.{_VERSION[1]}.{_VERSION[2]} (main, Feb  6 2024, 20:11:03) [GCC 12.3.0]")')

TEXT_STREAM = LIBS.opaque_type("text stream", "rt::TextStream", unionable=True)


def _lines_code(gen, e, code, t):
    return gen.as_list_code(code, t)


STREAM_LINES_KIND = Kind(
    "an iterable of str",
    lambda t: t == BOTTOM or (isinstance(t, (TList, TSet, TDeque, TVTuple, TIter)) and t.elem in (STR, BOTTOM)),
    _lines_code)
LIBS.iterable(TEXT_STREAM, STR)

STREAM_SLOTS = {"sys.stdin": "Stdin", "sys.stdout": "Stdout"}
STREAM_ACCESSORS = {
    **STREAM_SLOTS, "sys.__stdin__": "OriginalStdin", "sys.__stdout__": "OriginalStdout",
    "sys.__stderr__": "OriginalStderr",
}
for path, accessor in STREAM_ACCESSORS.items():
    LIBS.const(path, TEXT_STREAM, f"rt::{accessor}()")
    LIBS.module_paths.add(path)

STREAM_METHODS = (
    ("read", "StreamRead", STR, "size"),
    ("readline", "StreamReadline", STR, "size"),
    ("readlines", "StreamReadlines", TList(STR), "hint"),
)
STDIO_METHOD_RECEIVERS: dict[str, str] = {}
for name, cpp, returns, param in STREAM_METHODS:
    params = [P(param, OPT_INT_KIND, "std::nullopt")]
    LIBS.method(TEXT_STREAM, name, params, returns, f"rt::{cpp}({{self}}, {{{param}}})")
    for path, accessor in STREAM_ACCESSORS.items():
        method = f"{path}.{name}"
        receiver = f"rt::{accessor}()"
        STDIO_METHOD_RECEIVERS[method] = receiver
        LIBS.func(method, params, returns, f"rt::{cpp}({receiver}, {{{param}}})", callable_params=())

for name, cpp, params, returns, tail, callable_params in (
    ("write", "StreamWrite", [P("s", STR_KIND)], INT, ", {s}", (STR,)),
    ("writelines", "StreamWritelines", [P("lines", STREAM_LINES_KIND)], NONE, ", {lines}", ()),
    ("flush", "StreamFlush", [], NONE, "", ()),
    ("close", "StreamClose", [], NONE, "", ()),
    ("getvalue", "StreamGetvalue", [], STR, "", ()),
    ("fileno", "StreamFileno", [], INT, "", ()),
):
    LIBS.method(TEXT_STREAM, name, params, returns, f"rt::{cpp}({{self}}{tail})")
    for path, accessor in STREAM_ACCESSORS.items():
        method = f"{path}.{name}"
        receiver = f"rt::{accessor}()"
        STDIO_METHOD_RECEIVERS[method] = receiver
        LIBS.func(method, params, returns, f"rt::{cpp}({receiver}{tail})", callable_params=callable_params)
LIBS.attr(TEXT_STREAM, "closed", BOOL, "rt::StreamClosed({self})")
LIBS.attr(TEXT_STREAM, "mode", STR, "rt::StreamMode({self})")
for path, accessor in STREAM_ACCESSORS.items():
    LIBS.const(f"{path}.closed", BOOL, f"rt::StreamClosed(rt::{accessor}())")
for name, cpp, _, _ in STREAM_METHODS:
    method = f"sys.stdin.buffer.{name}"
    receiver = "rt::StreamBuffer(rt::Stdin(), rt::OriginalStdin())"
    STDIO_METHOD_RECEIVERS[method] = receiver
    wrapper, returns = ("BytesList", TList(BYTES)) if name == "readlines" else ("Bytes", BYTES)
    LIBS.func(method, [], returns, f"rt::{wrapper}(rt::{cpp}({receiver}))", callable_params=())
receiver = "rt::StreamBuffer(rt::Stdout(), rt::OriginalStdout())"
STDIO_METHOD_RECEIVERS["sys.stdout.buffer.write"] = receiver
LIBS.func("sys.stdout.buffer.write", [P("b", BYTES_KIND)], INT,
          f"rt::StreamWrite({receiver}, {{b}})", callable_params=(BYTES,))
for path, accessor, original in (
    ("sys.stdin", "Stdin", "OriginalStdin"),
    ("sys.stdout", "Stdout", "OriginalStdout"),
    ("sys.stderr", "OriginalStderr", "OriginalStderr"),
    ("sys.__stdin__", "OriginalStdin", "OriginalStdin"),
    ("sys.__stdout__", "OriginalStdout", "OriginalStdout"),
    ("sys.__stderr__", "OriginalStderr", "OriginalStderr"),
):
    LIBS.module_paths.add(f"{path}.buffer")
    method = f"{path}.buffer.fileno"
    receiver = f"rt::StreamBuffer(rt::{accessor}(), rt::{original}())"
    STDIO_METHOD_RECEIVERS[method] = receiver
    LIBS.func(method, [], INT, f"rt::StreamFileno({receiver})", callable_params=())
LIBS.func("sys.stderr.fileno", [], INT, "rt::StreamFileno(rt::OriginalStderr())", callable_params=())
STDIO_METHOD_RECEIVERS["sys.stderr.fileno"] = "rt::OriginalStderr()"
LIBS.func("sys.stderr.write", [P("s", STR_KIND)], INT, "rt::WriteErr({s})", callable_params=(STR,))
LIBS.func("sys.stderr.flush", [], NONE, "rt::FlushErr()", callable_params=())
LIBS.func("sys.setrecursionlimit", [P("limit", INT_KIND)], NONE, "rt::SetRecursionLimit({limit})")
LIBS.func("sys.set_int_max_str_digits", [P("maxdigits", INT_KIND)], NONE, "rt::Nop({maxdigits})")
LIBS.const("sys.maxsize", INT, "INT64_C(9223372036854775807)")
LIBS.const("sys.argv", TList(STR), "rt::Argv()")  # argv[0] is the executable name, not the script
LIBS.func("sys.gettrace", [], NONE, "rt::NoneType{{}}", callable_params=())
