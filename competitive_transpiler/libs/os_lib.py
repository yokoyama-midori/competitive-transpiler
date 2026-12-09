"""os: descriptor read, write, close, pipe, fstat (real system calls). C++ implementation: runtime/38_os_fd.h.
os.getenv is handled by the native call implementation."""

from __future__ import annotations

from ..types import BOOL, BYTES, INT, NONE, STR, TDict, TTuple
from .memoryview_lib import MEMORYVIEW
from .registry import BYTES_KIND, INT_KIND, LIBS, P, STR_KIND, Kind, _plain

LIBS.module("os", runtime=("38_os_fd",))

STAT = LIBS.opaque_type("os.stat_result", "rt::StatResult")  # only the st_size attribute

LIBS.func("os.read", [P("fd", INT_KIND), P("n", INT_KIND)], BYTES, "rt::OsRead({fd}, {n})")
BUFFER_KIND = Kind("bytes or memoryview", lambda t: t in (BYTES, MEMORYVIEW), _plain)
LIBS.func("os.write", [P("fd", INT_KIND), P("data", BUFFER_KIND)], INT, "rt::OsWrite({fd}, {data})")
LIBS.func("os.fstat", [P("fd", INT_KIND)], STAT, "rt::OsFstat({fd})")
LIBS.func("os.close", [P("fd", INT_KIND)], NONE, "rt::OsClose({fd})")
LIBS.func("os.pipe", [], TTuple((INT, INT)), "rt::OsPipe()")
LIBS.attr(STAT, "st_size", INT, "({self}).st_size")

LIBS.func("os.remove", [P("path", STR_KIND)], NONE, "rt::OsRemove({path})")
LIBS.func("os.unlink", [P("path", STR_KIND)], NONE, "rt::OsRemove({path})")
LIBS.func("os.getcwd", [], STR, "rt::OsGetcwd()")
LIBS.const("os.devnull", STR, 'rt::Str("/dev/null")')
LIBS.const("os.environ", TDict(STR, STR), "rt::Environ()")

# os.path (existence checks are selected by name in the C++ implementation 26_sys.h; getsize and join are in 38_os_fd.h)
LIBS.module("os.path", runtime=("38_os_fd",))
LIBS.func("os.path.exists", [P("path", STR_KIND)], BOOL, "rt::PathExists({path}, 0)")
LIBS.func("os.path.isfile", [P("path", STR_KIND)], BOOL, "rt::PathExists({path}, 1)")
LIBS.func("os.path.isdir", [P("path", STR_KIND)], BOOL, "rt::PathExists({path}, 2)")
LIBS.func("os.path.getsize", [P("path", STR_KIND)], INT, "rt::PathGetsize({path})")
LIBS.func("os.path.join", [P("a", STR_KIND)], STR, "",
          build=lambda v: "rt::PathJoin(" + v["a"] + "".join(", " + x for x in ([v["*"]] if v["*"] else [])) + ")",
          rest=P("p", STR_KIND))
